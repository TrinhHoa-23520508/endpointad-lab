"""TBD-01: dự phòng ATLASv2 cho track W. Chưa cài đặt – chỉ dùng khi nhóm chốt bỏ LMD-2023 (MAN-DATA-002/003)."""

from __future__ import annotations

from pathlib import Path

import pandas as pd

from pipeline.common.errors import CONFIG_INVALID, PipelineError
from pipeline.data.anonymize import Anonymizer


def load_atlasv2(raw_dir: Path, anonymizer: Anonymizer) -> tuple[pd.DataFrame, dict[str, int]]:
    raise PipelineError(
        CONFIG_INVALID,
        f"loader ATLASv2 chưa được cài đặt (TBD-01 chưa chốt); thư mục dự kiến {raw_dir}",
        "Đặt track_w.source: lmd2023 trong configs/bench.yaml, hoặc cài loader theo DATA_GUIDE §5 "
        "(ánh xạ Sysmon qua pipeline.data.sysmon.map_sysmon + nhãn theo thời gian tấn công s1).",
    )
