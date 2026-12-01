"""Bộ dựng dữ liệu nhỏ dạng BETH/LMD cho test (thuần tổng hợp)."""

from __future__ import annotations

import numpy as np
import pandas as pd

from pipeline.data.beth import BETH_COLUMNS


def beth_rows(host: str, n: int, evil_every: int = 0) -> pd.DataFrame:
    rows = []
    for i in range(n):
        evil = int(evil_every > 0 and i % evil_every == 0)
        rows.append(
            {
                "timestamp": 100.0 + i,
                "processId": 1 if i == 0 else 400 + i,
                "threadId": 400 + i,
                "parentProcessId": 1 if i == 0 else 400,
                "userId": 0 if i % 2 else 1000,
                "mountNamespace": 4026531840,
                "processName": "systemd" if i == 0 else "bash",
                "hostName": host,
                "eventId": 257,
                "eventName": "openat" if i % 3 else "connect",
                "stackAddresses": "[1, 2]",
                "argsNum": 2,
                "returnValue": -2 if i % 4 == 0 else 3,
                "args": "[{'name': 'pathname', 'type': 'const char*', 'value': '/etc/passwd'}]"
                if i % 3
                else "[{'name': 'addr', 'type': 'struct sockaddr*', 'value': {'sa_family': 'AF_INET', "
                "'sin_port': '443', 'sin_addr': '10.1.2.3'}}]",
                "sus": evil,
                "evil": evil,
            }
        )
    return pd.DataFrame(rows, columns=list(BETH_COLUMNS))


def lmd_frame(n: int = 300, seed: int = 0) -> pd.DataFrame:
    """CSV kiểu LMD với tên cột biến thể; dương rải đều theo thời gian."""
    rng = np.random.default_rng(seed)
    start = pd.Timestamp("2023-01-01T00:00:00Z")
    codes = rng.choice([1, 3, 10, 11, 13, 22], size=n)
    labels = np.where(np.arange(n) % 10 == 0, np.where(np.arange(n) % 20 == 0, "EoRS", "EoHT"), "Normal")
    return pd.DataFrame(
        {
            "Event ID": codes,
            "UtcTime": [(start + pd.Timedelta(minutes=i)).strftime("%Y-%m-%d %H:%M:%S.%f")[:-3] for i in range(n)],
            "Computer": [f"PC-{i % 4}.corp.local" for i in range(n)],
            "User": ["CORP\\alice"] * n,
            "Image": [r"C:\Windows\System32\cmd.exe"] * n,
            "ParentImage": [r"C:\Windows\explorer.exe"] * n,
            "CommandLine": ["cmd.exe /c whoami"] * n,
            "TargetImage": [r"C:\Windows\system32\lsass.exe"] * n,
            "TargetFilename": [r"C:\temp\a.txt"] * n,
            "TargetObject": [r"HKLM\Software\x"] * n,
            "QueryName": ["example.com"] * n,
            "DestinationIp": ["10.0.0.5"] * n,
            "DestinationPort": ["445"] * n,
            "ProcessId": ["1234"] * n,
            "Class": labels,
        }
    )
