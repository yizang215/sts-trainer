+++
title = 'sts-trainer：杀戮尖塔全能修改器'
date = '2026-12-25T15:40:00+08:00'
draft = false
summary = '面向 Steam 版《杀戮尖塔》（Slay the Spire，Build 2022-12-18）的 PyQt5 深色单窗口中文全能修改器，内置从 desktop-1.0.jar 自动提取的全量简中字典（423 牌 / 195 遗物 / 45 药水 / 54 事件 / 9 Boss / 46 成就），自动兼容明文 JSON 与 Base64+XOR（UTF-8/GBK）编码，支持运行存档编辑、图鉴/A20 一键解锁、进程防覆盖与 SHA256 隔离备份。'
tags = ['Python', 'PyQt5', '游戏修改器', '存档编辑', '开源项目']
categories = ['项目']
math = false
[cover]
  image = 'images/sts-trainer-cover.jpg'
  alt = '黑曜石尖塔与烈焰主题修改器封面'
+++

**sts-trainer** 是一个面向 Steam 版《杀戮尖塔》（`Slay the Spire`，Build `2022-12-18`）的 **PyQt5 深色现代风单窗口中文全能修改器与离线存档编辑器**。

{{< download file="https://github.com/yizang215/sts-trainer/releases/download/v1.0.0/STS-Trainer-v1.0.0.exe" title="杀戮尖塔 全能修改器 v1.0.0（Windows 单文件）" desc="GitHub Releases 官方构建 · 自动兼容明文 JSON 与 Base64+XOR（UTF-8/GBK）· 免安装单文件" type="EXE" >}}

## 功能模块一览

| 模块 | 核心能力 | 涉及文件 |
|---|---|---|
| 运行存档基础 | 当前/最大 HP、金币、层数、幕数、进阶等级（0–20）、地图种子、基础能量（`red`）、最大充能球（`max_orbs`）、每回合抽牌、删牌费用、三把钥匙与终局开关、快捷预设、角色切换 | `.autosave` / `.autosaveBETA` |
| 牌组编辑器 | 从全量简中字典按颜色/关键词搜索添加任意卡牌、单张升级/重置/一键全部升级、修改 `misc` 值、附魔/取消瓶装烈焰/闪电/旋风（自动同步顶层字段与遗物）、删除卡牌 | `cards` / `bottled_*` |
| 遗物与药水 | 添加/移除任意遗物并编辑 `relic_counters` 计数（自动维持 BaseMod 并行数组等长）；调整药水栏槽位（1–12）并配置任意 45 种原版药水，保留未知 Mod 药水 ID | `relics` / `potions` |
| 图鉴与进阶 | 四大角色进阶等级/胜负场/连胜/楼层编辑；实时进度条与一键解锁全角色、全 A20、全卡牌、全遗物、全 Boss 与全部成就 | `preferences/STSData*`、`STSUnlocks`、`STSSeen*`、`STSAchievements` |
| 安全与备份 | 游戏/ModTheSpire 进程实时检测（运行中禁写）、写前强制 SHA256 隔离备份（`%LOCALAPPDATA%\STSTrainer\backups\` + `manifest.json`）、原子写入与写后重解析校验 | 全部写入路径 |

## 字典规模与实测核验

- **自动提取全量简体中文字典（`data/catalog_zhs.json`，零手误）**：直接从本机 `desktop-1.0.jar` 的 `localization/zhs/*.json` 与 JVM `.class` 常量池提取 **423 张卡牌**（含 369 张颜色/类型/稀有度元信息）、**195 件遗物**（含 186 件稀有度）、**45 瓶药水**、**4 大角色**、**54 个事件**、**13 个荒疫**、**72 个怪物**、**9 名 Boss Seen Key** 与 **46 个成就 Key**。
- **自适应编码往返校验**：实测确认 Windows 中文玩家名存档在原版游戏中可能以 **Base64 + XOR `"key"` + GBK** 编码写入，而 `preferences/` 文件为 **明文 UTF-8 JSON**（全字符串值）。修改器自动识别并在写回时保持原传输格式与字符集，无损保留全部 BaseMod 与第三方 Mod 字段。
- **离线全流程自检（10/10 PASS）**：全部测试均在 `D:\Temp\test_sts\` 隔离副本与合成样本上执行，原始游戏存档 SHA256 零变动；打包后 `STS-Trainer-v1.0.0.exe --self-check` 返回退出码 `0` 与 `status: "PASS"`。

## 开源仓库与校验

- 仓库主页：[yizang215/sts-trainer](https://github.com/yizang215/sts-trainer)
- 版本下载：[Releases v1.0.0](https://github.com/yizang215/sts-trainer/releases/tag/v1.0.0)
- `STS-Trainer-v1.0.0.exe`（36.61 MB）SHA256：`432EF94EECC6D8251F0C818F4D7AD029C2DEEE87615FF6A80E56A44CACA3FC85`
