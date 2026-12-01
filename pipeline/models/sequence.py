"""FR-MDL-003: DeepLog và lstm_sup (torch tùy chọn); chấm điểm luồng theo host dùng chung offline/online.

Điểm sự kiện là nhân quả (chỉ dùng key quá khứ của cùng host) để điểm trực tuyến với bộ đệm 50 key
khớp điểm tính trước: DeepLog = tỷ lệ key ngoài top-g trong ≤ 50 vị trí gần nhất có đủ h key lịch sử
(cần ≥ h key trước sự kiện); lstm_sup = xác suất của cửa sổ 50 key kết thúc tại sự kiện.
"""

from __future__ import annotations

import json
import logging
import time
from collections import deque
from collections.abc import Sequence
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import numpy as np
from sklearn.metrics import average_precision_score

log = logging.getLogger(__name__)

try:
    import torch
    from torch import nn

    TORCH_AVAILABLE = True
except ImportError:  # pragma: no cover - phụ thuộc môi trường
    torch = None
    nn = None
    TORCH_AVAILABLE = False

TORCH_UNAVAILABLE = "TORCH_UNAVAILABLE"
PAD, UNK = 0, 1
BUFFER_SIZE = 50
DEFAULT_H = 10
DEFAULT_G = 9


class KeyVocab:
    def __init__(self, index: dict[str, int]) -> None:
        self.index = index

    @classmethod
    def build(cls, train_keys: Sequence[str]) -> KeyVocab:
        uniq = sorted(set(train_keys))
        return cls({k: i + 2 for i, k in enumerate(uniq)})

    @property
    def size(self) -> int:
        return len(self.index) + 2

    def encode(self, keys: Sequence[str]) -> np.ndarray:
        return np.array([self.index.get(k, UNK) for k in keys], dtype=np.int64)

    def to_json(self) -> dict[str, Any]:
        return {"pad": PAD, "unk": UNK, "keys": self.index}

    @classmethod
    def from_json(cls, data: dict[str, Any]) -> KeyVocab:
        return cls({str(k): int(v) for k, v in data["keys"].items()})


if TORCH_AVAILABLE:

    class DeepLogNet(nn.Module):
        def __init__(self, vocab_size: int, embedding: int = 32, hidden: int = 64, layers: int = 2) -> None:
            super().__init__()
            self.embed = nn.Embedding(vocab_size, embedding, padding_idx=PAD)
            self.lstm = nn.LSTM(embedding, hidden, num_layers=layers, batch_first=True)
            self.out = nn.Linear(hidden, vocab_size)

        def forward(self, ctx: torch.Tensor) -> torch.Tensor:
            hidden, _ = self.lstm(self.embed(ctx))
            return self.out(hidden[:, -1, :])

    class LstmSupNet(nn.Module):
        def __init__(self, vocab_size: int, embedding: int = 32, hidden: int = 64) -> None:
            super().__init__()
            self.embed = nn.Embedding(vocab_size, embedding, padding_idx=PAD)
            self.lstm = nn.LSTM(embedding, hidden, batch_first=True, bidirectional=True)
            self.attn = nn.Linear(2 * hidden, 1)
            self.out = nn.Linear(2 * hidden, 1)

        def forward(self, window: torch.Tensor) -> torch.Tensor:
            hidden, _ = self.lstm(self.embed(window))
            alpha = torch.softmax(self.attn(hidden).squeeze(-1), dim=1)
            context = (alpha.unsqueeze(-1) * hidden).sum(dim=1)
            return self.out(context).squeeze(-1)


@dataclass
class HostState:
    keys: deque = field(default_factory=lambda: deque(maxlen=BUFFER_SIZE))
    flags: deque = field(default_factory=lambda: deque(maxlen=BUFFER_SIZE))


class _Pending:
    __slots__ = ("idx",)

    def __init__(self, idx: int) -> None:
        self.idx = idx


@dataclass
class SequenceModels:
    """Mô hình chuỗi đã huấn luyện của một track (bất kỳ mô hình nào có thể vắng)."""

    vocab: KeyVocab
    deeplog: Any = None
    lstm_sup: Any = None
    h: int = DEFAULT_H
    g: int = DEFAULT_G
    window: int = BUFFER_SIZE
    configs: dict[str, dict[str, Any]] = field(default_factory=dict)

    @property
    def model_ids(self) -> list[str]:
        return [m for m in ("deeplog", "lstm_sup") if getattr(self, m) is not None]

    def score_stream(
        self, states: dict[str, HostState], hosts: Sequence[str], keys: Sequence[str]
    ) -> dict[str, np.ndarray]:
        """Chấm điểm sự kiện theo thứ tự cho trước, cập nhật bộ đệm theo host; thiếu lịch sử → NaN."""
        ids = self.vocab.encode(keys)
        contexts, windows, win_events, snapshots = [], [], [], []
        for event_idx, (host, key_id) in enumerate(zip(hosts, ids, strict=True)):
            state = states.setdefault(host, HostState())
            flag: object = None
            if self.deeplog is not None and len(state.keys) >= self.h:
                flag = _Pending(len(contexts))
                contexts.append(list(state.keys)[-self.h :] + [int(key_id)])
            state.flags.append(flag)
            snapshots.append(list(state.flags) if flag is not None else None)
            if self.lstm_sup is not None and len(state.keys) + 1 >= self.window:
                windows.append(list(state.keys)[-(self.window - 1) :] + [int(key_id)])
                win_events.append(event_idx)
            state.keys.append(int(key_id))
        misses = self._deeplog_misses(np.array(contexts, dtype=np.int64).reshape(-1, self.h + 1))
        out: dict[str, np.ndarray] = {}
        if self.deeplog is not None:
            out["deeplog"] = np.array([_mean_flags(s, misses) for s in snapshots], dtype=np.float64)
            _resolve(states, misses)
        if self.lstm_sup is not None:
            lstm = np.full(len(ids), np.nan)
            if windows:
                lstm[np.array(win_events)] = self._lstm_probs(np.array(windows, dtype=np.int64))
            out["lstm_sup"] = lstm
        return out

    def _deeplog_misses(self, rows: np.ndarray) -> np.ndarray:
        if self.deeplog is None or len(rows) == 0:
            return np.zeros(0, dtype=bool)
        with torch.no_grad():
            logits = _batched(self.deeplog, torch.from_numpy(rows[:, :-1]), 4096)
            k = min(self.g, logits.shape[1])
            top = torch.topk(logits, k=k, dim=1).indices.numpy()
        return ~(top == rows[:, -1:]).any(axis=1)

    def _lstm_probs(self, windows: np.ndarray) -> np.ndarray:
        with torch.no_grad():
            logits = _batched(self.lstm_sup, torch.from_numpy(windows), 2048)
        return torch.sigmoid(logits).numpy().astype(np.float64)

    def save(self, model_dir: Path) -> list[str]:
        files = []
        (model_dir / "key_vocab.json").write_text(json.dumps(self.vocab.to_json()), encoding="utf-8")
        for model_id in self.model_ids:
            net = getattr(self, model_id)
            path = model_dir / f"{model_id}.pt"
            torch.save({"config": self.configs[model_id], "state_dict": net.state_dict()}, path)
            files.append(path.name)
        return files

    @classmethod
    def load(cls, model_dir: Path, model_ids: Sequence[str]) -> SequenceModels | None:
        if not TORCH_AVAILABLE or not model_ids:
            return None
        vocab = KeyVocab.from_json(json.loads((model_dir / "key_vocab.json").read_text(encoding="utf-8")))
        models = cls(vocab=vocab)
        for model_id in model_ids:
            blob = torch.load(model_dir / f"{model_id}.pt", map_location="cpu", weights_only=True)
            models.attach(model_id, blob["state_dict"], blob["config"])
        return models

    def attach(self, model_id: str, state_dict: dict[str, Any], config: dict[str, Any]) -> None:
        net = _build_net(model_id, self.vocab.size, config)
        net.load_state_dict(state_dict)
        net.double().eval()
        setattr(self, model_id, net)
        self.configs[model_id] = dict(config)
        if model_id == "deeplog":
            self.h, self.g = int(config["h"]), int(config["g"])
        else:
            self.window = int(config["window"])


def _mean_flags(snapshot: list | None, misses: np.ndarray) -> float:
    if snapshot is None:
        return float("nan")
    values = [_flag_value(f, misses) for f in snapshot if f is not None]
    return float(sum(values)) / float(len(values))


def _flag_value(flag: object, misses: np.ndarray) -> bool:
    return bool(misses[flag.idx]) if isinstance(flag, _Pending) else bool(flag)


def _resolve(states: dict[str, HostState], misses: np.ndarray) -> None:
    for state in states.values():
        state.flags = deque(
            (_flag_value(f, misses) if f is not None else None for f in state.flags), maxlen=BUFFER_SIZE
        )


def _batched(net: Any, data: torch.Tensor, batch: int) -> torch.Tensor:
    parts = [net(data[i : i + batch]).double() for i in range(0, len(data), batch)]
    return torch.cat(parts) if parts else torch.zeros(0)


def _build_net(model_id: str, vocab_size: int, config: dict[str, Any]) -> Any:
    if model_id == "deeplog":
        return DeepLogNet(vocab_size, config["embedding"], config["hidden"], config["layers"])
    return LstmSupNet(vocab_size, config["embedding"], config["hidden"])


@dataclass(frozen=True)
class HostStreams:
    """Chuỗi key theo host (đã sắp ts, event_uid) của một split: (key_ids, labels) mỗi host."""

    streams: list[tuple[np.ndarray, np.ndarray]]

    @classmethod
    def build(cls, hosts: Sequence[str], key_ids: np.ndarray, labels: np.ndarray) -> HostStreams:
        by_host: dict[str, list[int]] = {}
        for i, host in enumerate(hosts):
            by_host.setdefault(host, []).append(i)
        return cls([(key_ids[idx], labels[idx]) for idx in by_host.values()])


@dataclass(frozen=True)
class TrainBudget:
    max_epochs: int
    patience: int
    timeout_seconds: float


def train_deeplog(
    train: HostStreams, val: HostStreams, vocab_size: int, params: dict[str, Any], seed: int
) -> tuple[Any, dict[str, Any], str | None]:
    """DeepLog chỉ trên cửa sổ train nhãn 0; dừng sớm theo loss next-key validation. Trả (net, config, note)."""
    torch.manual_seed(seed)
    h = int(params.get("h", DEFAULT_H))
    config = {
        "h": h,
        "g": int(params.get("g", DEFAULT_G)),
        "embedding": int(params.get("embedding", 32)),
        "hidden": int(params.get("hidden", 64)),
        "layers": int(params.get("layers", 2)),
    }
    x_tr, y_tr = _next_key_samples(train, h)
    x_va, y_va = _next_key_samples(val, h)
    net = DeepLogNet(vocab_size, config["embedding"], config["hidden"], config["layers"])
    loss_fn = nn.CrossEntropyLoss()

    def val_score() -> float:
        if len(x_va) == 0:
            return 0.0
        with torch.no_grad():
            return -float(loss_fn(_batched(net, torch.from_numpy(x_va), 4096).float(), torch.from_numpy(y_va)))

    def epoch(opt: Any, rng: np.random.Generator) -> None:
        _run_epoch(net, opt, rng, x_tr, lambda xb, yb: loss_fn(net(xb), yb), y_tr, int(params.get("batch_size", 1024)))

    note = _fit_loop(net, epoch, val_score, _budget(params), float(params.get("lr", 1e-3)), seed)
    return net, config, note


def train_lstm_sup(
    train: HostStreams, val: HostStreams, vocab_size: int, params: dict[str, Any], seed: int
) -> tuple[Any, dict[str, Any], str | None]:
    """BiLSTM + attention trên cửa sổ 50 key; BCE pos_weight; dừng sớm theo AUC-PR validation."""
    torch.manual_seed(seed)
    window = int(params.get("window", BUFFER_SIZE))
    config = {"window": window, "embedding": int(params.get("embedding", 32)), "hidden": int(params.get("hidden", 64))}
    rng = np.random.default_rng(seed)
    x_tr, y_tr = _window_samples(train, window, int(params.get("neg_stride", 1)), rng)
    x_va, y_va = _window_samples(val, window, 1, rng)
    net = LstmSupNet(vocab_size, config["embedding"], config["hidden"])
    pos_weight = torch.tensor([(len(y_tr) - y_tr.sum()) / max(y_tr.sum(), 1.0)], dtype=torch.float32)
    loss_fn = nn.BCEWithLogitsLoss(pos_weight=pos_weight)

    def val_score() -> float:
        if len(x_va) == 0 or y_va.sum() == 0:
            return 0.0
        with torch.no_grad():
            scores = _batched(net, torch.from_numpy(x_va), 2048).numpy()
        return float(average_precision_score(y_va, scores))

    def epoch(opt: Any, rng_: np.random.Generator) -> None:
        _run_epoch(net, opt, rng_, x_tr, lambda xb, yb: loss_fn(net(xb), yb), y_tr, int(params.get("batch_size", 256)))

    note = _fit_loop(net, epoch, val_score, _budget(params), float(params.get("lr", 1e-3)), seed)
    return net, config, note


def _budget(params: dict[str, Any]) -> TrainBudget:
    return TrainBudget(
        max_epochs=int(params.get("max_epochs", 10)),
        patience=int(params.get("patience", 3)),
        timeout_seconds=float(params.get("timeout_minutes", 30)) * 60.0,
    )


def _fit_loop(net: Any, epoch: Any, val_score: Any, budget: TrainBudget, lr: float, seed: int) -> str | None:
    opt = torch.optim.Adam(net.parameters(), lr=lr)
    rng = np.random.default_rng(seed)
    start = time.perf_counter()
    best, best_state, stale, note = -np.inf, None, 0, None
    for ep in range(budget.max_epochs):
        net.train()
        epoch(opt, rng)
        net.eval()
        score = val_score()
        log.info("epoch %d val=%.5f", ep + 1, score)
        if score > best + 1e-9:
            best, best_state, stale = score, {k: v.clone() for k, v in net.state_dict().items()}, 0
        else:
            stale += 1
        if stale >= budget.patience:
            break
        if time.perf_counter() - start > budget.timeout_seconds:
            note = "TIMEOUT"
            break
    if best_state is not None:
        net.load_state_dict(best_state)
    net.eval()
    return note


def _run_epoch(
    net: Any, opt: Any, rng: np.random.Generator, x: np.ndarray, loss_of: Any, y: np.ndarray, batch: int
) -> None:
    order = rng.permutation(len(x))
    for start in range(0, len(order), batch):
        idx = order[start : start + batch]
        xb = torch.from_numpy(x[idx])
        yb = torch.from_numpy(y[idx])
        opt.zero_grad()
        loss = loss_of(xb, yb)
        loss.backward()
        opt.step()


def _next_key_samples(streams: HostStreams, h: int) -> tuple[np.ndarray, np.ndarray]:
    xs, ys = [], []
    for keys, labels in streams.streams:
        if len(keys) <= h:
            continue
        ctx = np.lib.stride_tricks.sliding_window_view(keys, h + 1)
        lab = np.lib.stride_tricks.sliding_window_view(labels, h + 1).max(axis=1)
        clean = ctx[lab == 0]
        xs.append(clean[:, :h])
        ys.append(clean[:, h])
    if not xs:
        return np.zeros((0, h), dtype=np.int64), np.zeros(0, dtype=np.int64)
    return np.ascontiguousarray(np.concatenate(xs)), np.ascontiguousarray(np.concatenate(ys))


def _window_samples(
    streams: HostStreams, window: int, neg_stride: int, rng: np.random.Generator
) -> tuple[np.ndarray, np.ndarray]:
    xs, ys = [], []
    for keys, labels in streams.streams:
        if len(keys) < window:
            continue
        wins = np.lib.stride_tricks.sliding_window_view(keys, window)
        lab = labels[window - 1 :].astype(np.float32)
        keep = (lab > 0) | (np.arange(len(lab)) % max(neg_stride, 1) == 0)
        xs.append(wins[keep])
        ys.append(lab[keep])
    if not xs:
        return np.zeros((0, window), dtype=np.int64), np.zeros(0, dtype=np.float32)
    return np.ascontiguousarray(np.concatenate(xs)), np.ascontiguousarray(np.concatenate(ys))
