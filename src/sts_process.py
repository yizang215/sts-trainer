# -*- coding: utf-8 -*-
"""Detect whether Slay the Spire is currently running to prevent save overwrite."""
from __future__ import annotations

import subprocess
from dataclasses import dataclass


@dataclass
class ProcessStatus:
    running: bool
    matched: list[str]
    detail: str


def _decode_console(raw: bytes) -> str:
    for enc in ("utf-8", "gbk", "mbcs"):
        try:
            return raw.decode(enc)
        except Exception:
            continue
    return raw.decode("utf-8", errors="replace")


def detect_sts_process() -> ProcessStatus:
    """Check running processes without spawning any visible window."""
    matched: list[str] = []
    creationflags = getattr(subprocess, "CREATE_NO_WINDOW", 0)

    # 1. Check native launcher executable via tasklist
    try:
        raw = subprocess.check_output(
            ["tasklist", "/FI", "IMAGENAME eq SlayTheSpire.exe", "/NH"],
            stderr=subprocess.DEVNULL,
            creationflags=creationflags,
            timeout=5,
        )
        out = _decode_console(raw)
        if "SlayTheSpire.exe" in out:
            matched.append("SlayTheSpire.exe")
    except Exception:
        pass

    # 2. Check Java process launching desktop-1.0.jar / mts-launcher.jar (ModTheSpire)
    try:
        ps_cmd = (
            "Get-CimInstance Win32_Process -Filter \"Name='java.exe' OR Name='javaw.exe'\" "
            "| ForEach-Object { $_.Name + '|' + ($_.CommandLine -replace '\\r|\\n',' ') }"
        )
        raw = subprocess.check_output(
            ["powershell", "-NoProfile", "-Command", ps_cmd],
            stderr=subprocess.DEVNULL,
            creationflags=creationflags,
            timeout=6,
        )
        out = _decode_console(raw)
        for line in out.splitlines():
            low = line.lower()
            if any(k in low for k in ("desktop-1.0.jar", "mts-launcher.jar", "slaythespire", "cardcrawl")):
                proc_name = line.split("|", 1)[0].strip() or "java.exe"
                matched.append(f"{proc_name} (尖塔/MTS)")
    except Exception:
        pass

    if matched:
        return ProcessStatus(
            running=True,
            matched=matched,
            detail="检测到游戏正在运行：" + "、".join(matched) + "（已禁止写入防止存档被覆盖）",
        )
    return ProcessStatus(running=False, matched=[], detail="游戏未运行，可安全编辑并写入")
