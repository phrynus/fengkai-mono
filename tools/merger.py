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
- LXGW WenKai Mono GB is used ONLY for codepoints MISSING from Maple Mono, and only when
  they belong to the supported text ranges: Chinese (Han ideographs incl. extensions,
  CJK punctuation, fullwidth forms, enclosed numbers, ...), Korean (Hangul), Latin,
  Greek, Kana (Hiragana / Katakana) and Latin ligature presentation forms.
  Any codepoint Maple already covers is never taken from WenKai; symbol blocks
  (mahjong, hexagrams, tetragrams, ...) are not embedded.
- Layout follows the official Maple Mono CN design (Latin : CJK = 600 : 1200),
  with a 1 : 0.9 English : Chinese visual size ratio:
    * Latin stays at Maple Mono's native 600 advance (no horizontal squish); glyph
      outlines are scaled vertically x0.9 (cap height 730 -> 657, x-height 550 -> 495).
    * WenKai glyphs keep their original 1000-unit outline size, but their advance cell
      is widened x1.2 (500/1000 -> 600/1200) and the outline is centered inside the
      wider cell (+100 units on each side for a 1000-advance glyph): the CJK grid is
      exactly 2 x the Latin advance (2:1), and Chinese text gets breathing room
      around each glyph (same idea as Maple Mono CN: 600 : 1200).
  Composite glyphs: component glyphs are handled as their own entries, so only the
  component offsets are adjusted (Maple: y x0.9; WenKai: x shifted to keep the glyph
  centered in its widened cell); component matrices stay unchanged.
- Vertical metrics come from Maple Mono: 1020 / -300, UPM stays 1000.
- Glyphs taken from WenKai are prefixed with "wk." to avoid glyph-name collisions.
- Maple's GSUB table (calt ligatures, character variants, ...) is preserved verbatim;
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

from fontTools.pens.transformPen import TransformPen
from fontTools.pens.ttGlyphPen import TTGlyphPen
from fontTools.ttLib import TTFont

PREFIX = "wk."
ASCENT = 1020
DESCENT = 300

# Latin: native Maple advance 600 is kept; outlines are scaled vertically x0.9
# (English glyph size = 90% of Chinese size => 中 : 英 = 1 : 0.9).
LATIN_SCALE_Y = 0.9
# WenKai: outline size unchanged, advance cell widthened x1.2 (500/1000 -> 600/1200),
# outline centered inside the cell (+100 for a 1000-advance glyph).
# Latin 600 : CJK 1200 = 2:1 grid, same as the official Maple Mono CN build.
CJK_ADVANCE_SCALE = 1.2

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

# Codepoint ranges that may be embedded from LXGW WenKai Mono GB — but ONLY for codepoints
# that Maple Mono does not cover (Maple always wins). Grouped by script for readability.
WENKAI_EMBED_RANGES = [
    # --- Chinese / CJK ---
    (0x2E80, 0x2EFF),    # CJK Radicals Supplement
    (0x2F00, 0x2FDF),    # Kangxi Radicals
    (0x2FF0, 0x2FFF),    # Ideographic Description Characters
    (0x3000, 0x303F),    # CJK Symbols and Punctuation
    (0x3100, 0x312F),    # Bopomofo
    (0x31A0, 0x31BF),    # Bopomofo Extended
    (0x31C0, 0x31EF),    # CJK Strokes
    (0x3200, 0x32FF),    # Enclosed CJK Letters and Months
    (0x3300, 0x33FF),    # CJK Compatibility
    (0x3400, 0x4DBF),    # CJK Unified Ideographs Extension A
    (0x4E00, 0x9FFF),    # CJK Unified Ideographs
    (0xF900, 0xFAFF),    # CJK Compatibility Ideographs
    (0xFE10, 0xFE1F),    # Vertical Forms
    (0xFE30, 0xFE4F),    # CJK Compatibility Forms
    (0xFE50, 0xFE6F),    # Small Form Variants
    (0xFF00, 0xFFEF),    # Halfwidth and Fullwidth Forms
    (0x1F200, 0x1F2FF),  # Enclosed Ideographic Supplement
    (0x20000, 0x2EE5F),  # CJK Unified Ideographs Extensions B-F, I
    (0x2F800, 0x2FA1F),  # CJK Compatibility Ideographs Supplement
    (0x30000, 0x3347F),  # CJK Unified Ideographs Extensions G-H, J
    (0x2460, 0x24FF),    # Enclosed Alphanumerics (①②③, commonly used in Chinese text)
    (0x2776, 0x2793),    # Dingbat circled digits (❶❷❸)
    # --- Latin ---
    (0x0000, 0x024F),    # Basic Latin, Latin-1 Supplement, Latin Extended-A/B
    (0x0250, 0x036F),    # IPA Extensions, Spacing Modifier Letters, Combining Diacritics
    (0x1D00, 0x1DBF),    # Phonetic Extensions (+ Supplement)
    (0x1E00, 0x1EFF),    # Latin Extended Additional
    (0x2C60, 0x2C7F),    # Latin Extended-C
    (0xA720, 0xA7FF),    # Latin Extended-D
    (0xAB30, 0xAB6F),    # Latin Extended-E
    (0xFB00, 0xFB06),    # Latin ligatures (ff, fi, fl, ffi, ffl, st)
    (0x10780, 0x107BF),  # Latin Extended-F
    (0x1DF00, 0x1DFFF),  # Latin Extended-G
    # --- Greek ---
    (0x0370, 0x03FF),    # Greek and Coptic
    (0x1F00, 0x1FFF),    # Greek Extended
    # --- Kana (Japanese) ---
    (0x3040, 0x309F),    # Hiragana
    (0x30A0, 0x30FF),    # Katakana
    (0x31F0, 0x31FF),    # Katakana Phonetic Extensions
    (0x1AFF0, 0x1AFFF),  # Kana Extended-B
    (0x1B000, 0x1B16F),  # Kana Supplement, Kana Extended-A, Small Kana Extension
    # --- Hangul (Korean) ---
    (0x1100, 0x11FF),    # Hangul Jamo
    (0x3130, 0x318F),    # Hangul Compatibility Jamo
    (0xA960, 0xA97F),    # Hangul Jamo Extended-A
    (0xAC00, 0xD7AF),    # Hangul Syllables
    (0xD7B0, 0xD7FF),    # Hangul Jamo Extended-B
]


def is_wenkai_embed_codepoint(cp: int) -> bool:
    """True if cp belongs to a text range that may be embedded from WenKai
    (only used for codepoints that Maple Mono does not cover)."""
    return any(lo <= cp <= hi for lo, hi in WENKAI_EMBED_RANGES)


def scale_maple(font: TTFont) -> None:
    """Scale Maple Mono glyphs vertically to 90% (English : Chinese = 1 : 0.9).

    - Advances (600) and x coordinates are NOT touched: the Latin grid stays at
      Maple's native 600 width, which pairs with the 1200 CJK cell (2:1).
    - y coordinates and composite offsets are scaled by LATIN_SCALE_Y (0.9):
      cap height 730 -> 657, x-height 550 -> 495.
    - Composite glyphs keep referencing their component glyphs (which are scaled as
      their own entries), so only the component y offsets are scaled here.
    """
    glyf = font["glyf"]
    hmtx = font["hmtx"].metrics
    order = font.getGlyphOrder()

    new_glyphs = {}
    for name in order:
        glyph = glyf[name]
        if glyph.isComposite():
            ng = copy.copy(glyph)
            ng.components = []
            for comp in glyph.components:
                nc = copy.copy(comp)
                nc.y = int(round(comp.y * LATIN_SCALE_Y))
                ng.components.append(nc)
            new_glyphs[name] = ng
        else:
            pen = TTGlyphPen(None)
            glyph.draw(TransformPen(pen, (1, 0, 0, LATIN_SCALE_Y, 0, 0)), glyf)
            new_glyphs[name] = pen.glyph()

    glyf.glyphs = new_glyphs
    for name in order:
        g = new_glyphs[name]
        g.recalcBounds(glyf)
        adv, lsb = hmtx[name]
        new_lsb = lsb if g.numberOfContours == 0 else g.xMin
        hmtx[name] = (adv, new_lsb)


def add_wenkai_fallback(font: TTFont, wenkai: TTFont) -> tuple[int, int, int]:
    """Embed WenKai glyphs for Chinese codepoints missing from Maple.

    Returns (cps_added, glyphs_added, cps_skipped_non_chinese).
    """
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
        adv, lsb = w_hmtx[old_name]
        new_adv = int(round(adv * CJK_ADVANCE_SCALE))
        dx = int(round((new_adv - adv) / 2))  # center the glyph in the wider cell

        if src.isComposite():
            g = copy.copy(src)
            g.components = []
            for comp in src.components:
                c = copy.copy(comp)
                c.glyphName = copy_glyph(comp.glyphName)
                comp_adv = w_hmtx[comp.glyphName][0]
                comp_dx = int(round((int(round(comp_adv * CJK_ADVANCE_SCALE)) - comp_adv) / 2))
                # component glyph is itself shifted by comp_dx; adjust offset so the
                # composite outline ends up shifted by dx (same rule as simple glyphs)
                c.x = int(round(comp.x + dx - comp_dx))
                g.components.append(c)
            m_glyf.glyphs[new_name] = g
            g.recalcBounds(m_glyf)
            m_hmtx[new_name] = (new_adv, g.xMin if g.numberOfContours else int(round(lsb + dx)))
        else:
            g = copy.deepcopy(src)
            if dx and g.numberOfContours > 0:
                g.coordinates.translate((dx, 0))
                g.recalcBounds(m_glyf)
            m_glyf.glyphs[new_name] = g
            m_hmtx[new_name] = (new_adv, g.xMin if g.numberOfContours else int(round(lsb + dx)))
        return new_name

    added: dict[int, str] = {}
    skipped = 0
    for cp, old_name in w_cmap.items():
        if cp in m_cmap:
            continue
        if not is_wenkai_embed_codepoint(cp):
            skipped += 1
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

    return len(added), len(copied), skipped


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
        "Fengkai Mono: Maple Mono (Latin 600, vertical x0.9) + LXGW WenKai Mono GB "
        "(CJK 1200 cell, native outline centered) merged monospace font. "
        "Latin 600 : CJK 1200 (2:1 grid), English:Chinese size 0.9, UPM 1000, ascent 1020, descent 300.",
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
    os2.sxHeight = int(round(os2.sxHeight * LATIN_SCALE_Y))
    os2.sCapHeight = int(round(os2.sCapHeight * LATIN_SCALE_Y))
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
    cps_added, wenkai_glyphs, cps_skipped = add_wenkai_fallback(font, wenkai)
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
        "wenkai_codepoints_skipped_non_chinese": cps_skipped,
        "upm": font["head"].unitsPerEm,
        "latin_advance": hmtx[cmap[ord("M")]][0],
        "cjk_advance": hmtx[cmap[ord("中")]][0],
        "latin_scale_y": LATIN_SCALE_Y,
        "cjk_advance_scale": CJK_ADVANCE_SCALE,
        "latin_cap_height": font["OS/2"].sCapHeight,
        "latin_x_height": font["OS/2"].sxHeight,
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
