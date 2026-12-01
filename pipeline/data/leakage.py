"""FR-DAT-010: kiểm rò rỉ cấy-vs-nền (đặc trưng phi nội dung) + kiểm toàn vẹn tập → leakage_report.json."""

from __future__ import annotations

import numpy as np
import pandas as pd
from sklearn.ensemble import RandomForestClassifier
from sklearn.model_selection import StratifiedKFold, cross_val_score

from pipeline.data.split import hosts_overlap
from pipeline.schema import EVENT_COLUMNS, FORBIDDEN_FEATURE_FIELDS

PASS, WARN, FAIL = "PASS", "WARN", "FAIL"
AUC_PASS_MAX = 0.75
AUC_WARN_MAX = 0.90
N_FOLDS = 5
BENIGN_PER_INJECTED = 20
NULL_PATTERN_FIELDS = 20
LENGTH_FIELDS = ("command_line", "target", "raw_message")
_SEVERITY = {PASS: 0, WARN: 1, FAIL: 2}
_LABEL_FIELDS = FORBIDDEN_FEATURE_FIELDS - {"host_id", "raw_message"}


def adversarial_features(df: pd.DataFrame) -> pd.DataFrame:
    """Mẫu null 20 trường, độ dài chuỗi, Δt tới sự kiện trước cùng host (log), giờ trong ngày."""
    null_fields = [c for c in EVENT_COLUMNS if c in df.columns and c not in _LABEL_FIELDS][:NULL_PATTERN_FIELDS]
    feats = {f"null_{c}": df[c].isna().astype(float) for c in null_fields}
    feats |= {f"log2len_{c}": _log2_bucket(df[c].fillna("").astype(str).str.len()) for c in LENGTH_FIELDS}
    ordered = df.sort_values(["host_id", "ts", "event_uid"], kind="mergesort")
    delta = ordered.groupby("host_id")["ts"].diff().dt.total_seconds().fillna(-1.0)
    feats["log_dt_prev_same_host"] = np.sign(delta) * np.log1p(delta.abs())
    feats["hour_of_day"] = df["ts"].dt.hour.astype(float)
    return pd.DataFrame(feats, index=df.index)


def _log2_bucket(lengths: pd.Series) -> pd.Series:
    """Độ dài theo bậc log2: bắt khác biệt định dạng (cắt cụt, XML vs CSV) mà không vân tay từng chuỗi cụ thể."""
    return np.floor(np.log2(lengths.astype(float) + 1.0))


def adversarial_check(test_w: pd.DataFrame, injected: pd.DataFrame, seed: int) -> dict[str, object]:
    benign = test_w[test_w["label"] == 0]
    if injected.empty or benign.empty:
        return {"id": "adversarial_auc", "result": WARN, "detail": "N/A: thiếu sự kiện cấy hoặc nền", "auc_mean": None}
    pool = pd.concat([benign, injected], ignore_index=True)
    feats = adversarial_features(pool)
    y = np.r_[np.zeros(len(benign)), np.ones(len(injected))]
    rng = np.random.default_rng(seed)
    n_benign = min(len(benign), BENIGN_PER_INJECTED * len(injected))
    idx = np.r_[rng.choice(len(benign), n_benign, replace=False), np.arange(len(benign), len(pool))]
    x_s, y_s = feats.to_numpy()[idx], y[idx]
    clf = RandomForestClassifier(n_estimators=100, max_depth=8, random_state=seed, n_jobs=1)
    folds = StratifiedKFold(n_splits=N_FOLDS, shuffle=True, random_state=seed)
    aucs = cross_val_score(clf, x_s, y_s, cv=folds, scoring="roc_auc")
    clf.fit(x_s, y_s)
    top = sorted(zip(feats.columns, clf.feature_importances_, strict=True), key=lambda p: -p[1])[:5]
    mean = float(aucs.mean())
    return {
        "id": "adversarial_auc",
        "result": _auc_verdict(mean),
        "detail": f"AUC 5-fold cấy-vs-nền = {mean:.3f} ± {aucs.std():.3f}",
        "auc_mean": round(mean, 4),
        "auc_std": round(float(aucs.std()), 4),
        "top_features": [{"feature": f, "importance": round(float(v), 4)} for f, v in top],
    }


def _auc_verdict(auc: float) -> str:
    if auc <= AUC_PASS_MAX:
        return PASS
    return WARN if auc <= AUC_WARN_MAX else FAIL


def split_disjoint_check(track_w: pd.DataFrame, track_l: pd.DataFrame) -> dict[str, object]:
    problems: list[str] = []
    uid_sets = [set(track_w.loc[track_w["split"] == s, "event_uid"]) for s in ("train", "val", "test")]
    if (uid_sets[0] & uid_sets[1]) or (uid_sets[0] & uid_sets[2]) or (uid_sets[1] & uid_sets[2]):
        problems.append("event_uid W xuất hiện ở nhiều split")
    if not _time_ordered(track_w):
        problems.append("W: khoảng thời gian train/val/test chồng lấn (chấp nhận khi policy=time_blocks)")
    overlap = hosts_overlap(track_l) if not track_l.empty else []
    if overlap:
        problems.append(f"L: {len(overlap)} host xuất hiện ở nhiều split")
    result = PASS if not problems else (WARN if all("time_blocks" in p for p in problems) else FAIL)
    return {"id": "split_disjoint", "result": result, "detail": "; ".join(problems) or "Không giao giữa các split"}


def _time_ordered(track_w: pd.DataFrame) -> bool:
    spans = track_w.groupby("split")["ts"].agg(["min", "max"])
    if not {"train", "val", "test"} <= set(spans.index):
        return False
    return spans.loc["train", "max"] < spans.loc["val", "min"] and spans.loc["val", "max"] < spans.loc["test", "min"]


def uid_unique_check(frames: list[pd.DataFrame]) -> dict[str, object]:
    uids = pd.concat([f["event_uid"] for f in frames], ignore_index=True)
    dups = int(uids.duplicated().sum())
    return {"id": "event_uid_unique", "result": PASS if dups == 0 else FAIL, "detail": f"{dups} event_uid trùng"}


def injected_only_in_test_check(injected: pd.DataFrame, track_w: pd.DataFrame) -> dict[str, object]:
    bad_split = int((injected["split"] != "test").sum()) if not injected.empty else 0
    bad_source = int((injected["label_source"] != "injected").sum()) if not injected.empty else 0
    test = track_w[track_w["split"] == "test"]
    outside = 0
    if not injected.empty and not test.empty:
        outside = int(((injected["ts"] < test["ts"].min()) | (injected["ts"] > test["ts"].max())).sum())
    ok = bad_split == bad_source == outside == 0
    detail = f"split≠test: {bad_split}; label_source≠injected: {bad_source}; ngoài khoảng test: {outside}"
    return {"id": "injected_only_in_test", "result": PASS if ok else FAIL, "detail": detail}


def technique_unseen_check(excluded: dict[str, str], injected_techniques: list[str]) -> dict[str, object]:
    if not excluded:
        return {
            "id": "injection_technique_unseen",
            "result": PASS,
            "detail": f"{len(injected_techniques)} technique cấy không có ở train/val",
        }
    return {
        "id": "injection_technique_unseen",
        "result": WARN,
        "detail": f"INJECTION_TECHNIQUE_SEEN – đã loại khỏi T3: {sorted(excluded)}",
    }


def verdict(checks: list[dict[str, object]]) -> str:
    return max((str(c["result"]) for c in checks), key=_SEVERITY.__getitem__, default=PASS)
