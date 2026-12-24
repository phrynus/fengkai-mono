#!/usr/bin/env python3
"""Generate preview.html / preview.png / README.md / release notes for Fengkai Mono."""

from __future__ import annotations

import json
from pathlib import Path

TOOLS_DIR = Path(__file__).resolve().parent
TEMPLATE = TOOLS_DIR / "preview_template.html"


def human_size(n: int | float) -> str:
    n = float(n)
    if n >= 1024 * 1024:
        return f"{n / 1048576:.2f} MB"
    if n >= 1024:
        return f"{n / 1024:.1f} KB"
    return f"{n:.0f} B"


def short_date(s: str | None) -> str:
    return (s or "—")[:10]


def build_preview_html(out_html: Path, info: dict) -> Path:
    """Inject build info JSON into preview_template.html."""
    tpl = TEMPLATE.read_text(encoding="utf-8")
    payload = json.dumps(info, ensure_ascii=False).replace("</", "<\\/")
    html = tpl.replace("/*__INFO__*/", payload)
    out_html.parent.mkdir(parents=True, exist_ok=True)
    out_html.write_text(html, encoding="utf-8")
    return out_html


def screenshot(html_path: Path, out_png: Path) -> None:
    """Render preview.html to a full-page PNG via headless Chromium (Playwright)."""
    from playwright.sync_api import sync_playwright

    out_png.parent.mkdir(parents=True, exist_ok=True)
    with sync_playwright() as p:
        browser = p.chromium.launch(args=["--no-sandbox", "--disable-dev-shm-usage"])
        page = browser.new_page(viewport={"width": 1400, "height": 1200}, device_scale_factor=1)
        page.goto(html_path.resolve().as_uri())
        page.wait_for_function("window.__previewReady === true", timeout=180000)
        page.wait_for_timeout(250)
        page.screenshot(path=str(out_png), full_page=True)
        browser.close()


def write_readme(path: Path, info: dict) -> None:
    repo = info["repo"]
    repo_url = info["repo_url"]
    rel_url = info["releases_url"]
    actions_url = info["actions_url"]
    dl_base = (
        f"{repo_url}/releases/download/{info['tag']}"
        if info.get("tag")
        else f"{repo_url}/releases/latest/download"
    )

    M = info["maple"]
    W = info["wenkai"]
    Z = info["zhenkai"]
    FT = info["metrics"]
    FILES = info["files"]

    file_rows = []
    for f in FILES:
        file_rows.append(
            f"| {f['weight']} {f['style']} | [{f['file']}]({dl_base}/{f['file']}) | `{f['source_maple']}` | "
            f"`{f['source_cjk']}` | {human_size(f['size'])} | `{f['sha256']}` |"
        )
    files_table = "\n".join(file_rows)

    mapping_rows = "\n".join(
        f"| `{f['file']}` | {f['weight']} {f['style']} | `{f['source_maple']}` | `{f['source_cjk']}` |"
        for f in FILES
    )

    cjk_asset_lines = "\n".join(
        f"- `{a['name']}` · {human_size(a['size'])} · sha256 `{a['sha256']}`" for a in W["assets"] + Z["assets"]
    )

    release_line = (
        f"[`{info['tag']}`]({info['release_url']})" if info.get("tag") else "（本地构建，尚未发布 Release）"
    )

    sha_blocks = "\n".join(
        f"{f['sha256']}  {f['file']}  ({f['weight']} {f['style']}, {human_size(f['size'])})" for f in FILES
    )

    readme = f"""# Fengkai Mono · 枫楷等宽

[![GitHub release](https://img.shields.io/github/v/release/{repo}?label=release)]({repo_url}/releases/latest)
[![Build](https://github.com/{repo}/actions/workflows/build.yml/badge.svg)]({actions_url})
[![License: OFL-1.1](https://img.shields.io/badge/license-OFL--1.1-blue)](OFL.txt)

**Fengkai Mono（枫楷等宽）** 是一款由 **Maple Mono**（英文 / 代码为主）与 **霞鹜文楷 GB 等宽版 / 霞鹜臻楷 Slab GB**（中文为辅）合并而成的开源等宽字体。单一 TTF 文件同时包含英文字形与中文字形，沿用 Maple Mono 官方中文版的 2:1 网格（拉丁 {FT['latin']} : 汉字 {FT['cjk']}），英文 : 中文视觉大小 = 1 : 0.9，无需任何 CSS `size-adjust` 修正。

> 本仓库**全自动构建**：GitHub Actions 每 6 小时检查一次上游 [Maple Mono](https://github.com/subframe7536/maple-font)、[霞鹜文楷 GB](https://github.com/lxgw/LxgwWenkaiGB) 与 [霞鹜臻楷 GB](https://github.com/lxgw/LxgwZhenKai) 的 Release；任一上游更新即自动下载字体、重新合并、生成测试预览图、发布到 **Releases**，并自动更新本说明文档。

## 预览图

![Fengkai Mono 测试预览图：上游来源 / 合并规格 / 字重 / 代码连字 / 中文 / 符号 / 字号阶梯 / 对齐实测](preview.png)

> 上图由 `tools/docs.py` 使用合并后的真实字体文件在 Chromium 中渲染生成，信息包含：上游版本与 SHA-256、产物文件与校验和、字体度量规格、字重对比、代码连字、中文混排、符号覆盖、字号阶梯、实时对齐实测。

## 下载

最新版本见 **[Releases]({rel_url})**。当前构建：{release_line} · {info['build_date']}

| 字重 | 文件 | Maple Mono 源 | 中文源 | 大小 | SHA-256 |
|---|---|---|---|---|---|
{files_table}

SHA-256 校验清单：

```text
{sha_blocks}
```

## 字重映射

Maple Mono 保持原始字重不再移动；中文源整体上移一档，且 500 Medium 的中文源更换为**霞鹜臻楷 Slab GB**：

| 输出字体 | 字重 | Maple Mono 源（不变） | 中文源（上移一档 / 更换） |
|---|---|---|---|
{mapping_rows}

- 300 Light：Maple `Light`（300）+ 霞鹜文楷 GB 等宽版 `Regular`（400）
- 400 Regular：Maple `Regular`（400）+ 霞鹜文楷 GB 等宽版 `Medium`（500）
- 500 Medium：Maple `Medium`（500）+ 霞鹜臻楷 Slab GB `Regular`（臻楷仅提供 Regular）

## 字体规格

| 项目 | 数值 | 说明 |
|---|---|---|
| 格式 | TTF（TrueType `glyf`） | 单文件，含英文 + 中文 + 符号 |
| UPM | {FT['upm']} | 两上游原本均为 1000 |
| 拉丁字宽 | {FT['latin']} / 1000 em（1ch，0.6 em） | Maple 原宽保留，未做横向缩放（仅纵向 ×0.9） |
| 汉字 / 全宽字宽 | {FT['cjk']} / 1000 em（2ch，1.2 em） | 中文源字形 1000 原大小居中于 1200 字格，两侧各留 100 空隙（同 Maple Mono 官方 CN 设计）；非 1000 宽字形（半角假名、臻楷的比例拉丁）按 {FT['half_cell']}/{FT['full_cell']} 字格吸附居中 |
| 宽比 | {FT['latin']} : {FT['cjk']} = 1 : {FT['ratio']} | 原生 2:1，表格 / 注释对齐 |
| 垂直度量 | ascent {FT['ascent']} · descent {FT['descent']} · lineGap {FT['line_gap']} | hhea / OS/2 typo / win 统一，`USE_TYPO_METRICS` |
| x-height / cap-height | {FT['latin_xheight']} / {FT['latin_cap']} | Maple 原值 550 / 730 × 0.9（{FT['latin_scale_y']}） |
| 中文 / 英文大小比例 | 1 : 0.9 | 英文字形纵向 ×0.9；汉字字格 1200 内字形 1000 居中，留出空隙 |
| 字形总数 | {FT['glyphs']:,} | Maple 基底 + 中文源补充（以 400 Regular 计） |
| cmap 码位数 | {FT['cmap']:,} | 含 CJK 扩展区（cmap format 4 + 12，以 400 Regular 计） |
| 中文源嵌入码位 | {FT['cjk_added']:,} | 仅填补 Maple 缺失码位（中文 / 韩文 / 拉丁 / 希腊 / 假名等文字）；Light/Regular 用文楷 GB，Medium 用臻楷 Slab GB，各文件数量见下表 |
| 字重 | 300 / 400 / 500 | Light / Regular / Medium |
| OpenType 特性 | Maple `GSUB` 保留 | `calt` 连字、`cvXX` / `ssXX` 变体等全部可用 |
| Hinting | 无 | 上游源字体本身均无 TrueType 指令 |

## 合并规则

1. **English first**：Maple Mono 已覆盖的码位（拉丁、希腊、数学运算符、框图、PowerLine 等）全部保留 Maple 字形，其 `GSUB`（连字 / 变体）表原样保留。
2. **按需嵌入（Maple 优先）**：仅当 Maple Mono 缺失该码位时，才从中文源（Light/Regular：霞鹜文楷 GB 等宽版；Medium：霞鹜臻楷 Slab GB）嵌入——范围包括中文（汉字含 CJK 扩展区、中文标点、全角形式、带圈序号等）、韩文、拉丁、希腊、假名等文字，共 {FT['cjk_added']:,} 个（以 400 Regular 计，各字重略有差异）；Maple Mono 已有的码位一律保留 Maple 字形，不取中文源；符号区块（麻将、卦象等）不嵌入。字形名统一加 `wk.`（文楷）/ `zk.`（臻楷）前缀避免冲突。
3. **网格与字号比例**：采用与 Maple Mono 官方中文版（Maple Mono CN）相同的 2:1 网格：拉丁保持 Maple 原生 {FT['latin']} 宽，汉字字格由中文源的 1000 放大到 {FT['cjk']}（= 2 × {FT['latin']}）且字形原大小居中放入（两侧各留 100 单位空隙）；半角假名、臻楷的比例拉丁等非 1000 宽字形按 {FT['half_cell']} / {FT['full_cell']} 字格吸附并居中（adv ≤ {FT['half_cell']} → 1 格，否则 → 2 格，零宽组合符不变）；另将英文字形纵向 ×0.9，使中文 : 英文 = 1 : 0.9（cap 730 → {FT['latin_cap']}、x-height 550 → {FT['latin_xheight']}）。
4. **垂直度量统一**：hhea、OS/2 typo、OS/2 win 全部设为 {FT['ascent']} / {FT['descent']}，行高不再随中英文跳变。
5. **命名**：合并字体命名为 `Fengkai Mono`，未使用霞鹜文楷 GB / 霞鹜臻楷 GB 的保留字体名（`LXGW`、`霞鹜`、`霞鶩`、`落霞孤鹜`、`落霞孤鶩`）；各上游版权声明完整写入字体 `name` 表与 `OFL.txt`。

## 自动构建流程

Workflow：[`.github/workflows/build.yml`](.github/workflows/build.yml) · [运行记录]({actions_url})

- **触发**：每 6 小时定时（`cron: 23 */6 * * *`）+ 手动 `workflow_dispatch`（可选 `force` 强制重建并发布）
- **上游检测**：读取三个上游仓库最新 Release（Maple 含预发布，取 `MapleMono-TTF.zip`；文楷取 `LXGWWenKaiMonoGB-Regular.ttf` / `LXGWWenKaiMonoGB-Medium.ttf`；臻楷取 `LXGWZhenKaiSlabGB-Regular.ttf` 直链），与 `state.json` 中的指纹比较
- **构建**：下载 → 提取 → `tools/merger.py` 合并 → `tools/docs.py` 生成 `preview.png` 与 `README.md`
- **发布**：仅在源码变化或强制构建时创建 GitHub Release，上传 3 个 TTF、`preview.png`、`OFL.txt`
- **回写**：自动提交更新后的 `README.md`、`preview.png`、`state.json`（字体本体只进 Releases，不占 Git 仓库体积）

## 当前构建信息

- 构建时间（UTC）：`{info['build_time_utc']}`（{info['build_date']}）
- Release：{release_line}
- **Maple Mono**：[`{M['tag']}`]({M['html_url']}){' · pre-release' if M['prerelease'] else ''} · 发布 {short_date(M['published_at'])}
  - asset：`{M['asset']}`（{human_size(M['asset_size'])}）· sha256 `{M.get('asset_sha256', '—')}`
  - 内部版本：`{M.get('font_version', '—')}`
- **LXGW WenKai GB**：[`{W['tag']}`]({W['html_url']}){' · pre-release' if W['prerelease'] else ''} · 发布 {short_date(W['published_at'])}
  - 内部版本：`{W.get('font_version', '—')}`
- **LXGW ZhenKai GB**：[`{Z['tag']}`]({Z['html_url']}){' · pre-release' if Z['prerelease'] else ''} · 发布 {short_date(Z['published_at'])}
  - 内部版本：`{Z.get('font_version', '—')}`
{cjk_asset_lines}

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
- **LXGW ZhenKai GB / 霞鹜臻楷 GB** © 2022-2026 LXGW（<https://github.com/lxgw/LxgwZhenKai>），含保留字体名 `霞鹜`、`霞鶩`、`落霞孤鹜`、`落霞孤鶩`、`LXGW`；基于 © 2020 The Klee Project Authors（<https://github.com/fontworks-fonts/Klee>）及 © 2024 The Batang and Gungsuh Project Authors（<https://github.com/googlefonts/batang>，仅 Slab 西文部分），SIL OFL 1.1
- 本仓库与上述上游作者无隶属关系；`Fengkai Mono` 为衍生合并字体，未使用上述保留字体名，各上游版权声明完整保留于字体 `name` 表及 `OFL.txt`

---

*本 README 与 `preview.png` 由 `tools/docs.py` 自动生成 · 最后构建：{info['build_time_utc']}*
"""
    path.write_text(readme, encoding="utf-8")


def write_release_notes(path: Path, info: dict) -> None:
    M = info["maple"]
    W = info["wenkai"]
    Z = info["zhenkai"]
    rows = "\n".join(
        f"| {f['weight']} {f['style']} | `{f['file']}` | {human_size(f['size'])} | `{f['sha256']}` |" for f in info["files"]
    )
    notes = f"""## Fengkai Mono {info['tag']}

Maple Mono `{M['tag']}` + LXGW WenKai GB `{W['tag']}` + LXGW ZhenKai GB `{Z['tag']}` 合并构建（{info['build_date']}）。

| 字重 | 文件 | 大小 | SHA-256 |
|---|---|---|---|
{rows}

### 上游来源

- **Maple Mono** [`{M['tag']}`]({M['html_url']}){' (pre-release)' if M['prerelease'] else ''} · 发布 {short_date(M['published_at'])} · asset `{M['asset']}`
- **LXGW WenKai GB** [`{W['tag']}`]({W['html_url']}){' (pre-release)' if W['prerelease'] else ''} · 发布 {short_date(W['published_at'])} · assets `LXGWWenKaiMonoGB-Regular/Medium.ttf`
- **LXGW ZhenKai GB** [`{Z['tag']}`]({Z['html_url']}){' (pre-release)' if Z['prerelease'] else ''} · 发布 {short_date(Z['published_at'])} · asset `LXGWZhenKaiSlabGB-Regular.ttf`

### 规格

- 单一 TTF：UPM {info['metrics']['upm']} · 拉丁 {info['metrics']['latin']} / 汉字 {info['metrics']['cjk']}（1:{info['metrics']['ratio']}）· ascent {info['metrics']['ascent']} / descent {info['metrics']['descent']}　· 中:英 = 1:0.9
- 字形 / 码位：见各文件（Maple 基底 + 中文源补充，仅嵌入 Maple 缺失码位）
- 字重映射：Maple 不变（Light 300 / Regular 400 / Medium 500）；中文源上移一档（Light=文楷 Regular 400、Regular=文楷 Medium 500），Medium 改用霞鹜臻楷 Slab GB Regular
- 附加资源：`preview.png`（测试预览图）、`OFL.txt`（SIL Open Font License 1.1 全文及全部上游版权声明）

详细说明与预览图见仓库 README：{info['repo_url']}#readme

> 本 Release 由 GitHub Actions 自动生成。Fengkai Mono 为 Maple Mono、LXGW WenKai GB 与 LXGW ZhenKai GB 的合并衍生物，均为 SIL OFL 1.1；未使用 LXGW 的保留字体名。
"""
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(notes, encoding="utf-8")
