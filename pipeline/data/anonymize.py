"""FR-DAT-005: ẩn danh host/user bằng HMAC-SHA-256(ANON_KEY), rút 8 hex; không lưu bảng ngược."""

from __future__ import annotations

import hashlib
import hmac
import os

import pandas as pd

from pipeline.common.errors import CONFIG_INVALID, PipelineError

ANON_KEY_ENV = "ANON_KEY"
SYNTHETIC_ANON_KEY = "demo"
HOST_PREFIX = "h_"
USER_PREFIX = "u_"
DIGEST_HEX_CHARS = 8


def anon_key_from_env(env: dict[str, str] | None = None) -> str:
    source = os.environ if env is None else env
    key = source.get(ANON_KEY_ENV, "").strip()
    if not key:
        raise PipelineError(
            CONFIG_INVALID,
            "thiếu biến môi trường ANON_KEY",
            "Đặt ANON_KEY trong .env (chuỗi bí mật bất kỳ, giữ cố định giữa các lần chạy) rồi chạy lại.",
        )
    return key


class Anonymizer:
    def __init__(self, key: str) -> None:
        if not key:
            raise PipelineError(CONFIG_INVALID, "ANON_KEY rỗng")
        self._key = key.encode()

    def token(self, value: str, prefix: str) -> str:
        digest = hmac.new(self._key, value.encode(), hashlib.sha256).hexdigest()
        return prefix + digest[:DIGEST_HEX_CHARS]

    def series(self, values: pd.Series, prefix: str) -> pd.Series:
        mapping = {v: self.token(str(v), prefix) for v in values.dropna().unique()}
        return values.map(mapping).astype(object).where(values.notna(), None)

    def hosts(self, values: pd.Series) -> pd.Series:
        return self.series(values, HOST_PREFIX)

    def users(self, values: pd.Series) -> pd.Series:
        return self.series(values, USER_PREFIX)
