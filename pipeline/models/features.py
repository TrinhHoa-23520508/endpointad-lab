"""FR-MDL-001: biến đổi `endpoint_event` → ma trận đặc trưng; chỉ fit trên train; chặn trường cấm (BR-03)."""

from __future__ import annotations

import math
import re
from collections import Counter
from collections.abc import Iterable
from typing import Any

import numpy as np
import pandas as pd
from sklearn.feature_extraction.text import TfidfVectorizer

from pipeline.common.errors import FEATURE_FORBIDDEN, PipelineError
from pipeline.models.config import FeatureConfig
from pipeline.schema import BETH_FLAG_COLUMNS, FORBIDDEN_FEATURE_FIELDS

OTHER = "OTHER"
EVENT_CATEGORIES: tuple[str, ...] = ("process", "network", "file", "registry", "dns", "auth", "system")
STRING_INPUTS: tuple[str, ...] = (
    "event_category",
    "event_code",
    "process_name",
    "parent_process_name",
    "command_line",
    "target",
    "outcome",
)
FAIL_OUTCOMES = frozenset({"fail", "failure", "failed", "error", "denied", "negative"})
SYSTEM_PATH_MARKERS: tuple[str, ...] = ("\\windows\\", "\\system32\\", "/etc/", "/bin/", "/sbin/", "/usr/", "/proc/")
SPECIAL_CHARS = re.compile(r"[\\/|;&$%^`'\"=<>-]")
IP_PATTERN = re.compile(r"^\d{1,3}(\.\d{1,3}){3}(:\d+)?$")
PORT_PATTERN = re.compile(r":(\d{1,5})$")
PRIVILEGED_PORT_MAX = 1024

# Nguồn của từng nhóm đặc trưng: kiểm BR-03 bằng dữ liệu, không bằng lời hứa.
FEATURE_SOURCES: dict[str, tuple[str, ...]] = {
    "time": ("ts",),
    "category": ("event_category",),
    "code": ("event_code",),
    "command": ("command_line", "num_args"),
    "target": ("target",),
    "outcome": ("outcome",),
    "rarity": ("process_name", "parent_process_name", "event_code"),
    "beth": BETH_FLAG_COLUMNS,
    "tfidf": ("command_line",),
}


def assert_no_forbidden(source_columns: Iterable[str]) -> None:
    used = sorted(set(source_columns) & FORBIDDEN_FEATURE_FIELDS)
    if used:
        raise PipelineError(
            FEATURE_FORBIDDEN,
            f"đặc trưng dùng trường cấm {used} (BR-03)",
            "Bỏ các trường này khỏi FEATURE_SOURCES / cấu hình đặc trưng",
        )


def prepare_frame(df: pd.DataFrame) -> pd.DataFrame:
    """Chuẩn hóa khung đầu vào (offline Parquet hay online dict) về cùng kiểu: thiếu cột → rỗng."""
    out = pd.DataFrame(index=pd.RangeIndex(len(df)))
    for col in STRING_INPUTS:
        values = df[col] if col in df.columns else pd.Series([None] * len(df))
        out[col] = [_clean_str(v) for v in values]
    out["process_name"] = out["process_name"].str.lower()
    out["parent_process_name"] = out["parent_process_name"].str.lower()
    num_args = df["num_args"] if "num_args" in df.columns else pd.Series([None] * len(df))
    out["num_args"] = pd.to_numeric(pd.Series(list(num_args)), errors="coerce").fillna(-1.0).astype("float64")
    ts = df["ts"] if "ts" in df.columns else pd.Series([None] * len(df))
    out["ts"] = pd.to_datetime(pd.Series(list(ts)), utc=True, errors="coerce", format="mixed")
    for flag in BETH_FLAG_COLUMNS:
        values = df[flag] if flag in df.columns else pd.Series([False] * len(df))
        out[flag] = [1.0 if _truthy(v) else 0.0 for v in values]
    return out


def _clean_str(value: object) -> str:
    if value is None or (isinstance(value, float) and math.isnan(value)) or value is pd.NA:
        return ""
    return str(value)


def _truthy(value: object) -> bool:
    if value is None or value is pd.NA or (isinstance(value, float) and math.isnan(value)):
        return False
    if isinstance(value, str):
        return value.strip().lower() in {"1", "true", "yes"}
    return bool(value)


def log_key(event_code: str, process_name: str, top_processes: frozenset[str]) -> str:
    """FR-MDL-001(d): log key = (event_code, process_name nếu thuộc top-200 train, ngược lại OTHER)."""
    proc = process_name if process_name in top_processes else OTHER
    return f"{event_code}|{proc}"


def shannon_entropy(text: str) -> float:
    if not text:
        return 0.0
    counts = Counter(text)
    n = len(text)
    return float(-sum((c / n) * math.log2(c / n) for c in counts.values()))


class FeaturePipeline:
    """Đối tượng lưu thành `feature_pipeline.joblib` (ARTIFACT_CONTRACT §4)."""

    def __init__(self, config: FeatureConfig) -> None:
        self.config = config
        self.feature_names_: list[str] = []
        self.event_codes_: list[str] = []
        self.top_processes_: frozenset[str] = frozenset()
        self.use_beth_flags_: bool = False
        self._log_counts: dict[str, dict[str, int]] = {}
        self._n_train: int = 0
        self._tfidf: TfidfVectorizer | None = None

    def fit(self, train: pd.DataFrame) -> FeaturePipeline:
        assert_no_forbidden(col for group in FEATURE_SOURCES.values() for col in group)
        frame = prepare_frame(train)
        self._n_train = len(frame)
        codes = frame["event_code"].value_counts()
        self.event_codes_ = sorted(codes.index[: self.config.top_event_codes].tolist())
        procs = frame["process_name"][frame["process_name"] != ""].value_counts()
        self.top_processes_ = frozenset(procs.index[: self.config.top_processes].tolist())
        self.use_beth_flags_ = self.config.beth_flags and any(c in train.columns for c in BETH_FLAG_COLUMNS)
        self._log_counts = {
            "proc": frame["process_name"].value_counts().to_dict(),
            "parent": frame["parent_process_name"].value_counts().to_dict(),
            "pair": _pairs(frame).value_counts().to_dict(),
            "key": pd.Series(self._keys(frame)).value_counts().to_dict(),
        }
        self._fit_tfidf(frame["command_line"])
        self.feature_names_ = self._names()
        return self

    def _fit_tfidf(self, commands: pd.Series) -> None:
        docs = commands[commands != ""]
        if docs.empty:
            self._tfidf = None
            return
        vec = TfidfVectorizer(
            analyzer="char",
            ngram_range=(self.config.tfidf_ngram_min, self.config.tfidf_ngram_max),
            max_features=self.config.tfidf_max_features,
            lowercase=True,
            sublinear_tf=True,
            dtype=np.float64,
        )
        try:
            vec.fit(docs.tolist())
        except ValueError:
            self._tfidf = None
            return
        self._tfidf = vec

    def _names(self) -> list[str]:
        names = ["hour_sin", "hour_cos"]
        names += [f"category={c}" for c in (*EVENT_CATEGORIES, OTHER)]
        names += [f"event_code={c}" for c in (*self.event_codes_, OTHER)]
        names += ["num_args", "cmd_len", "cmd_entropy", "cmd_special_chars", "cmd_max_token_len"]
        names += ["target_len", "target_is_ip", "target_privileged_port", "target_system_path", "target_is_exe"]
        names += ["outcome_fail"]
        names += ["proc_rarity", "parent_rarity", "pair_rarity", "key_rarity"]
        if self.use_beth_flags_:
            names += list(BETH_FLAG_COLUMNS)
        if self._tfidf is not None:
            names += [f"cmd_tfidf[{g}]" for g in self._tfidf.get_feature_names_out()]
        return names

    def log_keys(self, df: pd.DataFrame) -> list[str]:
        return self._keys(prepare_frame(df))

    def _keys(self, frame: pd.DataFrame) -> list[str]:
        return [
            log_key(code, proc, self.top_processes_)
            for code, proc in zip(frame["event_code"], frame["process_name"], strict=True)
        ]

    def transform(self, df: pd.DataFrame) -> np.ndarray:
        frame = prepare_frame(df)
        blocks = [
            _time_block(frame["ts"]),
            _onehot(frame["event_category"], EVENT_CATEGORIES),
            _onehot(frame["event_code"], tuple(self.event_codes_)),
            _command_block(frame),
            _target_block(frame["target"]),
            frame["outcome"].map(_is_fail).to_numpy(dtype=np.float64)[:, None],
            self._rarity_block(frame),
        ]
        if self.use_beth_flags_:
            blocks.append(frame[list(BETH_FLAG_COLUMNS)].to_numpy(dtype=np.float64))
        sparse = self._tfidf.transform(frame["command_line"].tolist()) if self._tfidf is not None else None
        return _assemble(blocks, sparse)

    def _rarity_block(self, frame: pd.DataFrame) -> np.ndarray:
        cols = [
            _rarity(frame["process_name"], self._log_counts["proc"], self._n_train),
            _rarity(frame["parent_process_name"], self._log_counts["parent"], self._n_train),
            _rarity(_pairs(frame), self._log_counts["pair"], self._n_train),
            _rarity(pd.Series(self._keys(frame)), self._log_counts["key"], self._n_train),
        ]
        return np.column_stack(cols)


def _pairs(frame: pd.DataFrame) -> pd.Series:
    return frame["parent_process_name"] + "->" + frame["process_name"]


def _rarity(values: pd.Series, counts: dict[str, int], n_train: int) -> np.ndarray:
    freq = np.array([counts.get(v, 0) for v in values], dtype=np.float64)
    return -np.log((freq + 1.0) / (n_train + 1.0))


def _time_block(ts: pd.Series) -> np.ndarray:
    hours = (ts.dt.hour + ts.dt.minute / 60.0).fillna(0.0).to_numpy(dtype=np.float64)
    angle = 2.0 * np.pi * hours / 24.0
    return np.column_stack([np.sin(angle), np.cos(angle)])


def _onehot(values: pd.Series, vocab: tuple[str, ...]) -> np.ndarray:
    index = {v: i for i, v in enumerate(vocab)}
    out = np.zeros((len(values), len(vocab) + 1), dtype=np.float64)
    for row, value in enumerate(values):
        out[row, index.get(value, len(vocab))] = 1.0
    return out


def _command_block(frame: pd.DataFrame) -> np.ndarray:
    cmds = frame["command_line"]
    return np.column_stack(
        [
            frame["num_args"].to_numpy(dtype=np.float64),
            cmds.str.len().to_numpy(dtype=np.float64),
            np.array([shannon_entropy(c) for c in cmds], dtype=np.float64),
            np.array([len(SPECIAL_CHARS.findall(c)) for c in cmds], dtype=np.float64),
            np.array([max((len(t) for t in c.split()), default=0) for c in cmds], dtype=np.float64),
        ]
    )


def _target_block(targets: pd.Series) -> np.ndarray:
    lowered = targets.str.lower()
    return np.column_stack(
        [
            targets.str.len().to_numpy(dtype=np.float64),
            np.array([1.0 if IP_PATTERN.match(t) else 0.0 for t in targets]),
            np.array([_privileged_port(t) for t in targets]),
            np.array([1.0 if any(m in t for m in SYSTEM_PATH_MARKERS) else 0.0 for t in lowered]),
            np.array([1.0 if t.endswith((".exe", ".dll", ".ps1", ".bat")) else 0.0 for t in lowered]),
        ]
    )


def _privileged_port(target: str) -> float:
    match = PORT_PATTERN.search(target)
    if not match:
        return 0.0
    return 1.0 if int(match.group(1)) < PRIVILEGED_PORT_MAX else 0.0


def _is_fail(outcome: str) -> float:
    text = outcome.strip().lower()
    return 1.0 if text.startswith("-") or text in FAIL_OUTCOMES else 0.0


FEATURE_DTYPE = (
    np.float32
)  # cây (iforest/rf/xgb) vốn tính trên float32; giảm 1/2 RAM với LMD-2023 thật (~1,75 triệu dòng)
DENSE_CHUNK_ROWS = 100_000


def _assemble(blocks: list[np.ndarray], sparse: Any | None) -> np.ndarray:
    """Ghép các khối vào một ma trận float32 cấp phát một lần; TF-IDF thưa đổ theo lô (không tạo bản sao float64)."""
    n = len(blocks[0])
    widths = [b.shape[1] for b in blocks] + ([sparse.shape[1]] if sparse is not None else [])
    out = np.empty((n, sum(widths)), dtype=FEATURE_DTYPE)
    col = 0
    for block in blocks:
        out[:, col : col + block.shape[1]] = block
        col += block.shape[1]
    if sparse is not None:
        for start in range(0, n, DENSE_CHUNK_ROWS):
            out[start : start + DENSE_CHUNK_ROWS, col:] = sparse[start : start + DENSE_CHUNK_ROWS].toarray()
    return out
