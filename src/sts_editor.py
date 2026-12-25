# -*- coding: utf-8 -*-
"""High-level editors for Slay the Spire run saves and preference files."""
from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Any

from .sts_catalog import STSCatalog
from .sts_codec import SaveDocument, read_save, write_save_atomic

BOTTLE_MAP = {
    "flame": ("bottled_flame", "bottled_flame_upgrade", "bottled_flame_misc", "Bottled Flame", "瓶装烈焰"),
    "lightning": ("bottled_lightning", "bottled_lightning_upgrade", "bottled_lightning_misc", "Bottled Lightning", "瓶装闪电"),
    "tornado": ("bottled_tornado", "bottled_tornado_upgrade", "bottled_tornado_misc", "Bottled Tornado", "瓶装旋风"),
}

CHARACTER_ORDER = ("IRONCLAD", "THE_SILENT", "DEFECT", "WATCHER")

SAVE_CHAR_MAP = {
    "IRONCLAD.autosave": "IRONCLAD",
    "IRONCLAD.autosaveBETA": "IRONCLAD",
    "THE_SILENT.autosave": "THE_SILENT",
    "THE_SILENT.autosaveBETA": "THE_SILENT",
    "DEFECT.autosave": "DEFECT",
    "DEFECT.autosaveBETA": "DEFECT",
    "WATCHER.autosave": "WATCHER",
    "WATCHER.autosaveBETA": "WATCHER",
}


def find_game_dirs() -> list[Path]:
    """Probe common Steam install locations without scanning full drives."""
    candidates = [
        Path(r"D:\steam\steamapps\common\SlayTheSpire"),
        Path(r"D:\SteamLibrary\steamapps\common\SlayTheSpire"),
        Path(r"C:\Program Files (x86)\Steam\steamapps\common\SlayTheSpire"),
        Path(r"E:\SteamLibrary\steamapps\common\SlayTheSpire"),
    ]
    return [p for p in candidates if (p / "saves").exists() or (p / "preferences").exists()]


def list_run_saves(game_dir: Path) -> list[Path]:
    saves_dir = Path(game_dir) / "saves"
    if not saves_dir.is_dir():
        return []
    files = [
        p for p in saves_dir.iterdir()
        if p.is_file() and (p.name.endswith(".autosave") or p.name.endswith(".autosaveBETA"))
    ]
    files.sort(key=lambda p: p.name)
    return files


class RunSaveEditor:
    """In-memory editor wrapping a Slay the Spire .autosave / .autosaveBETA file."""

    def __init__(self, doc: SaveDocument, catalog: STSCatalog) -> None:
        self.doc = doc
        self.catalog = catalog
        self.dirty = False

    @classmethod
    def load(cls, path: Path | str, catalog: STSCatalog) -> "RunSaveEditor":
        return cls(read_save(path), catalog)

    @property
    def data(self) -> dict[str, Any]:
        return self.doc.data

    @property
    def path(self) -> Path:
        return self.doc.path

    @property
    def is_beta(self) -> bool:
        return self.path.name.endswith(".autosaveBETA")

    @property
    def character_id(self) -> str:
        return SAVE_CHAR_MAP.get(self.path.name, self.path.name.split(".")[0])

    @property
    def character_name(self) -> str:
        return self.catalog.characters.get(self.character_id, {}).get("name", self.character_id)

    # --- Basic scalar fields ---
    def get_basic_stats(self) -> dict[str, Any]:
        d = self.data
        return {
            "name": str(d.get("name", "")),
            "current_health": int(d.get("current_health", 0)),
            "max_health": int(d.get("max_health", 1)),
            "gold": int(d.get("gold", 0)),
            "floor_num": int(d.get("floor_num", 0)),
            "act_num": int(d.get("act_num", 1)),
            "ascension_level": int(d.get("ascension_level", 0)),
            "is_ascension_mode": bool(d.get("is_ascension_mode", False)),
            "seed": str(d.get("seed", 0)),
            "red": int(d.get("red", 3)),
            "max_orbs": int(d.get("max_orbs", 0)),
            "hand_size": int(d.get("hand_size", 5)),
            "potion_slots": int(d.get("potion_slots", len(d.get("potions", [])))),
            "has_ruby_key": bool(d.get("has_ruby_key", False)),
            "has_emerald_key": bool(d.get("has_emerald_key", False)),
            "has_sapphire_key": bool(d.get("has_sapphire_key", False)),
            "is_final_act_on": bool(d.get("is_final_act_on", False)),
            "purgeCost": int(d.get("purgeCost", 75)),
        }

    def update_basic_stats(self, updates: dict[str, Any]) -> None:
        d = self.data
        int_fields = (
            "current_health", "max_health", "gold", "floor_num",
            "act_num", "ascension_level", "red", "max_orbs",
            "hand_size", "purgeCost",
        )
        for k in int_fields:
            if k in updates:
                d[k] = int(updates[k])
        bool_fields = (
            "is_ascension_mode", "has_ruby_key", "has_emerald_key",
            "has_sapphire_key", "is_final_act_on",
        )
        for k in bool_fields:
            if k in updates:
                d[k] = bool(updates[k])
        if "name" in updates:
            d["name"] = str(updates["name"])
        if "seed" in updates:
            raw_seed = str(updates["seed"]).strip()
            try:
                seed_int = int(raw_seed)
                d["seed"] = seed_int
                if "metric_seed_played" in d:
                    d["metric_seed_played"] = str(seed_int)
            except ValueError:
                raise ValueError(f"种子必须为整数：{raw_seed}")
        if "potion_slots" in updates:
            self.set_potion_slots(int(updates["potion_slots"]))
        if d.get("current_health", 0) > d.get("max_health", 1):
            d["current_health"] = int(d["max_health"])
        self.dirty = True

    # --- BaseMod parallel array helpers ---
    def _sync_basemod_append(self, key: str, old_len: int) -> None:
        arr = self.data.get(key)
        if isinstance(arr, list) and len(arr) == old_len:
            arr.append(None)

    def _sync_basemod_pop(self, key: str, index: int, old_len: int) -> None:
        arr = self.data.get(key)
        if isinstance(arr, list) and len(arr) == old_len and 0 <= index < len(arr):
            arr.pop(index)

    # --- Cards / deck ---
    def get_cards(self) -> list[dict[str, Any]]:
        cards = self.data.get("cards", [])
        return cards if isinstance(cards, list) else []

    def get_card_bottles(self, card: dict[str, Any]) -> list[str]:
        cid = card.get("id")
        upg = int(card.get("upgrades", 0))
        misc = int(card.get("misc", 0))
        tags: list[str] = []
        d = self.data
        for kind, (fk, fu, fm, _rid, label) in BOTTLE_MAP.items():
            if (
                d.get(fk) == cid
                and int(d.get(fu, 0)) == upg
                and int(d.get(fm, 0)) == misc
            ):
                tags.append(kind)
        return tags

    def add_card(self, card_id: str, upgrades: int = 0, misc: int = 0) -> int:
        cards = self.data.setdefault("cards", [])
        old_len = len(cards)
        cards.append({"upgrades": int(upgrades), "misc": int(misc), "id": str(card_id)})
        self._sync_basemod_append("basemod:mod_card_saves", old_len)
        self._sync_basemod_append("basemod:abstract_card_modifiers_save", old_len)
        self.dirty = True
        return len(cards) - 1

    def remove_card(self, index: int) -> None:
        cards = self.get_cards()
        if not (0 <= index < len(cards)):
            raise IndexError(f"卡牌索引越界: {index}")
        card = cards[index]
        # Clear any bottle pointing to this card before removing
        for kind in self.get_card_bottles(card):
            self.clear_bottle(kind)
        old_len = len(cards)
        cards.pop(index)
        self._sync_basemod_pop("basemod:mod_card_saves", index, old_len)
        self._sync_basemod_pop("basemod:abstract_card_modifiers_save", index, old_len)
        self.dirty = True

    def set_card_upgrades(self, index: int, upgrades: int) -> None:
        cards = self.get_cards()
        if not (0 <= index < len(cards)):
            raise IndexError(f"卡牌索引越界: {index}")
        card = cards[index]
        bottles = self.get_card_bottles(card)
        card["upgrades"] = max(0, int(upgrades))
        for kind in bottles:
            fk, fu, fm, _rid, _label = BOTTLE_MAP[kind]
            self.data[fu] = card["upgrades"]
        self.dirty = True

    def set_card_misc(self, index: int, misc: int) -> None:
        cards = self.get_cards()
        if not (0 <= index < len(cards)):
            raise IndexError(f"卡牌索引越界: {index}")
        card = cards[index]
        bottles = self.get_card_bottles(card)
        card["misc"] = int(misc)
        for kind in bottles:
            fk, fu, fm, _rid, _label = BOTTLE_MAP[kind]
            self.data[fm] = card["misc"]
        self.dirty = True

    def upgrade_all_cards(self) -> int:
        count = 0
        for i, card in enumerate(self.get_cards()):
            if int(card.get("upgrades", 0)) == 0:
                self.set_card_upgrades(i, 1)
                count += 1
        return count

    def enchant_bottle(self, index: int, kind: str) -> None:
        if kind not in BOTTLE_MAP:
            raise ValueError(f"未知瓶装类型: {kind}")
        cards = self.get_cards()
        if not (0 <= index < len(cards)):
            raise IndexError(f"卡牌索引越界: {index}")
        card = cards[index]
        fk, fu, fm, relic_id, _label = BOTTLE_MAP[kind]
        self.data[fk] = card["id"]
        self.data[fu] = int(card.get("upgrades", 0))
        self.data[fm] = int(card.get("misc", 0))
        # Ensure matching bottle relic is owned so the game honors the field
        if relic_id not in self.get_relics():
            self.add_relic(relic_id, -1)
        self.dirty = True

    def clear_bottle(self, kind: str) -> None:
        if kind not in BOTTLE_MAP:
            raise ValueError(f"未知瓶装类型: {kind}")
        fk, fu, fm, _rid, _label = BOTTLE_MAP[kind]
        for k in (fk, fu, fm):
            self.data.pop(k, None)
        self.dirty = True

    def clear_card_bottles(self, index: int) -> None:
        cards = self.get_cards()
        if not (0 <= index < len(cards)):
            raise IndexError(f"卡牌索引越界: {index}")
        for kind in self.get_card_bottles(cards[index]):
            self.clear_bottle(kind)

    # --- Relics ---
    def get_relics(self) -> list[str]:
        r = self.data.get("relics", [])
        return r if isinstance(r, list) else []

    def get_relic_counters(self) -> list[int]:
        relics = self.get_relics()
        counters = self.data.get("relic_counters")
        if not isinstance(counters, list):
            counters = [-1] * len(relics)
            self.data["relic_counters"] = counters
        while len(counters) < len(relics):
            counters.append(-1)
        if len(counters) > len(relics):
            del counters[len(relics):]
        return counters

    def add_relic(self, relic_id: str, counter: int = -1) -> int:
        relics = self.data.setdefault("relics", [])
        counters = self.get_relic_counters()
        old_len = len(relics)
        relics.append(str(relic_id))
        counters.append(int(counter))
        self._sync_basemod_append("basemod:mod_relic_saves", old_len)
        self.dirty = True
        return len(relics) - 1

    def remove_relic(self, index: int) -> None:
        relics = self.get_relics()
        counters = self.get_relic_counters()
        if not (0 <= index < len(relics)):
            raise IndexError(f"遗物索引越界: {index}")
        old_len = len(relics)
        relics.pop(index)
        counters.pop(index)
        self._sync_basemod_pop("basemod:mod_relic_saves", index, old_len)
        self.dirty = True

    def set_relic_counter(self, index: int, counter: int) -> None:
        counters = self.get_relic_counters()
        if not (0 <= index < len(counters)):
            raise IndexError(f"遗物索引越界: {index}")
        counters[index] = int(counter)
        self.dirty = True

    # --- Potions ---
    def get_potions(self) -> list[str]:
        p = self.data.get("potions", [])
        if not isinstance(p, list):
            p = []
            self.data["potions"] = p
        return p

    def set_potion_slots(self, slots: int) -> None:
        slots = max(1, min(12, int(slots)))
        potions = self.get_potions()
        while len(potions) < slots:
            old_len = len(potions)
            potions.append("Potion Slot")
            self._sync_basemod_append("basemod:mod_potion_saves", old_len)
        while len(potions) > slots:
            old_len = len(potions)
            idx = len(potions) - 1
            potions.pop(idx)
            self._sync_basemod_pop("basemod:mod_potion_saves", idx, old_len)
        self.data["potion_slots"] = slots
        self.dirty = True

    def set_potion(self, slot_index: int, potion_id: str) -> None:
        potions = self.get_potions()
        if not (0 <= slot_index < len(potions)):
            raise IndexError(f"药水栏索引越界: {slot_index}")
        potions[slot_index] = str(potion_id) if potion_id else "Potion Slot"
        self.dirty = True

    # --- Character switch ---
    def switch_character(
        self,
        new_char_id: str,
        *,
        replace_starter_relic: bool = True,
        apply_base_orbs_energy: bool = True,
    ) -> Path:
        """Switch target autosave filename to another playable character."""
        if new_char_id not in self.catalog.characters:
            raise ValueError(f"不支持的角色 ID: {new_char_id}")
        old_char = self.character_id
        char_info = self.catalog.characters[new_char_id]
        old_info = self.catalog.characters.get(old_char, {})
        if replace_starter_relic:
            old_starter = old_info.get("starter_relic")
            new_starter = char_info.get("starter_relic")
            relics = self.get_relics()
            if old_starter and old_starter in relics and new_starter:
                idx = relics.index(old_starter)
                relics[idx] = new_starter
            elif new_starter and new_starter not in relics:
                self.add_relic(new_starter, -1)
        if apply_base_orbs_energy:
            self.data["max_orbs"] = max(int(self.data.get("max_orbs", 0)), int(char_info.get("base_orbs", 0)))
            if new_char_id != "DEFECT" and old_char == "DEFECT" and int(self.data.get("max_orbs", 0)) == 3:
                self.data["max_orbs"] = 0
            if int(self.data.get("red", 0)) < int(char_info.get("base_energy", 3)):
                self.data["red"] = int(char_info.get("base_energy", 3))
        new_filename = char_info["beta_save_file"] if self.is_beta else char_info["save_file"]
        new_path = self.path.parent / new_filename
        self.dirty = True
        return new_path

    def save(self, target_path: Path | str | None = None) -> SaveDocument:
        saved = write_save_atomic(self.doc, target_path)
        self.doc = saved
        self.dirty = False
        return saved


class PreferencesEditor:
    """Manage Slay the Spire preferences/ files (all string-valued JSON dicts)."""

    def __init__(self, pref_dir: Path | str, catalog: STSCatalog) -> None:
        self.pref_dir = Path(pref_dir)
        self.catalog = catalog
        self.docs: dict[str, SaveDocument] = {}
        self.dirty_files: set[str] = set()

    def load_file(self, filename: str) -> SaveDocument:
        if filename in self.docs:
            return self.docs[filename]
        p = self.pref_dir / filename
        if p.exists():
            doc = read_save(p)
        else:
            doc = SaveDocument(path=p, data={}, transport="plain", charset="utf-8", indent=2)
        self.docs[filename] = doc
        return doc

    def reload(self) -> None:
        self.docs.clear()
        self.dirty_files.clear()

    def get_char_stats(self, char_id: str) -> dict[str, Any]:
        cinfo = self.catalog.characters[char_id]
        doc = self.load_file(cinfo["pref_file"])
        d = doc.data
        return {
            "char_id": char_id,
            "name": cinfo["name"],
            "pref_file": cinfo["pref_file"],
            "ascension_level": int(d.get("ASCENSION_LEVEL", "0")),
            "last_ascension_level": int(d.get("LAST_ASCENSION_LEVEL", "0")),
            "win_count": int(d.get("WIN_COUNT", "0")),
            "lose_count": int(d.get("LOSE_COUNT", "0")),
            "win_streak": int(d.get("WIN_STREAK", "0")),
            "best_win_streak": int(d.get("BEST_WIN_STREAK", "0")),
            "total_floors": int(d.get("TOTAL_FLOORS", "0")),
            "highest_floor": int(d.get("HIGHEST_FLOOR", "0")),
            "enemy_kill": int(d.get("ENEMY_KILL", "0")),
            "boss_kill": int(d.get("BOSS_KILL", "0")),
            "playtime": int(d.get("PLAYTIME", "0")),
        }

    def set_char_stats(self, char_id: str, updates: dict[str, int]) -> None:
        cinfo = self.catalog.characters[char_id]
        fname = cinfo["pref_file"]
        doc = self.load_file(fname)
        mapping = {
            "ascension_level": "ASCENSION_LEVEL",
            "last_ascension_level": "LAST_ASCENSION_LEVEL",
            "win_count": "WIN_COUNT",
            "lose_count": "LOSE_COUNT",
            "win_streak": "WIN_STREAK",
            "best_win_streak": "BEST_WIN_STREAK",
            "total_floors": "TOTAL_FLOORS",
            "highest_floor": "HIGHEST_FLOOR",
            "enemy_kill": "ENEMY_KILL",
            "boss_kill": "BOSS_KILL",
            "playtime": "PLAYTIME",
        }
        for key, pref_key in mapping.items():
            if key in updates:
                val = max(0, int(updates[key]))
                if key in ("ascension_level", "last_ascension_level"):
                    val = min(20, val)
                doc.data[pref_key] = str(val)
        self.dirty_files.add(fname)

    def get_summary(self) -> dict[str, Any]:
        seen_cards = self.load_file("STSSeenCards").data
        seen_relics = self.load_file("STSSeenRelics").data
        seen_bosses = self.load_file("STSSeenBosses").data
        unlocks = self.load_file("STSUnlocks").data
        achs = self.load_file("STSAchievements").data
        total_cards = len(self.catalog.cards)
        total_relics = len(self.catalog.relics)
        total_bosses = len(self.catalog.boss_keys)
        total_achs = len(self.catalog.achievement_keys)
        return {
            "cards_seen": sum(1 for k in self.catalog.cards if str(seen_cards.get(k, "0")) == "1"),
            "cards_total": total_cards,
            "relics_seen": sum(1 for k in self.catalog.relics if str(seen_relics.get(k, "0")) == "1"),
            "relics_total": total_relics,
            "bosses_seen": sum(1 for k in self.catalog.boss_keys if str(seen_bosses.get(k, "0")) == "1"),
            "bosses_total": total_bosses,
            "unlocks_total_keys": len(unlocks),
            "chars_unlocked": sum(1 for k in self.catalog.character_unlock_keys if str(unlocks.get(k, "0")) in ("1", "2")),
            "chars_total": len(self.catalog.character_unlock_keys),
            "achievements_unlocked": sum(1 for k in self.catalog.achievement_keys if str(achs.get(k, "0")) == "1"),
            "achievements_total": total_achs,
        }

    def unlock_all_characters(self) -> int:
        doc = self.load_file("STSUnlocks")
        for key in self.catalog.character_unlock_keys:
            doc.data[key] = "2"
        self.dirty_files.add("STSUnlocks")
        return len(self.catalog.character_unlock_keys)

    def unlock_all_ascension_20(self) -> int:
        for cid in CHARACTER_ORDER:
            cur = self.get_char_stats(cid)
            self.set_char_stats(
                cid,
                {
                    "ascension_level": 20,
                    "last_ascension_level": 20,
                    "win_count": max(1, cur["win_count"]),
                    "best_win_streak": max(1, cur["best_win_streak"]),
                },
            )
        return len(CHARACTER_ORDER)

    def unlock_all_cards(self) -> int:
        seen = self.load_file("STSSeenCards")
        unlocks = self.load_file("STSUnlocks")
        for cid in self.catalog.cards:
            seen.data[cid] = "1"
            unlocks.data[cid] = "2"
        self.dirty_files.add("STSSeenCards")
        self.dirty_files.add("STSUnlocks")
        return len(self.catalog.cards)

    def unlock_all_relics(self) -> int:
        seen = self.load_file("STSSeenRelics")
        unlocks = self.load_file("STSUnlocks")
        for rid in self.catalog.relics:
            seen.data[rid] = "1"
            unlocks.data[rid] = "2"
        self.dirty_files.add("STSSeenRelics")
        self.dirty_files.add("STSUnlocks")
        return len(self.catalog.relics)

    def unlock_all_bosses(self) -> int:
        bosses = self.load_file("STSSeenBosses")
        for bid in self.catalog.boss_keys:
            bosses.data[bid] = "1"
        self.dirty_files.add("STSSeenBosses")
        return len(self.catalog.boss_keys)

    def unlock_all_achievements(self) -> int:
        achs = self.load_file("STSAchievements")
        for ak in self.catalog.achievement_keys:
            achs.data[ak] = "1"
        self.dirty_files.add("STSAchievements")
        return len(self.catalog.achievement_keys)

    def unlock_everything(self) -> dict[str, int]:
        res = {
            "characters": self.unlock_all_characters(),
            "ascension_20": self.unlock_all_ascension_20(),
            "cards": self.unlock_all_cards(),
            "relics": self.unlock_all_relics(),
            "bosses": self.unlock_all_bosses(),
            "achievements": self.unlock_all_achievements(),
        }
        # Update slot completion indicator if present
        slots = self.load_file("STSSaveSlots")
        if "COMPLETION" in slots.data:
            slots.data["COMPLETION"] = "100.0"
            self.dirty_files.add("STSSaveSlots")
        return res

    def dirty_paths(self) -> list[Path]:
        return [self.pref_dir / fn for fn in sorted(self.dirty_files)]

    def save_all_dirty(self) -> list[SaveDocument]:
        saved: list[SaveDocument] = []
        for fn in sorted(list(self.dirty_files)):
            doc = self.docs[fn]
            reparsed = write_save_atomic(doc, self.pref_dir / fn)
            self.docs[fn] = reparsed
            self.dirty_files.discard(fn)
            saved.append(reparsed)
        return saved
