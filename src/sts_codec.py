# -*- coding: utf-8 -*-
"""Adaptive codec for Slay the Spire saves and preferences.

Automatically detects:
- Plain JSON (UTF-8 / GBK / GB18030)
- Base64 + XOR("key") JSON (UTF-8 / GBK / GB18030)

Real Windows saves with Chinese player names are often encoded by Java using the
OS default charset (GBK) before XOR("key") + Base64. Writing back preserves the
original transport format and charset unless the new payload cannot be encoded
with that charset (in which case it safely falls back to UTF-8).
"""
from __future__ import annotations

import base64
import json
from dataclasses import dataclass
from pathlib import Path
from typing import Any

XOR_KEY = b"key"
TRY_CHARSETS = ("utf-8", "gbk", "gb18030")


@dataclass
class SaveDocument:
    path: Path
    data: dict[str, Any]
    transport: str  # "plain" | "b64xor"
    charset: str  # "utf-8" | "gbk" | "gb18030"
    indent: int | None = 2
    trailing_newline: bool = False
    raw_size: int = 0

    @property
    def format_label(self) -> str:
        t = "Base64+XOR" if self.transport == "b64xor" else "明文JSON"
        return f"{t} ({self.charset.upper()})"


def xor_bytes(payload: bytes, key: bytes = XOR_KEY) -> bytes:
    klen = len(key)
    return bytes(b ^ key[i % klen] for i, b in enumerate(payload))


def _try_parse_json(raw: bytes) -> tuple[dict[str, Any], str] | None:
    for cs in TRY_CHARSETS:
        try:
            text = raw.decode(cs)
            obj = json.loads(text)
            if isinstance(obj, dict):
                return obj, cs
        except Exception:
            continue
    return None


def _detect_indent(raw: bytes, charset: str) -> tuple[int | None, bool]:
    text = raw.decode(charset, errors="replace")
    trailing_nl = text.endswith("\n")
    stripped = text.strip()
    if "\n" not in stripped:
        return None, trailing_nl
    for line in stripped.splitlines()[1:6]:
        lead = len(line) - len(line.lstrip(" "))
        if lead in (2, 4):
            return lead, trailing_nl
    return 2, trailing_nl


def decode_bytes(raw: bytes, path: Path | None = None) -> SaveDocument:
    p = path or Path("<memory>")
    # 1. Try plain JSON first
    parsed = _try_parse_json(raw)
    if parsed is not None:
        obj, cs = parsed
        indent, trailing_nl = _detect_indent(raw, cs)
        return SaveDocument(
            path=p,
            data=obj,
            transport="plain",
            charset=cs,
            indent=indent,
            trailing_newline=trailing_nl,
            raw_size=len(raw),
        )

    # 2. Try Base64 + XOR("key")
    stripped_ws = b"".join(raw.split())
    try:
        decoded_b64 = base64.b64decode(stripped_ws, validate=False)
    except Exception as exc:
        raise ValueError(f"无法解析文件 {p.name}：既非明文 JSON 也非有效 Base64 ({exc})") from exc

    xored = xor_bytes(decoded_b64)
    parsed = _try_parse_json(xored)
    if parsed is not None:
        obj, cs = parsed
        indent, trailing_nl = _detect_indent(xored, cs)
        return SaveDocument(
            path=p,
            data=obj,
            transport="b64xor",
            charset=cs,
            indent=indent,
            trailing_newline=trailing_nl,
            raw_size=len(raw),
        )

    raise ValueError(f"无法解析文件 {p.name}：明文与 Base64+XOR('key') 解密后均不是合法 JSON 对象")


def encode_document(doc: SaveDocument) -> tuple[bytes, str]:
    """Encode SaveDocument back to bytes using original transport & charset.

    Returns (payload_bytes, actual_charset_used).
    """
    ensure_ascii = False
    if doc.indent is None:
        text = json.dumps(doc.data, ensure_ascii=ensure_ascii, separators=(",", ":"))
    else:
        text = json.dumps(doc.data, ensure_ascii=ensure_ascii, indent=doc.indent)
    if doc.trailing_newline and not text.endswith("\n"):
        text += "\n"

    actual_charset = doc.charset
    try:
        raw_json = text.encode(doc.charset)
    except UnicodeEncodeError:
        actual_charset = "utf-8"
        raw_json = text.encode("utf-8")

    if doc.transport == "b64xor":
        encoded = base64.b64encode(xor_bytes(raw_json))
        return encoded, actual_charset
    return raw_json, actual_charset


def read_save(path: Path | str) -> SaveDocument:
    p = Path(path)
    raw = p.read_bytes()
    return decode_bytes(raw, p)


def write_save_atomic(doc: SaveDocument, target_path: Path | str | None = None) -> SaveDocument:
    """Write SaveDocument atomically and re-parse to verify integrity."""
    dest = Path(target_path) if target_path is not None else doc.path
    dest.parent.mkdir(parents=True, exist_ok=True)
    payload, used_charset = encode_document(doc)
    tmp = dest.with_suffix(dest.suffix + ".sts_tmp")
    tmp.write_bytes(payload)
    # Re-parse written temp file BEFORE replacing destination
    reparsed = decode_bytes(tmp.read_bytes(), dest)
    if len(reparsed.data) != len(doc.data):
        tmp.unlink(missing_ok=True)
        raise RuntimeError(f"写后校验失败：键数量不一致 ({len(reparsed.data)} != {len(doc.data)})")
    tmp.replace(dest)
    reparsed.raw_size = len(payload)
    reparsed.charset = used_charset
    return reparsed
