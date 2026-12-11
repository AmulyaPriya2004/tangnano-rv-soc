# Small helper for drawing block diagrams as SVG files.
# Only what the diagrams in this folder need: boxes, muxes, an ALU shape,
# arrows made of straight segments, text and colored backgrounds.

FONT = "Helvetica, Arial, sans-serif"

# one color pair (background, border) per pipeline stage
STAGE = {
    "IF":  ("#e7f5d9", "#6aaa3a"),
    "ID":  ("#ececec", "#8d8d8d"),
    "EX":  ("#dbeafb", "#2f7fd1"),
    "MEM": ("#fff4c7", "#d9a400"),
    "WB":  ("#fde0e0", "#d84a4a"),
}

# wire colors
DATA    = "#37474f"
CONTROL = "#e07000"
FORWARD = "#1565c0"
BRANCH  = "#2e7d32"
WRITEBK = "#8e24aa"
HAZARD  = "#d32f2f"

# block colors
UNIT_FILL, UNIT_LINE = "#ffe3bf", "#e07000"      # hazard / forwarding / control units
MEM_FILL,  MEM_LINE  = "#ede4f7", "#6a3fb5"      # memories
REG_FILL             = "#455a64"                 # pipeline registers


def esc(s):
    return s.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


class Drawing:
    def __init__(self, width, height, background="#ffffff"):
        self.width = width
        self.height = height
        self.background = background
        self.parts = []
        self.markers = set()

    # ---------------------------------------------------------- basics

    def rect(self, x, y, w, h, fill="#ffffff", stroke="#333333", sw=1.5, rx=6,
             dash=None, opacity=None):
        extra = f' stroke-dasharray="{dash}"' if dash else ""
        if opacity is not None:
            extra += f' fill-opacity="{opacity}"'
        self.parts.append(
            f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="{rx}" '
            f'fill="{fill}" stroke="{stroke}" stroke-width="{sw}"{extra}/>')

    def text(self, x, y, s, size=13, anchor="middle", weight="normal", color="#222222",
             italic=False, rotate=None, halo=False):
        lines = s.split("\n")
        style = "font-style:italic;" if italic else ""
        transform = f' transform="rotate({rotate} {x} {y})"' if rotate is not None else ""
        # center a multi-line block around y
        first = y - (len(lines) - 1) * size * 0.6
        spans = "".join(
            f'<tspan x="{x}" y="{first + i * size * 1.2:.1f}">{esc(line)}</tspan>'
            for i, line in enumerate(lines))
        common = (f'font-family="{FONT}" font-size="{size}" text-anchor="{anchor}" '
                  f'dominant-baseline="middle" font-weight="{weight}" style="{style}"')
        if halo:
            # white outline underneath, so the label stays readable on top of wires
            self.parts.append(
                f'<text {common} fill="#ffffff" stroke="#ffffff" stroke-width="4" '
                f'stroke-linejoin="round"{transform}>{spans}</text>')
        self.parts.append(f'<text {common} fill="{color}"{transform}>{spans}</text>')

    def line(self, points, color=DATA, sw=1.8, dash=None, arrow=True):
        pts = " ".join(f"{x},{y}" for x, y in points)
        extra = f' stroke-dasharray="{dash}"' if dash else ""
        if arrow:
            mid = "m" + color.lstrip("#")
            self.markers.add(color)
            extra += f' marker-end="url(#{mid})"'
        self.parts.append(
            f'<polyline points="{pts}" fill="none" stroke="{color}" stroke-width="{sw}" '
            f'stroke-linejoin="round"{extra}/>')

    def dot(self, x, y, color=DATA, r=3.2):
        self.parts.append(f'<circle cx="{x}" cy="{y}" r="{r}" fill="{color}"/>')

    def polygon(self, points, fill, stroke, sw=1.5):
        pts = " ".join(f"{x},{y}" for x, y in points)
        self.parts.append(
            f'<polygon points="{pts}" fill="{fill}" stroke="{stroke}" stroke-width="{sw}" '
            f'stroke-linejoin="round"/>')

    # ---------------------------------------------------------- shapes

    def box(self, x, y, w, h, label, fill="#ffffff", stroke=DATA, size=13,
            weight="bold", rx=6, sw=1.6, color="#222222", sub=None):
        self.rect(x, y, w, h, fill, stroke, sw, rx)
        if sub:
            # title on top, sub-text lines below it, the whole block centered in the box
            n = len(sub.split("\n"))
            small = size - 3
            block = size * 1.2 + n * small * 1.2
            top = y + (h - block) / 2
            self.text(x + w / 2, top + size * 0.6, label, size, weight=weight, color=color)
            self.text(x + w / 2, top + size * 1.2 + n * small * 0.6 + 2, sub, small,
                      color="#555555")
        else:
            self.text(x + w / 2, y + h / 2, label, size, weight=weight, color=color)

    def mux(self, x, y, w, h, fill="#ffffff", stroke=DATA, label="M\nU\nX", size=9):
        self.rect(x, y, w, h, fill, stroke, 1.5, rx=w / 2)
        self.text(x + w / 2, y + h / 2, label, size, weight="bold", color="#444444")

    def alu(self, x, y, w, h, fill="#ffffff", stroke=DATA, label="ALU"):
        notch = h * 0.12
        pts = [(x, y), (x + w, y + h * 0.28), (x + w, y + h * 0.72), (x, y + h),
               (x, y + h / 2 + notch), (x + w * 0.3, y + h / 2), (x, y + h / 2 - notch)]
        self.polygon(pts, fill, stroke, 1.8)
        self.text(x + w * 0.62, y + h / 2, label, 14, weight="bold")

    def pipe_reg(self, x, y, w, h, label):
        self.rect(x, y, w, h, REG_FILL, "#263238", 1.5, rx=3)
        self.text(x + w / 2, y + h / 2, label, 13, weight="bold", color="#ffffff",
                  rotate=-90)

    def stage(self, x, y, w, h, name, title):
        fill, line = STAGE[name]
        self.rect(x, y, w, h, fill, line, 1.5, rx=8)
        self.rect(x, y, w, 30, line, line, 1.5, rx=8)
        self.rect(x, y + 18, w, 12, line, line, 0, rx=0)   # square bottom of the header
        self.text(x + w / 2, y + 15, title, 14, weight="bold", color="#ffffff")

    def legend_line(self, x, y, color, label, dash=None):
        self.line([(x, y), (x + 34, y)], color, 2.2, dash)
        self.text(x + 42, y, label, 12, anchor="start")

    def badge(self, x, y, label, color):
        self.parts.append(f'<circle cx="{x}" cy="{y}" r="9" fill="#ffffff" stroke="{color}" '
                          f'stroke-width="2"/>')
        self.text(x, y + 0.5, label, 11, weight="bold", color=color)

    def legend_chip(self, x, y, fill, stroke, label):
        self.rect(x, y - 8, 22, 16, fill, stroke, 1.4, rx=3)
        self.text(x + 30, y, label, 12, anchor="start")

    # ---------------------------------------------------------- output

    def save(self, path):
        defs = []
        for c in sorted(self.markers):
            mid = "m" + c.lstrip("#")
            defs.append(
                f'<marker id="{mid}" viewBox="0 0 10 10" refX="9" refY="5" '
                f'markerWidth="7" markerHeight="7" orient="auto-start-reverse">'
                f'<path d="M0,0 L10,5 L0,10 z" fill="{c}"/></marker>')
        out = [
            f'<svg xmlns="http://www.w3.org/2000/svg" width="{self.width}" '
            f'height="{self.height}" viewBox="0 0 {self.width} {self.height}">',
            "<defs>" + "".join(defs) + "</defs>",
            f'<rect width="100%" height="100%" fill="{self.background}"/>',
        ] + self.parts + ["</svg>"]
        with open(path, "w") as f:
            f.write("\n".join(out) + "\n")
