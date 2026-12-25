# -*- coding: utf-8 -*-
"""Slay the Spire (杀戮尖塔) All-in-One Trainer & Save Editor (PyQt5)."""
from __future__ import annotations

import argparse
import json
import os
import sys
import tempfile
from pathlib import Path
from typing import Any

from src import APP_NAME, __version__
from src.sts_backup import BackupManager
from src.sts_catalog import STSCatalog, get_resource_path
from src.sts_codec import SaveDocument, decode_bytes, encode_document
from src.sts_editor import (
    BOTTLE_MAP,
    CHARACTER_ORDER,
    PreferencesEditor,
    RunSaveEditor,
    find_game_dirs,
    list_run_saves,
)
from src.sts_process import detect_sts_process


def run_self_check() -> int:
    """Headless smoke check used after build/packaging to verify runtime integrity."""
    checks: dict[str, Any] = {}
    catalog = STSCatalog()
    checks["catalog_version"] = catalog.meta.get("game_build")
    checks["counts"] = catalog.meta.get("counts")
    assert len(catalog.cards) >= 350, "卡牌字典数量异常"
    assert len(catalog.relics) >= 150, "遗物字典数量异常"
    assert len(catalog.potions) >= 35, "药水字典数量异常"
    assert len(catalog.boss_keys) == 9, "Boss 键数量异常"
    assert len(catalog.achievement_keys) >= 40, "成就键数量异常"

    # Synthetic round-trip check for both plain UTF-8 and Base64+XOR+GBK
    sample = {
        "name": "1啊a",
        "current_health": 70,
        "max_health": 80,
        "gold": 99,
        "cards": [{"id": "Strike_R", "upgrades": 0, "misc": 0}],
        "relics": ["Burning Blood"],
        "relic_counters": [-1],
        "potions": ["Potion Slot", "Potion Slot", "Potion Slot"],
        "potion_slots": 3,
        "seed": 123456789,
    }
    doc_gbk = SaveDocument(path=Path("SYNTH.autosave"), data=dict(sample), transport="b64xor", charset="gbk")
    blob, used_cs = encode_document(doc_gbk)
    dec = decode_bytes(blob, Path("SYNTH.autosave"))
    assert dec.transport == "b64xor" and dec.charset == "gbk" and dec.data["name"] == "1啊a"
    checks["codec_b64xor_gbk"] = f"OK ({used_cs})"

    doc_plain = SaveDocument(path=Path("STSDataVagabond"), data={"ASCENSION_LEVEL": "20"}, transport="plain", charset="utf-8")
    pblob, _ = encode_document(doc_plain)
    pdec = decode_bytes(pblob, Path("STSDataVagabond"))
    assert pdec.transport == "plain" and pdec.data["ASCENSION_LEVEL"] == "20"
    checks["codec_plain_utf8"] = "OK"

    # Process detection smoke check
    pstatus = detect_sts_process()
    checks["process_detect"] = {"running": pstatus.running, "detail": pstatus.detail}

    # Backup manager smoke check in temp dir (does not pollute real backups)
    with tempfile.TemporaryDirectory(prefix="sts_chk_") as td:
        tdir = Path(td)
        f1 = tdir / "demo.autosave"
        f1.write_bytes(blob)
        bm = BackupManager(root=tdir / "bk")
        entry = bm.create_backup([f1], label="selfcheck")
        ok, errs = bm.verify_backup(entry["id"])
        assert ok and not errs
        checks["backup_verify"] = "OK"

    # Confirm PyQt5 imports cleanly (without opening any window)
    import PyQt5.QtWidgets  # noqa: F401
    checks["pyqt5_import"] = "OK"

    print(json.dumps({"app": APP_NAME, "version": __version__, "status": "PASS", "checks": checks}, ensure_ascii=False, indent=2))
    return 0


DARK_STYLESHEET = """
QMainWindow, QWidget {
    background-color: #0f1219;
    color: #e6ebf4;
    font-family: "Microsoft YaHei UI", "Segoe UI", sans-serif;
    font-size: 13px;
}
QTabWidget::pane {
    border: 1px solid #262e3f;
    border-radius: 8px;
    background-color: #141923;
    top: -1px;
}
QTabBar::tab {
    background-color: #1a202d;
    color: #9aa7bf;
    padding: 9px 18px;
    margin-right: 4px;
    border-top-left-radius: 6px;
    border-top-right-radius: 6px;
    border: 1px solid #262e3f;
    border-bottom: none;
    font-weight: 600;
}
QTabBar::tab:selected {
    background-color: #141923;
    color: #f3b15b;
    border-top: 2px solid #f09038;
}
QTabBar::tab:hover:!selected {
    background-color: #21293a;
    color: #dce4f2;
}
QGroupBox {
    border: 1px solid #262e3f;
    border-radius: 8px;
    margin-top: 12px;
    padding: 12px 10px 10px 10px;
    background-color: #171d29;
    font-weight: 600;
    color: #f0b25c;
}
QGroupBox::title {
    subcontrol-origin: margin;
    left: 12px;
    padding: 0 6px;
}
QLineEdit, QSpinBox, QComboBox, QTextEdit, QPlainTextEdit {
    background-color: #0c0f15;
    color: #eef2fa;
    border: 1px solid #2c364a;
    border-radius: 5px;
    padding: 5px 8px;
    selection-background-color: #d96b2b;
}
QLineEdit:focus, QSpinBox:focus, QComboBox:focus {
    border: 1px solid #f09a43;
}
QPushButton {
    background-color: #242d3f;
    color: #edf1f8;
    border: 1px solid #354159;
    border-radius: 6px;
    padding: 6px 14px;
    font-weight: 600;
}
QPushButton:hover {
    background-color: #2e3950;
    border-color: #f09a43;
}
QPushButton:pressed {
    background-color: #1e2636;
}
QPushButton:disabled {
    background-color: #181d27;
    color: #5b667c;
    border-color: #222938;
}
QPushButton#primaryBtn {
    background-color: #d86228;
    border: 1px solid #f29a4b;
    color: #ffffff;
    padding: 7px 20px;
}
QPushButton#primaryBtn:hover {
    background-color: #e87234;
}
QPushButton#goldBtn {
    background-color: #9e6b1d;
    border: 1px solid #eab354;
    color: #fff8e8;
}
QPushButton#goldBtn:hover {
    background-color: #b67d24;
}
QPushButton#dangerBtn {
    background-color: #7d252b;
    border: 1px solid #c94750;
    color: #ffecee;
}
QPushButton#dangerBtn:hover {
    background-color: #982e35;
}
QTableWidget {
    background-color: #0d1017;
    alternate-background-color: #131823;
    border: 1px solid #262e3f;
    border-radius: 6px;
    gridline-color: #1f2635;
    selection-background-color: #7a3e1f;
    selection-color: #ffffff;
}
QHeaderView::section {
    background-color: #1d2433;
    color: #d8e1f0;
    border: none;
    border-right: 1px solid #283144;
    border-bottom: 1px solid #2c364a;
    padding: 6px 8px;
    font-weight: 600;
}
QProgressBar {
    background-color: #0c0f15;
    border: 1px solid #283246;
    border-radius: 5px;
    text-align: center;
    color: #f3f6fb;
    height: 20px;
}
QProgressBar::chunk {
    background: qlineargradient(x1:0, y1:0, x2:1, y2:0, stop:0 #c84b24, stop:1 #f0a444);
    border-radius: 4px;
}
QScrollBar:vertical {
    background: #10141c;
    width: 10px;
    border-radius: 5px;
}
QScrollBar::handle:vertical {
    background: #303a4f;
    border-radius: 5px;
    min-height: 24px;
}
QScrollBar::handle:vertical:hover {
    background: #485675;
}
QLabel#badgeOk {
    background-color: #133829;
    color: #6ce8b0;
    border: 1px solid #237452;
    border-radius: 10px;
    padding: 3px 10px;
    font-weight: 600;
}
QLabel#badgeWarn {
    background-color: #4a191e;
    color: #ff8e96;
    border: 1px solid #a8323e;
    border-radius: 10px;
    padding: 3px 10px;
    font-weight: 600;
}
QLabel#badgeInfo {
    background-color: #1b283f;
    color: #8cc2ff;
    border: 1px solid #355280;
    border-radius: 8px;
    padding: 2px 8px;
}
"""


def launch_gui() -> int:
    from PyQt5.QtCore import Qt, QTimer
    from PyQt5.QtGui import QColor, QIcon
    from PyQt5.QtWidgets import (
        QAbstractItemView,
        QApplication,
        QCheckBox,
        QComboBox,
        QDialog,
        QFileDialog,
        QFormLayout,
        QGridLayout,
        QGroupBox,
        QHBoxLayout,
        QHeaderView,
        QInputDialog,
        QLabel,
        QLineEdit,
        QMainWindow,
        QMessageBox,
        QPlainTextEdit,
        QProgressBar,
        QPushButton,
        QScrollArea,
        QSpinBox,
        QTabWidget,
        QTableWidget,
        QTableWidgetItem,
        QVBoxLayout,
        QWidget,
    )

    class STSTrainerWindow(QMainWindow):
        def __init__(self) -> None:
            super().__init__()
            self.catalog = STSCatalog()
            self.backup_mgr = BackupManager()
            self.game_dir: Path | None = None
            self.run_editor: RunSaveEditor | None = None
            self.pref_editor: PreferencesEditor | None = None
            self.game_running = False
            self._updating_ui = False

            self.setWindowTitle(f"{APP_NAME} v{__version__}  (Build {self.catalog.meta.get('game_build', '')})")
            self.resize(1180, 790)
            ico_path = get_resource_path("assets/sts_trainer.ico")
            if ico_path.exists():
                self.setWindowIcon(QIcon(str(ico_path)))

            self._build_ui()
            self._init_default_dir()

            # Poll game process status every 3 seconds
            self.proc_timer = QTimer(self)
            self.proc_timer.timeout.connect(self._refresh_process_status)
            self.proc_timer.start(3000)
            self._refresh_process_status()

        def _build_ui(self) -> None:
            central = QWidget()
            self.setCentralWidget(central)
            root = QVBoxLayout(central)
            root.setContentsMargins(12, 10, 12, 10)
            root.setSpacing(8)

            # Header bar
            header = QHBoxLayout()
            title = QLabel(f"🔥 {APP_NAME}  <span style='color:#8e9cb5;font-size:12px;'>v{__version__} · 全量简中字典 {len(self.catalog.cards)}牌 / {len(self.catalog.relics)}遗物 / {len(self.catalog.potions)}药水</span>")
            title.setStyleSheet("font-size: 16px; font-weight: 700; color: #f6b662;")
            header.addWidget(title)
            header.addStretch()
            self.proc_badge = QLabel("正在检测游戏进程...")
            self.proc_badge.setObjectName("badgeInfo")
            header.addWidget(self.proc_badge)
            root.addLayout(header)

            # Directory & Save selector row
            top_bar = QHBoxLayout()
            top_bar.addWidget(QLabel("游戏目录:"))
            self.dir_edit = QLineEdit()
            self.dir_edit.setPlaceholderText("请选择 SlayTheSpire 安装目录（含 saves/ 和 preferences/）")
            top_bar.addWidget(self.dir_edit, 3)
            btn_browse = QPushButton("浏览...")
            btn_browse.clicked.connect(self._browse_game_dir)
            top_bar.addWidget(btn_browse)
            btn_reload = QPushButton("刷新读取")
            btn_reload.clicked.connect(self._reload_all)
            top_bar.addWidget(btn_reload)

            top_bar.addSpacing(12)
            top_bar.addWidget(QLabel("运行存档:"))
            self.save_combo = QComboBox()
            self.save_combo.setMinimumWidth(210)
            self.save_combo.currentIndexChanged.connect(self._on_save_selected)
            top_bar.addWidget(self.save_combo, 1)
            self.fmt_badge = QLabel("未加载")
            self.fmt_badge.setObjectName("badgeInfo")
            top_bar.addWidget(self.fmt_badge)
            root.addLayout(top_bar)

            # Tabs
            self.tabs = QTabWidget()
            self.tabs.addTab(self._build_run_tab(), "⚔ 运行存档")
            self.tabs.addTab(self._build_deck_tab(), "🃏 牌组编辑")
            self.tabs.addTab(self._build_relic_potion_tab(), "🏺 遗物与药水")
            self.tabs.addTab(self._build_progress_tab(), "🏆 图鉴与进阶")
            self.tabs.addTab(self._build_backup_tab(), "🛡 备份与还原")
            root.addWidget(self.tabs, 1)

            # Bottom action bar
            action_bar = QHBoxLayout()
            self.status_label = QLabel("就绪：修改后点击右侧「保存并校验」，写前自动 SHA256 备份。")
            self.status_label.setStyleSheet("color: #9aa8c0;")
            action_bar.addWidget(self.status_label, 1)
            self.btn_save_run = QPushButton("保存当前运行存档")
            self.btn_save_run.setObjectName("primaryBtn")
            self.btn_save_run.clicked.connect(self._save_run)
            action_bar.addWidget(self.btn_save_run)
            self.btn_save_pref = QPushButton("保存图鉴/进阶设置")
            self.btn_save_pref.setObjectName("goldBtn")
            self.btn_save_pref.clicked.connect(self._save_prefs)
            action_bar.addWidget(self.btn_save_pref)
            root.addLayout(action_bar)

            # Compact log area
            self.log_box = QPlainTextEdit()
            self.log_box.setReadOnly(True)
            self.log_box.setMaximumHeight(92)
            self.log_box.setPlaceholderText("操作日志...")
            root.addWidget(self.log_box)

        # ---- Tab 1: Run Save Basics ----
        def _build_run_tab(self) -> QWidget:
            w = QWidget()
            lay = QVBoxLayout(w)

            row = QHBoxLayout()
            # Core stats box
            g_core = QGroupBox("角色与基础数值")
            f1 = QFormLayout(g_core)
            self.ed_name = QLineEdit()
            self.sp_hp = QSpinBox(); self.sp_hp.setRange(0, 99999)
            self.sp_max_hp = QSpinBox(); self.sp_max_hp.setRange(1, 99999)
            self.sp_gold = QSpinBox(); self.sp_gold.setRange(0, 9999999)
            self.sp_energy = QSpinBox(); self.sp_energy.setRange(0, 99)
            self.sp_orbs = QSpinBox(); self.sp_orbs.setRange(0, 20)
            self.sp_hand = QSpinBox(); self.sp_hand.setRange(1, 10)
            self.sp_purge = QSpinBox(); self.sp_purge.setRange(0, 9999)
            f1.addRow("玩家名称:", self.ed_name)
            f1.addRow("当前生命 (HP):", self.sp_hp)
            f1.addRow("最大生命 (Max HP):", self.sp_max_hp)
            f1.addRow("金币 (Gold):", self.sp_gold)
            f1.addRow("基础能量 (red):", self.sp_energy)
            f1.addRow("最大充能球 (max_orbs):", self.sp_orbs)
            f1.addRow("每回合抽牌 (hand_size):", self.sp_hand)
            f1.addRow("商店删牌价格:", self.sp_purge)
            row.addWidget(g_core, 1)

            # Progression & keys box
            g_prog = QGroupBox("进度、种子与钥匙")
            f2 = QFormLayout(g_prog)
            self.sp_floor = QSpinBox(); self.sp_floor.setRange(0, 9999)
            self.sp_act = QSpinBox(); self.sp_act.setRange(1, 10)
            self.sp_asc = QSpinBox(); self.sp_asc.setRange(0, 20)
            self.chk_asc = QCheckBox("启用进阶模式 (is_ascension_mode)")
            self.ed_seed = QLineEdit()
            self.chk_final = QCheckBox("启用第四幕/终局 (is_final_act_on)")
            self.chk_ruby = QCheckBox("红宝石钥匙 (营火)")
            self.chk_emerald = QCheckBox("绿宝石钥匙 (精英)")
            self.chk_sapphire = QCheckBox("蓝宝石钥匙 (宝箱)")
            f2.addRow("当前层数 (floor_num):", self.sp_floor)
            f2.addRow("当前幕数 (act_num):", self.sp_act)
            f2.addRow("进阶等级 (0–20):", self.sp_asc)
            f2.addRow("", self.chk_asc)
            f2.addRow("地图种子 (seed):", self.ed_seed)
            f2.addRow("", self.chk_final)
            f2.addRow("三把钥匙:", self.chk_ruby)
            f2.addRow("", self.chk_emerald)
            f2.addRow("", self.chk_sapphire)
            row.addWidget(g_prog, 1)
            lay.addLayout(row)

            # Quick presets & character switcher
            row2 = QHBoxLayout()
            g_quick = QGroupBox("快捷预设（立即写入内存编辑区，记得点底部保存）")
            ql = QHBoxLayout(g_quick)
            for label, fn in [
                ("💖 回满生命", self._preset_full_hp),
                ("🛡 999 HP上限", self._preset_god_hp),
                ("💰 9999 金币", lambda: self.sp_gold.setValue(9999)),
                ("⚡ 能量 +2", lambda: self.sp_energy.setValue(self.sp_energy.value() + 2)),
                ("🔑 集齐三钥匙", self._preset_all_keys),
                ("🔥 进阶 20", lambda: (self.sp_asc.setValue(20), self.chk_asc.setChecked(True))),
            ]:
                b = QPushButton(label)
                b.clicked.connect(fn)
                ql.addWidget(b)
            row2.addWidget(g_quick, 2)

            g_sw = QGroupBox("角色切换（另存/转换运行存档文件名）")
            sl = QHBoxLayout(g_sw)
            self.sw_char_combo = QComboBox()
            for cid in CHARACTER_ORDER:
                self.sw_char_combo.addItem(f"{self.catalog.characters[cid]['name']} ({cid})", cid)
            sl.addWidget(self.sw_char_combo)
            self.chk_sw_relic = QCheckBox("替换初始遗物")
            self.chk_sw_relic.setChecked(True)
            sl.addWidget(self.chk_sw_relic)
            self.chk_sw_del_old = QCheckBox("删除旧角色档")
            self.chk_sw_del_old.setChecked(False)
            sl.addWidget(self.chk_sw_del_old)
            btn_sw = QPushButton("执行角色切换")
            btn_sw.setObjectName("goldBtn")
            btn_sw.clicked.connect(self._do_switch_character)
            sl.addWidget(btn_sw)
            row2.addWidget(g_sw, 2)
            lay.addLayout(row2)
            lay.addStretch()
            return w

        # ---- Tab 2: Deck Editor ----
        def _build_deck_tab(self) -> QWidget:
            w = QWidget()
            lay = QVBoxLayout(w)

            # Deck actions top row
            top = QHBoxLayout()
            self.deck_info_lbl = QLabel("牌组：0 张")
            self.deck_info_lbl.setStyleSheet("font-weight:700; color:#f3b15b;")
            top.addWidget(self.deck_info_lbl)
            top.addStretch()
            for label, fn in [
                ("升级 +1", self._deck_upgrade_sel),
                ("重置未升级", self._deck_downgrade_sel),
                ("一键全部升级", self._deck_upgrade_all),
                ("改 misc 值", self._deck_edit_misc),
                ("🔥 瓶装烈焰", lambda: self._deck_bottle("flame")),
                ("⚡ 瓶装闪电", lambda: self._deck_bottle("lightning")),
                ("🌪 瓶装旋风", lambda: self._deck_bottle("tornado")),
                ("取消瓶装", self._deck_unbottle),
            ]:
                b = QPushButton(label)
                b.clicked.connect(fn)
                top.addWidget(b)
            btn_del = QPushButton("删除选中")
            btn_del.setObjectName("dangerBtn")
            btn_del.clicked.connect(self._deck_remove_sel)
            top.addWidget(btn_del)
            lay.addLayout(top)

            self.deck_table = QTableWidget(0, 7)
            self.deck_table.setHorizontalHeaderLabels(["#", "中文名", "内部 ID", "分类/颜色", "升级", "misc", "瓶装附魔"])
            self.deck_table.setAlternatingRowColors(True)
            self.deck_table.setSelectionBehavior(QAbstractItemView.SelectRows)
            self.deck_table.setSelectionMode(QAbstractItemView.SingleSelection)
            self.deck_table.setEditTriggers(QAbstractItemView.NoEditTriggers)
            self.deck_table.horizontalHeader().setSectionResizeMode(1, QHeaderView.Stretch)
            self.deck_table.horizontalHeader().setSectionResizeMode(2, QHeaderView.Stretch)
            self.deck_table.horizontalHeader().setSectionResizeMode(6, QHeaderView.ResizeToContents)
            lay.addWidget(self.deck_table, 2)

            # Add card picker box
            g_add = QGroupBox("从全量简中字典添加任意卡牌")
            al = QVBoxLayout(g_add)
            flt = QHBoxLayout()
            flt.addWidget(QLabel("颜色:"))
            self.card_color_filter = QComboBox()
            for code, label in [
                ("ALL", "全部颜色"),
                ("red", "铁甲战士(红)"),
                ("green", "静默猎手(绿)"),
                ("blue", "故障机器人(蓝)"),
                ("purple", "观者(紫)"),
                ("colorless", "无色"),
                ("curses", "诅咒"),
                ("status", "状态"),
                ("other", "其他/衍生"),
            ]:
                self.card_color_filter.addItem(label, code)
            self.card_color_filter.currentIndexChanged.connect(self._refresh_card_catalog)
            flt.addWidget(self.card_color_filter)
            self.card_search = QLineEdit()
            self.card_search.setPlaceholderText("搜索卡牌中文名或英文 ID（如：腐化 / Corruption / 灼热攻击）")
            self.card_search.textChanged.connect(self._refresh_card_catalog)
            flt.addWidget(self.card_search, 1)
            flt.addWidget(QLabel("升级次数:"))
            self.add_card_upg = QSpinBox(); self.add_card_upg.setRange(0, 99)
            flt.addWidget(self.add_card_upg)
            flt.addWidget(QLabel("数量:"))
            self.add_card_cnt = QSpinBox(); self.add_card_cnt.setRange(1, 20)
            flt.addWidget(self.add_card_cnt)
            btn_add = QPushButton("添加到牌组")
            btn_add.setObjectName("primaryBtn")
            btn_add.clicked.connect(self._deck_add_selected_catalog)
            flt.addWidget(btn_add)
            al.addLayout(flt)

            self.card_cat_table = QTableWidget(0, 5)
            self.card_cat_table.setHorizontalHeaderLabels(["中文名", "内部 ID", "颜色", "类型/稀有度", "效果摘要"])
            self.card_cat_table.setAlternatingRowColors(True)
            self.card_cat_table.setSelectionBehavior(QAbstractItemView.SelectRows)
            self.card_cat_table.setSelectionMode(QAbstractItemView.SingleSelection)
            self.card_cat_table.setEditTriggers(QAbstractItemView.NoEditTriggers)
            self.card_cat_table.horizontalHeader().setSectionResizeMode(4, QHeaderView.Stretch)
            self.card_cat_table.doubleClicked.connect(self._deck_add_selected_catalog)
            al.addWidget(self.card_cat_table, 1)
            lay.addWidget(g_add, 2)

            self._refresh_card_catalog()
            return w

        # ---- Tab 3: Relics & Potions ----
        def _build_relic_potion_tab(self) -> QWidget:
            w = QWidget()
            lay = QHBoxLayout(w)

            # Left: Relics
            left = QVBoxLayout()
            g_rel = QGroupBox("当前拥有遗物")
            rl = QVBoxLayout(g_rel)
            rbar = QHBoxLayout()
            self.relic_info_lbl = QLabel("遗物：0 件")
            self.relic_info_lbl.setStyleSheet("font-weight:700; color:#f3b15b;")
            rbar.addWidget(self.relic_info_lbl)
            rbar.addStretch()
            btn_cnt = QPushButton("修改计数")
            btn_cnt.clicked.connect(self._relic_edit_counter)
            rbar.addWidget(btn_cnt)
            btn_rdel = QPushButton("移除遗物")
            btn_rdel.setObjectName("dangerBtn")
            btn_rdel.clicked.connect(self._relic_remove_sel)
            rbar.addWidget(btn_rdel)
            rl.addLayout(rbar)

            self.relic_table = QTableWidget(0, 4)
            self.relic_table.setHorizontalHeaderLabels(["#", "中文名", "内部 ID", "计数 (counter)"])
            self.relic_table.setAlternatingRowColors(True)
            self.relic_table.setSelectionBehavior(QAbstractItemView.SelectRows)
            self.relic_table.setSelectionMode(QAbstractItemView.SingleSelection)
            self.relic_table.setEditTriggers(QAbstractItemView.NoEditTriggers)
            self.relic_table.horizontalHeader().setSectionResizeMode(1, QHeaderView.Stretch)
            self.relic_table.horizontalHeader().setSectionResizeMode(2, QHeaderView.Stretch)
            self.relic_table.doubleClicked.connect(self._relic_edit_counter)
            rl.addWidget(self.relic_table, 1)
            left.addWidget(g_rel, 2)

            # Add relic picker
            g_radd = QGroupBox("添加任意遗物")
            ral = QVBoxLayout(g_radd)
            rflt = QHBoxLayout()
            self.relic_tier_filter = QComboBox()
            for code, label in [
                ("ALL", "全部"),
                ("STARTER", "初始"),
                ("COMMON", "普通"),
                ("UNCOMMON", "罕见"),
                ("RARE", "稀有"),
                ("BOSS", "Boss"),
                ("SHOP", "商店"),
                ("SPECIAL", "特殊"),
            ]:
                self.relic_tier_filter.addItem(label, code)
            self.relic_tier_filter.currentIndexChanged.connect(self._refresh_relic_catalog)
            rflt.addWidget(self.relic_tier_filter)
            self.relic_search = QLineEdit()
            self.relic_search.setPlaceholderText("搜索遗物中文名或 ID（如：枯木树枝 / Dead Branch）")
            self.relic_search.textChanged.connect(self._refresh_relic_catalog)
            rflt.addWidget(self.relic_search, 1)
            self.add_relic_cnt = QSpinBox(); self.add_relic_cnt.setRange(-1, 9999); self.add_relic_cnt.setValue(-1)
            rflt.addWidget(QLabel("计数:"))
            rflt.addWidget(self.add_relic_cnt)
            btn_radd = QPushButton("添加遗物")
            btn_radd.setObjectName("primaryBtn")
            btn_radd.clicked.connect(self._relic_add_selected)
            rflt.addWidget(btn_radd)
            ral.addLayout(rflt)

            self.relic_cat_table = QTableWidget(0, 4)
            self.relic_cat_table.setHorizontalHeaderLabels(["中文名", "内部 ID", "稀有度", "效果摘要"])
            self.relic_cat_table.setAlternatingRowColors(True)
            self.relic_cat_table.setSelectionBehavior(QAbstractItemView.SelectRows)
            self.relic_cat_table.setSelectionMode(QAbstractItemView.SingleSelection)
            self.relic_cat_table.setEditTriggers(QAbstractItemView.NoEditTriggers)
            self.relic_cat_table.horizontalHeader().setSectionResizeMode(3, QHeaderView.Stretch)
            self.relic_cat_table.doubleClicked.connect(self._relic_add_selected)
            ral.addWidget(self.relic_cat_table, 1)
            left.addWidget(g_radd, 2)
            lay.addLayout(left, 3)

            # Right: Potions
            g_pot = QGroupBox("药水栏管理")
            pl = QVBoxLayout(g_pot)
            pbar = QHBoxLayout()
            pbar.addWidget(QLabel("药水栏数量:"))
            self.sp_potion_slots = QSpinBox()
            self.sp_potion_slots.setRange(1, 12)
            pbar.addWidget(self.sp_potion_slots)
            btn_apply_slots = QPushButton("应用槽位数")
            btn_apply_slots.clicked.connect(self._potion_apply_slots)
            pbar.addWidget(btn_apply_slots)
            pbar.addStretch()
            btn_clear_pot = QPushButton("全部清空")
            btn_clear_pot.clicked.connect(self._potion_clear_all)
            pbar.addWidget(btn_clear_pot)
            pl.addLayout(pbar)

            scroll = QScrollArea()
            scroll.setWidgetResizable(True)
            scroll.setStyleSheet("QScrollArea { border: none; background: transparent; }")
            self.potion_slots_host = QWidget()
            self.potion_slots_layout = QVBoxLayout(self.potion_slots_host)
            self.potion_slots_layout.setContentsMargins(2, 2, 2, 2)
            self.potion_combos: list[QComboBox] = []
            scroll.setWidget(self.potion_slots_host)
            pl.addWidget(scroll, 1)
            lay.addWidget(g_pot, 2)

            self._refresh_relic_catalog()
            return w

        # ---- Tab 4: Progress & Codex ----
        def _build_progress_tab(self) -> QWidget:
            w = QWidget()
            lay = QVBoxLayout(w)

            # Coverage bars
            g_sum = QGroupBox("图鉴与解锁总览（preferences/）")
            grid = QGridLayout(g_sum)
            self.prog_bars: dict[str, QProgressBar] = {}
            for row_idx, (key, title) in enumerate([
                ("chars", "角色解锁:"),
                ("cards", "卡牌图鉴 (STSSeenCards):"),
                ("relics", "遗物图鉴 (STSSeenRelics):"),
                ("bosses", "Boss 图鉴 (STSSeenBosses):"),
                ("achievements", "游戏成就 (STSAchievements):"),
            ]):
                grid.addWidget(QLabel(title), row_idx, 0)
                pb = QProgressBar()
                pb.setFormat("%v / %m (%p%)")
                self.prog_bars[key] = pb
                grid.addWidget(pb, row_idx, 1)
            lay.addWidget(g_sum)

            # One-click unlock buttons
            g_one = QGroupBox("一键解锁（修改后需点击「保存图鉴/进阶设置」）")
            ol = QHBoxLayout(g_one)
            for label, fn, obj in [
                ("🔓 解锁全角色", self._unlock_chars, ""),
                ("🔥 全角色 A20", self._unlock_a20, ""),
                ("🃏 全卡牌图鉴", self._unlock_cards, ""),
                ("🏺 全遗物图鉴", self._unlock_relics, ""),
                ("👹 全 Boss 图鉴", self._unlock_bosses, ""),
                ("🏆 全部成就", self._unlock_achievements, ""),
                ("👑 一键全满级大满贯", self._unlock_all, "primaryBtn"),
            ]:
                b = QPushButton(label)
                if obj:
                    b.setObjectName(obj)
                b.clicked.connect(fn)
                ol.addWidget(b)
            lay.addWidget(g_one)

            # Per-character stats table
            g_char = QGroupBox("四大角色进阶与统计编辑（直接双击数值单元格修改）")
            cl = QVBoxLayout(g_char)
            self.char_table = QTableWidget(4, 10)
            self.char_table.setHorizontalHeaderLabels([
                "角色", "偏好文件", "进阶(0-20)", "上次进阶", "胜场", "负场", "连胜", "最佳连胜", "总楼层", "最高层"
            ])
            self.char_table.setAlternatingRowColors(True)
            self.char_table.horizontalHeader().setSectionResizeMode(0, QHeaderView.ResizeToContents)
            self.char_table.horizontalHeader().setSectionResizeMode(1, QHeaderView.Stretch)
            self.char_table.itemChanged.connect(self._on_char_table_edited)
            cl.addWidget(self.char_table)
            lay.addWidget(g_char, 1)
            return w

        # ---- Tab 5: Backup & Restore ----
        def _build_backup_tab(self) -> QWidget:
            w = QWidget()
            lay = QVBoxLayout(w)

            bar = QHBoxLayout()
            lbl = QLabel(f"隔离备份根目录：{self.backup_mgr.root}")
            lbl.setStyleSheet("color:#9eb0cc;")
            bar.addWidget(lbl, 1)
            btn_bk_now = QPushButton("立即全量备份")
            btn_bk_now.setObjectName("goldBtn")
            btn_bk_now.clicked.connect(self._manual_backup_now)
            bar.addWidget(btn_bk_now)
            btn_verify = QPushButton("校验 SHA256")
            btn_verify.clicked.connect(self._verify_selected_backup)
            bar.addWidget(btn_verify)
            btn_restore = QPushButton("还原选中备份")
            btn_restore.setObjectName("primaryBtn")
            btn_restore.clicked.connect(self._restore_selected_backup)
            bar.addWidget(btn_restore)
            btn_open = QPushButton("打开备份目录")
            btn_open.clicked.connect(self._open_backup_dir)
            bar.addWidget(btn_open)
            lay.addLayout(bar)

            self.backup_table = QTableWidget(0, 5)
            self.backup_table.setHorizontalHeaderLabels(["备份时间", "标签", "文件数", "备份 ID", "首文件 SHA256"])
            self.backup_table.setAlternatingRowColors(True)
            self.backup_table.setSelectionBehavior(QAbstractItemView.SelectRows)
            self.backup_table.setSelectionMode(QAbstractItemView.SingleSelection)
            self.backup_table.setEditTriggers(QAbstractItemView.NoEditTriggers)
            self.backup_table.horizontalHeader().setSectionResizeMode(3, QHeaderView.Stretch)
            self.backup_table.horizontalHeader().setSectionResizeMode(4, QHeaderView.Stretch)
            lay.addWidget(self.backup_table, 1)

            self._refresh_backup_table()
            return w

        # ---- Initialization & status ----
        def _log(self, msg: str) -> None:
            self.log_box.appendPlainText(msg)
            self.status_label.setText(msg)

        def _init_default_dir(self) -> None:
            found = find_game_dirs()
            if found:
                self.game_dir = found[0]
                self.dir_edit.setText(str(self.game_dir))
                self._reload_all()
            else:
                self._log("未自动检测到 SlayTheSpire 目录，请点击「浏览...」手动选择。")

        def _browse_game_dir(self) -> None:
            d = QFileDialog.getExistingDirectory(self, "选择 SlayTheSpire 安装目录", str(self.game_dir or Path("D:\\")))
            if d:
                self.game_dir = Path(d)
                self.dir_edit.setText(d)
                self._reload_all()

        def _refresh_process_status(self) -> None:
            st = detect_sts_process()
            self.game_running = st.running
            if st.running:
                self.proc_badge.setObjectName("badgeWarn")
                self.proc_badge.setText("● 游戏运行中 · 已禁写")
            else:
                self.proc_badge.setObjectName("badgeOk")
                self.proc_badge.setText("● 游戏未运行 · 可写入")
            self.proc_badge.style().unpolish(self.proc_badge)
            self.proc_badge.style().polish(self.proc_badge)
            self.btn_save_run.setEnabled(not st.running and self.run_editor is not None)
            self.btn_save_pref.setEnabled(not st.running and self.pref_editor is not None)

        def _ensure_not_running(self) -> bool:
            self._refresh_process_status()
            if self.game_running:
                QMessageBox.warning(self, "已禁止写入", "检测到《杀戮尖塔》正在运行！\n请先彻底关闭游戏再保存修改，避免存档被覆盖损坏。")
                return False
            return True

        def _reload_all(self) -> None:
            text = self.dir_edit.text().strip()
            if not text:
                return
            gdir = Path(text)
            if not gdir.is_dir():
                QMessageBox.warning(self, "目录无效", f"目录不存在：{gdir}")
                return
            self.game_dir = gdir

            # Load preferences
            pref_dir = gdir / "preferences"
            if pref_dir.is_dir():
                self.pref_editor = PreferencesEditor(pref_dir, self.catalog)
                self._refresh_progress_tab()
            else:
                self.pref_editor = None
                self._log("提示：未找到 preferences/ 目录")

            # List run saves
            saves = list_run_saves(gdir)
            self.save_combo.blockSignals(True)
            self.save_combo.clear()
            for sp in saves:
                self.save_combo.addItem(sp.name, str(sp))
            self.save_combo.blockSignals(False)

            if saves:
                self._load_run_save(saves[0])
            else:
                self.run_editor = None
                self.fmt_badge.setText("无运行存档")
                self._clear_run_views()
                self._log("提示：saves/ 目录下当前没有 .autosave / .autosaveBETA 运行存档（可能尚未开局）。")
            self._refresh_process_status()
            self._refresh_backup_table()

        def _on_save_selected(self, idx: int) -> None:
            if idx < 0:
                return
            p = self.save_combo.itemData(idx)
            if p:
                self._load_run_save(Path(p))

        def _load_run_save(self, path: Path) -> None:
            try:
                self.run_editor = RunSaveEditor.load(path, self.catalog)
                self.fmt_badge.setText(self.run_editor.doc.format_label)
                self._sync_run_to_ui()
                self._log(f"已加载运行存档：{path.name} [{self.run_editor.doc.format_label}] · {len(self.run_editor.get_cards())} 张牌 / {len(self.run_editor.get_relics())} 件遗物")
            except Exception as exc:
                self.run_editor = None
                self.fmt_badge.setText("解析失败")
                QMessageBox.critical(self, "加载存档失败", str(exc))
                self._log(f"加载失败：{exc}")

        def _clear_run_views(self) -> None:
            self.deck_table.setRowCount(0)
            self.relic_table.setRowCount(0)
            self.deck_info_lbl.setText("牌组：0 张")
            self.relic_info_lbl.setText("遗物：0 件")

        def _sync_run_to_ui(self) -> None:
            if not self.run_editor:
                return
            self._updating_ui = True
            s = self.run_editor.get_basic_stats()
            self.ed_name.setText(s["name"])
            self.sp_hp.setValue(s["current_health"])
            self.sp_max_hp.setValue(s["max_health"])
            self.sp_gold.setValue(s["gold"])
            self.sp_energy.setValue(s["red"])
            self.sp_orbs.setValue(s["max_orbs"])
            self.sp_hand.setValue(s["hand_size"])
            self.sp_purge.setValue(s["purgeCost"])
            self.sp_floor.setValue(s["floor_num"])
            self.sp_act.setValue(s["act_num"])
            self.sp_asc.setValue(s["ascension_level"])
            self.chk_asc.setChecked(s["is_ascension_mode"])
            self.ed_seed.setText(s["seed"])
            self.chk_final.setChecked(s["is_final_act_on"])
            self.chk_ruby.setChecked(s["has_ruby_key"])
            self.chk_emerald.setChecked(s["has_emerald_key"])
            self.chk_sapphire.setChecked(s["has_sapphire_key"])
            self.sp_potion_slots.setValue(s["potion_slots"])

            cur_cid = self.run_editor.character_id
            for i in range(self.sw_char_combo.count()):
                if self.sw_char_combo.itemData(i) == cur_cid:
                    self.sw_char_combo.setCurrentIndex(i)
                    break
            self._updating_ui = False

            self._refresh_deck_table()
            self._refresh_relic_table()
            self._refresh_potion_slots()

        def _pull_ui_basics_to_editor(self) -> None:
            if not self.run_editor:
                return
            self.run_editor.update_basic_stats(
                {
                    "name": self.ed_name.text(),
                    "current_health": self.sp_hp.value(),
                    "max_health": self.sp_max_hp.value(),
                    "gold": self.sp_gold.value(),
                    "red": self.sp_energy.value(),
                    "max_orbs": self.sp_orbs.value(),
                    "hand_size": self.sp_hand.value(),
                    "purgeCost": self.sp_purge.value(),
                    "floor_num": self.sp_floor.value(),
                    "act_num": self.sp_act.value(),
                    "ascension_level": self.sp_asc.value(),
                    "is_ascension_mode": self.chk_asc.isChecked(),
                    "seed": self.ed_seed.text().strip(),
                    "is_final_act_on": self.chk_final.isChecked(),
                    "has_ruby_key": self.chk_ruby.isChecked(),
                    "has_emerald_key": self.chk_emerald.isChecked(),
                    "has_sapphire_key": self.chk_sapphire.isChecked(),
                }
            )

        # ---- Presets & Character switch ----
        def _preset_full_hp(self) -> None:
            self.sp_hp.setValue(self.sp_max_hp.value())

        def _preset_god_hp(self) -> None:
            self.sp_max_hp.setValue(999)
            self.sp_hp.setValue(999)

        def _preset_all_keys(self) -> None:
            self.chk_ruby.setChecked(True)
            self.chk_emerald.setChecked(True)
            self.chk_sapphire.setChecked(True)
            self.chk_final.setChecked(True)

        def _do_switch_character(self) -> None:
            if not self.run_editor or not self._ensure_not_running():
                return
            new_cid = self.sw_char_combo.currentData()
            old_path = self.run_editor.path
            try:
                self._pull_ui_basics_to_editor()
                # Mandatory backup before switching
                bk = self.backup_mgr.create_backup([old_path], label=f"switch_char_{new_cid}")
                new_path = self.run_editor.switch_character(
                    new_cid, replace_starter_relic=self.chk_sw_relic.isChecked()
                )
                self.run_editor.save(new_path)
                if self.chk_sw_del_old.isChecked() and new_path.resolve() != old_path.resolve():
                    old_path.unlink(missing_ok=True)
                self._log(f"已切换角色至 {new_cid} → {new_path.name}（已备份 {bk['id']}）")
                self._reload_all()
                for i in range(self.save_combo.count()):
                    if self.save_combo.itemText(i) == new_path.name:
                        self.save_combo.setCurrentIndex(i)
                        break
            except Exception as exc:
                QMessageBox.critical(self, "角色切换失败", str(exc))

        # ---- Deck operations ----
        def _refresh_deck_table(self) -> None:
            if not self.run_editor:
                return
            cards = self.run_editor.get_cards()
            self.deck_info_lbl.setText(f"牌组：{len(cards)} 张")
            self.deck_table.setRowCount(len(cards))
            for i, card in enumerate(cards):
                cid = str(card.get("id", ""))
                info = self.catalog.card_info(cid)
                upg = int(card.get("upgrades", 0))
                misc = int(card.get("misc", 0))
                bottles = self.run_editor.get_card_bottles(card)
                bottle_str = " / ".join(BOTTLE_MAP[b][4] for b in bottles)
                name_disp = info["name"] + (f"+{upg}" if upg > 1 else ("+" if upg == 1 else ""))
                row_vals = [
                    str(i + 1),
                    name_disp,
                    cid,
                    info.get("color_label", ""),
                    str(upg),
                    str(misc),
                    bottle_str,
                ]
                for c_idx, val in enumerate(row_vals):
                    item = QTableWidgetItem(val)
                    if c_idx == 6 and bottle_str:
                        item.setForeground(QColor("#f6be68"))
                    elif c_idx == 4 and upg > 0:
                        item.setForeground(QColor("#7ee6a6"))
                    self.deck_table.setItem(i, c_idx, item)

        def _refresh_card_catalog(self) -> None:
            color = self.card_color_filter.currentData() or "ALL"
            q = self.card_search.text()
            items = self.catalog.search_cards(q, color)
            self.card_cat_table.setRowCount(len(items))
            for r, (cid, info) in enumerate(items):
                self.card_cat_table.setItem(r, 0, QTableWidgetItem(info.get("name", cid)))
                self.card_cat_table.setItem(r, 1, QTableWidgetItem(cid))
                self.card_cat_table.setItem(r, 2, QTableWidgetItem(info.get("color_label", "")))
                tr = f"{info.get('type_label', '')} / {info.get('rarity_label', '')}".strip(" /")
                self.card_cat_table.setItem(r, 3, QTableWidgetItem(tr))
                self.card_cat_table.setItem(r, 4, QTableWidgetItem(info.get("description", "")))

        def _deck_sel_row(self) -> int:
            return self.deck_table.currentRow()

        def _deck_add_selected_catalog(self) -> None:
            if not self.run_editor:
                return
            r = self.card_cat_table.currentRow()
            if r < 0:
                return
            cid = self.card_cat_table.item(r, 1).text()
            upg = self.add_card_upg.value()
            cnt = self.add_card_cnt.value()
            for _ in range(cnt):
                self.run_editor.add_card(cid, upgrades=upg, misc=0)
            self._refresh_deck_table()
            self._log(f"已添加卡牌：{self.catalog.card_name(cid)} ({cid}) ×{cnt}")

        def _deck_upgrade_sel(self) -> None:
            r = self._deck_sel_row()
            if not self.run_editor or r < 0:
                return
            cur = int(self.run_editor.get_cards()[r].get("upgrades", 0))
            self.run_editor.set_card_upgrades(r, cur + 1)
            self._refresh_deck_table()
            self.deck_table.selectRow(r)

        def _deck_downgrade_sel(self) -> None:
            r = self._deck_sel_row()
            if not self.run_editor or r < 0:
                return
            self.run_editor.set_card_upgrades(r, 0)
            self._refresh_deck_table()
            self.deck_table.selectRow(r)

        def _deck_upgrade_all(self) -> None:
            if not self.run_editor:
                return
            n = self.run_editor.upgrade_all_cards()
            self._refresh_deck_table()
            self._log(f"已一键升级 {n} 张未升级卡牌。")

        def _deck_edit_misc(self) -> None:
            r = self._deck_sel_row()
            if not self.run_editor or r < 0:
                return
            cur = int(self.run_editor.get_cards()[r].get("misc", 0))
            val, ok = QInputDialog.getInt(self, "修改卡牌 misc 值", "请输入新的 misc 整数值：", cur, -999999, 999999)
            if ok:
                self.run_editor.set_card_misc(r, val)
                self._refresh_deck_table()
                self.deck_table.selectRow(r)

        def _deck_bottle(self, kind: str) -> None:
            r = self._deck_sel_row()
            if not self.run_editor or r < 0:
                return
            self.run_editor.enchant_bottle(r, kind)
            self._refresh_deck_table()
            self._refresh_relic_table()
            self.deck_table.selectRow(r)
            self._log(f"已附魔 {BOTTLE_MAP[kind][4]} 并确保持有对应遗物。")

        def _deck_unbottle(self) -> None:
            r = self._deck_sel_row()
            if not self.run_editor or r < 0:
                return
            self.run_editor.clear_card_bottles(r)
            self._refresh_deck_table()
            self.deck_table.selectRow(r)

        def _deck_remove_sel(self) -> None:
            r = self._deck_sel_row()
            if not self.run_editor or r < 0:
                return
            cid = self.run_editor.get_cards()[r].get("id", "")
            self.run_editor.remove_card(r)
            self._refresh_deck_table()
            self._log(f"已删除卡牌：{self.catalog.card_name(cid)} ({cid})")

        # ---- Relic & Potion operations ----
        def _refresh_relic_table(self) -> None:
            if not self.run_editor:
                return
            relics = self.run_editor.get_relics()
            counters = self.run_editor.get_relic_counters()
            self.relic_info_lbl.setText(f"遗物：{len(relics)} 件")
            self.relic_table.setRowCount(len(relics))
            for i, rid in enumerate(relics):
                self.relic_table.setItem(i, 0, QTableWidgetItem(str(i + 1)))
                self.relic_table.setItem(i, 1, QTableWidgetItem(self.catalog.relic_name(rid)))
                self.relic_table.setItem(i, 2, QTableWidgetItem(rid))
                self.relic_table.setItem(i, 3, QTableWidgetItem(str(counters[i])))

        def _refresh_relic_catalog(self) -> None:
            tier = self.relic_tier_filter.currentData() or "ALL"
            q = self.relic_search.text()
            items = self.catalog.search_relics(q, tier)
            self.relic_cat_table.setRowCount(len(items))
            for r, (rid, info) in enumerate(items):
                self.relic_cat_table.setItem(r, 0, QTableWidgetItem(info.get("name", rid)))
                self.relic_cat_table.setItem(r, 1, QTableWidgetItem(rid))
                self.relic_cat_table.setItem(r, 2, QTableWidgetItem(info.get("tier_label", "")))
                self.relic_cat_table.setItem(r, 3, QTableWidgetItem(info.get("description", "")))

        def _relic_add_selected(self) -> None:
            if not self.run_editor:
                return
            r = self.relic_cat_table.currentRow()
            if r < 0:
                return
            rid = self.relic_cat_table.item(r, 1).text()
            cnt = self.add_relic_cnt.value()
            self.run_editor.add_relic(rid, counter=cnt)
            self._refresh_relic_table()
            self._log(f"已添加遗物：{self.catalog.relic_name(rid)} ({rid}), counter={cnt}")

        def _relic_remove_sel(self) -> None:
            r = self.relic_table.currentRow()
            if not self.run_editor or r < 0:
                return
            rid = self.run_editor.get_relics()[r]
            self.run_editor.remove_relic(r)
            self._refresh_relic_table()
            self._log(f"已移除遗物：{self.catalog.relic_name(rid)} ({rid})")

        def _relic_edit_counter(self) -> None:
            r = self.relic_table.currentRow()
            if not self.run_editor or r < 0:
                return
            cur = self.run_editor.get_relic_counters()[r]
            val, ok = QInputDialog.getInt(self, "修改遗物计数", "请输入新的 counter 值（-1 表示无计数）：", cur, -1, 999999)
            if ok:
                self.run_editor.set_relic_counter(r, val)
                self._refresh_relic_table()
                self.relic_table.selectRow(r)

        def _refresh_potion_slots(self) -> None:
            while self.potion_slots_layout.count():
                item = self.potion_slots_layout.takeAt(0)
                if item.widget():
                    item.widget().deleteLater()
            self.potion_combos.clear()
            if not self.run_editor:
                return

            potion_choices = [("Potion Slot", "空药水栏 (Potion Slot)")]
            for pid, info in sorted(self.catalog.potions.items(), key=lambda kv: (kv[1].get("name", kv[0]), kv[0])):
                potion_choices.append((pid, f"{info.get('name', pid)} ({pid})"))

            potions = self.run_editor.get_potions()
            for idx, cur_pid in enumerate(potions):
                row = QWidget()
                rl = QHBoxLayout(row)
                rl.setContentsMargins(0, 2, 0, 2)
                rl.addWidget(QLabel(f"槽位 {idx + 1}:"))
                cb = QComboBox()
                for pid, label in potion_choices:
                    cb.addItem(label, pid)
                # Preserve any unknown/Mod potion ID
                if all(pid != cur_pid for pid, _ in potion_choices):
                    cb.addItem(f"[Mod] {cur_pid}", cur_pid)
                for ci in range(cb.count()):
                    if cb.itemData(ci) == cur_pid:
                        cb.setCurrentIndex(ci)
                        break
                cb.currentIndexChanged.connect(lambda _=0, i=idx, box=cb: self._on_potion_changed(i, box))
                rl.addWidget(cb, 1)
                self.potion_slots_layout.addWidget(row)
                self.potion_combos.append(cb)
            self.potion_slots_layout.addStretch()

        def _on_potion_changed(self, slot_idx: int, box: QComboBox) -> None:
            if not self.run_editor:
                return
            self.run_editor.set_potion(slot_idx, box.currentData())

        def _potion_apply_slots(self) -> None:
            if not self.run_editor:
                return
            self.run_editor.set_potion_slots(self.sp_potion_slots.value())
            self._refresh_potion_slots()
            self._log(f"已将药水栏调整为 {self.sp_potion_slots.value()} 个槽位。")

        def _potion_clear_all(self) -> None:
            if not self.run_editor:
                return
            for i in range(len(self.run_editor.get_potions())):
                self.run_editor.set_potion(i, "Potion Slot")
            self._refresh_potion_slots()

        # ---- Progress / Codex operations ----
        def _refresh_progress_tab(self) -> None:
            if not self.pref_editor:
                return
            s = self.pref_editor.get_summary()
            pairs = [
                ("chars", s["chars_unlocked"], s["chars_total"]),
                ("cards", s["cards_seen"], s["cards_total"]),
                ("relics", s["relics_seen"], s["relics_total"]),
                ("bosses", s["bosses_seen"], s["bosses_total"]),
                ("achievements", s["achievements_unlocked"], s["achievements_total"]),
            ]
            for key, val, total in pairs:
                pb = self.prog_bars[key]
                pb.setMaximum(max(1, total))
                pb.setValue(val)

            self.char_table.blockSignals(True)
            fields = [
                "ascension_level", "last_ascension_level", "win_count", "lose_count",
                "win_streak", "best_win_streak", "total_floors", "highest_floor",
            ]
            for r, cid in enumerate(CHARACTER_ORDER):
                st = self.pref_editor.get_char_stats(cid)
                name_item = QTableWidgetItem(st["name"])
                name_item.setFlags(name_item.flags() & ~Qt.ItemIsEditable)
                name_item.setData(Qt.UserRole, cid)
                file_item = QTableWidgetItem(st["pref_file"])
                file_item.setFlags(file_item.flags() & ~Qt.ItemIsEditable)
                self.char_table.setItem(r, 0, name_item)
                self.char_table.setItem(r, 1, file_item)
                for ci, fk in enumerate(fields, start=2):
                    it = QTableWidgetItem(str(st[fk]))
                    it.setData(Qt.UserRole, fk)
                    self.char_table.setItem(r, ci, it)
            self.char_table.blockSignals(False)

        def _on_char_table_edited(self, item: QTableWidgetItem) -> None:
            if not self.pref_editor or item.column() < 2:
                return
            cid = self.char_table.item(item.row(), 0).data(Qt.UserRole)
            fk = item.data(Qt.UserRole)
            try:
                val = int(item.text().strip())
                self.pref_editor.set_char_stats(cid, {fk: val})
                self._log(f"已更新 {cid} 的 {fk} = {val}（待保存）")
            except ValueError:
                self._refresh_progress_tab()

        def _unlock_chars(self) -> None:
            if self.pref_editor:
                n = self.pref_editor.unlock_all_characters()
                self._refresh_progress_tab()
                self._log(f"已标记解锁全部 {n} 个可解锁角色（请点击「保存图鉴/进阶设置」写入）。")

        def _unlock_a20(self) -> None:
            if self.pref_editor:
                n = self.pref_editor.unlock_all_ascension_20()
                self._refresh_progress_tab()
                self._log(f"已设置全部 {n} 大角色解锁 A20 进阶（请点击「保存图鉴/进阶设置」写入）。")

        def _unlock_cards(self) -> None:
            if self.pref_editor:
                n = self.pref_editor.unlock_all_cards()
                self._refresh_progress_tab()
                self._log(f"已标记解锁全部 {n} 张原版卡牌图鉴（请点击「保存图鉴/进阶设置」写入）。")

        def _unlock_relics(self) -> None:
            if self.pref_editor:
                n = self.pref_editor.unlock_all_relics()
                self._refresh_progress_tab()
                self._log(f"已标记解锁全部 {n} 件原版遗物图鉴（请点击「保存图鉴/进阶设置」写入）。")

        def _unlock_bosses(self) -> None:
            if self.pref_editor:
                n = self.pref_editor.unlock_all_bosses()
                self._refresh_progress_tab()
                self._log(f"已标记解锁全部 {n} 名 Boss 图鉴（请点击「保存图鉴/进阶设置」写入）。")

        def _unlock_achievements(self) -> None:
            if self.pref_editor:
                n = self.pref_editor.unlock_all_achievements()
                self._refresh_progress_tab()
                self._log(f"已标记解锁全部 {n} 个游戏成就（请点击「保存图鉴/进阶设置」写入）。")

        def _unlock_all(self) -> None:
            if self.pref_editor:
                res = self.pref_editor.unlock_everything()
                self._refresh_progress_tab()
                self._log(f"已标记全满级大满贯解锁：{res}（请点击「保存图鉴/进阶设置」写入）。")

        # ---- Saving with mandatory backup & post-write reparse ----
        def _save_run(self) -> None:
            if not self.run_editor or not self._ensure_not_running():
                return
            try:
                self._pull_ui_basics_to_editor()
                bk = self.backup_mgr.create_backup([self.run_editor.path], label="run_save")
                saved = self.run_editor.save()
                self.fmt_badge.setText(saved.format_label)
                self._refresh_backup_table()
                self._log(f"✓ 已安全保存 {saved.path.name} [{saved.format_label}] · 写前备份 {bk['id']} · 写后重解析通过")
                QMessageBox.information(self, "保存成功", f"已保存并完成重解析校验！\n\n文件：{saved.path.name}\n编码：{saved.format_label}\n备份 ID：{bk['id']}")
            except Exception as exc:
                QMessageBox.critical(self, "保存失败", str(exc))
                self._log(f"✗ 保存失败：{exc}")

        def _save_prefs(self) -> None:
            if not self.pref_editor or not self._ensure_not_running():
                return
            dirty = self.pref_editor.dirty_paths()
            if not dirty:
                QMessageBox.information(self, "提示", "当前图鉴与进阶设置没有未保存的改动。")
                return
            try:
                existing = [p for p in dirty if p.exists()]
                bk_id = "（首次创建）"
                if existing:
                    bk = self.backup_mgr.create_backup(existing, label="preferences")
                    bk_id = bk["id"]
                saved_docs = self.pref_editor.save_all_dirty()
                self._refresh_backup_table()
                self._refresh_progress_tab()
                self._log(f"✓ 已保存 {len(saved_docs)} 个偏好文件 · 备份 {bk_id} · 全部写后校验通过")
                QMessageBox.information(self, "保存成功", f"已写入 {len(saved_docs)} 个 preferences 文件并校验通过！\n备份 ID：{bk_id}")
            except Exception as exc:
                QMessageBox.critical(self, "保存失败", str(exc))
                self._log(f"✗ 保存偏好失败：{exc}")

        # ---- Backup tab actions ----
        def _refresh_backup_table(self) -> None:
            entries = self.backup_mgr.list_backups()
            self.backup_table.setRowCount(len(entries))
            for r, e in enumerate(entries):
                first_sha = e["files"][0]["sha256"][:20] + "..." if e.get("files") else ""
                self.backup_table.setItem(r, 0, QTableWidgetItem(e.get("timestamp", "")))
                self.backup_table.setItem(r, 1, QTableWidgetItem(e.get("label", "")))
                self.backup_table.setItem(r, 2, QTableWidgetItem(str(e.get("file_count", 0))))
                id_item = QTableWidgetItem(e.get("id", ""))
                id_item.setData(Qt.UserRole, e.get("id", ""))
                self.backup_table.setItem(r, 3, id_item)
                self.backup_table.setItem(r, 4, QTableWidgetItem(first_sha))

        def _selected_backup_id(self) -> str | None:
            r = self.backup_table.currentRow()
            if r < 0:
                return None
            return self.backup_table.item(r, 3).data(Qt.UserRole)

        def _manual_backup_now(self) -> None:
            if not self.game_dir:
                return
            paths: list[Path] = []
            for sub in ("saves", "preferences"):
                sd = self.game_dir / sub
                if sd.is_dir():
                    paths.extend(p for p in sd.iterdir() if p.is_file() and not p.name.endswith(".vdf"))
            if not paths:
                QMessageBox.information(self, "提示", "没有找到可备份的文件。")
                return
            entry = self.backup_mgr.create_backup(paths, label="manual_full")
            self._refresh_backup_table()
            self._log(f"✓ 已创建手动全量备份：{entry['id']}（{entry['file_count']} 个文件）")

        def _verify_selected_backup(self) -> None:
            bid = self._selected_backup_id()
            if not bid:
                return
            ok, errs = self.backup_mgr.verify_backup(bid)
            if ok:
                QMessageBox.information(self, "校验通过", f"备份 {bid} 所有文件 SHA256 校验 100% 一致！")
            else:
                QMessageBox.warning(self, "校验异常", "\n".join(errs))

        def _restore_selected_backup(self) -> None:
            bid = self._selected_backup_id()
            if not bid or not self._ensure_not_running():
                return
            ans = QMessageBox.question(self, "确认还原", f"确定要从备份 {bid} 还原文件吗？\n（当前对应位置将被覆盖）")
            if ans != QMessageBox.Yes:
                return
            try:
                restored = self.backup_mgr.restore_backup(bid)
                self._log(f"✓ 已还原 {len(restored)} 个文件（来自 {bid}）")
                self._reload_all()
                QMessageBox.information(self, "还原成功", f"已校验并还原 {len(restored)} 个文件！")
            except Exception as exc:
                QMessageBox.critical(self, "还原失败", str(exc))

        def _open_backup_dir(self) -> None:
            self.backup_mgr.root.mkdir(parents=True, exist_ok=True)
            os.startfile(str(self.backup_mgr.root))

    app = QApplication(sys.argv)
    app.setStyleSheet(DARK_STYLESHEET)
    win = STSTrainerWindow()
    win.show()
    return app.exec_()


def main() -> int:
    parser = argparse.ArgumentParser(description=f"{APP_NAME} v{__version__}")
    parser.add_argument("--self-check", action="store_true", help="运行无窗口离线自检并退出")
    args = parser.parse_args()
    if args.self_check:
        return run_self_check()
    return launch_gui()


if __name__ == "__main__":
    raise SystemExit(main())
