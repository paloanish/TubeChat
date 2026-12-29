import re
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont, ImageTk

# Tkinter uses GDI on Windows, which renders Segoe UI Emoji in monochrome.
# Rasterize with Pillow and keep PhotoImage refs cached to prevent Tk GC.
_EMOJI_FONT_PATH = Path(r"C:\Windows\Fonts\seguiemj.ttf")
_FONT_CACHE = {}
_IMAGE_CACHE = {}

_EMOJI_BASE = (
    r"(?:"
    r"[\U0001F1E6-\U0001F1FF]{2}"
    r"|[#*0-9]\ufe0f?\u20e3"
    r"|[\U0001F300-\U0001FAFF\U0000231A-\U000023FA\U00002600-\U00002604\U00002606-\U000027BF\U00002B05-\U00002B55]"
    r"\ufe0f?[\U0001F3FB-\U0001F3FF]?"
    r")"
)
EMOJI_RE = re.compile(rf"{_EMOJI_BASE}(?:\u200d{_EMOJI_BASE})*")


def get_emoji_photo(emoji, size=16, bg_color=None):
    key = (emoji, size, bg_color)
    if key in _IMAGE_CACHE:
        return _IMAGE_CACHE[key]

    if not _EMOJI_FONT_PATH.exists():
        _IMAGE_CACHE[key] = None
        return None

    render_px = 36
    font = _FONT_CACHE.get(render_px)
    if font is None:
        try:
            font = ImageFont.truetype(str(_EMOJI_FONT_PATH), render_px)
            _FONT_CACHE[render_px] = font
        except OSError:
            _IMAGE_CACHE[key] = None
            return None

    try:
        canvas = Image.new("RGBA", (render_px * 2, render_px * 2), (0, 0, 0, 0))
        draw = ImageDraw.Draw(canvas)
        draw.text((render_px, render_px), emoji, font=font, anchor="mm", embedded_color=True)

        bbox = canvas.getbbox()
        if not bbox:
            _IMAGE_CACHE[key] = None
            return None

        glyph = canvas.crop(bbox)
        glyph.thumbnail((size, size), Image.Resampling.LANCZOS)

        # Bottom-align so align="baseline" sits level with surrounding text
        bg = bg_color if bg_color else (0, 0, 0, 0)
        out = Image.new("RGBA", (size, size), bg)
        offset = ((size - glyph.width) // 2, size - glyph.height)
        out.alpha_composite(glyph, offset)

        photo = ImageTk.PhotoImage(out)
        _IMAGE_CACHE[key] = photo
        return photo
    except (OSError, TypeError, ValueError):
        _IMAGE_CACHE[key] = None
        return None