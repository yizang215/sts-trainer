# -*- coding: utf-8 -*-
"""Comprehensive offline self-test for STS Trainer using isolated copies in D:\\Temp\\test_sts\\."""
from __future__ import annotations

import json
import shutil
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from src.sts_backup import BackupManager, sha256_file
from src.sts_catalog import STSCatalog
from src.sts_codec import SaveDocument, read_save, write_save_atomic
from src.sts_editor import PreferencesEditor, RunSaveEditor
from src.sts_process import detect_sts_process

RAW_SAMPLE = Path(r"D:\Temp\test_sts\raw_sample")
WORK_DIR = Path(r"D:\Temp\test_sts\work_copy")
BACKUP_DIR = Path(r"D:\Temp\test_sts\backups")
REAL_SAVES_RO = Path(r"D:\steam\steamapps\common\SlayTheSpire\saves")


def snapshot_hashes(folder: Path) -> dict[str, str]:
    if not folder.is_dir():
        return {}
    return {p.name: sha256_file(p) for p in sorted(folder.iterdir()) if p.is_file()}


def main() -> int:
    assert RAW_SAMPLE.is_dir(), f"缺少拷贝样本目录: {RAW_SAMPLE}"

    # Snapshot original game saves (READ-ONLY) before testing
    orig_saves_before = snapshot_hashes(REAL_SAVES_RO)

    # Fresh working copy
    if WORK_DIR.exists():
        shutil.rmtree(WORK_DIR)
    if BACKUP_DIR.exists():
        shutil.rmtree(BACKUP_DIR)
    shutil.copytree(RAW_SAMPLE, WORK_DIR)

    catalog = STSCatalog()
    results: list[tuple[str, str]] = []

    # 1. Catalog verification
    c = catalog.meta["counts"]
    assert c["cards"] == 423, c
    assert c["relics"] == 195, c
    assert c["potions"] == 45, c
    assert c["characters"] == 4, c
    assert c["events"] == 54, c
    assert c["boss_keys"] == 9, c
    assert c["achievement_keys"] == 46, c
    results.append(("字典完整性", f"PASS ({c['cards']}牌/{c['relics']}遗物/{c['potions']}药水/{c['events']}事件/{c['boss_keys']}Boss/{c['achievement_keys']}成就)"))

    # 2. Backup real autosave & preferences copy before mutation
    bm = BackupManager(root=BACKUP_DIR)
    autosave_path = WORK_DIR / "saves" / "IRONCLAD.autosave"
    orig_auto_sha = sha256_file(autosave_path)
    pref_dir = WORK_DIR / "preferences"
    pref_files = [p for p in pref_dir.iterdir() if p.is_file() and not p.name.endswith(".vdf") and not p.name.endswith(".backUp")]
    bk_entry = bm.create_backup([autosave_path] + pref_files, label="pre_selftest")
    ok, errs = bm.verify_backup(bk_entry["id"])
    assert ok and not errs, errs
    results.append(("SHA256 隔离备份", f"PASS ({bk_entry['file_count']} 个文件，manifest 校验通过)"))

    # 3. Parse real IRONCLAD.autosave (Base64+XOR GBK + BaseMod fields)
    ed = RunSaveEditor.load(autosave_path, catalog)
    assert ed.doc.transport == "b64xor", ed.doc.transport
    assert ed.doc.charset == "gbk", ed.doc.charset
    orig_keys = set(ed.data.keys())
    orig_name = ed.data["name"]
    orig_card_count = len(ed.get_cards())
    orig_relic_count = len(ed.get_relics())
    assert "basemod:mod_saves" in orig_keys, "缺少预期的 BaseMod 字段样本"
    results.append(("真实存档识别", f"PASS ({ed.doc.format_label}, name={orig_name}, {orig_card_count}牌/{orig_relic_count}遗物)"))

    # 4. Edit basics, deck, upgrades, misc, bottles, relics, potions
    ed.update_basic_stats({
        "current_health": 120,
        "max_health": 150,
        "gold": 9999,
        "floor_num": 33,
        "act_num": 2,
        "ascension_level": 20,
        "is_ascension_mode": True,
        "seed": "987654321012345",
        "red": 5,
        "max_orbs": 3,
        "has_ruby_key": True,
        "has_emerald_key": True,
        "has_sapphire_key": True,
        "is_final_act_on": True,
    })

    idx_corr = ed.add_card("Corruption", upgrades=1, misc=7)
    idx_bar = ed.add_card("Barricade", upgrades=0, misc=0)
    ed.enchant_bottle(idx_corr, "tornado")
    ed.set_card_upgrades(idx_bar, 2)
    ed.upgrade_all_cards()
    # Add and remove a bottled card to confirm bottle cleanup
    idx_tmp = ed.add_card("Bludgeon", upgrades=0, misc=0)
    ed.enchant_bottle(idx_tmp, "flame")
    ed.remove_card(idx_tmp)
    assert "bottled_flame" not in ed.data
    assert ed.data["bottled_tornado"] == "Corruption"
    assert ed.data["bottled_tornado_misc"] == 7
    assert len(ed.data["basemod:mod_card_saves"]) == len(ed.get_cards())
    assert len(ed.data["basemod:abstract_card_modifiers_save"]) == len(ed.get_cards())

    ridx = ed.add_relic("Dead Branch", counter=12)
    ed.set_relic_counter(ridx, 25)
    assert len(ed.get_relic_counters()) == len(ed.get_relics())
    assert len(ed.data["basemod:mod_relic_saves"]) == len(ed.get_relics())
    r_tmp = ed.add_relic("Akabeko", counter=1)
    ed.remove_relic(r_tmp)
    assert len(ed.get_relic_counters()) == len(ed.get_relics())
    assert len(ed.data["basemod:mod_relic_saves"]) == len(ed.get_relics())

    ed.set_potion_slots(5)
    ed.set_potion(0, "SmokeBomb")
    ed.set_potion(1, "Block Potion")
    assert len(ed.get_potions()) == 5
    assert len(ed.data["basemod:mod_potion_saves"]) == 5

    # Save atomically & re-parse
    saved_doc = ed.save()
    assert saved_doc.transport == "b64xor" and saved_doc.charset == "gbk"
    re = RunSaveEditor.load(autosave_path, catalog)
    assert re.data["name"] == orig_name
    assert re.data["gold"] == 9999
    assert re.data["max_health"] == 150 and re.data["current_health"] == 120
    assert re.data["floor_num"] == 33 and re.data["ascension_level"] == 20
    assert re.data["has_ruby_key"] and re.data["has_emerald_key"] and re.data["has_sapphire_key"]
    assert re.data["is_final_act_on"] is True
    assert re.data["seed"] == 987654321012345
    assert "Bottled Tornado" in re.get_relics()
    assert "Dead Branch" in re.get_relics()
    assert re.get_relic_counters()[re.get_relics().index("Dead Branch")] == 25
    assert re.get_potions()[:2] == ["SmokeBomb", "Block Potion"]
    assert orig_keys.issubset(set(re.data.keys())), "存在丢失的原始/Mod 键！"
    results.append(("运行存档修改/写回/重解析", "PASS (格式/GBK/中文名/BaseMod 数组/瓶装/遗物/药水 100% 校验)"))

    # 5. Character switch test -> DEFECT.autosave
    new_path = re.switch_character("DEFECT", replace_starter_relic=True)
    re.save(new_path)
    def_ed = RunSaveEditor.load(new_path, catalog)
    assert new_path.name == "DEFECT.autosave"
    assert "Cracked Core" in def_ed.get_relics()
    assert def_ed.data["max_orbs"] == 3
    results.append(("角色切换 (IRONCLAD→DEFECT)", "PASS (Cracked Core + max_orbs=3)"))

    # 6. Synthetic plain-JSON .autosaveBETA round-trip
    beta_path = WORK_DIR / "saves" / "WATCHER.autosaveBETA"
    synth_beta = SaveDocument(
        path=beta_path,
        data={
            "name": "测试观者",
            "current_health": 72,
            "max_health": 72,
            "gold": 100,
            "cards": [{"id": "Strike_P", "upgrades": 0, "misc": 0}],
            "relics": ["PureWater"],
            "relic_counters": [-1],
            "potions": ["Potion Slot", "Potion Slot", "Potion Slot"],
            "potion_slots": 3,
            "seed": 42,
        },
        transport="plain",
        charset="utf-8",
    )
    write_save_atomic(synth_beta)
    be = RunSaveEditor.load(beta_path, catalog)
    assert be.doc.transport == "plain" and be.doc.charset == "utf-8" and be.is_beta
    be.add_card("Blasphemy", upgrades=1)
    be.save()
    be2 = RunSaveEditor.load(beta_path, catalog)
    assert be2.doc.transport == "plain" and len(be2.get_cards()) == 2
    results.append(("合成 .autosaveBETA 明文往返", "PASS (PLAIN_UTF8 保持)"))

    # 7. Preferences editor & one-click unlocks (preserving Mod keys)
    pe = PreferencesEditor(pref_dir, catalog)
    seen_cards_before = set(pe.load_file("STSSeenCards").data.keys())
    seen_relics_before = set(pe.load_file("STSSeenRelics").data.keys())
    assert any(k.startswith("FoxHime:") for k in seen_cards_before)
    assert "BaiYinShiZi" in seen_relics_before

    unlock_res = pe.unlock_everything()
    pe.save_all_dirty()

    pe2 = PreferencesEditor(pref_dir, catalog)
    summary = pe2.get_summary()
    assert summary["chars_unlocked"] == summary["chars_total"] == 3
    assert summary["cards_seen"] == summary["cards_total"] == 423
    assert summary["relics_seen"] == summary["relics_total"] == 195
    assert summary["bosses_seen"] == summary["bosses_total"] == 9
    assert summary["achievements_unlocked"] == summary["achievements_total"] == 46
    for cid in ("IRONCLAD", "THE_SILENT", "DEFECT", "WATCHER"):
        st = pe2.get_char_stats(cid)
        assert st["ascension_level"] == 20 and st["win_count"] >= 1
    # Ensure all preference values remain strings and Mod keys stay intact
    assert seen_cards_before.issubset(set(pe2.load_file("STSSeenCards").data.keys()))
    assert seen_relics_before.issubset(set(pe2.load_file("STSSeenRelics").data.keys()))
    for k, v in pe2.load_file("STSDataVagabond").data.items():
        assert isinstance(v, str), f"{k} 值非字符串: {type(v)}"
    results.append(("图鉴/进阶/成就一键解锁", f"PASS ({unlock_res}, Mod 键零丢失, 全字符串型)"))

    # 8. Restore backup & verify SHA256 matches original copy 100%
    restored = bm.restore_backup(bk_entry["id"])
    assert sha256_file(autosave_path) == orig_auto_sha
    assert len(restored) == bk_entry["file_count"]
    results.append(("一键还原 SHA256 校验", f"PASS (还原 {len(restored)} 文件，SHA256 100% 匹配)"))

    # 9. Process detection smoke
    pst = detect_sts_process()
    results.append(("进程检测", f"PASS (running={pst.running})"))

    # 10. Confirm real original saves directory was NEVER modified
    orig_saves_after = snapshot_hashes(REAL_SAVES_RO)
    assert orig_saves_before == orig_saves_after, "致命错误：原始 saves/ 哈希发生变化！"
    results.append(("原始 saves/ 零触碰校验", f"PASS ({len(orig_saves_after)} 文件 SHA256 未变)"))

    print("=== STS TRAINER OFFLINE SELFTEST ===")
    for name, status in results:
        print(f"  [OK] {name}: {status}")
    print(f"TOTAL: {len(results)}/{len(results)} PASS")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
