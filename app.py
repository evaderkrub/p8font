"""PICO-8 font demo: type in the built TTF, change scale and colours, pick glyphs.

    python app.py
    python app.py --tab sizes            # open on the size comparison
    python app.py --screenshot out.png   # open, capture the window, exit

Windows only: the fonts in dist/ are loaded for this process alone, nothing is
installed. If dist/ is empty the fonts are built first.
"""
import argparse
import ctypes
import sys
import tkinter as tk
from pathlib import Path
from tkinter import font as tkfont
from tkinter import ttk

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT / "tools"))
import build_font  # noqa: E402

PALETTE = [
    ("black", "#000000"), ("dark-blue", "#1D2B53"), ("dark-purple", "#7E2553"),
    ("dark-green", "#008751"), ("brown", "#AB5236"), ("dark-grey", "#5F574F"),
    ("light-grey", "#C2C3C7"), ("white", "#FFF1E8"), ("red", "#FF004D"),
    ("orange", "#FFA300"), ("yellow", "#FFEC27"), ("green", "#00E436"),
    ("blue", "#29ADFF"), ("lavender", "#83769C"), ("pink", "#FF77A8"),
    ("light-peach", "#FFCCAA"),
]
VARIANTS = {  # case -> (font file, family name)
    "natural": ("PICO-8.ttf", "PICO-8"),
    "p8scii": ("PICO-8-P8SCII.ttf", "PICO-8 P8SCII"),
}
SAMPLE = """PICO-8 FONT DEMO
the quick brown fox jumps over the lazy dog
THE QUICK BROWN FOX JUMPS OVER THE LAZY DOG
0123456789 !"#$%&'()*+,-./:;<=>?@[\\]^_`{|}~

press ❎ to jump, 🅾 to dash  ⬅➡⬆⬇
♥♥♥  ★ 1200  ⧗ 0:42  ♪
こんにちは ピコ

type here, or click a glyph on the right.
"""
UI = ("Segoe UI", 9)
SIZE_SAMPLE = "PICO-8 ♥ The Quick Brown Fox 0123 ❎🅾"
EXACT_SIZES = [6, 12, 18, 24, 30, 36, 48, 60, 72]   # whole multiples of 6 px
OTHER_SIZES = [8, 9, 10, 14, 16, 20, 32]            # pixels land off the grid


def load_fonts():
    """Build the fonts if missing and make them visible to this process."""
    if sys.platform != "win32":
        sys.exit("This demo loads the fonts through the Windows API; "
                 "on other systems install dist/*.ttf and adapt load_fonts().")
    for case, (name, _) in VARIANTS.items():
        path = ROOT / "dist" / name
        if not path.exists():
            build_font.build(case, path)
        FR_PRIVATE = 0x10
        if not ctypes.windll.gdi32.AddFontResourceExW(str(path), FR_PRIVATE, 0):
            sys.exit(f"could not load {path}")


class Demo(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title("PICO-8 font demo")
        self.scale = tk.IntVar(value=4)
        self.case = tk.StringVar(value="natural")
        self.fg, self.bg = PALETTE[7][1], PALETTE[1][1]
        # Negative sizes are pixels. 6 px is the font's native line height.
        self.text_font = tkfont.Font(family="PICO-8", size=-24)
        self.grid_font = tkfont.Font(family="PICO-8", size=-18)

        bar = tk.Frame(self, padx=8, pady=6)
        bar.pack(side="top", fill="x")
        tk.Label(bar, text="Scale", font=UI).pack(side="left")
        tk.Spinbox(bar, from_=1, to=12, width=3, textvariable=self.scale,
                   command=self.refresh, font=UI).pack(side="left", padx=(4, 2))
        self.size_label = tk.Label(bar, font=UI, width=8, anchor="w")
        self.size_label.pack(side="left")
        tk.Label(bar, text="Letters", font=UI).pack(side="left", padx=(8, 4))
        for value, label in (("natural", "Capitals large"),
                             ("p8scii", "As in PICO-8")):
            tk.Radiobutton(bar, text=label, value=value, variable=self.case,
                           command=self.refresh, font=UI).pack(side="left")
        for label, attr in (("Text", "fg"), ("Background", "bg")):
            tk.Label(bar, text=label, font=UI).pack(side="left", padx=(12, 4))
            for name, colour in PALETTE:
                sw = tk.Frame(bar, width=16, height=16, bg=colour,
                              highlightthickness=1, highlightbackground="#888",
                              cursor="hand2")
                sw.pack(side="left", padx=1)
                sw.bind("<Button-1>",
                        lambda e, a=attr, c=colour: self.set_colour(a, c))
                sw.bind("<Enter>", lambda e, n=name, c=colour:
                        self.status.config(text=f"{n}  {c}"))

        self.status = tk.Label(self, font=UI, anchor="w", padx=8, pady=3)
        self.status.pack(side="bottom", fill="x")

        self.picker = tk.Frame(self, padx=6, pady=6)
        self.picker.pack(side="right", fill="y")
        self.cells = []
        self.fill_picker()

        self.tabs = ttk.Notebook(self)
        self.tabs.pack(side="left", fill="both", expand=True)
        self.text = tk.Text(self.tabs, font=self.text_font, wrap="word",
                            width=44, height=14, padx=12, pady=12,
                            borderwidth=0, undo=True, insertwidth=3)
        self.tabs.add(self.text, text="Type")
        self.text.insert("1.0", SAMPLE)
        self.text.focus_set()

        sizes_tab = tk.Frame(self.tabs)
        self.tabs.add(sizes_tab, text="Sizes")
        row = tk.Frame(sizes_tab, padx=8, pady=6)
        row.pack(side="top", fill="x")
        tk.Label(row, text="Sample", font=UI).pack(side="left")
        self.sample = tk.StringVar(value=SIZE_SAMPLE)
        tk.Entry(row, textvariable=self.sample, font=UI).pack(
            side="left", fill="x", expand=True, padx=(6, 0))
        scroll = tk.Scrollbar(sizes_tab)
        scroll.pack(side="right", fill="y")
        self.sizes = tk.Text(sizes_tab, wrap="none", padx=12, pady=8,
                             borderwidth=0, cursor="arrow", height=34,
                             yscrollcommand=scroll.set)
        self.sizes.pack(side="left", fill="both", expand=True)
        scroll.config(command=self.sizes.yview)
        self.size_fonts = {}
        self.sample.trace_add("write", lambda *_: self.fill_sizes())
        self.scale.trace_add("write", lambda *_: self.refresh())
        self.refresh()

    def fill_picker(self):
        """One clickable cell per glyph, in P8SCII order, 16 to a row."""
        for cell in self.cells:
            cell.destroy()
        self.cells = []
        umap = build_font.unicode_map(self.case.get())
        for code in range(16, 256):
            ch = chr(umap[code])
            cell = tk.Label(self.picker, text=ch, font=self.grid_font, width=2,
                            cursor="hand2")
            cell.grid(row=code // 16, column=code % 16, padx=1, pady=1)
            cell.bind("<Button-1>", lambda e, c=ch: self.insert_glyph(c))
            cell.bind("<Enter>", lambda e, code=code, c=ch: self.status.config(
                text=f"P8SCII {code}   U+{ord(c):04X}   {c!r}"))
            self.cells.append(cell)

    def insert_glyph(self, ch):
        """Add a picked glyph to whichever tab is showing."""
        if self.tabs.index("current") == 0:
            self.text.insert("insert", ch)
        else:
            self.sample.set(self.sample.get() + ch)

    def fill_sizes(self):
        """Show the sample once per size: exact multiples first, then others."""
        family = VARIANTS[self.case.get()][1]
        view = self.sizes
        top = view.yview()[0]
        view.config(state="normal")
        view.delete("1.0", "end")
        view.tag_config("label", font=UI, foreground=self.fg)
        view.tag_config("head", font=UI + ("bold",), foreground=self.fg,
                        spacing1=6, spacing3=4)
        for heading, sizes in (("Whole multiples of 6 px: pixel-exact", EXACT_SIZES),
                               ("Other sizes: uneven or blurred pixels", OTHER_SIZES)):
            view.insert("end", heading + "\n", "head")
            for px in sizes:
                if px not in self.size_fonts:
                    self.size_fonts[px] = tkfont.Font(size=-px)
                self.size_fonts[px].config(family=family)
                tag = f"px{px}"
                view.tag_config(tag, font=self.size_fonts[px],
                                foreground=self.fg, spacing3=6)
                note = f"{px // 6}x" if px % 6 == 0 else f"{px / 6:.2f}x"
                view.insert("end", f"{px:>3} px  {note:<6}\t", "label")
                view.insert("end", self.sample.get() + "\n", tag)
        view.config(state="disabled", bg=self.bg, tabs=("90",))
        view.yview_moveto(top)

    def set_colour(self, attr, colour):
        setattr(self, attr, colour)
        self.refresh()

    def refresh(self):
        try:
            scale = max(1, min(12, int(self.scale.get())))
        except (tk.TclError, ValueError):
            return   # spinbox is mid-edit
        family = VARIANTS[self.case.get()][1]
        if self.grid_font.cget("family") != family:
            self.text_font.config(family=family)
            self.grid_font.config(family=family)
            self.fill_picker()
        self.text_font.config(size=-6 * scale)
        self.size_label.config(text=f"= {6 * scale} px")
        self.text.config(fg=self.fg, bg=self.bg, insertbackground=self.fg,
                         selectbackground=self.fg, selectforeground=self.bg)
        self.picker.config(bg=self.bg)
        for cell in self.cells:
            cell.config(fg=self.fg, bg=self.bg)
        self.fill_sizes()


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--tab", choices=["type", "sizes"], default="type",
                    help="tab to open on")
    ap.add_argument("--screenshot", type=Path,
                    help="capture the window to this file and exit")
    args = ap.parse_args()
    load_fonts()
    try:   # real pixels, so Windows does not stretch the window on scaled displays
        ctypes.windll.shcore.SetProcessDpiAwareness(1)
    except (AttributeError, OSError):
        pass
    app = Demo()
    app.tabs.select(0 if args.tab == "type" else 1)
    if args.screenshot:
        def grab():
            from PIL import ImageGrab
            x, y = app.winfo_rootx(), app.winfo_rooty()
            box = (x, y, x + app.winfo_width(), y + app.winfo_height())
            ImageGrab.grab(box).save(args.screenshot)
            app.destroy()
        app.attributes("-topmost", True)
        app.after(800, grab)
    app.mainloop()


if __name__ == "__main__":
    main()
