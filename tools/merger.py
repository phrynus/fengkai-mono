#!/usr/bin/env python3
"""
Merge Maple Mono (Latin primary) + LXGW WenKai Mono GB (CJK fallback)
into single "Fengkai Mono" TTF files.

Weight mapping (Maple Mono is shifted one step lighter, WenKai unchanged):
    Fengkai Mono Light   (300) = Maple Mono ExtraLight (200) + LXGW WenKai Mono GB Light   (300)
    Fengkai Mono Regular (400) = Maple Mono Light      (300) + LXGW WenKai Mono GB Regular (400)
    Fengkai Mono Medium  (500) = Maple Mono Regular    (400) + LXGW WenKai Mono GB Medium  (500)

Merge rules:
- Every codepoint covered by Maple Mono keeps the Maple Mono glyph (Latin / code primary).
- Codepoints missing from Maple Mono are filled from LXGW WenKai Mono GB.
- Maple outlines + metrics are scaled by 5/6 (advance 600 -> 500) so the merged grid
  matches WenKai's native 500 (half-width) / 1000 (full-width) grid:
  CJK = 2 x Latin, so no CSS size-adjust hack is needed.
- Vertical metrics are unified to 928 / -250, UPM stays 1000.
- Glyphs taken from WenKai are prefixed with "wk." to avoid glyph-name collisions.
- Maple's GSUB table (calt ligatures, character variants, ...) is preserved as-is;
  WenKai's own GSUB/GPOS tables are intentionally dropped (CJK needs no shaping here).

Licensing:
- Both source fonts are licensed under SIL Open Font License 1.1.
- "LXGW", "霞鹜", "霞鶩", "落霞孤鹜", "落霞孤鶩" are Reserved Font Names of LXGW WenKai GB,
  so the merged derivative is named "Fengkai Mono" and does not use those names.
- Upstream copyright notices are copied verbatim into the merged font's name table.
"""

from __future__ import annotations

import copy
import hashlib
from pathlib import Path

from fontTools.ttLib import TTFont
from fontTools.pens.ttGlyphPen import TTGlyphPen
from fontTools.pens.transformPen import TransformPen

SCALE = 5.0 / 6.0  # Maple advance 600 -> 500, matching WenKai half-width 500
PREFIX = "wk."
ASCENT = 928
DESCENT = 250

# (output file, maple upstream file, wenkai upstream file, weight class, style)
PAIRS = [
    ("FengkaiMono-Light.ttf", "MapleMono-ExtraLight.ttf", "LXGWWenKaiMonoGB-Light.ttf", 300, "Light"),
    ("FengkaiMono-Regular.ttf", "MapleMono-Light.ttf", "LXGWWenKaiMonoGB-Regular.ttf", 400, "Regular"),
    ("FengkaiMono-Medium.ttf", "MapleMono-Regular.ttf", "LXGWWenKaiMonoGB-Medium.ttf", 500, "Medium"),
]

OFL_DESC = (
    "This Font Software is licensed under the SIL Open Font License, Version 1.1. "
    "This license is available with a FAQ at: https://openfontlicense.org"
)


def scale_maple(font: TTFont) -> None:
    """Scale Maple Mono outlines and advances by SCALE (5/6), keeping glyph names."""
    glyf = font["glyf"]
    hmtx = font["hmtx"].metrics
    order = font.getGlyphOrder()
    glyph_set = font.getGlyphSet()

    new_glyphs = {}
    for name in order:
        pen = TTGlyphPen(glyph_set)
        glyph_set[name].draw(TransformPen(pen, (SCALE, 0, 0, SCALE, 0, 0)))
        g = pen.glyph()
        g.recalcBounds(glyf)
        new_glyphs[name] = g

    for name in order:
        adv, lsb = hmtx[name]
        g = new_glyphs[name]
        new_lsb = int(round(lsb * SCALE)) if g.numberOfContours == 0 else g.xMin
        hmtx[name] = (int(round(adv * SCALE)), new_lsb)

    glyf.glyphs = new_glyphs


def add_wenkai_fallback(font: TTFont, wenkai: TTFont) -> tuple[int, int]:
    """Copy WenKai glyphs for codepoints missing from Maple. Returns (cps_added, glyphs_added)."""
    m_cmap = font.getBestCmap()
    w_cmap = wenkai.getBestCmap()
    m_glyf = font["glyf"]
    m_hmtx = font["hmtx"].metrics
    w_glyf = wenkai["glyf"]
    w_hmtx = wenkai["hmtx"].metrics

    copied: dict[str, str] = {}  # old wenkai glyph name -> new glyph name (insertion ordered)

    def copy_glyph(old_name: str) -> str:
        if old_name in copied:
            return copied[old_name]
        new_name = PREFIX + old_name
        copied[old_name] = new_name

        src = w_glyf[old_name]
        if src.isComposite():
            g = copy.copy(src)
            g.components = []
            for comp in src.components:
                c = copy.copy(comp)
                c.glyphName = copy_glyph(comp.glyphName)
                g.components.append(c)
            m_glyf.glyphs[new_name] = g
        else:
            # reuse the expanded glyph object directly (no mutation happens on save)
            m_glyf.glyphs[new_name] = src

        m_hmtx[new_name] = w_hmtx[old_name]
        return new_name

    added: dict[int, str] = {}
    for cp, old_name in w_cmap.items():
        if cp in m_cmap:
            continue
        added[cp] = copy_glyph(old_name)

    order = list(font.getGlyphOrder())
    known = set(order)
    for new_name in copied.values():
        if new_name not in known:
            order.append(new_name)
            known.add(new_name)
    font.setGlyphOrder(order)
    font["maxp"].numGlyphs = len(order)

    for table in font["cmap"].tables:
        if table.format == 4:
            for cp, name in added.items():
                if cp <= 0xFFFF:
                    table.cmap[cp] = name
        elif table.format == 12:
            table.cmap.update(added)

    return len(added), len(copied)


def finalize(
    font: TTFont,
    weight: int,
    style: str,
    maple_copyright: str,
    wenkai_copyright: str,
    version_str: str,
    build_date: str,
) -> None:
    is_regular = style == "Regular"
    legacy_family = "Fengkai Mono" if is_regular else "Fengkai Mono " + style
    full_name = "Fengkai Mono " + style
    ps_name = "FengkaiMono-" + style

    copyright_text = (
        maple_copyright.strip()
        + "\n"
        + wenkai_copyright.strip()
        + "\nFengkai Mono is a merged derivative combining the above fonts; "
        "licensed under the SIL Open Font License, Version 1.1."
    )

    # --- name table ---
    name = font["name"]
    name.names = []

    def add(nid, text):
        name.setName(text, nid, 3, 1, 0x409)

    add(0, copyright_text)
    add(1, legacy_family)
    add(2, "Regular")
    add(3, "1.000;FKM;" + ps_name + (";" + build_date if build_date else ""))
    add(4, full_name)
    add(5, version_str or "Version 1.000")
    add(6, ps_name)
    add(
        10,
        "Fengkai Mono: Maple Mono (Latin) + LXGW WenKai Mono GB (CJK) merged monospace font. "
        "Latin advance 500 / CJK advance 1000 (2:1 grid), UPM 1000, ascent 928, descent 250.",
    )
    add(13, OFL_DESC)
    add(14, "https://openfontlicense.org")
    add(16, "Fengkai Mono")
    add(17, style)

    # --- OS/2 ---
    os2 = font["OS/2"]
    os2.usWeightClass = weight
    os2.sTypoAscender = ASCENT
    os2.sTypoDescender = -DESCENT
    os2.sTypoLineGap = 0
    os2.usWinAscent = ASCENT
    os2.usWinDescent = DESCENT
    os2.sxHeight = int(round(550 * SCALE))  # Maple xHeight scaled
    os2.sCapHeight = int(round(730 * SCALE))  # Maple capHeight scaled
    fs = os2.fsSelection & ~0x41  # clear ITALIC + REGULAR bits
    if is_regular:
        fs |= 0x40  # REGULAR
    fs |= 0x80  # USE_TYPO_METRICS
    os2.fsSelection = fs
    try:
        os2.recalcAvgCharWidth(font)
    except Exception as exc:  # pragma: no cover
        print("  [warn] OS/2.recalcAvgCharWidth:", exc)

    # --- hhea / head ---
    hhea = font["hhea"]
    hhea.ascent = ASCENT
    hhea.descent = -DESCENT
    hhea.lineGap = 0
    font["head"].macStyle = 0

    try:
        hhea.recalc(font)
    except Exception as exc:  # pragma: no cover
        print("  [warn] hhea.recalc:", exc)
    try:
        font["maxp"].recalc(font)
    except Exception as exc:  # pragma: no cover
        print("  [warn] maxp.recalc:", exc)


def _sha256(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def merge_one(
    maple_path: str | Path,
    wenkai_path: str | Path,
    out_path: str | Path,
    weight: int,
    style: str,
    maple_version: str = "",
    wenkai_version: str = "",
    build_date: str = "",
) -> dict:
    """Merge one weight pair and return metadata about the generated font."""
    maple_path = Path(maple_path)
    wenkai_path = Path(wenkai_path)
    out_path = Path(out_path)
    out_path.parent.mkdir(parents=True, exist_ok=True)

    font = TTFont(str(maple_path))
    wenkai = TTFont(str(wenkai_path))

    maple_copyright = font["name"].getDebugName(0) or ""
    wenkai_copyright = wenkai["name"].getDebugName(0) or ""
    maple_ver_internal = font["name"].getDebugName(5) or ""
    wenkai_ver_internal = wenkai["name"].getDebugName(5) or ""

    src_parts = []
    if maple_version:
        src_parts.append("Maple Mono " + maple_version)
    if wenkai_version:
        src_parts.append("LXGW WenKai Mono GB " + wenkai_version)
    version_str = ("Version " + (build_date or "1.000")) + ("; " + " + ".join(src_parts) if src_parts else "")

    scale_maple(font)
    cps_added, wenkai_glyphs = add_wenkai_fallback(font, wenkai)
    finalize(font, weight, style, maple_copyright, wenkai_copyright, version_str, build_date)

    font.save(str(out_path))

    cmap = font.getBestCmap()
    hmtx = font["hmtx"].metrics
    meta = {
        "file": out_path.name,
        "weight": weight,
        "style": style,
        "source_maple": maple_path.name,
        "source_wenkai": wenkai_path.name,
        "source_maple_version": maple_ver_internal,
        "source_wenkai_version": wenkai_ver_internal,
        "glyphs": len(font.getGlyphOrder()),
        "cmap_codepoints": len(cmap),
        "wenkai_codepoints_added": cps_added,
        "wenkai_glyphs_added": wenkai_glyphs,
        "upm": font["head"].unitsPerEm,
        "latin_advance": hmtx[cmap[ord("M")]][0],
        "cjk_advance": hmtx[cmap[ord("中")]][0],
        "ascent": font["hhea"].ascent,
        "descent": font["hhea"].descent,
        "line_gap": font["hhea"].lineGap,
        "us_weight_class": font["OS/2"].usWeightClass,
    }
    font.close()
    wenkai.close()

    meta["size"] = out_path.stat().st_size
    meta["sha256"] = _sha256(out_path)
    return meta
