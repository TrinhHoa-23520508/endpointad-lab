"""Bộ sinh dữ liệu tổng hợp đúng PROCESSED_DATA_CONTRACT (demo/CI): `python -m pipeline.data synth`.

Track W: log Sysmon giả lập 8 host × 3 ngày, ~3% dương là chuỗi di chuyển ngang (EoRS: psexec/wmic/sc; EoHT:
wmiexec/smbexec kiểu pass-the-hash) xen sự kiện trông bình thường; có hoạt động quản trị hợp lệ giống tấn công
(âm khó) để metric không quá đẹp. Track L: eBPF kiểu BETH, train/val không có dương (T2 có giám sát = N/A).
T3: 7 mẫu tấn công tổng hợp của 6 technique không có ở train/val, cấy 3 lần mỗi mẫu vào khoảng test.
Bản ghi thô đi qua đúng bộ ánh xạ của dữ liệu thật (`map_sysmon`, `map_beth`).
"""

from __future__ import annotations

import base64
import hashlib
import string
from dataclasses import dataclass
from pathlib import Path

import numpy as np
import pandas as pd

from pipeline.data.anonymize import SYNTHETIC_ANON_KEY, Anonymizer
from pipeline.data.beth import BETH_COLUMNS, map_beth
from pipeline.data.bundle import ProcessedBundle, write_bundle
from pipeline.data.events import event_uids
from pipeline.data.inject import InjectConfig, inject
from pipeline.data.lmd import label_lmd
from pipeline.data.reports import SourceInfo
from pipeline.data.split import host_split_report, split_by_time
from pipeline.data.synth_templates import (
    DISCOVERY,
    FILLERS_DST,
    LATERAL_CHAINS,
    LIN_BENIGN,
    LIN_EVENT_IDS,
    LIN_EVIL,
    T3_SAMPLES,
    WIN_BENIGN,
    LinTpl,
    Step,
    WinTpl,
)
from pipeline.data.sysmon import map_sysmon

SYNTHETIC = "synthetic"
GENERATOR_VERSION = "1"
W_START = pd.Timestamp("2026-11-02T00:00:00Z")
W_DAYS = 3
L_START = pd.Timestamp("2026-11-05T00:00:00Z")
SAMPLE_START = pd.Timestamp("2019-03-01T09:00:00Z")
N_LATERAL_CHAINS = 170
FILLER_PROB = 0.35
USER_CODES = frozenset({"1", "3", "11", "22", "23"})
SYSTEM_USER = r"NT AUTHORITY\SYSTEM"
SECONDS_PER_DAY = 86400.0
MEAN_BURST_SIZE = 6
BURST_GAP_SECONDS = 5.0
SAMPLE_FILLER_PROB = 0.6


@dataclass(frozen=True)
class WinHost:
    name: str
    kind: int  # 0 máy trạm, 1 máy chủ, 2 máy quản trị (chỉ số trọng số WinTpl.w)
    user: str
    ip: str
    n_events: int


W_HOSTS: tuple[WinHost, ...] = (
    WinHost("WS-01", 0, "alice", "10.0.2.11", 7200),
    WinHost("WS-02", 0, "bob", "10.0.2.12", 7200),
    WinHost("WS-03", 0, "carol", "10.0.2.13", 7200),
    WinHost("WS-04", 0, "dave", "10.0.2.14", 7200),
    WinHost("WS-05", 0, "erin", "10.0.2.15", 7200),
    WinHost("WS-06", 0, "frank", "10.0.2.16", 7200),
    WinHost("SRV-FILE01", 1, "svc_backup", "10.0.1.20", 8000),
    WinHost("ADM-01", 2, "itadmin", "10.0.3.5", 7000),
)


@dataclass(frozen=True)
class LinHost:
    name: str
    split: str
    n_benign: int
    n_evil: int


L_HOSTS: tuple[LinHost, ...] = (
    LinHost("ip-10-100-1-34", "train", 5000, 0),
    LinHost("ip-10-100-1-79", "train", 5000, 0),
    LinHost("ip-10-100-1-105", "train", 5000, 0),
    LinHost("ip-10-100-1-120", "train", 4500, 0),
    LinHost("ip-10-100-1-217", "train", 4500, 0),
    LinHost("ip-10-100-1-55", "val", 4000, 0),
    LinHost("ip-10-100-1-169", "val", 4000, 0),
    LinHost("ip-10-100-1-4", "test", 3300, 800),
    LinHost("ip-10-100-1-26", "test", 3200, 700),
)

_DOCS = ("report", "budget_2026", "invoice", "meeting_notes", "plan_Q4", "hop_dong", "bao_cao", "draft", "slides")
_CHOICES: dict[str, tuple[str, ...]] = {
    "svc": ("Dnscache", "BITS", "wuauserv", "Schedule", "LanmanWorkstation", "EventLog", "CryptSvc", "Winmgmt"),
    "svcgroup": (
        "netsvcs",
        "LocalServiceNetworkRestricted",
        "NetworkService",
        "utcsvc",
        "LocalSystemNetworkRestricted",
    ),
    "cpl": ("desk.cpl", "ncpa.cpl", "appwiz.cpl", "timedate.cpl"),
    "teams_port": ("3478", "3479", "443"),
    "dll": (
        "ntdll",
        "kernel32",
        "KernelBase",
        "user32",
        "advapi32",
        "crypt32",
        "wininet",
        "mswsock",
        "ws2_32",
        "combase",
        "sechost",
        "bcrypt",
        "rpcrt4",
        "ole32",
    ),
    "sysproc": ("svchost.exe", "lsass.exe", "explorer.exe", "services.exe"),
    "pf": ("CHROME.EXE", "SVCHOST.EXE", "CONHOST.EXE", "WINWORD.EXE", "TASKHOSTW.EXE", "CMD.EXE"),
    "dept": ("Finance", "HR", "Sales", "IT"),
    "regval": ("Start", "Type", "ServiceDll", "LastUpdate", "ErrorControl", "Version", "State"),
    "site": (
        "google.com",
        "microsoft.com",
        "github.com",
        "stackoverflow.com",
        "youtube.com",
        "vnexpress.net",
        "facebook.com",
        "uit.edu.vn",
        "office.com",
        "zalo.me",
    ),
    "dns_internal": ("dc01.corp.local", "srv-file01.corp.local", "wpad.corp.local", "_ldap._tcp.dc._msdcs.corp.local"),
    "c2_domain": ("cdn-update.net", "msupdate-check.com", "telemetry-cloud.org", "static-assets.io"),
    "c2_port": ("443", "8080", "4444", "8443"),
    "miner": ("xmrig", "kdevtmpfsi", "kinsing"),
    "pool_port": ("3333", "4444", "5555", "14444"),
    "user_path": (
        "/home/ubuntu/.bashrc",
        "/etc/ld.so.cache",
        "/lib/x86_64-linux-gnu/libc.so.6",
        "/usr/lib/locale/locale-archive",
        "/etc/nsswitch.conf",
        "/home/ubuntu/.profile",
    ),
    "sys_path": (
        "/proc/self/mountinfo",
        "/sys/fs/cgroup/memory/memory.stat",
        "/etc/localtime",
        "/proc/1/stat",
        "/run/systemd/units/invocation",
    ),
    "pymod": ("os", "json", "subprocess", "socket", "re", "encodings/utf_8"),
}
_PSEXEC_NAMES = ("PsExec.exe", "PsExec64.exe", "PsExec64.exe", "svchost64.exe")
_BENIGN_EXT_IPS = 150
_C2_IPS = 12


class Filler(dict):
    """Điền placeholder: khóa có sẵn trong ngữ cảnh, khóa thiếu được sinh ngẫu nhiên (có seed) và ghi nhớ."""

    def __init__(self, rng: np.random.Generator, pools: dict[str, list[str]], ctx: dict[str, str]) -> None:
        super().__init__(ctx)
        self._rng = rng
        self._pools = pools

    def pick(self, options: tuple[str, ...] | list[str]) -> str:
        return options[int(self._rng.integers(len(options)))]

    def __missing__(self, key: str) -> str:
        value = self._generate(key)
        self[key] = value
        return value

    def _generate(self, key: str) -> str:
        if key in _CHOICES:
            return self.pick(_CHOICES[key])
        if key in self._pools:
            return self.pick(self._pools[key])
        if key.startswith("n") and key[1:].isdigit():
            return "".join(self.pick(string.digits) for _ in range(int(key[1:])))
        if key in ("hex", "hex6"):
            return "".join(self.pick("0123456789abcdef") for _ in range(8 if key == "hex" else 6))
        if key == "disc_exe":
            return self["disc"].split()[0] + ".exe"
        return self._generate_special(key)

    def _generate_special(self, key: str) -> str:
        if key == "guid":
            raw = "".join(self.pick("0123456789ABCDEF") for _ in range(32))
            return f"{raw[:8]}-{raw[8:12]}-{raw[12:16]}-{raw[16:20]}-{raw[20:]}"
        if key == "doc":
            return f"{self.pick(_DOCS)}_{int(self._rng.integers(1, 40))}"
        if key == "disc":
            return self.pick(DISCOVERY)
        if key == "pw":
            return "".join(self.pick(string.ascii_letters + string.digits) for _ in range(10))
        if key == "b64":
            payload = bytes(self._rng.integers(0, 256, size=90, dtype=np.uint8).tolist())
            return base64.b64encode(payload).decode()
        if key == "svcname":
            return "".join(self.pick(string.ascii_uppercase) for _ in range(int(self._rng.integers(5, 9))))
        if key == "psexec":
            return self.pick(_PSEXEC_NAMES)
        if key == "payload":
            return self.pick(
                (
                    r"whoami > C:\Windows\Temp\o.txt",
                    r"net user /domain > C:\Windows\Temp\u.txt",
                    r"tasklist /v > C:\Windows\Temp\t.txt",
                    "ipconfig /all",
                )
            )
        if key in ("ext_ip", "aws_ip", "int_ip"):
            return self.pick(self._pools["benign_ext_ip" if key != "int_ip" else "int_ip"])
        raise KeyError(key)


def _fill(text: str | None, filler: Filler) -> str | None:
    return None if text is None else text.format_map(filler)


def _pools(rng: np.random.Generator) -> dict[str, list[str]]:
    def ips(n: int, first: tuple[int, ...]) -> list[str]:
        return [
            f"{first[int(rng.integers(len(first)))]}.{rng.integers(1, 255)}.{rng.integers(1, 255)}."
            f"{rng.integers(1, 255)}"
            for _ in range(n)
        ]

    return {
        "benign_ext_ip": ips(_BENIGN_EXT_IPS, (13, 20, 40, 52, 104, 142, 172, 216)),
        "c2_ip": ips(_C2_IPS, (45, 89, 185, 193)),
        "int_ip": [h.ip for h in W_HOSTS],
        "ws_ip": [h.ip for h in W_HOSTS if h.kind == 0],
    }


def _image_path(proc: str) -> str:
    if proc == "System":
        return "System"
    if proc in ("chrome.exe",):
        return r"C:\Program Files\Google\Chrome\Application" + "\\" + proc
    return r"C:\Windows\System32" + "\\" + proc


def _sysmon_record(tpl: WinTpl, filler: Filler, host: WinHost, ts: pd.Timestamp) -> dict[str, object]:
    proc = _fill(tpl.proc, filler) or ""
    target = _fill(tpl.target, filler)
    user = SYSTEM_USER if tpl.system_user else f"CORP\\{filler['user']}"
    rec: dict[str, object] = {
        "EventID": int(tpl.code),
        "UtcTime": ts,
        "Computer": f"{host.name}.corp.local",
        "User": user if tpl.code in USER_CODES else None,
        "Image": _image_path(proc) if tpl.code != "10" else None,
        "SourceImage": _image_path(proc) if tpl.code == "10" else None,
        "ParentImage": _image_path(_fill(tpl.parent, filler)) if tpl.parent else None,
        "CommandLine": _fill(tpl.cmd, filler),
    }
    rec |= _target_fields(tpl.code, target)
    return rec


def _target_fields(code: str, target: str | None) -> dict[str, object]:
    if target is None:
        return {}
    if code == "3":
        ip, port = target.rsplit(":", 1)
        return {"DestinationIp": ip, "DestinationPort": port}
    field = {
        "7": "ImageLoaded",
        "10": "TargetImage",
        "12": "TargetObject",
        "13": "TargetObject",
        "17": "PipeName",
        "18": "PipeName",
        "22": "QueryName",
    }.get(code, "TargetFilename")
    return {field: target}


def _host_ctx(host: WinHost, rng: np.random.Generator) -> dict[str, str]:
    peers = [h for h in W_HOSTS if h.name != host.name]
    peer = peers[int(rng.integers(len(peers)))]
    sid = "S-1-5-21-" + "-".join(str(int(rng.integers(10**8, 10**9))) for _ in range(3)) + "-1104"
    return {
        "user": host.user,
        "sid": sid,
        "peer": peer.name,
        "peer_ip": peer.ip,
        "fileserver": "SRV-FILE01",
        "fileserver_ip": "10.0.1.20",
    }


def _diurnal_offsets(rng: np.random.Generator, n: int, kind: int) -> np.ndarray:
    """Sự kiện đến theo cụm (một hành động sinh nhiều sự kiện cách nhau vài giây), tâm cụm theo nhịp ngày."""
    work_share = (0.8, 0.0, 0.85)[kind]
    n_bursts = max(n // MEAN_BURST_SIZE, 1)
    day = rng.integers(0, W_DAYS, size=n_bursts).astype(float)
    working = rng.random(n_bursts) < work_share
    hour = np.where(working, rng.uniform(7.5, 18.5, size=n_bursts), rng.uniform(0, 24, size=n_bursts))
    centers = day * SECONDS_PER_DAY + hour * 3600.0
    burst = np.sort(rng.integers(0, n_bursts, size=n))
    gaps = pd.Series(rng.exponential(BURST_GAP_SECONDS, size=n))
    within = gaps.groupby(burst).cumsum().to_numpy()
    return centers[burst] + within


def _benign_w(rng: np.random.Generator, pools: dict[str, list[str]]) -> list[dict[str, object]]:
    records: list[dict[str, object]] = []
    for host in W_HOSTS:
        weights = np.array([t.w[host.kind] for t in WIN_BENIGN], dtype=float)
        choice = rng.choice(len(WIN_BENIGN), size=host.n_events, p=weights / weights.sum())
        offsets = _diurnal_offsets(rng, host.n_events, host.kind)
        base_ctx = _host_ctx(host, rng)
        for idx, off in zip(choice, offsets, strict=True):
            ctx = base_ctx | _host_ctx(host, rng) | {"sid": base_ctx["sid"]}
            filler = Filler(rng, pools, ctx)
            rec = _sysmon_record(WIN_BENIGN[idx], filler, host, W_START + pd.Timedelta(seconds=float(off)))
            records.append(rec | {"Label": "Normal"})
    return records


def _chain_start(rng: np.random.Generator) -> pd.Timestamp:
    day = int(rng.integers(0, W_DAYS))
    hour = rng.uniform(8, 19) if rng.random() < 0.7 else rng.uniform(0, 23)
    return W_START + pd.Timedelta(seconds=day * SECONDS_PER_DAY + hour * 3600.0)


def _lateral_chain(rng: np.random.Generator, pools: dict[str, list[str]]) -> list[dict[str, object]]:
    probs = np.array([p for _, _, p in LATERAL_CHAINS])
    label, steps, _ = LATERAL_CHAINS[int(rng.choice(len(LATERAL_CHAINS), p=probs / probs.sum()))]
    dst = W_HOSTS[int(rng.integers(len(W_HOSTS)))]
    sources = [h for h in W_HOSTS if h.name != dst.name and h.kind != 1]
    src = sources[int(rng.integers(len(sources)))]
    chain_ctx = {"dst_ip": dst.ip, "src_name": src.name, "user": src.user, "ext_ip": pools["c2_ip"][0]}
    chain_ctx |= {
        k: Filler(rng, pools, {})[k]
        for k in ("svcname", "n10", "n6", "pw", "psexec", "payload", "c2_domain", "c2_port")
    }
    chain_ctx["ext_ip"] = pools["c2_ip"][int(rng.integers(len(pools["c2_ip"])))]
    ts = _chain_start(rng)
    records: list[dict[str, object]] = []
    for step in _with_fillers(steps, rng):
        ts += pd.Timedelta(seconds=float(rng.uniform(0.2, step.gap)))
        host = src if step.on == "src" else dst
        ctx = _host_ctx(host, rng) | chain_ctx | ({"user": dst.user} if step.on == "dst" else {})
        rec = _sysmon_record(step.tpl, Filler(rng, pools, ctx), host, ts)
        records.append(rec | {"Label": label})
    return records


def _with_fillers(steps: tuple[Step, ...], rng: np.random.Generator, prob: float = FILLER_PROB) -> list[Step]:
    out: list[Step] = []
    for step in steps:
        out.append(step)
        if rng.random() < prob:
            out.append(FILLERS_DST[int(rng.integers(len(FILLERS_DST)))])
    return out


def generate_track_w_raw(rng: np.random.Generator) -> pd.DataFrame:
    pools = _pools(rng)
    records = _benign_w(rng, pools)
    for _ in range(N_LATERAL_CHAINS):
        records.extend(_lateral_chain(rng, pools))
    return pd.DataFrame.from_records(records)


def _map_w(raw: pd.DataFrame, anonymizer: Anonymizer) -> pd.DataFrame:
    ordered = raw.sort_values("UtcTime", kind="mergesort").reset_index(drop=True)
    mapped = map_sysmon(ordered.drop(columns=["Label"]), SYNTHETIC, "synthetic_W.csv", anonymizer)
    return label_lmd(mapped, ordered["Label"])


def generate_attack_samples(rng: np.random.Generator, anonymizer: Anonymizer) -> pd.DataFrame:
    pools = _pools(rng)
    victim = WinHost("VICTIM-PC", 0, "victim", "192.168.56.10", 0)
    frames = []
    for i, (sample_id, technique, steps) in enumerate(T3_SAMPLES):
        ts = SAMPLE_START + pd.Timedelta(days=i * 3)
        ctx = {
            "user": victim.user,
            "sid": "S-1-5-21-1-2-3-1001",
            "peer_ip": "192.168.56.20",
            "ext_ip": pools["c2_ip"][i % len(pools["c2_ip"])],
        }
        records = []
        for step in _with_fillers(steps, rng, SAMPLE_FILLER_PROB):
            ts += pd.Timedelta(seconds=float(rng.uniform(0.2, step.gap)))
            records.append(_sysmon_record(step.tpl, Filler(rng, pools, dict(ctx)), victim, ts))
        mapped = map_sysmon(pd.DataFrame.from_records(records), SYNTHETIC, f"synthetic/{sample_id}.evtx", anonymizer)
        frames.append(mapped.assign(sample_id=sample_id, attack_technique=technique))
    return pd.concat(frames, ignore_index=True)


def _lin_record(tpl: LinTpl, filler: Filler, host: LinHost, ts_s: float, evil: bool) -> dict[str, object]:
    proc = _fill(tpl.proc, filler) or ""
    target = _fill(tpl.target, filler)
    ip, port = target.rsplit(":", 1) if target and ":" in target else ("", "")
    argv = repr([proc, *(["-c", filler["hex"]] if tpl.event_name == "execve" else [])])
    args = (tpl.args or "[]").format_map(
        Filler(
            filler._rng,
            filler._pools,
            {
                "path": target or "",
                "flags": "O_RDONLY|O_CLOEXEC",
                "fd": str(int(filler._rng.integers(3, 40))),
                "argv": argv,
                "ip": ip,
                "port": port,
                "n2": filler["n2"],
                "n4": filler["n4"],
            },
        )
    )
    uid = 0 if tpl.uid == "root" else 1000
    if evil and filler._rng.random() < 0.35:
        uid = 1001
    pid = 1 if proc == "systemd" else int(filler._rng.integers(100, 32000))
    ppid = (
        0
        if tpl.parent == "systemd" and proc == "systemd"
        else (1 if tpl.parent == "systemd" else int(filler._rng.integers(100, 32000)))
    )
    ret = {"zero": 0, "pos": int(filler._rng.integers(1, 40)), "neg": -int(filler._rng.choice([2, 11, 115]))}[tpl.ret]
    in_container = proc in ("containerd", "dockerd") and filler._rng.random() < 0.3
    return {
        "timestamp": ts_s,
        "processId": pid,
        "threadId": pid,
        "parentProcessId": ppid,
        "userId": uid,
        "mountNamespace": 4026532231 if in_container else 4026531840,
        "processName": proc,
        "hostName": host.name,
        "eventId": LIN_EVENT_IDS[tpl.event_name],
        "eventName": tpl.event_name,
        "stackAddresses": "[]",
        "argsNum": args.count("'name'"),
        "returnValue": ret,
        "args": args,
        "sus": int(evil or tpl.sus or filler._rng.random() < 0.005),
        "evil": int(evil),
    }


def _lin_host_events(
    host: LinHost, offset_s: float, rng: np.random.Generator, pools: dict[str, list[str]]
) -> list[dict[str, object]]:
    n = host.n_benign + host.n_evil
    times = offset_s + np.cumsum(rng.exponential(0.6, size=n))
    is_evil = np.zeros(n, dtype=bool)
    if host.n_evil:
        sessions = np.array_split(np.arange(host.n_evil), 4)
        starts = np.sort(rng.choice(np.arange(n // 10, n - host.n_evil // 2), size=len(sessions), replace=False))
        for start, sess in zip(starts, sessions, strict=True):
            is_evil[np.clip(start + np.arange(len(sess)) * 2, 0, n - 1)] = True
    benign_w = np.array([t.w for t in LIN_BENIGN])
    evil_w = np.array([t.w for t in LIN_EVIL])
    records = []
    for ts_s, evil in zip(times, is_evil, strict=True):
        pool, weights = (LIN_EVIL, evil_w) if evil else (LIN_BENIGN, benign_w)
        tpl = pool[int(rng.choice(len(pool), p=weights / weights.sum()))]
        records.append(_lin_record(tpl, Filler(rng, pools, {}), host, float(ts_s), bool(evil)))
    return records


def generate_track_l(rng: np.random.Generator, anonymizer: Anonymizer) -> pd.DataFrame:
    pools = _pools(rng)
    frames = []
    for split in ("train", "val", "test"):
        records: list[dict[str, object]] = []
        for i, host in enumerate(h for h in L_HOSTS if h.split == split):
            records.extend(_lin_host_events(host, i * 7200.0 + rng.uniform(0, 600), rng, pools))
        raw = pd.DataFrame.from_records(records, columns=list(BETH_COLUMNS))
        mapped = map_beth(raw, f"synthetic_L_{split}.csv", split, anonymizer, L_START.isoformat())
        frames.append(mapped.assign(source_dataset=SYNTHETIC))
    out = pd.concat(frames, ignore_index=True)
    out["event_uid"] = event_uids(out["source_dataset"], out["source_file"], out["row_id"])
    return out


SYNTH_SOURCES: tuple[SourceInfo, ...] = (
    SourceInfo(
        SYNTHETIC,
        "W",
        "T1",
        "pipeline/data/synth.py",
        "Tổng hợp (không có giấy phép bên thứ ba)",
        notes=("Track W tổng hợp mô phỏng LMD-2023 (Sysmon); không phản ánh hiệu năng trên dữ liệu thật.",),
    ),
    SourceInfo(
        SYNTHETIC,
        "L",
        "T2",
        "pipeline/data/synth.py",
        "Tổng hợp (không có giấy phép bên thứ ba)",
        notes=("Track L tổng hợp mô phỏng BETH (eBPF); train/val không có dương như BETH gốc.",),
    ),
)


def build_synthetic_bundle(seed: int) -> ProcessedBundle:
    rng = np.random.default_rng(seed)
    anonymizer = Anonymizer(SYNTHETIC_ANON_KEY)
    split_w = split_by_time(_map_w(generate_track_w_raw(rng), anonymizer))
    track_l = generate_track_l(rng, anonymizer)
    samples = generate_attack_samples(rng, anonymizer)
    injected = inject(samples, split_w.frame, InjectConfig(seed=seed))
    return ProcessedBundle(
        track_w=split_w.frame.assign(scenario="T1"),
        track_l=track_l,
        injected=injected.events,
        attack_samples=samples,
        split_report={"T1": split_w.report, "T2": host_split_report(track_l)},
        sources=list(SYNTH_SOURCES),
        data_sha256={SYNTHETIC: hashlib.sha256(f"{SYNTHETIC}|{GENERATOR_VERSION}|seed={seed}".encode()).hexdigest()},
        synthetic=True,
        seed=seed,
        excluded_techniques=injected.excluded,
    )


def run_synth(out_dir: Path, seed: int) -> dict[str, object]:
    return write_bundle(build_synthetic_bundle(seed), out_dir)
