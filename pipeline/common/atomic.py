"""Ghi thư mục đầu ra nguyên tử: ghi vào thư mục tạm rồi đổi tên; lỗi giữa chừng không đụng kết quả cũ."""

from __future__ import annotations

import os
import shutil
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path


@contextmanager
def atomic_output_dir(final_dir: Path) -> Iterator[Path]:
    final_dir = Path(final_dir)
    final_dir.parent.mkdir(parents=True, exist_ok=True)
    tmp_dir = final_dir.with_name(f".{final_dir.name}.tmp-{os.getpid()}")
    backup_dir = final_dir.with_name(f".{final_dir.name}.bak-{os.getpid()}")
    shutil.rmtree(tmp_dir, ignore_errors=True)
    tmp_dir.mkdir(parents=True)
    try:
        yield tmp_dir
    except BaseException:
        shutil.rmtree(tmp_dir, ignore_errors=True)
        raise
    _swap_in(tmp_dir, final_dir, backup_dir)


def _swap_in(tmp_dir: Path, final_dir: Path, backup_dir: Path) -> None:
    had_previous = final_dir.exists()
    if had_previous:
        os.replace(final_dir, backup_dir)
    try:
        os.replace(tmp_dir, final_dir)
    except OSError:
        if had_previous:
            os.replace(backup_dir, final_dir)
        raise
    if had_previous:
        shutil.rmtree(backup_dir, ignore_errors=True)
