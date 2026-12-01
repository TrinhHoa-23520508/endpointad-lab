"""FR-MDL-001 / BR-03: đặc trưng chỉ fit trên train và không dùng trường cấm."""

from __future__ import annotations

from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from pipeline.common.errors import FEATURE_FORBIDDEN, PipelineError
from pipeline.models import features as F
from pipeline.models.config import FeatureConfig
from pipeline.schema import FORBIDDEN_FEATURE_FIELDS


@pytest.fixture(scope="module")
def train_w(processed_dir: Path) -> pd.DataFrame:
    df = pd.read_parquet(processed_dir / "track_W.parquet")
    return df[df["split"] == "train"].reset_index(drop=True)


def test_no_forbidden_features(train_w: pd.DataFrame) -> None:
    fp = F.FeaturePipeline(FeatureConfig(tfidf_max_features=30)).fit(train_w)
    sources = {col for group in F.FEATURE_SOURCES.values() for col in group}
    assert not sources & FORBIDDEN_FEATURE_FIELDS
    assert not set(fp.feature_names_) & FORBIDDEN_FEATURE_FIELDS
    poisoned = train_w.copy()
    for col in FORBIDDEN_FEATURE_FIELDS & set(poisoned.columns):
        poisoned[col] = poisoned[col].sample(frac=1.0, random_state=1).to_numpy()
    np.testing.assert_array_equal(fp.transform(train_w), fp.transform(poisoned))


def test_forbidden_source_raises(monkeypatch: pytest.MonkeyPatch, train_w: pd.DataFrame) -> None:
    monkeypatch.setitem(F.FEATURE_SOURCES, "leak", ("label",))
    with pytest.raises(PipelineError) as err:
        F.FeaturePipeline(FeatureConfig()).fit(train_w)
    assert err.value.code == FEATURE_FORBIDDEN


def test_transform_accepts_online_dicts_with_missing_columns(train_w: pd.DataFrame) -> None:
    fp = F.FeaturePipeline(FeatureConfig(tfidf_max_features=30)).fit(train_w)
    online = pd.DataFrame([{"event_code": "1", "process_name": "PsExec.exe", "ts": "2026-11-20T09:14:03.120Z"}])
    X = fp.transform(online)
    assert X.shape == (1, len(fp.feature_names_))
    assert X.dtype == F.FEATURE_DTYPE


def test_log_key_uses_top_processes_only() -> None:
    assert F.log_key("1", "cmd.exe", frozenset({"cmd.exe"})) == "1|cmd.exe"
    assert F.log_key("1", "evil.exe", frozenset({"cmd.exe"})) == "1|OTHER"
