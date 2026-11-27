"""
The project's logo: a price line pulling back into a demand zone and bouncing
to an alert dot - the reversal setup the monitor was built to catch.

One set of shapes, two renderers: svg() for the dashboard favicon and header,
png() for the README, the Telegram bot's profile picture and the phone
home-screen icon. `python brand.py` rewrites the files in Docs/images.
"""
import io

NAVY = "#0e1726"     # tile
ZONE = "#16573c"     # demand zone (green, muted so the line stays on top)
ZONE_EDGE = "#2fbf71"
LINE = "#4f9dff"     # price - the dashboard's series blue
DOT = "#ffc145"      # the alert

# 64 x 64 grid.
ZONE_BOX = (8, 41, 56, 53)                                   # x0, y0, x1, y1
PRICE = [(10, 17), (21, 31), (28, 25), (39, 45), (52, 16)]   # dips into the zone
LINE_W = 6.5
DOT_R = 7
AVATAR_SCALE = 0.8   # Telegram crops avatars to a circle: pull the mark inwards


def _geometry(scale: float):
    """Shapes on the 64 grid, shrunk towards the centre by `scale`."""
    def p(v):
        return round(32 + (v - 32) * scale, 2)
    x0, y0, x1, y1 = ZONE_BOX
    return {
        "zone": (p(x0), p(y0), p(x1), p(y1)),
        "edge_h": round(1.6 * scale, 2),
        "price": [(p(x), p(y)) for x, y in PRICE],
        "line_w": round(LINE_W * scale, 2),
        "dot_r": round(DOT_R * scale, 2),
        "corner": round(2.5 * scale, 2),
    }


def svg(size: int = 64, avatar: bool = False) -> str:
    """The icon as an SVG string: a rounded tile, or for avatar=True a full
    square with the mark pulled in (apps crop avatars to a circle)."""
    g = _geometry(AVATAR_SCALE if avatar else 1.0)
    x0, y0, x1, y1 = g["zone"]
    pts = " ".join(f"{x},{y}" for x, y in g["price"])
    dx, dy = g["price"][-1]
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 64 64" width="{size}" height="{size}">'
        f'<rect width="64" height="64" rx="{0 if avatar else 14}" fill="{NAVY}"/>'
        f'<rect x="{x0}" y="{y0}" width="{round(x1 - x0, 2)}" height="{round(y1 - y0, 2)}" '
        f'rx="{g["corner"]}" fill="{ZONE}"/>'
        f'<rect x="{x0}" y="{y0}" width="{round(x1 - x0, 2)}" height="{g["edge_h"]}" fill="{ZONE_EDGE}"/>'
        f'<polyline points="{pts}" fill="none" stroke="{LINE}" stroke-width="{g["line_w"]}" '
        f'stroke-linecap="round" stroke-linejoin="round"/>'
        f'<circle cx="{dx}" cy="{dy}" r="{g["dot_r"]}" fill="{DOT}" stroke="{NAVY}" stroke-width="2.5"/>'
        f'</svg>'
    )


def png(size: int, avatar: bool = False) -> bytes:
    """The icon as PNG bytes, drawn 4x larger and scaled down for smooth edges."""
    from PIL import Image, ImageDraw   # Pillow arrives with matplotlib

    g = _geometry(AVATAR_SCALE if avatar else 1.0)
    ss = 4
    k = size * ss / 64

    def s(v):
        return v * k

    img = Image.new("RGBA", (size * ss, size * ss), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    d.rounded_rectangle([0, 0, s(64) - 1, s(64) - 1], radius=0 if avatar else s(14), fill=NAVY)
    x0, y0, x1, y1 = g["zone"]
    d.rounded_rectangle([s(x0), s(y0), s(x1), s(y1)], radius=s(g["corner"]), fill=ZONE)
    d.rectangle([s(x0), s(y0), s(x1), s(y0 + g["edge_h"])], fill=ZONE_EDGE)
    pts = [(s(x), s(y)) for x, y in g["price"]]
    w = s(g["line_w"])
    d.line(pts, fill=LINE, width=round(w), joint="curve")
    for x, y in (pts[0], pts[-1]):                       # round caps
        d.ellipse([x - w / 2, y - w / 2, x + w / 2, y + w / 2], fill=LINE)
    dx, dy = pts[-1]
    r = s(g["dot_r"])
    ring = r + s(1.25)
    d.ellipse([dx - ring, dy - ring, dx + ring, dy + ring], fill=NAVY)
    d.ellipse([dx - r, dy - r, dx + r, dy + r], fill=DOT)

    img = img.resize((size, size), Image.LANCZOS)
    buf = io.BytesIO()
    img.save(buf, "PNG", optimize=True)
    return buf.getvalue()


def svg_data_uri(size: int = 64) -> str:
    """For <link rel="icon">: the SVG inlined in the page, no extra file to host."""
    from urllib.parse import quote
    return "data:image/svg+xml," + quote(svg(size))


if __name__ == "__main__":
    from pathlib import Path
    out = Path(__file__).resolve().parent / "Docs" / "images"
    out.mkdir(parents=True, exist_ok=True)
    files = {"logo.svg": svg(128).encode(), "logo.png": png(256),
             "telegram-avatar.png": png(640, avatar=True)}
    for name, data in files.items():
        (out / name).write_bytes(data)
    print("wrote", ", ".join(files))
