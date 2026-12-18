r"""Add Ї/ї to the font that draws language names in the game's settings, on a COPY of sharedassets0.assets.

Usage: python -I tools/patch_settings_font.py <sharedassets0.assets> <fonts bundle with a TMP type tree> <out sharedassets0.assets> [preview.png]

Why: the language list ("УКРАЇНСЬКА" since tools/patch_language_name.py) is drawn with the small TMP font
"Settings NotoSansHans-Bold SDF" (sharedassets0.assets; used by the four language labels in level2). Its atlas only holds
the letters of the stock language names (Russian Cyrillic, no Ї/І/Є/Ґ), so Ї shows as a gap.

How: no new font rendering. Ї = this font's own "I" + two dots cut from its "i"; ї = the stem of "i" + the same two dots.
The pieces are signed-distance fields, so they are joined with a per-pixel max (union) into free atlas space. The glyphs
use the same pixel-to-unit mapping as "I"/"i", so stem width and dots match the neighbouring letters. New entries are
added to the glyph and character tables (and the used/free rect lists). The atlas texture (Alpha8 256x256, stored in
sharedassets0.assets.resS) is written INLINE into the .assets file, so the .resS file stays untouched and only
sharedassets0.assets changes. The .resS must sit next to the input file. Never writes to the game folder.
The TMP_FontAsset type tree is borrowed from any font bundle of the game (e.g. StreamingAssets/.../fonts/russian).
"""
import struct
import sys
from pathlib import Path

import numpy as np
import UnityPy

sys.stdout.reconfigure(encoding="utf-8")
FONT_NAME = "Settings NotoSansHans-Bold SDF"
EDGE = 128  # SDF iso-level (alpha) of the glyph outline


def font_type_tree(bundle):
    for o in UnityPy.load(str(bundle)).objects:
        for ty in o.assets_file.types:
            if ty.class_id == 114 and ty.node and any(c.m_Name == "m_CharacterTable" for c in ty.node.m_Children):
                return ty.node
    raise SystemExit(f"no TMP_FontAsset type tree in {bundle}")


def find_font(env):
    hits = []
    for o in env.objects:
        if o.type.name == "MonoBehaviour" and o.byte_size > 2000:
            r = o.get_raw_data()
            n = struct.unpack_from("<i", r, 28)[0]
            if 0 < n < 100 and r[32:32 + n].decode("utf-8", "replace") == FONT_NAME:
                hits.append(o)
    assert len(hits) == 1, f"expected one '{FONT_NAME}', found {len(hits)}"
    return hits[0]


def region(atlas, rect, pad):
    """SDF pixels of a glyph incl. padding, rows bottom-up (atlas coordinates)."""
    x, y, w, h = rect["m_X"], rect["m_Y"], rect["m_Width"], rect["m_Height"]
    return atlas[y - pad:y + h + pad, x - pad:x + w + pad].copy()


def split_i(reg, pad):
    """Split the padded 'i' region into (stem rows, dot rows) at the lowest outside row between them."""
    inside = (reg >= EDGE).any(axis=1)
    rows = np.where(inside)[0]
    gaps = [r for r in range(rows[0], rows[-1]) if not inside[r]]
    assert gaps, "no gap between the stem and the dot of 'i'"
    cut = gaps[len(gaps) // 2]
    dot_bottom = max(r for r in gaps) + 1  # first inside row of the dot
    stem_top = min(r for r in gaps) - 1
    return reg[:cut + 1], reg[cut + 1:], stem_top, dot_bottom - cut - 1


def compose(base, base_left, dot, gap_rows, dot_dx):
    """Canvas = base (padded, bottom-up) + two dots centred over it, gap_rows above the base's top inside row."""
    pad_top = base.shape[0] - 1 - np.where((base >= EDGE).any(axis=1))[0][-1]
    dot_inside = np.where((dot >= EDGE).any(axis=1))[0]
    dh = dot.shape[0]
    top_in = base.shape[0] - pad_top - 1
    y0 = top_in + 1 + gap_rows - dot_inside[0]  # canvas row of the dot region's bottom row
    centre = base_left + base.shape[1] / 2
    lefts = [int(round(centre + s * dot_dx - dot.shape[1] / 2)) for s in (-1, 1)]
    x_min = min(0, *lefts)
    width = max(base.shape[1], *(l + dot.shape[1] for l in lefts)) - x_min
    height = max(base.shape[0], y0 + dh)
    canvas = np.zeros((height, width), np.uint8)
    canvas[0:base.shape[0], -x_min:-x_min + base.shape[1]] = base
    for l in lefts:
        sub = canvas[y0:y0 + dh, l - x_min:l - x_min + dot.shape[1]]
        np.maximum(sub, dot, out=sub)
    return canvas, -x_min


def place(free_rects, used_mask, w, h):
    for fr in sorted(free_rects, key=lambda r: (r["m_Width"] * r["m_Height"])):
        if fr["m_Width"] >= w and fr["m_Height"] >= h:
            x, y = fr["m_X"], fr["m_Y"]
            if not used_mask[y:y + h, x:x + w].any():
                return x, y
    raise SystemExit(f"no free atlas space for {w}x{h}")


def main():
    src, type_bundle, dst = Path(sys.argv[1]), Path(sys.argv[2]), Path(sys.argv[3])
    preview = Path(sys.argv[4]) if len(sys.argv) > 4 else None
    tnode = font_type_tree(type_bundle)
    env = UnityPy.load(str(src))
    fobj = find_font(env)
    ft = fobj.read_typetree(tnode)
    pad = ft["m_AtlasPadding"]
    chars = {c["m_Unicode"]: c for c in ft["m_CharacterTable"]}
    glyphs = {g["m_Index"]: g for g in ft["m_GlyphTable"]}
    assert 0x407 not in chars and 0x457 not in chars, "Ї/ї already present"
    tex_obj = next(o for o in env.objects if o.path_id == ft["m_AtlasTextures"][0]["m_PathID"])
    tex = tex_obj.read()
    W, H = tex.m_Width, tex.m_Height
    atlas = np.array(tex.image)[:, :, 3][::-1].copy()  # bottom-up, like glyph rects
    assert atlas.shape == (H, W)

    gI, gi = glyphs[chars[ord("I")]["m_GlyphIndex"]], glyphs[chars[ord("i")]["m_GlyphIndex"]]
    regI, regi = region(atlas, gI["m_GlyphRect"], pad), region(atlas, gi["m_GlyphRect"], pad)
    stem_i, dot, stem_top, _ = split_i(regi, pad)
    inside_rows = (regi >= EDGE).any(axis=1)  # gap between the stem and the dot of 'i', in pixel rows
    gap_rows = sum(1 for r in range(stem_top + 1, np.where(inside_rows)[0][-1]) if not inside_rows[r])
    dot_core = np.where((dot >= EDGE).any(axis=0))[0]
    dot_w = dot_core[-1] - dot_core[0] + 1
    dot_dx = (dot_w + 2) / 2  # dot centres: one dot width + 2 px apart

    used = np.zeros((H, W), bool)
    for r in ft["m_UsedGlyphRects"]:
        used[r["m_Y"]:r["m_Y"] + r["m_Height"], r["m_X"]:r["m_X"] + r["m_Width"]] = True
    used |= atlas > 0

    new = []
    for cp, base, src_glyph in ((0x407, regI, gI), (0x457, stem_i, gi)):
        canvas, shift = compose(base, 0, dot, gap_rows, dot_dx)
        h, w = canvas.shape
        x, y = place(ft["m_FreeGlyphRects"], used, w, h)
        atlas[y:y + h, x:x + w] = np.maximum(atlas[y:y + h, x:x + w], canvas)
        used[y:y + h, x:x + w] = True
        m = src_glyph["m_Metrics"]
        sx = m["m_Width"] / src_glyph["m_GlyphRect"]["m_Width"]   # units per atlas pixel, as in the source glyph
        sy = m["m_Height"] / src_glyph["m_GlyphRect"]["m_Height"]
        rect = {"m_X": x + pad, "m_Y": y + pad, "m_Width": w - 2 * pad, "m_Height": h - 2 * pad}
        metrics = {"m_Width": rect["m_Width"] * sx, "m_Height": rect["m_Height"] * sy,
                   "m_HorizontalBearingX": m["m_HorizontalBearingX"] - shift * sx,
                   "m_HorizontalBearingY": m["m_HorizontalBearingY"] + (rect["m_Height"] - src_glyph["m_GlyphRect"]["m_Height"]) * sy,
                   "m_HorizontalAdvance": m["m_HorizontalAdvance"]}
        idx = max(glyphs) + 1 + len(new)
        g = {"m_Index": idx, "m_Metrics": metrics, "m_GlyphRect": rect, "m_Scale": 1.0, "m_AtlasIndex": 0}
        ft["m_GlyphTable"].append(g)
        ft["m_CharacterTable"].append({"m_ElementType": 1, "m_Unicode": cp, "m_GlyphIndex": idx, "m_Scale": 1.0})
        ft["m_UsedGlyphRects"].append({"m_X": x, "m_Y": y, "m_Width": w, "m_Height": h})
        new.append((chr(cp), rect, metrics))
        print(f"added {chr(cp)} U+{cp:04X}: atlas rect {rect}, metrics " + ", ".join(f"{k[2:]}={v:.2f}" for k, v in metrics.items()))

    # free rects: drop the ones now overlapping used space (TMP only needs them for dynamic fonts; keep the list honest)
    ft["m_FreeGlyphRects"] = [r for r in ft["m_FreeGlyphRects"]
                              if not used[r["m_Y"]:r["m_Y"] + r["m_Height"], r["m_X"]:r["m_X"] + r["m_Width"]].any()]
    ft["m_CreationSettings"]["characterSequence"] += ",407,457"
    fobj.save_typetree(ft, tnode)

    # texture: write the pixels inline into the .assets file (the .resS stays as it is)
    tt = tex_obj.read_typetree()
    raw = atlas.astype(np.uint8).tobytes()  # Unity stores rows bottom-up, like `atlas`
    assert len(raw) == tt["m_CompleteImageSize"], (len(raw), tt["m_CompleteImageSize"])
    tt["image data"] = raw
    tt["m_StreamData"] = {"offset": 0, "size": 0, "path": ""}
    tex_obj.save_typetree(tt)

    dst.parent.mkdir(parents=True, exist_ok=True)
    dst.write_bytes(env.file.save())
    print("written", dst, dst.stat().st_size, "bytes (source", src.stat().st_size, ")")
    if preview:
        from PIL import Image
        Image.fromarray(atlas[::-1]).save(preview)


if __name__ == "__main__":
    main()
