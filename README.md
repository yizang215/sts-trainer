# sts-trainer — 《杀戮尖塔》全能修改器

面向 Steam 版《杀戮尖塔》（Slay the Spire，Build `2022-12-18`）的 **PyQt5 深色现代风单窗口中文全能修改器、离线存档编辑器与图鉴/进阶解锁工具**。

内置从本机 `desktop-1.0.jar` 直接提取的全量简体中文（`zhs`）字典（**423 张卡牌、195 件遗物、45 瓶药水、4 大角色、54 个事件、13 个荒疫、72 个怪物、9 名 Boss Seen Key、46 个成就 Key**），自动兼容 **明文 JSON（UTF-8/GBK）** 与 **Base64 + XOR `"key"`（UTF-8/GBK）** 编码，无损保留全部 BaseMod / 第三方 Mod 字段。

## 核心功能

- **运行存档全能编辑（`.autosave` / `.autosaveBETA`）**
  - 基础数值：玩家名、当前/最大 HP、金币、层数、幕数、进阶等级（0–20）、进阶开关、地图种子、基础能量（`red`）、最大充能球（`max_orbs`）、每回合抽牌、商店删牌价格、三把钥匙与第四幕终局开关。
  - 快捷预设：回满生命、999 HP 上限、9999 金币、能量 +2、集齐三钥匙、进阶 20。
  - 角色切换：一键转换目标存档文件名至铁甲战士 / 静默猎手 / 故障机器人 / 观者，可选同步替换初始遗物与基础充能球/能量。
- **牌组编辑器**
  - 支持按颜色筛选与中英文关键词搜索，从全量 423 张简中字典添加任意卡牌与升级次数。
  - 支持单张升级 +1、重置未升级、一键全部升级、修改 `misc` 值、附魔/取消 **瓶装烈焰 / 瓶装闪电 / 瓶装旋风**（自动同步顶层 `bottled_*` 字段与对应瓶子遗物）、删除卡牌。
  - 若存档含 `basemod:mod_card_saves` / `basemod:abstract_card_modifiers_save`，增删卡牌时自动保持数组等长。
- **遗物与药水管理**
  - 添加/移除任意遗物（含稀有度筛选与中文搜索），编辑 `relic_counters` 计数，并自动维护 `basemod:mod_relic_saves` 等长。
  - 调整药水栏槽位数（1–12），每槽位可下拉选择任意 45 种原版药水或清空为 `Potion Slot`，并无损保留未知 Mod 药水 ID。
- **图鉴与进阶解锁（`preferences/`）**
  - 实时进度条展示角色、卡牌（`STSSeenCards`）、遗物（`STSSeenRelics`）、Boss（`STSSeenBosses`）、成就（`STSAchievements`）覆盖率。
  - 支持编辑四大角色（`STSDataVagabond` / `STSDataTheSilent` / `STSDataDefect` / `STSDataWatcher`）的进阶等级、胜/负场次、连胜、总楼层与最高层。
  - 一键解锁：全角色 / 全 A20 / 全卡牌 / 全遗物 / 全 Boss / 全部成就 / 一键全满级大满贯（严格保持字符串型 JSON 值，保留原有 Mod 条目）。
- **安全机制**
  - **进程检测**：每 3 秒自动检测 `SlayTheSpire.exe` 及运行 `desktop-1.0.jar` / `mts-launcher.jar` 的 Java 进程，运行中强制禁写防止覆盖。
  - **写前强制 SHA256 隔离备份**：所有写入前自动备份至 `%LOCALAPPDATA%\STSTrainer\backups\` 并生成 `manifest.json`，支持一键完整性校验与还原。
  - **原子写入 + 写后重解析校验**：先写临时文件并重新解码验证键数量无误，再替换目标文件。

## 快速使用

1. **直接运行单文件 EXE**：前往 GitHub Releases 下载 `STS-Trainer-v1.0.0.exe` 双击运行（或运行根目录 `启动修改器.bat`）。
2. **从源码运行**：
   ```bash
   pip install PyQt5 Pillow pyinstaller
   python trainer.py
   ```
3. **从本机 `desktop-1.0.jar` 重新提取简中字典**：
   ```bash
   python tools/extract_catalog.py
   ```
4. **运行离线自检（仅在 `D:\Temp\test_sts\` 副本上执行）**：
   ```bash
   python tests/selftest.py
   python trainer.py --self-check
   ```

## 目录结构

```text
sts-trainer/
├── trainer.py                # PyQt5 深色 GUI 主入口与 --self-check 烟测
├── src/
│   ├── sts_catalog.py        # 简中字典加载与搜索
│   ├── sts_codec.py          # 明文 JSON / Base64+XOR (UTF-8/GBK) 自适应编解码器
│   ├── sts_editor.py         # RunSaveEditor & PreferencesEditor 核心逻辑
│   ├── sts_backup.py         # SHA256 隔离备份与还原管理器
│   └── sts_process.py        # 游戏与 ModTheSpire 进程检测
├── data/catalog_zhs.json     # 从 desktop-1.0.jar 提取的全量简中字典
├── assets/sts_trainer.ico    # 火焰尖塔主题多尺寸图标
├── tools/
│   ├── extract_catalog.py    # 字典自动提取脚本（含 JVM .class 解析）
│   └── make_icon.py          # 图标生成脚本
├── tests/selftest.py         # 10 项全流程离线自检
├── STS-Trainer-v1.0.0.spec   # PyInstaller 单文件打包配置
└── 启动修改器.bat
```

## 开源协议

[MIT License](LICENSE)
