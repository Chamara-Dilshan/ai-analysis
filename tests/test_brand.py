"""The logo (brand.py) and where it shows up: the dashboard's tab icon,
home-screen icon and header, and the committed image files."""
import io
import xml.etree.ElementTree as ET
from datetime import datetime, timezone
from pathlib import Path

import brand
import dashboard

IMAGES = Path(__file__).resolve().parent.parent / "Docs" / "images"


def test_svg_is_valid_and_sized():
    for avatar in (False, True):
        root = ET.fromstring(brand.svg(48, avatar=avatar))
        assert root.get("width") == "48" and root.get("viewBox") == "0 0 64 64"


def test_avatar_keeps_the_mark_inside_the_circle_telegram_crops_to():
    g = brand._geometry(brand.AVATAR_SCALE)
    x0, y0, x1, y1 = g["zone"]
    reach = g["line_w"] / 2
    points = [(x0, y0), (x1, y0), (x0, y1), (x1, y1)]
    points += [(x, y) for x, y in g["price"]]
    for x, y in points:
        assert ((x - 32) ** 2 + (y - 32) ** 2) ** 0.5 + reach < 32, (x, y)
    dx, dy = g["price"][-1]
    assert ((dx - 32) ** 2 + (dy - 32) ** 2) ** 0.5 + g["dot_r"] < 32


def test_png_renders_at_the_requested_size():
    from PIL import Image
    data = brand.png(32)
    assert data[:8] == b"\x89PNG\r\n\x1a\n"
    assert Image.open(io.BytesIO(data)).size == (32, 32)


def test_dashboard_carries_the_icons_and_logo():
    page = dashboard.build_dashboard([], [], datetime(2026, 11, 28, tzinfo=timezone.utc),
                                     sequences=[], public=True)
    assert "<title>Crypto Setup Monitor</title>" in page
    assert '<link rel="icon" type="image/svg+xml" href="data:image/svg+xml,' in page
    assert '<link rel="apple-touch-icon" href="data:image/png;base64,' in page
    assert '<div class="brand"><svg' in page


def test_committed_images_match_the_code():
    """`python brand.py` was re-run after the last change to the shapes."""
    assert (IMAGES / "logo.svg").read_text(encoding="utf-8") == brand.svg(128)
