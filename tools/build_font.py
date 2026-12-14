"""Build a TrueType font from the official PICO-8 font sheet.

    python tools/build_font.py                 # -> dist/PICO-8.ttf
    python tools/build_font.py --case p8scii   # letters keep their P8SCII codes
    python tools/build_font.py --verify        # also render the TTF and compare to the sheet

The sheet (source/pico-8_font_022.png, CC0, from the Lexaloffle FAQ) is a
16x16 grid of 8x8 cells drawn at 4x; cell index = P8SCII code. Glyphs sit in
the top-left of the cell and are 5 rows tall. Codes below 128 advance 4 pixels,
codes 128 and above advance 8.

One pixel is 100 font units and the em is 600 (the 6 pixel line height), so
the font is pixel-exact at 6 px and every whole multiple of it.
"""
import argparse
import sys
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont
from fontTools.fontBuilder import FontBuilder
from fontTools.pens.ttGlyphPen import TTGlyphPen

ROOT = Path(__file__).resolve().parent.parent
SHEET = ROOT / "source" / "pico-8_font_022.png"

SCALE = 4        # sheet pixels per font pixel
CELL = 8         # font pixels per cell
ROWS = 5         # glyph height in font pixels
LINE = 6         # line height in font pixels
UNIT = 100       # font units per font pixel
ASCENT = ROWS * UNIT
DESCENT = (LINE - ROWS) * UNIT

# Unicode for the P8SCII codes that are not plain ASCII, as PICO-8 writes them
# in .p8 files (emoji without their variation selectors).
LOW = "▮■□⁙⁘‖◀▶「」¥•、。゛゜"                                   # 16..31
SYMBOLS = "█▒🐱⬇░✽●♥☉웃⌂⬅😐♪🅾◆…➡★⧗⬆ˇ∧❎▤▥"                      # 128..153
HIRAGANA = "あいうえおかきくけこさしすせそたちつてとなにぬねのはひふへほまみむめもやゆよらりるれろわをんっゃゅょ"  # 154..203
KATAKANA = "アイウエオカキクケコサシスセソタチツテトナニヌネノハヒフヘホマミムメモヤユヨラリルレロワヲンッャュョ"  # 204..253
TAIL = "◜◝"                                                    # 254..255


def unicode_map(case):
    """P8SCII code -> Unicode code point."""
    m = {16 + i: ord(c) for i, c in enumerate(LOW)}
    m.update({c: c for c in range(32, 127)})
    m[127] = ord("○")
    high = SYMBOLS + HIRAGANA + KATAKANA + TAIL
    assert len(LOW) == 16 and len(high) == 128, (len(LOW), len(high))
    m.update({128 + i: ord(c) for i, c in enumerate(high)})
    if case == "natural":
        # PICO-8 keeps its large letters at the lowercase ASCII codes and its
        # small ("puny") letters at the uppercase ones. Swap them so that typed
        # capitals are large and typed lowercase is small.
        for i in range(26):
            m[65 + i], m[97 + i] = 97 + i, 65 + i
    assert len(set(m.values())) == len(m)
    return m


def read_sheet(path):
    """Return {code: [row strings of '#'/'.']} for all 256 cells."""
    img = Image.open(path).convert("L")
    side = CELL * 16 * SCALE
    if img.size != (side, side):
        sys.exit(f"{path}: expected {side}x{side}, got {img.size}")
    px = img.load()
    for y in range(side):
        for x in range(side):
            if px[x, y] != px[x // SCALE * SCALE, y // SCALE * SCALE]:
                sys.exit(f"{path}: not a clean {SCALE}x upscale at {x},{y}")
    cells = {}
    for code in range(256):
        cx, cy = code % 16 * CELL, code // 16 * CELL
        cells[code] = [
            "".join("#" if px[(cx + x) * SCALE, (cy + y) * SCALE] > 127 else "."
                    for x in range(CELL))
            for y in range(CELL)
        ]
    return cells


def contours(rows):
    """Trace the outline of the lit pixels as closed loops of (x, y) corners.

    Coordinates are in font pixels, y up, baseline under the fifth row. Outer
    loops run clockwise and holes counter-clockwise, as TrueType expects.
    """
    edges = set()
    for r, row in enumerate(rows):
        for x, ch in enumerate(row):
            if ch != "#":
                continue
            top, bot = ROWS - r, ROWS - r - 1
            for e in (((x, bot), (x, top)), ((x, top), (x + 1, top)),
                      ((x + 1, top), (x + 1, bot)), ((x + 1, bot), (x, bot))):
                if (e[1], e[0]) in edges:
                    edges.remove((e[1], e[0]))   # shared between two lit pixels
                else:
                    edges.add(e)
    out_of = {}
    for a, b in edges:
        out_of.setdefault(a, []).append(b)
    loops = []
    while out_of:
        start = next(iter(out_of))
        prev, cur, loop = None, start, []
        while True:
            options = out_of[cur]
            nxt = options[0]
            if len(options) > 1 and prev is not None:
                # Two pixels touch at this corner: turn right so each stays
                # its own loop.
                dx, dy = cur[0] - prev[0], cur[1] - prev[1]
                right = (cur[0] + dy, cur[1] - dx)
                if right in options:
                    nxt = right
            options.remove(nxt)
            if not options:
                del out_of[cur]
            loop.append(cur)
            prev, cur = cur, nxt
            if cur == start and (start not in out_of or len(loop) > 2):
                if cur == start:
                    break
        # drop corners that lie on a straight run
        n = len(loop)
        loop = [p for i, p in enumerate(loop)
                if (p[0] - loop[i - 1][0], p[1] - loop[i - 1][1])
                != (loop[(i + 1) % n][0] - p[0], loop[(i + 1) % n][1] - p[1])]
        loops.append(loop)
    return loops


def glyph_from(rows):
    pen = TTGlyphPen(None)
    for loop in contours(rows):
        pen.moveTo((loop[0][0] * UNIT, loop[0][1] * UNIT))
        for x, y in loop[1:]:
            pen.lineTo((x * UNIT, y * UNIT))
        pen.closePath()
    return pen.glyph()


def build(case, out):
    cells = read_sheet(SHEET)
    for code, rows in cells.items():
        if any("#" in r for r in rows[ROWS:]):
            sys.exit(f"code {code}: pixels below the {ROWS} glyph rows")
    umap = unicode_map(case)

    order, glyphs, metrics, cmap = [".notdef"], {}, {}, {}
    glyphs[".notdef"] = glyph_from(["###", "#.#", "#.#", "#.#", "###"])
    metrics[".notdef"] = (4 * UNIT, 0)
    for code in sorted(umap):
        name = "space" if code == 32 else f"p8_{code:03d}"
        order.append(name)
        glyphs[name] = glyph_from(cells[code][:ROWS])
        lit = [x for row in cells[code][:ROWS] for x, ch in enumerate(row)
               if ch == "#"]
        metrics[name] = ((4 if code < 128 else 8) * UNIT,
                         min(lit, default=0) * UNIT)
        cmap[umap[code]] = name
    cmap[0xA0] = "space"

    family = "PICO-8" if case == "natural" else "PICO-8 P8SCII"
    fb = FontBuilder(LINE * UNIT, isTTF=True)
    fb.setupGlyphOrder(order)
    fb.setupCharacterMap(cmap)
    fb.setupGlyf(glyphs)
    fb.setupHorizontalMetrics(metrics)
    fb.setupHorizontalHeader(ascent=ASCENT, descent=-DESCENT, lineGap=0)
    fb.setupNameTable({
        "familyName": family,
        "styleName": "Regular",
        "uniqueFontIdentifier": f"{family} Regular 0.22",
        "fullName": family,
        "psName": family.replace(" ", "-") + "-Regular",
        "version": "Version 0.22",
        "designer": "Lexaloffle Games (zep)",
        "designerURL": "https://www.lexaloffle.com/pico-8.php",
        "licenseDescription": "CC0 1.0 Universal. Built from the official "
                              "PICO-8 font sheet, pico-8_font_022.png.",
        "licenseInfoURL": "https://creativecommons.org/publicdomain/zero/1.0/",
    })
    fb.setupOS2(version=4, sTypoAscender=ASCENT, sTypoDescender=-DESCENT, sTypoLineGap=0,
                usWinAscent=ASCENT, usWinDescent=DESCENT,
                sxHeight=ROWS * UNIT, sCapHeight=ROWS * UNIT,
                fsSelection=0x40 | 0x80,   # regular, use typo metrics
                achVendID="P8  ")
    fb.setupPost(underlinePosition=-DESCENT, underlineThickness=UNIT)
    out.parent.mkdir(parents=True, exist_ok=True)
    fb.save(out)
    print(f"wrote {out} ({len(order) - 1} glyphs, {len(cmap)} code points)")
    return cells, umap


def verify(out, cells, umap):
    """Render every glyph from the TTF at 4x and compare it to its sheet cell."""
    font = ImageFont.truetype(str(out), LINE * SCALE)
    bad = []
    for code, cp in sorted(umap.items()):
        # Pillow drops the left bearing of the first glyph in a string, so
        # draw a full block first and read the cell after it.
        img = Image.new("1", (2 * CELL * SCALE, CELL * SCALE), 0)
        draw = ImageDraw.Draw(img)
        draw.fontmode = "1"
        draw.text((0, 0), "\u2588" + chr(cp), font=font, fill=1)
        got = [
            "".join("#" if img.getpixel(((CELL + x) * SCALE + 1, y * SCALE + 1))
                    else "." for x in range(CELL))
            for y in range(CELL)
        ]
        want = cells[code]
        advance = font.getlength(chr(cp))
        if got != want or advance != (4 if code < 128 else 8) * SCALE:
            bad.append((code, cp, want, got, advance))
    for code, cp, want, got, advance in bad[:10]:
        print(f"MISMATCH code {code} U+{cp:04X} advance {advance}")
        for w, g in zip(want, got):
            print(f"  {w}  {g}")
    print(f"verify: {len(umap) - len(bad)}/{len(umap)} glyphs match the sheet")
    return not bad


def specimen(out, path):
    """Write a preview image rendered from the built font."""
    font = ImageFont.truetype(str(out), LINE * SCALE)
    lines = [
        "THE QUICK BROWN FOX JUMPS OVER THE LAZY DOG",
        "the quick brown fox jumps over the lazy dog",
        "0123456789 !\"#$%&'()*+,-./:;<=>?@[\\]^_`{|}~",
        LOW + "○",
        SYMBOLS,
        HIRAGANA[:25],
        HIRAGANA[25:],
        KATAKANA[:25],
        KATAKANA[25:] + TAIL,
    ]
    pad = 2 * SCALE
    width = max(int(font.getlength(s)) for s in lines) + 2 * pad
    img = Image.new("RGB", (width, len(lines) * (LINE + 1) * SCALE + 2 * pad),
                    (29, 43, 83))
    draw = ImageDraw.Draw(img)
    draw.fontmode = "1"
    for i, s in enumerate(lines):
        draw.text((pad, pad + i * (LINE + 1) * SCALE), s, font=font,
                  fill=(255, 241, 232))
    img.save(path)
    print(f"wrote {path}")


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--case", choices=["natural", "p8scii"], default="natural",
                    help="natural: capitals are the large letters (default); "
                         "p8scii: letters keep their PICO-8 codes")
    ap.add_argument("--out", type=Path)
    ap.add_argument("--verify", action="store_true",
                    help="render the built font and compare it to the sheet")
    args = ap.parse_args()
    name = "PICO-8.ttf" if args.case == "natural" else "PICO-8-P8SCII.ttf"
    out = args.out or ROOT / "dist" / name
    cells, umap = build(args.case, out)
    if args.verify:
        ok = verify(out, cells, umap)
        specimen(out, out.with_suffix(".png"))
        sys.exit(0 if ok else 1)


if __name__ == "__main__":
    main()
