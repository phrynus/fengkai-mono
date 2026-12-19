# Fengkai Mono · 枫楷等宽

[![GitHub release](https://img.shields.io/github/v/release/phrynus/fengkai-mono?label=release)](https://github.com/phrynus/fengkai-mono/releases/latest)
[![Build](https://github.com/phrynus/fengkai-mono/actions/workflows/build.yml/badge.svg)](https://github.com/phrynus/fengkai-mono/actions/workflows/build.yml)
[![License: OFL-1.1](https://img.shields.io/badge/license-OFL--1.1-blue)](OFL.txt)

**Fengkai Mono（枫楷等宽）** 是一款由 **Maple Mono**（英文 / 代码为主）与 **霞鹜文楷 GB 等宽版**（中文为辅）合并而成的开源等宽字体。单一 TTF 文件同时包含英文字形与中文字形，沿用 Maple Mono 官方中文版的 2:1 网格（拉丁 600 : 汉字 1200），英文 : 中文视觉大小 = 1 : 0.9，无需任何 CSS `size-adjust` 修正。

> 本仓库**全自动构建**：GitHub Actions 每 6 小时检查一次上游 [Maple Mono](https://github.com/subframe7536/maple-font) 与 [霞鹜文楷 GB](https://github.com/lxgw/LxgwWenkaiGB) 的 Release；任一上游更新即自动下载字体、重新合并、生成测试预览图、发布到 **Releases**，并自动更新本说明文档。

## 预览图

![Fengkai Mono 测试预览图：上游来源 / 合并规格 / 字重 / 代码连字 / 中文 / 符号 / 字号阶梯 / 对齐实测](preview.png)

> 上图由 `tools/docs.py` 使用合并后的真实字体文件在 Chromium 中渲染生成，信息包含：上游版本与 SHA-256、产物文件与校验和、字体度量规格、字重对比、代码连字、中文混排、符号覆盖、字号阶梯、实时对齐实测。

## 下载

最新版本见 **[Releases](https://github.com/phrynus/fengkai-mono/releases)**。当前构建：[`v2026.12.19-6`](https://github.com/phrynus/fengkai-mono/releases/tag/v2026.12.19-6) · 2026-12-19

| 字重 | 文件 | Maple Mono 源 | 霞鹜文楷 GB 源 | 大小 | SHA-256 |
|---|---|---|---|---|---|
| 300 Light | [FengkaiMono-Light.ttf](https://github.com/phrynus/fengkai-mono/releases/download/v2026.12.19-6/FengkaiMono-Light.ttf) | `MapleMono-ExtraLight.ttf` | `LXGWWenKaiMonoGB-Light.ttf` | 25.94 MB | `a24788ce93cbb6266b5c71107f3856898af769052b02d2cdda4eefdf1d01d671` |
| 400 Regular | [FengkaiMono-Regular.ttf](https://github.com/phrynus/fengkai-mono/releases/download/v2026.12.19-6/FengkaiMono-Regular.ttf) | `MapleMono-Light.ttf` | `LXGWWenKaiMonoGB-Regular.ttf` | 24.60 MB | `db94914ab0bf7ffa4f7e67a59d75a6728579a2130f7fce478a70d4d33d26f35d` |
| 500 Medium | [FengkaiMono-Medium.ttf](https://github.com/phrynus/fengkai-mono/releases/download/v2026.12.19-6/FengkaiMono-Medium.ttf) | `MapleMono-Regular.ttf` | `LXGWWenKaiMonoGB-Medium.ttf` | 24.60 MB | `720fb4d3e895e484a16c64c23de353a9f293807fb363097c9c01e2a44a61fb8c` |

SHA-256 校验清单：

```text
a24788ce93cbb6266b5c71107f3856898af769052b02d2cdda4eefdf1d01d671  FengkaiMono-Light.ttf  (300 Light, 25.94 MB)
db94914ab0bf7ffa4f7e67a59d75a6728579a2130f7fce478a70d4d33d26f35d  FengkaiMono-Regular.ttf  (400 Regular, 24.60 MB)
720fb4d3e895e484a16c64c23de353a9f293807fb363097c9c01e2a44a61fb8c  FengkaiMono-Medium.ttf  (500 Medium, 24.60 MB)
```

## 字重映射

Maple Mono 整体上移一档（ExtraLight→Light、Light→Regular、Regular→Medium）；霞鹜文楷 GB 等宽版不变：

| 输出字体 | 字重 | Maple Mono 源（上移一档） | 霞鹜文楷 GB 源（不变） |
|---|---|---|---|
| `FengkaiMono-Light.ttf` | 300 Light | `MapleMono-ExtraLight.ttf`（200） | `LXGWWenKaiMonoGB-Light.ttf`（300） |
| `FengkaiMono-Regular.ttf` | 400 Regular | `MapleMono-Light.ttf`（300） | `LXGWWenKaiMonoGB-Regular.ttf`（400） |
| `FengkaiMono-Medium.ttf` | 500 Medium | `MapleMono-Regular.ttf`（400） | `LXGWWenKaiMonoGB-Medium.ttf`（500） |

## 字体规格

| 项目 | 数值 | 说明 |
|---|---|---|
| 格式 | TTF（TrueType `glyf`） | 单文件，含英文 + 中文 + 符号 |
| UPM | 1000 | 两上游原本均为 1000 |
| 拉丁字宽 | 600 / 1000 em（1ch，0.6 em） | Maple 原宽保留，未做横向缩放（仅纵向 ×0.9） |
| 汉字 / 全宽字宽 | 1200 / 1000 em（2ch，1.2 em） | 文楷字形 1000 原大小居中于 1200 字格，两侧各留 100 空隙（同 Maple Mono 官方 CN 设计） |
| 宽比 | 600 : 1200 = 1 : 2.0 | 原生 2:1，表格 / 注释对齐 |
| 垂直度量 | ascent 1020 · descent -300 · lineGap 0 | hhea / OS/2 typo / win 统一，`USE_TYPO_METRICS` |
| x-height / cap-height | 495 / 657 | Maple 原值 550 / 730 × 0.9（0.9） |
| 中文 / 英文大小比例 | 1 : 0.9 | 英文字形纵向 ×0.9；汉字字格 1200 内字形 1000 居中，留出空隙 |
| 字形总数 | 47,268 | Maple 基底 + 文楷补充 |
| cmap 码位数 | 46,702 | 含 CJK 扩展区（cmap format 4 + 12） |
| 文楷嵌入码位 | 44,779 | 仅填补 Maple 缺失码位（中文 / 韩文 / 拉丁 / 希腊 / 假名等文字） |
| 字重 | 300 / 400 / 500 | Light / Regular / Medium |
| OpenType 特性 | Maple `GSUB` 保留 | `calt` 连字、`cvXX` / `ssXX` 变体等全部可用 |
| Hinting | 无 | 上游源字体本身均无 TrueType 指令 |

## 合并规则

1. **English first**：Maple Mono 已覆盖的码位（拉丁、希腊、数学运算符、框图、PowerLine 等）全部保留 Maple 字形，其 `GSUB`（连字 / 变体）表原样保留。
2. **按需嵌入（Maple 优先）**：仅当 Maple Mono 缺失该码位时，才从霞鹜文楷 GB 等宽版嵌入——范围包括中文（汉字含 CJK 扩展区、中文标点、全角形式、带圈序号等）、韩文、拉丁、希腊、假名等文字，共 44,779 个；Maple Mono 已有的码位一律保留 Maple 字形，不取文楷；符号区块（麻将、卦象等）不嵌入。字形名统一加 `wk.` 前缀避免冲突。
3. **网格与字号比例**：采用与 Maple Mono 官方中文版（Maple Mono CN）相同的 2:1 网格：拉丁保持 Maple 原生 600 宽，汉字字格由文楷的 1000 放大到 1200（= 2 × 600）且文楷字形 1000 原大小居中放入（两侧各留 100 单位空隙，中文不再挤在一起）；另将英文字形纵向 ×0.9，使中文 : 英文 = 1 : 0.9（cap 730 → 657、x-height 550 → 495）。
4. **垂直度量统一**：hhea、OS/2 typo、OS/2 win 全部设为 1020 / -300，行高不再随中英文跳变。
5. **命名**：合并字体命名为 `Fengkai Mono`，未使用霞鹜文楷的保留字体名（`LXGW`、`霞鹜`、`霞鶩`、`落霞孤鹜`、`落霞孤鶩`）；双方版权声明完整写入字体 `name` 表。

## 自动构建流程

Workflow：[`.github/workflows/build.yml`](.github/workflows/build.yml) · [运行记录](https://github.com/phrynus/fengkai-mono/actions/workflows/build.yml)

- **触发**：每 6 小时定时（`cron: 23 */6 * * *`）+ 手动 `workflow_dispatch`（可选 `force` 强制重建并发布）
- **上游检测**：读取两个上游仓库最新 Release（Maple 含预发布，取 `MapleMono-TTF.zip`；文楷取 `LXGWWenKaiMonoGB-*.ttf` 直链），与 `state.json` 中的指纹比较
- **构建**：下载 → 提取 → `tools/merger.py` 合并 → `tools/docs.py` 生成 `preview.png` 与 `README.md`
- **发布**：仅在源码变化或强制构建时创建 GitHub Release，上传 3 个 TTF、`preview.png`、`OFL.txt`
- **回写**：自动提交更新后的 `README.md`、`preview.png`、`state.json`（字体本体只进 Releases，不占 Git 仓库体积）

## 当前构建信息

- 构建时间（UTC）：`2026-12-19T08:44:42Z`（2026-12-19）
- Release：[`v2026.12.19-6`](https://github.com/phrynus/fengkai-mono/releases/tag/v2026.12.19-6)
- **Maple Mono**：[`v8.0-beta.4`](https://github.com/subframe7536/maple-font/releases/tag/v8.0-beta.4) · pre-release · 发布 2026-11-22
  - asset：`MapleMono-TTF.zip`（2.51 MB）· sha256 `737c3fc5b65d756b04e7d4d538d84c0d459409124afe3565e2a95df86e429fe7`
  - 内部版本：`Version 8.004`
- **LXGW WenKai GB**：[`v1.530`](https://github.com/lxgw/LxgwWenkaiGB/releases/tag/v1.530) · 发布 2026-10-17
  - 内部版本：`Version 1.530; October 18, 2026`
- `LXGWWenKaiMonoGB-Light.ttf` · 26.35 MB · sha256 `ca0963dc4c644d615b0ea97332044e39803d4b32ef76c079d2734883e2c6ce17`
- `LXGWWenKaiMonoGB-Medium.ttf` · 24.98 MB · sha256 `34d96d3858ba2c89732e2517f08b236e56047171e82ba0e18f2db7e2921759bc`
- `LXGWWenKaiMonoGB-Regular.ttf` · 24.99 MB · sha256 `4baa9679b0aae3983a8b03c49f5cccce796b503b95e900120e8e6f3c07a6519c`

## 本地构建

```bash
pip install fonttools pillow playwright
python -m playwright install chromium
python tools/build.py --force --skip-release
```

- 产物输出到 `build/out/`，`preview.png` / `README.md` / `state.json` / `OFL.txt` 写回仓库根目录
- 在 GitHub Actions 中不带 `--skip-release` 运行，会自动通过 `GITHUB_TOKEN` 创建 Release

## 仓库文件

| 文件 | 说明 |
|---|---|
| `tools/merger.py` | 字体合并核心（缩放、回退字形、cmap、命名与度量） |
| `tools/build.py` | 构建编排：上游检测、下载、合并、文档、发布输出 |
| `tools/docs.py` | 预览 HTML、Chromium 截图、README 与 Release Notes 生成 |
| `tools/preview_template.html` | 预览图 HTML 模板 |
| `.github/workflows/build.yml` | 自动构建 / 发布 workflow |
| `preview.png` | 自动生成的测试预览图 |
| `state.json` | 上游版本指纹与本地产物校验信息 |
| `OFL.txt` | SIL Open Font License 1.1 全文 |

## 许可与署名

合并字体 **Fengkai Mono** 以 [SIL Open Font License 1.1](OFL.txt) 发布（见 `OFL.txt`）。

- **Maple Mono** © 2022 The Maple Mono Project Authors（<https://github.com/subframe7536/maple-font>），SIL OFL 1.1
- **LXGW WenKai GB / 霞鹜文楷 GB** © 2022-2026 LXGW（<https://github.com/lxgw/LxgwWenkaiGB>），含保留字体名 `霞鹜`、`霞鶩`、`落霞孤鹜`、`落霞孤鶩`、`LXGW`；基于 © 2020 The Klee Project Authors（<https://github.com/fontworks-fonts/Klee>），SIL OFL 1.1
- 本仓库与上述上游作者无隶属关系；`Fengkai Mono` 为衍生合并字体，未使用上述保留字体名，版权声明完整保留于字体 `name` 表及 `OFL.txt`

---

*本 README 与 `preview.png` 由 `tools/docs.py` 自动生成 · 最后构建：2026-12-19T08:44:42Z*
