# kitdev/core/consolepic.py

"""Imagen de cómo se ve KitDev en la consola al arrancar (logo, versiones, plugins cargados y «activo»)."""

import io
from pathlib import Path

from PIL import Image, ImageDraw, ImageFilter, ImageFont

from kitdev.core.banner import ART, BAR_WIDTH, COLORS
from kitdev.core.carbon import FONT_FILES, FONTS_DIR, SYSTEM_FONTS

FONT_SIZE = 22
PAD = 40  # margen entre el borde de la imagen y la ventana
INNER = 30  # margen dentro de la ventana
BAR_H = 52

BG_TOP, BG_BOTTOM = (106, 90, 205), (37, 117, 252)
WINDOW = (30, 41, 30)  # verde oscuro, como la consola
BAR = (38, 52, 38)
FG = (178, 205, 130)  # texto normal
DIM = (112, 130, 88)  # texto atenuado (la línea de versiones)
BAR_BLUE = (0, 175, 255)  # color 39 de la barra de progreso
GREEN = (0, 255, 0)  # color 46 del punto de «activo»
DOTS = ((255, 95, 86), (255, 189, 46), (39, 201, 63))
LEVELS = (0, 95, 135, 175, 215, 255)  # niveles del cubo de colores de 256 de xterm


def _xterm(index):
    """Color RGB de un índice 16-231 de la paleta de 256 colores."""
    index -= 16
    return (LEVELS[index // 36], LEVELS[index // 6 % 6], LEVELS[index % 6])


def _font():
    for path in [FONTS_DIR / FONT_FILES[0], *map(Path, SYSTEM_FONTS)]:
        try:
            return ImageFont.truetype(str(path), FONT_SIZE)
        except OSError:
            continue
    return ImageFont.load_default(FONT_SIZE)


def _gradient(size):
    width, height = size
    image = Image.new("RGB", size)
    draw = ImageDraw.Draw(image)
    for y in range(height):
        k = y / max(1, height - 1)
        draw.line([(0, y), (width, y)], fill=tuple(int(a + (b - a) * k) for a, b in zip(BG_TOP, BG_BOTTOM)))
    return image


def render_console(version, kurigram, python, plugins):
    """PNG (bytes) de la consola de KitDev ya activo."""
    font = _font()
    ascent, descent = font.getmetrics()
    line = ascent + descent  # alto de celda: así los bloques del logo se tocan entre sí
    cell = font.getlength("M")
    subtitle = f"Userbot de Telegram modular · v{version} · Kurigram {kurigram} · Python {python}"
    progress = f"[{' ' * BAR_WIDTH}]"
    progress_text = f" 100% {plugins} plugins cargados"
    ready = "● "
    ready_text = "KitDev activo · escuchando mensajes · Ctrl+C para detener"

    columns = max(len(subtitle), len(progress + progress_text), len(ready + ready_text), len(ART[0]))
    content_w = int(columns * cell)
    rows = 1 + len(ART) + 2 + 1 + 1  # línea en blanco, logo, versiones + espacio, progreso, activo
    window_w = content_w + 2 * INNER
    window_h = BAR_H + INNER + rows * line + INNER
    size = (window_w + 2 * PAD, window_h + 2 * PAD)

    shadow = Image.new("RGBA", size, (0, 0, 0, 0))
    ImageDraw.Draw(shadow).rounded_rectangle(
        [PAD, PAD + 14, PAD + window_w, PAD + window_h + 14], radius=16, fill=(0, 0, 0, 110)
    )
    image = Image.alpha_composite(_gradient(size).convert("RGBA"), shadow.filter(ImageFilter.GaussianBlur(16))).convert("RGB")
    draw = ImageDraw.Draw(image)
    draw.rounded_rectangle([PAD, PAD, PAD + window_w, PAD + window_h], radius=16, fill=WINDOW)
    draw.rounded_rectangle([PAD, PAD, PAD + window_w, PAD + BAR_H + 16], radius=16, fill=BAR)
    draw.rectangle([PAD, PAD + BAR_H, PAD + window_w, PAD + BAR_H + 16], fill=WINDOW)
    for i, color in enumerate(DOTS):
        cx = PAD + 28 + i * 26
        draw.ellipse([cx - 8, PAD + BAR_H // 2 - 8, cx + 8, PAD + BAR_H // 2 + 8], fill=color)
    draw.text((PAD + window_w // 2, PAD + BAR_H // 2), "python -m kitdev", font=font, fill=DIM, anchor="mm")

    x0, y = PAD + INNER, PAD + BAR_H + INNER + line  # una línea en blanco antes del logo
    for text, index in zip(ART, COLORS):
        draw.text((x0, y), text, font=font, fill=_xterm(index))
        y += line
    draw.text((x0, y), subtitle, font=font, fill=DIM)
    y += 2 * line
    draw.text((x0, y), progress, font=font, fill=BAR_BLUE)
    draw.rectangle([x0 + cell, y, x0 + cell * (1 + BAR_WIDTH) - 1, y + line - 1], fill=BAR_BLUE)  # la barra llena
    draw.text((x0 + len(progress) * cell, y), progress_text, font=font, fill=FG)
    y += line
    draw.text((x0, y), ready, font=font, fill=GREEN)
    draw.text((x0 + len(ready) * cell, y), ready_text, font=font, fill=FG)

    out = io.BytesIO()
    image.save(out, "PNG", optimize=True)
    return out.getvalue()
