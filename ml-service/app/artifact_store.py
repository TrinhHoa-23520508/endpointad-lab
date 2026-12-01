"""Nạp artifact đang hoạt động và thay thế nguyên tử khi reload (ML_SERVICE_CONTRACT §5, FR-ING-003)."""

from __future__ import annotations

import json
import logging
import re
import threading
from collections.abc import Callable
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Protocol

from app.errors import artifact_incomplete
from pipeline.schema import CONTRACT_VERSION, TRACKS

logger = logging.getLogger(__name__)

RUN_ID_PATTERN = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{0,127}$")
WARMUP_EVENT: dict[str, Any] = {
    "event_uid": "warmup",
    "ts": "2026-01-01T00:00:00.000Z",
    "host_id": "h_warmup00",
    "os_family": "windows",
    "log_channel": "sysmon",
    "event_code": "1",
    "event_category": "process",
    "user": "u_warmup00",
    "process_name": "cmd.exe",
    "parent_process_name": "explorer.exe",
    "command_line": "cmd.exe /c whoami",
    "target": None,
    "outcome": None,
    "num_args": 2,
}


def warmup_event(track: str) -> dict[str, Any]:
    if track == "W":
        return dict(WARMUP_EVENT)
    return dict(WARMUP_EVENT, os_family="linux", log_channel="ebpf", event_code="execve", event_category=None)


class Scorer(Protocol):
    track: str
    models: list[str]
    tau_ens: float

    def predict(self, events: list[dict[str, Any]]) -> list[dict[str, Any]]: ...


ScorerLoader = Callable[[Path, str], Scorer]


def default_scorer_loader(artifact_dir: Path, track: str) -> Scorer:
    from pipeline.models.runtime import TrackScorer

    return TrackScorer.load(artifact_dir, track)


@dataclass
class LoadedTrack:
    scorer: Scorer
    lock: threading.Lock = field(default_factory=threading.Lock)

    def predict(self, events: list[dict[str, Any]]) -> list[dict[str, Any]]:
        # Bộ đệm chuỗi theo host trong scorer không an toàn đa luồng.
        with self.lock:
            return self.scorer.predict(events)


@dataclass(frozen=True)
class LoadedArtifact:
    run_id: str
    manifest: dict[str, Any]
    registry: list[dict[str, Any]]
    tracks: dict[str, LoadedTrack]

    def loaded_models(self) -> dict[str, list[str]]:
        return {track: list(loaded.scorer.models) for track, loaded in self.tracks.items()}


def _read_json(path: Path) -> Any:
    return json.loads(path.read_text(encoding="utf-8"))


def read_manifest(run_dir: Path) -> dict[str, Any] | None:
    try:
        manifest = _read_json(run_dir / "manifest.json")
    except (OSError, ValueError):
        return None
    if not isinstance(manifest, dict) or manifest.get("contract_version") != CONTRACT_VERSION:
        return None
    return manifest


def _tracks_with_models(registry: list[dict[str, Any]]) -> list[str]:
    ok_tracks = {
        entry.get("track") for entry in registry if entry.get("status") == "OK" and entry.get("family") != "ensemble"
    }
    return [track for track in TRACKS if track in ok_tracks]


def _warm_up(scorer: Scorer, track: str) -> None:
    """Chạy một lần để nạp lười/JIT xong trước request đầu; xóa bộ đệm chuỗi để không lẫn sự kiện giả."""
    scorer.predict([warmup_event(track)])
    reset_buffers = getattr(scorer, "reset_buffers", None)
    if callable(reset_buffers):
        reset_buffers()


def load_artifact(run_dir: Path, scorer_loader: ScorerLoader) -> LoadedArtifact:
    manifest = read_manifest(run_dir)
    if manifest is None:
        raise artifact_incomplete(f"Thiếu hoặc sai manifest.json (contract {CONTRACT_VERSION})")
    try:
        registry = _read_json(run_dir / "model_registry.json")
    except (OSError, ValueError) as exc:
        raise artifact_incomplete("Thiếu hoặc sai model_registry.json") from exc
    tracks: dict[str, LoadedTrack] = {}
    for track in _tracks_with_models(registry):
        try:
            scorer = scorer_loader(run_dir, track)
            _warm_up(scorer, track)
        except Exception as exc:
            logger.exception("track_load_failed", extra={"track": track})
            raise artifact_incomplete(f"Không nạp được mô hình track {track}: {type(exc).__name__}") from exc
        tracks[track] = LoadedTrack(scorer)
    if not tracks:
        raise artifact_incomplete("Artifact không có mô hình khả dụng cho track nào")
    return LoadedArtifact(manifest.get("run_id") or run_dir.name, manifest, registry, tracks)


class ArtifactStore:
    """Giữ một tham chiếu bất biến tới artifact hoạt động; reload tải xong mới hoán đổi."""

    def __init__(self, artifact_dir: Path, scorer_loader: ScorerLoader = default_scorer_loader) -> None:
        self._artifact_dir = artifact_dir
        self._scorer_loader = scorer_loader
        self._active: LoadedArtifact | None = None
        self._reload_lock = threading.Lock()

    @property
    def active(self) -> LoadedArtifact | None:
        return self._active

    def candidate_run_ids(self) -> list[str]:
        if not self._artifact_dir.is_dir():
            return []
        names = [p.name for p in self._artifact_dir.iterdir() if p.is_dir() and RUN_ID_PATTERN.match(p.name)]
        return [name for name in sorted(names, reverse=True) if read_manifest(self._artifact_dir / name)]

    def load_initial(self, preferred_run_id: str | None) -> None:
        candidates = [preferred_run_id] if preferred_run_id else self.candidate_run_ids()
        for run_id in candidates:
            try:
                self.reload(run_id)
                return
            except Exception as exc:
                logger.warning("artifact_skip", extra={"run_id": run_id, "reason": str(exc)})
        logger.warning("no_artifact_loaded", extra={"artifact_dir": str(self._artifact_dir)})

    def reload(self, run_id: str | None) -> LoadedArtifact:
        with self._reload_lock:
            target = run_id or next(iter(self.candidate_run_ids()), None)
            if not target or not RUN_ID_PATTERN.match(target):
                raise artifact_incomplete("run_id không hợp lệ hoặc không có artifact")
            run_dir = self._artifact_dir / target
            if not run_dir.is_dir():
                raise artifact_incomplete(f"Không tìm thấy artifact {target}")
            loaded = load_artifact(run_dir, self._scorer_loader)
            self._active = loaded
            logger.info("artifact_loaded", extra={"run_id": loaded.run_id, "tracks": list(loaded.tracks)})
            return loaded
