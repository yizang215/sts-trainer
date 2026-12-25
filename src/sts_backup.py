# -*- coding: utf-8 -*-
"""Mandatory SHA256 isolated backup and restore manager for STS Trainer."""
from __future__ import annotations

import hashlib
import json
import os
import shutil
import uuid
from datetime import datetime
from pathlib import Path
from typing import Any


def default_backup_root() -> Path:
    local_app = os.environ.get("LOCALAPPDATA") or str(Path.home() / "AppData" / "Local")
    return Path(local_app) / "STSTrainer" / "backups"


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(65536), b""):
            h.update(chunk)
    return h.hexdigest().upper()


class BackupManager:
    def __init__(self, root: Path | None = None) -> None:
        self.root = Path(root) if root is not None else default_backup_root()
        self.manifest_path = self.root / "manifest.json"

    def _load_manifest(self) -> list[dict[str, Any]]:
        if not self.manifest_path.exists():
            return []
        try:
            data = json.loads(self.manifest_path.read_text(encoding="utf-8"))
            if isinstance(data, list):
                return data
        except Exception:
            pass
        return []

    def _save_manifest(self, entries: list[dict[str, Any]]) -> None:
        self.root.mkdir(parents=True, exist_ok=True)
        tmp = self.manifest_path.with_suffix(".tmp")
        tmp.write_text(json.dumps(entries, ensure_ascii=False, indent=2), encoding="utf-8")
        tmp.replace(self.manifest_path)

    def create_backup(self, paths: list[Path], label: str = "manual") -> dict[str, Any]:
        """Backup existing files into a timestamped isolated directory with SHA256 manifest."""
        existing = [Path(p) for p in paths if Path(p).is_file()]
        if not existing:
            raise ValueError("没有可备份的文件")

        ts = datetime.now().strftime("%Y%m%d_%H%M%S")
        short_id = uuid.uuid4().hex[:6]
        safe_label = "".join(c if c.isalnum() or c in ("-", "_") else "_" for c in label)[:32]
        backup_id = f"{ts}_{safe_label}_{short_id}"
        bdir = self.root / backup_id
        bdir.mkdir(parents=True, exist_ok=True)

        items: list[dict[str, Any]] = []
        used_names: set[str] = set()
        for src in existing:
            # Keep parent folder tag to avoid colliding basenames
            store_name = f"{src.parent.name}__{src.name}"
            if store_name in used_names:
                store_name = f"{uuid.uuid4().hex[:4]}__{store_name}"
            used_names.add(store_name)
            dst = bdir / store_name
            shutil.copy2(src, dst)
            digest_src = sha256_file(src)
            digest_dst = sha256_file(dst)
            if digest_src != digest_dst:
                raise RuntimeError(f"备份校验失败：{src} SHA256 不一致")
            items.append(
                {
                    "source": str(src.resolve()),
                    "stored": store_name,
                    "size": dst.stat().st_size,
                    "sha256": digest_dst,
                }
            )

        entry = {
            "id": backup_id,
            "timestamp": datetime.now().isoformat(timespec="seconds"),
            "label": label,
            "dir": str(bdir),
            "file_count": len(items),
            "files": items,
        }
        manifest = self._load_manifest()
        manifest.insert(0, entry)
        self._save_manifest(manifest)
        return entry

    def list_backups(self) -> list[dict[str, Any]]:
        return self._load_manifest()

    def verify_backup(self, backup_id: str) -> tuple[bool, list[str]]:
        entry = self._find(backup_id)
        if not entry:
            return False, [f"未找到备份记录: {backup_id}"]
        bdir = Path(entry["dir"])
        errors: list[str] = []
        for item in entry.get("files", []):
            fp = bdir / item["stored"]
            if not fp.is_file():
                errors.append(f"缺失文件: {item['stored']}")
                continue
            actual = sha256_file(fp)
            if actual != item["sha256"]:
                errors.append(f"SHA256 不匹配: {item['stored']}")
        return (len(errors) == 0), errors

    def restore_backup(self, backup_id: str) -> list[str]:
        ok, errors = self.verify_backup(backup_id)
        if not ok:
            raise RuntimeError("备份完整性校验失败，已中止还原：" + "; ".join(errors))
        entry = self._find(backup_id)
        assert entry is not None
        bdir = Path(entry["dir"])
        restored: list[str] = []
        for item in entry.get("files", []):
            src = bdir / item["stored"]
            dst = Path(item["source"])
            dst.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(src, dst)
            if sha256_file(dst) != item["sha256"]:
                raise RuntimeError(f"还原后 SHA256 校验失败: {dst}")
            restored.append(str(dst))
        return restored

    def _find(self, backup_id: str) -> dict[str, Any] | None:
        for e in self._load_manifest():
            if e.get("id") == backup_id:
                return e
        return None
