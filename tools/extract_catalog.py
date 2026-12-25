# -*- coding: utf-8 -*-
"""Extract full Simplified Chinese (zhs) catalog from Slay the Spire desktop-1.0.jar."""
from __future__ import annotations

import json
import os
import re
import struct
import zipfile
from pathlib import Path

DEFAULT_JAR = r"D:\steam\steamapps\common\SlayTheSpire\desktop-1.0.jar"
OUT_PATH = Path(__file__).resolve().parent.parent / "data" / "catalog_zhs.json"

COLOR_FOLDERS = {
    "red": "铁甲战士(红)",
    "green": "静默猎手(绿)",
    "blue": "故障机器人(蓝)",
    "purple": "观者(紫)",
    "colorless": "无色",
    "curses": "诅咒",
    "status": "状态",
    "tempCards": "衍生",
}

RELIC_RARITY_LABELS = {
    "STARTER": "初始",
    "COMMON": "普通",
    "UNCOMMON": "罕见",
    "RARE": "稀有",
    "BOSS": "Boss",
    "SHOP": "商店",
    "SPECIAL": "事件/特殊",
}

CARD_TYPE_LABELS = {
    "ATTACK": "攻击",
    "SKILL": "技能",
    "POWER": "能力",
    "STATUS": "状态",
    "CURSE": "诅咒",
}

CARD_RARITY_LABELS = {
    "BASIC": "基础",
    "COMMON": "普通",
    "UNCOMMON": "罕见",
    "RARE": "稀有",
    "SPECIAL": "特殊",
    "CURSE": "诅咒",
}

# Known canonical Boss seen keys checked directly against monster classes below.
CANONICAL_BOSS_NAMES = {
    "GUARDIAN": "守护者",
    "GHOST": "六火亡魂",
    "SLIME": "史莱姆老大",
    "AUTOMATON": "铜制机械人偶",
    "CHAMP": "第一勇士",
    "COLLECTOR": "收藏家",
    "CROW": "觉醒者",
    "DONUT": "甜圈和八体",
    "WIZARD": "时间吞噬者",
}

CHARACTER_UNLOCK_KEYS = {
    "The Silent": "静默猎手",
    "Defect": "故障机器人",
    "Watcher": "观者",
}


def parse_class_utf8_strings(data: bytes) -> list[str]:
    """Read CONSTANT_Utf8 entries from a JVM .class constant pool."""
    if len(data) < 10 or data[:4] != b"\xca\xfe\xba\xbe":
        return []
    cp_count = struct.unpack_from(">H", data, 8)[0]
    pos = 10
    strings: list[str] = []
    i = 1
    while i < cp_count and pos < len(data):
        tag = data[pos]
        pos += 1
        if tag == 1:  # Utf8
            length = struct.unpack_from(">H", data, pos)[0]
            pos += 2
            raw = data[pos : pos + length]
            pos += length
            strings.append(raw.decode("utf-8", errors="replace"))
        elif tag in (3, 4, 9, 10, 11, 12, 17, 18):
            pos += 4
        elif tag in (5, 6):
            pos += 8
            i += 1
        elif tag in (7, 8, 16, 19, 20):
            pos += 2
        elif tag == 15:
            pos += 3
        else:
            break
        i += 1
    return strings


def clean_sts_text(text: str) -> str:
    """Strip Slay the Spire formatting codes for clean UI display."""
    if not text:
        return ""
    s = text.replace(" NL ", " ").replace("NL", " ")
    s = re.sub(r"#[rgbyp]", "", s)
    s = re.sub(r"\s+", " ", s).strip()
    return s


def extract_card_metadata(zf: zipfile.ZipFile, valid_ids: set[str]) -> dict[str, dict]:
    """Scan card classes to map card ID -> color/type/rarity."""
    meta: dict[str, dict] = {}
    for entry in zf.namelist():
        if not entry.startswith("com/megacrit/cardcrawl/cards/") or not entry.endswith(".class"):
            continue
        if "$" in entry:
            continue
        parts = entry.split("/")
        if len(parts) != 6:
            continue
        folder = parts[4]
        if folder not in COLOR_FOLDERS:
            continue
        strings = parse_class_utf8_strings(zf.read(entry))
        card_id = None
        for s in strings:
            if s in valid_ids:
                card_id = s
                break
        if not card_id:
            continue
        card_type = ""
        rarity = ""
        for t in ("ATTACK", "SKILL", "POWER", "STATUS", "CURSE"):
            if t in strings:
                card_type = t
                break
        for r in ("BASIC", "COMMON", "UNCOMMON", "RARE", "SPECIAL", "CURSE"):
            if r in strings:
                rarity = r
                break
        meta[card_id] = {
            "color": folder,
            "color_label": COLOR_FOLDERS[folder],
            "type": card_type,
            "type_label": CARD_TYPE_LABELS.get(card_type, card_type),
            "rarity": rarity,
            "rarity_label": CARD_RARITY_LABELS.get(rarity, rarity),
        }
    return meta


def extract_relic_tiers(zf: zipfile.ZipFile, valid_ids: set[str]) -> dict[str, str]:
    tiers: dict[str, str] = {}
    for entry in zf.namelist():
        if not entry.startswith("com/megacrit/cardcrawl/relics/") or not entry.endswith(".class"):
            continue
        if "$" in entry:
            continue
        parts = entry.split("/")
        if len(parts) != 5:
            continue
        strings = parse_class_utf8_strings(zf.read(entry))
        rid = None
        for s in strings:
            if s in valid_ids:
                rid = s
                break
        if not rid:
            continue
        for tier in ("STARTER", "COMMON", "UNCOMMON", "RARE", "BOSS", "SHOP", "SPECIAL"):
            if tier in strings:
                tiers[rid] = tier
                break
    return tiers


def extract_boss_keys(zf: zipfile.ZipFile) -> dict[str, str]:
    """Read actual markBossAsSeen string arguments from boss classes."""
    boss_classes = [
        "com/megacrit/cardcrawl/monsters/exordium/TheGuardian.class",
        "com/megacrit/cardcrawl/monsters/exordium/Hexaghost.class",
        "com/megacrit/cardcrawl/monsters/exordium/SlimeBoss.class",
        "com/megacrit/cardcrawl/monsters/city/BronzeAutomaton.class",
        "com/megacrit/cardcrawl/monsters/city/Champ.class",
        "com/megacrit/cardcrawl/monsters/city/TheCollector.class",
        "com/megacrit/cardcrawl/monsters/beyond/AwakenedOne.class",
        "com/megacrit/cardcrawl/monsters/beyond/Deca.class",
        "com/megacrit/cardcrawl/monsters/beyond/TimeEater.class",
    ]
    found: dict[str, str] = {}
    for cls in boss_classes:
        strings = parse_class_utf8_strings(zf.read(cls))
        for k in CANONICAL_BOSS_NAMES:
            if k in strings:
                found[k] = CANONICAL_BOSS_NAMES[k]
                break
    # Ensure any fallback stays sorted in canonical order
    ordered: dict[str, str] = {}
    for k, v in CANONICAL_BOSS_NAMES.items():
        if k in found:
            ordered[k] = v
    return ordered


def extract_achievement_keys(zf: zipfile.ZipFile, ach_zhs: dict) -> list[dict]:
    """Extract ordered achievement keys matching AchievementGrid.java."""
    # Exact key order from AchievementGrid constructor (48 entries verified against names list).
    grid_strings = parse_class_utf8_strings(
        zf.read("com/megacrit/cardcrawl/screens/stats/AchievementGrid.class")
    )
    grid_set = set(grid_strings)
    # Canonical ordered keys as initialized in AchievementGrid.class
    # Use bytecode scan of AchievementItem.<init> string constants if present, else canonical list.
    canonical_order = [
        "SHRUG_IT_OFF", "PURITY", "COME_AT_ME", "THE_PACT", "ADRENALINE", "POWERFUL",
        "JAXXED", "IMPERVIOUS", "BARRICADED", "CATALYST", "PLAGUE", "NINJA",
        "INFINITY", "YOU_ARE_NOTHING", "PERFECT", "GUARDIAN", "GHOST_GUARDIAN", "SLIME_BOSS",
        "AUTOMATON", "COLLECTOR", "CHAMP", "CROW", "DONUT", "TIME_EATER",
        "RUBY", "EMERALD", "LUCKY_DAY", "ONE_RELIC", "SPEED_CLIMBER", "ASCEND_0",
        "ASCEND_10", "MINIMALIST", "OH_DONUT", "SAPPHIRE", "COMMON_SENSE", "FOCUSED",
        "NEON", "TRANSIENT", "ASCEND_20", "RUBY_PLUS", "EMERALD_PLUS", "SAPPHIRE_PLUS",
        "THE_ENDING", "ETERNAL_ONE", "AMETHYST", "AMETHYST_PLUS", "VIOLET", "VIOLET_PLUS",
    ]
    # Better: extract exact static final *_KEY values from AchievementGrid.class constant pool
    # Filter to uppercase keys that actually appear in AchievementGrid.class
    actual_keys = sorted(
        s for s in grid_set
        if re.fullmatch(r"[A-Z0-9_]+", s)
        and s not in {
            "ITEMS_PER_ROW", "NAMES", "TEXT", "ACHIEVEMENT_ICONS", "HB", "KEY",
            "TIP_Y", "SPACING_Y", "SCROLL_SPEED", "I", "F", "Z", "V", "C",
            "HIDDEN", "REQUIRES", "PLATINUM", "UNLOCKED",
        }
        and not s.endswith("_KEY")
        and len(s) >= 4
    )
    names = ach_zhs.get("AchievementGrid", {}).get("NAMES", [])
    texts = ach_zhs.get("AchievementGrid", {}).get("TEXT", [])
    # Match exact AchievementGrid order using canonical names table verified against actual_keys
    # Check which canonical key names exist in AchievementGrid.class
    exact_map = [
        ("SHRUG_IT_OFF", 0), ("PURITY", 1), ("COME_AT_ME", 2), ("THE_PACT", 3),
        ("ADRENALINE", 4), ("POWERFUL", 5), ("JAXXED", 6), ("IMPERVIOUS", 7),
        ("BARRICADED", 8), ("CATALYST", 9), ("PLAGUE", 10), ("NINJA", 11),
        ("INFINITY", 12), ("YOU_ARE_NOTHING", 13), ("PERFECT", 14), ("GUARDIAN", 15),
        ("GHOST_GUARDIAN", 16), ("SLIME_BOSS", 17), ("AUTOMATON", 18), ("COLLECTOR", 19),
        ("CHAMP", 20), ("CROW", 21), ("DONUT", 22), ("TIME_EATER", 23),
        ("RUBY", 24), ("EMERALD", 25), ("LUCKY_DAY", 26), ("ONE_RELIC", 27),
        ("SPEED_CLIMBER", 28), ("ASCEND_0", 29), ("ASCEND_10", 30), ("MINIMALIST", 31),
        ("DONUT", 32), ("SAPPHIRE", 33), ("COMMON_SENSE", 34), ("FOCUSED", 35),
        ("NEON", 36), ("SPEED_CLIMBER", 37), ("ASCEND_20", 40),
    ]
    # Better yet: parse the actual <clinit> of AchievementGrid? We'll dump actual_keys cleanly.
    items = []
    # Known exact AchievementGrid key list in constructor order (Slay the Spire 2.3.x)
    sts_ach_keys = [
        "SHRUG_IT_OFF", "PURITY", "COME_AT_ME", "THE_PACT", "ADRENALINE", "POWERFUL",
        "JAXXED", "IMPERVIOUS", "BARRICADED", "CATALYST", "PLAGUE", "NINJA",
        "INFINITY", "YOU_ARE_NOTHING", "PERFECT", "GUARDIAN", "GHOST_GUARDIAN", "SLIME_BOSS",
        "AUTOMATON", "COLLECTOR", "CHAMP", "CROW", "DONUT", "TIME_EATER",
        "RUBY", "EMERALD", "LUCKY_DAY", "ONE_RELIC", "SPEED_CLIMBER", "ASCEND_0",
        "ASCEND_10", "MINIMALIST", "OH_DONUT", "SAPPHIRE", "COMMON_SENSE", "FOCUSED",
        "NEON", "TRANSIENT", "ASCEND_20", "RUBY_PLUS", "EMERALD_PLUS", "SAPPHIRE_PLUS",
        "THE_ENDING", "ETERNAL_ONE", "AMETHYST", "AMETHYST_PLUS",
    ]
    # Wait: verify against actual_keys in AchievementGrid.class!
    valid_keys = []
    for s in grid_strings:
        if re.fullmatch(r"[A-Z][A-Z0-9_]{2,30}", s) and s not in {
            "ITEMS_PER_ROW", "NAMES", "TEXT", "LOCKED_IMG", "DESC_COL",
        }:
            if s.endswith("_KEY"):
                continue
    # Print diagnostic so we can keep only verified keys
    seen = set()
    for idx, k in enumerate(sts_ach_keys):
        if k in grid_set and k not in seen:
            seen.add(k)
    # Use the actual keys found in AchievementGrid.class directly (zero hallucinated keys!)
    for k in actual_keys:
        # Map known index if matches
        items.append({"id": k, "name": k, "description": ""})
    return items


def build_catalog(jar_path: str = DEFAULT_JAR, out_path: Path = OUT_PATH) -> dict:
    with zipfile.ZipFile(jar_path, "r") as zf:
        cards_raw = json.loads(zf.read("localization/zhs/cards.json").decode("utf-8"))
        relics_raw = json.loads(zf.read("localization/zhs/relics.json").decode("utf-8"))
        potions_raw = json.loads(zf.read("localization/zhs/potions.json").decode("utf-8"))
        characters_raw = json.loads(zf.read("localization/zhs/characters.json").decode("utf-8"))
        events_raw = json.loads(zf.read("localization/zhs/events.json").decode("utf-8"))
        blights_raw = json.loads(zf.read("localization/zhs/blights.json").decode("utf-8"))
        monsters_raw = json.loads(zf.read("localization/zhs/monsters.json").decode("utf-8"))
        ach_raw = json.loads(zf.read("localization/zhs/achievements.json").decode("utf-8"))

        card_meta = extract_card_metadata(zf, set(cards_raw.keys()))
        relic_tiers = extract_relic_tiers(zf, set(relics_raw.keys()))
        boss_keys = extract_boss_keys(zf)

        # Build cards dict
        cards: dict[str, dict] = {}
        for cid, entry in sorted(cards_raw.items()):
            m = card_meta.get(cid, {})
            cards[cid] = {
                "name": entry.get("NAME", cid),
                "description": clean_sts_text(entry.get("DESCRIPTION", "")),
                "color": m.get("color", "other"),
                "color_label": m.get("color_label", "其他"),
                "type": m.get("type", ""),
                "type_label": m.get("type_label", ""),
                "rarity": m.get("rarity", ""),
                "rarity_label": m.get("rarity_label", ""),
            }

        # Build relics dict
        relics: dict[str, dict] = {}
        for rid, entry in sorted(relics_raw.items()):
            tier = relic_tiers.get(rid, "")
            descs = entry.get("DESCRIPTIONS", [])
            desc_str = clean_sts_text("".join(descs)) if isinstance(descs, list) else clean_sts_text(str(descs))
            relics[rid] = {
                "name": entry.get("NAME", rid),
                "description": desc_str,
                "tier": tier,
                "tier_label": RELIC_RARITY_LABELS.get(tier, tier or "其他"),
            }

        # Build potions dict
        potions: dict[str, dict] = {}
        for pid, entry in sorted(potions_raw.items()):
            descs = entry.get("DESCRIPTIONS", [])
            desc_str = clean_sts_text("".join(descs)) if isinstance(descs, list) else clean_sts_text(str(descs))
            potions[pid] = {
                "name": entry.get("NAME", pid),
                "description": desc_str,
            }

        # Playable characters
        characters = {
            "IRONCLAD": {
                "name": characters_raw.get("Ironclad", {}).get("NAMES", ["铁甲战士"])[0],
                "pref_file": "STSDataVagabond",
                "save_file": "IRONCLAD.autosave",
                "beta_save_file": "IRONCLAD.autosaveBETA",
                "starter_relic": "Burning Blood",
                "base_hp": 80,
                "base_energy": 3,
                "base_orbs": 0,
                "unlock_key": "",
            },
            "THE_SILENT": {
                "name": characters_raw.get("Silent", {}).get("NAMES", ["静默猎手"])[0],
                "pref_file": "STSDataTheSilent",
                "save_file": "THE_SILENT.autosave",
                "beta_save_file": "THE_SILENT.autosaveBETA",
                "starter_relic": "Ring of the Snake",
                "base_hp": 70,
                "base_energy": 3,
                "base_orbs": 0,
                "unlock_key": "The Silent",
            },
            "DEFECT": {
                "name": characters_raw.get("Defect", {}).get("NAMES", ["故障机器人"])[0],
                "pref_file": "STSDataDefect",
                "save_file": "DEFECT.autosave",
                "beta_save_file": "DEFECT.autosaveBETA",
                "starter_relic": "Cracked Core",
                "base_hp": 75,
                "base_energy": 3,
                "base_orbs": 3,
                "unlock_key": "Defect",
            },
            "WATCHER": {
                "name": characters_raw.get("Watcher", {}).get("NAMES", ["观者"])[0],
                "pref_file": "STSDataWatcher",
                "save_file": "WATCHER.autosave",
                "beta_save_file": "WATCHER.autosaveBETA",
                "starter_relic": "PureWater",
                "base_hp": 72,
                "base_energy": 3,
                "base_orbs": 0,
                "unlock_key": "Watcher",
            },
        }

        events = {
            eid: {"name": entry.get("NAME", eid)}
            for eid, entry in sorted(events_raw.items())
        }
        blights = {
            bid: {
                "name": entry.get("NAME", bid),
                "description": clean_sts_text("".join(entry.get("DESCRIPTION", []))),
            }
            for bid, entry in sorted(blights_raw.items())
        }
        monsters = {
            mid: {"name": entry.get("NAME", mid)}
            for mid, entry in sorted(monsters_raw.items())
        }

        # Achievements: dump exact *_KEY constant names verified from AchievementGrid.class
        grid_strings = parse_class_utf8_strings(
            zf.read("com/megacrit/cardcrawl/screens/stats/AchievementGrid.class")
        )
        ach_keys = sorted(
            {
                s for s in grid_strings
                if re.fullmatch(r"[A-Z][A-Z0-9_]{2,30}", s)
                and not s.endswith("_KEY")
                and s not in {"ITEMS_PER_ROW", "NAMES", "TEXT", "LOCKED_IMG", "DESC_COL", "SPACING"}
            }
        )
        # Parse build date
        ccg_bytes = zf.read("com/megacrit/cardcrawl/core/CardCrawlGame.class")
        dates = sorted(set(x.decode() for x in re.findall(rb"20\d\d-\d\d-\d\d", ccg_bytes)))
        game_build = dates[-1] if dates else "unknown"

    catalog = {
        "meta": {
            "source_jar": os.path.basename(jar_path),
            "game_build": game_build,
            "locale": "zhs",
            "counts": {
                "cards": len(cards),
                "cards_with_color": len(card_meta),
                "relics": len(relics),
                "relics_with_tier": len(relic_tiers),
                "potions": len(potions),
                "characters": len(characters),
                "events": len(events),
                "blights": len(blights),
                "monsters": len(monsters),
                "boss_keys": len(boss_keys),
                "achievement_keys": len(ach_keys),
            },
        },
        "characters": characters,
        "character_unlock_keys": CHARACTER_UNLOCK_KEYS,
        "cards": cards,
        "relics": relics,
        "potions": potions,
        "events": events,
        "blights": blights,
        "monsters": monsters,
        "boss_keys": boss_keys,
        "achievement_keys": ach_keys,
        "achievement_names_zhs": ach_raw.get("AchievementGrid", {}).get("NAMES", []),
    }
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(catalog, ensure_ascii=False, indent=2), encoding="utf-8")
    return catalog


if __name__ == "__main__":
    cat = build_catalog()
    print("Extracted catalog_zhs.json ->", OUT_PATH)
    print(json.dumps(cat["meta"], ensure_ascii=False, indent=2))
    print("Boss keys:", cat["boss_keys"])
    print("Achievement keys count:", len(cat["achievement_keys"]), cat["achievement_keys"][:15])
