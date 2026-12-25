# -*- coding: utf-8 -*-
"""Load and query the extracted Simplified Chinese Slay the Spire catalog."""
from __future__ import annotations

import json
import sys
from pathlib import Path
from typing import Any


def get_resource_path(relative: str) -> Path:
    """Resolve resource path both in source mode and PyInstaller onefile bundle."""
    base = Path(getattr(sys, "_MEIPASS", Path(__file__).resolve().parent.parent))
    p = base / relative
    if p.exists():
        return p
    return Path(__file__).resolve().parent.parent / relative


class STSCatalog:
    def __init__(self, path: Path | None = None) -> None:
        self.path = path or get_resource_path("data/catalog_zhs.json")
        self.raw: dict[str, Any] = json.loads(self.path.read_text(encoding="utf-8"))
        self.meta: dict[str, Any] = self.raw.get("meta", {})
        self.characters: dict[str, dict[str, Any]] = self.raw.get("characters", {})
        self.character_unlock_keys: dict[str, str] = self.raw.get("character_unlock_keys", {})
        self.cards: dict[str, dict[str, Any]] = self.raw.get("cards", {})
        self.relics: dict[str, dict[str, Any]] = self.raw.get("relics", {})
        self.potions: dict[str, dict[str, Any]] = self.raw.get("potions", {})
        self.events: dict[str, dict[str, Any]] = self.raw.get("events", {})
        self.blights: dict[str, dict[str, Any]] = self.raw.get("blights", {})
        self.monsters: dict[str, dict[str, Any]] = self.raw.get("monsters", {})
        self.boss_keys: dict[str, str] = self.raw.get("boss_keys", {})
        self.achievement_keys: list[str] = self.raw.get("achievement_keys", [])

    def card_name(self, card_id: str) -> str:
        info = self.cards.get(card_id)
        if info:
            return info.get("name", card_id)
        return card_id

    def card_info(self, card_id: str) -> dict[str, Any]:
        return self.cards.get(
            card_id,
            {
                "name": card_id,
                "description": "（非原版或 Mod 卡牌，原样保留）",
                "color": "mod",
                "color_label": "Mod/未知",
                "type": "",
                "type_label": "",
                "rarity": "",
                "rarity_label": "",
            },
        )

    def relic_name(self, relic_id: str) -> str:
        info = self.relics.get(relic_id)
        if info:
            return info.get("name", relic_id)
        return relic_id

    def relic_info(self, relic_id: str) -> dict[str, Any]:
        return self.relics.get(
            relic_id,
            {
                "name": relic_id,
                "description": "（非原版或 Mod 遗物，原样保留）",
                "tier": "MOD",
                "tier_label": "Mod/未知",
            },
        )

    def potion_name(self, potion_id: str) -> str:
        if potion_id == "Potion Slot":
            return "空药水栏"
        info = self.potions.get(potion_id)
        if info:
            return info.get("name", potion_id)
        return potion_id

    def potion_desc(self, potion_id: str) -> str:
        if potion_id == "Potion Slot":
            return "空槽位"
        info = self.potions.get(potion_id)
        return info.get("description", "（非原版或 Mod 药水）") if info else "（非原版或 Mod 药水）"

    def search_cards(self, query: str = "", color: str = "") -> list[tuple[str, dict[str, Any]]]:
        q = query.strip().lower()
        res = []
        for cid, info in self.cards.items():
            if color and color != "ALL" and info.get("color") != color:
                continue
            if q and q not in cid.lower() and q not in info.get("name", "").lower():
                continue
            res.append((cid, info))
        res.sort(key=lambda kv: (kv[1].get("color", "z"), kv[1].get("name", kv[0]), kv[0]))
        return res

    def search_relics(self, query: str = "", tier: str = "") -> list[tuple[str, dict[str, Any]]]:
        q = query.strip().lower()
        res = []
        for rid, info in self.relics.items():
            if tier and tier != "ALL" and info.get("tier") != tier:
                continue
            if q and q not in rid.lower() and q not in info.get("name", "").lower():
                continue
            res.append((rid, info))
        res.sort(key=lambda kv: (kv[1].get("tier", "Z"), kv[1].get("name", kv[0]), kv[0]))
        return res

    def search_potions(self, query: str = "") -> list[tuple[str, dict[str, Any]]]:
        q = query.strip().lower()
        res = []
        for pid, info in self.potions.items():
            if q and q not in pid.lower() and q not in info.get("name", "").lower():
                continue
            res.append((pid, info))
        res.sort(key=lambda kv: (kv[1].get("name", kv[0]), kv[0]))
        return res
