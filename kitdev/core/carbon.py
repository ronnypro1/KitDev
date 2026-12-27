# kitdev/core/carbon.py

"""Imagen estilo Carbon (ventana oscura con código) con la lista de commits de una actualización."""

import io
import re
from pathlib import Path

from PIL import Image, ImageDraw, ImageFilter, ImageFont

FONTS_DIR = Path(__file__).resolve().parents[2] / "assets" / "fonts"
FONT_FILES = ("DejaVuSansMono.ttf", "DejaVuSansMono-Bold.ttf")
# Respaldo si faltan las fuentes incluidas (Linux, Android, Windows, macOS)
SYSTEM_FONTS = (
    "/usr/share/fonts/truetype/dejavu/DejaVuSansMono.ttf",
    "/system/fonts/DroidSansMono.ttf",
    "C:/Windows/Fonts/consola.ttf",
    "/System/Library/Fonts/Menlo.ttc",
)

FONT_SIZE = 20
LINE = 30  # alto de cada línea
PAD = 44  # margen entre el borde de la imagen y la ventana
INNER = 34  # margen dentro de la ventana
WIDTH = 1080
MAX_SHOWN = 12  # commits que se dibujan; el resto se resume en una línea

BG_TOP, BG_BOTTOM = (106, 90, 205), (37, 117, 252)  # degradado del fondo
WINDOW = (30, 31, 41)
BAR = (40, 42, 54)
WHITE = (248, 248, 242)
GREY = (118, 126, 166)
ORANGE = (255, 184, 108)
GREEN = (80, 250, 123)
PINK = (255, 121, 198)
CYAN = (139, 233, 253)
PURPLE = (189, 147, 249)
DOTS = ((255, 95, 86), (255, 189, 46), (39, 201, 63))

_TYPE = re.compile(r"^(\w+)(\([^)]*\))?(!)?:\s*(.*)$")
_NOT_DRAWABLE = re.compile("[\U0001f000-\U0001faff\u200d\ufe0f\u2600-\u27bf]")  # emojis: la fuente no los trae


def _font(bold=False, size=FONT_SIZE):
    candidates = [FONTS_DIR / FONT_FILES[1 if bold else 0]]
    candidates += [Path(p) for p in SYSTEM_FONTS]
    for path in candidates:
        try:
            return ImageFont.truetype(str(path), size)
        except OSError:
            continue
    return ImageFont.load_default(size)  # no es monoespaciada, pero siempre existe


def _clean(text):
    text = _NOT_DRAWABLE.sub("", text or "").replace("\t", " ")
    return re.sub(r" {2,}", " ", text).strip()


def _wrap_spans(text, font, max_width):
    """Posiciones (inicio, fin) de las líneas en que cabe `text` en `max_width` píxeles, cortando por palabras."""
    spans, i, n = [], 0, len(text)
    while i < n:
        while i < n and text[i] == " ":
            i += 1
        if i >= n:
            break
        start, end = i, n
        if font.getlength(text[start:n]) > max_width:
            low, high = start + 1, n  # mayor `end` que cabe
            while low < high:
                mid = (low + high + 1) // 2
                if font.getlength(text[start:mid]) <= max_width:
                    low = mid
                else:
                    high = mid - 1
            end = low
            space = text.rfind(" ", start + 1, end)
            if end < n and text[end] != " " and space > start:
                end = space  # no se corta una palabra si hay un espacio antes
        spans.append((start, end))
        i = end
    return spans or [(0, 0)]


def _gradient(size):
    width, height = size
    image = Image.new("RGB", size)
    draw = ImageDraw.Draw(image)
    for y in range(height):
        k = y / max(1, height - 1)
        color = tuple(int(a + (b - a) * k) for a, b in zip(BG_TOP, BG_BOTTOM))
        draw.line([(0, y), (width, y)], fill=color)
    return image


def _layout(commits, font, text_width, total, more_text):
    """Filas a dibujar: cada una es una lista de (texto, color, negrita)."""
    rows = []
    for c in commits[:MAX_SHOWN]:
        message = _clean(c["subject"])
        head = c["hash"] + " "
        indent = " " * len(head)
        match = _TYPE.match(message)
        if match:
            kind, scope, bang, rest = match.groups()
            segments = [(kind, GREEN, True)]
            if scope:
                segments.append((scope, CYAN, False))
            segments += [((bang or "") + ":", WHITE, False), (" " + rest, WHITE, False)]
        else:
            segments = [(message, WHITE, False)]
        flat = "".join(text for text, _, _ in segments)
        for n, (start, end) in enumerate(_wrap_spans(flat, font, text_width - font.getlength(head))):
            row = [(head if n == 0 else indent, ORANGE, False)]
            offset = 0
            for text, color, bold in segments:
                a, b = max(offset, start), min(offset + len(text), end)
                if a < b:
                    row.append((flat[a:b], color, bold))
                offset += len(text)
            rows.append(row)
        rows.append([(indent + f"{c['author']} · {c['ago']}", GREY, False)])
    if total > min(len(commits), MAX_SHOWN):
        rows.append([(more_text, PURPLE, False)])
    return rows


def render_commits(commits, title, more_text="", total=None):
    """PNG (bytes) con los commits. Cada commit: {hash, author, ago, subject}."""
    font, bold = _font(), _font(bold=True)
    total = total or len(commits)
    text_width = WIDTH - 2 * PAD - 2 * INNER
    rows = _layout(commits, font, text_width, total, more_text)
    bar_h = 56
    window_h = bar_h + INNER + len(rows) * LINE + INNER
    size = (WIDTH, window_h + 2 * PAD)
    image = _gradient(size)

    # sombra suave de la ventana
    shadow = Image.new("RGBA", size, (0, 0, 0, 0))
    ImageDraw.Draw(shadow).rounded_rectangle(
        [PAD, PAD + 14, WIDTH - PAD, PAD + window_h + 14], radius=18, fill=(0, 0, 0, 110)
    )
    image = Image.alpha_composite(image.convert("RGBA"), shadow.filter(ImageFilter.GaussianBlur(16))).convert("RGB")
    draw = ImageDraw.Draw(image)
    box = [PAD, PAD, WIDTH - PAD, PAD + window_h]
    draw.rounded_rectangle(box, radius=18, fill=WINDOW)
    draw.rounded_rectangle([PAD, PAD, WIDTH - PAD, PAD + bar_h + 18], radius=18, fill=BAR)
    draw.rectangle([PAD, PAD + bar_h, WIDTH - PAD, PAD + bar_h + 18], fill=WINDOW)  # la barra solo redondea arriba
    for i, color in enumerate(DOTS):
        cx = PAD + 30 + i * 28
        draw.ellipse([cx - 8, PAD + bar_h // 2 - 8, cx + 8, PAD + bar_h // 2 + 8], fill=color)
    title = _clean(title)
    draw.text((WIDTH // 2, PAD + bar_h // 2), title, font=font, fill=GREY, anchor="mm")

    y = PAD + bar_h + INNER
    for row in rows:
        x = PAD + INNER
        for text, color, is_bold in row:
            f = bold if is_bold else font
            draw.text((x, y), text, font=f, fill=color)
            x += f.getlength(text)
        y += LINE
    out = io.BytesIO()
    image.save(out, "PNG", optimize=True)
    return out.getvalue()


def render_summary(changes, title, verified, branch, version):
    """Readable Carbon-style signed release overview without raw Git subjects."""
    font = _font(size=30)
    bold = _font(bold=True, size=34)
    small = _font(size=24)
    pad, inner, bar_h, line_h = 34, 42, 62, 46
    text_width = WIDTH - 2 * (pad + inner)
    rows = []
    for change in changes[:6]:
        change = _clean(change)
        for index, (start, end) in enumerate(_wrap_spans(change, font, text_width - 42)):
            rows.append(("+ " if index == 0 else "  ", change[start:end]))
    window_h = bar_h + inner + 58 + len(rows) * line_h + 28 + 70 + inner
    image = _gradient((WIDTH, window_h + 2 * pad))
    draw = ImageDraw.Draw(image)
    draw.rounded_rectangle([pad, pad, WIDTH - pad, pad + window_h], radius=21, fill=WINDOW)
    draw.rounded_rectangle([pad, pad, WIDTH - pad, pad + bar_h + 19], radius=21, fill=BAR)
    draw.rectangle([pad, pad + bar_h, WIDTH - pad, pad + bar_h + 19], fill=WINDOW)
    for i, color in enumerate(DOTS):
        x = pad + 33 + i * 28
        draw.ellipse([x - 8, pad + bar_h//2 - 8, x + 8, pad + bar_h//2 + 8], fill=color)
    draw.text((WIDTH//2, pad + bar_h//2), "KitDev / Update", font=small, fill=GREY, anchor="mm")
    x, y = pad + inner, pad + bar_h + inner
    draw.text((x, y), _clean(title), font=bold, fill=WHITE)
    y += 58
    for prefix, content in rows:
        draw.text((x, y), prefix, font=font, fill=GREEN)
        draw.text((x + 42, y), content, font=font, fill=WHITE)
        y += line_h
    y += 8
    draw.line((x, y, WIDTH - x, y), fill=BAR, width=2)
    y += 22
    draw.text((x, y), _clean(verified), font=small, fill=GREEN)
    draw.text((x, y + 34), _clean(branch + "  /  " + version), font=small, fill=GREY)
    out = io.BytesIO()
    image.save(out, "PNG", optimize=True)
    return out.getvalue()
