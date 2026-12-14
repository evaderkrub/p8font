# p8font

A TrueType build of the PICO-8 font, generated from the official font sheet, with a small demo app.

![Specimen](dist/PICO-8.png)

## Fonts

- `dist/PICO-8.ttf`: typed capitals are the large letters, typed lowercase is PICO-8's small letters.
- `dist/PICO-8-P8SCII.ttf`: letters keep their PICO-8 codes (lowercase codes are the large letters).

Both contain 240 glyphs: ASCII, the PICO-8 symbols and button icons, hiragana and katakana, mapped to the Unicode characters PICO-8 writes in `.p8` files.

The font is pixel-exact at 6 px and whole multiples of it (12, 18, 24, ...). At other sizes the pixels come out uneven or blurred.

## Build

Requires Python 3 with `fonttools` and `Pillow`.

```
python tools/build_font.py --verify
python tools/build_font.py --case p8scii --verify
```

`--verify` renders every glyph from the built font and compares it with the sheet.

## Demo

```
python app.py
```

Windows only. It loads the fonts for its own process, so nothing is installed. Type in the font, change scale and colours, pick glyphs, and compare sizes on the Sizes tab.

## Licence

The code is MIT, see `LICENSE`.

The PICO-8 font is by Lexaloffle Games and is available under CC0, as stated in the [PICO-8 FAQ](https://www.lexaloffle.com/pico-8.php?page=faq). `source/pico-8_font_022.png` is the sheet published there, and the fonts in `dist/` are derived from it and carry the same CC0 dedication. This project is not affiliated with Lexaloffle.
