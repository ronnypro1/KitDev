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


def _scene(version, kurigram, python, plugins):
    """Dibuja la consola sin el relleno de la barra. Devuelve (imagen, caja de la barra con coordenadas incluidas)."""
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
    box = (int(x0 + cell), int(y), int(x0 + cell * (1 + BAR_WIDTH)) - 1, int(y + line) - 1)
    draw.text((x0 + len(progress) * cell, y), progress_text, font=font, fill=FG)
    y += line
    draw.text((x0, y), ready, font=font, fill=GREEN)
    draw.text((x0 + len(ready) * cell, y), ready_text, font=font, fill=FG)

    return image, box


def render_console(version, kurigram, python, plugins):
    """PNG (bytes) de la consola de KitDev ya activo, con la barra llena."""
    image, box = _scene(version, kurigram, python, plugins)
    ImageDraw.Draw(image).rectangle(box, fill=BAR_BLUE)
    out = io.BytesIO()
    image.save(out, "PNG", optimize=True)
    return out.getvalue()


# ---------- GIF: la barra se llena y, ya llena, le corre un destello ----------

TRACK = (14, 62, 88)  # fondo de la barra mientras se llena
HIGHLIGHT = (205, 242, 255)  # color del destello
SHADES = 10  # tonos entre el azul de la barra y el destello
FILL_FRAMES = 28
FILL_MS = 55
HOLD_MS = 700  # pausa con la barra ya llena antes del primer destello
SWEEP_FRAMES = 30
SWEEP_MS = 45
PAUSE_FRAMES = 8  # frames con la barra quieta entre un destello y el siguiente
PAUSE_MS = 80
SWEEPS = 7  # destellos por vuelta (el GIF se repite al terminar)
BAND = 46  # semiancho del destello, en píxeles


def _lerp(a, b, k):
    return tuple(round(x + (y - x) * k) for x, y in zip(a, b))


def render_console_gif(version, kurigram, python, plugins):
    """GIF (bytes): solo la barra se mueve; el resto de la consola queda quieto."""
    image, (bx0, by0, bx1, by1) = _scene(version, kurigram, python, plugins)
    shades = [_lerp(BAR_BLUE, HIGHLIGHT, k / (SHADES - 1)) for k in range(SHADES)]
    # Colores reservados en la paleta: la barra y los que la reducción a 256 colores apagaría (puntos, «activo»)
    reserved = [TRACK, *shades, *DOTS, GREEN, FG, DIM]
    free = 256 - len(reserved)
    palette_image = image.quantize(colors=free, method=Image.Quantize.MEDIANCUT, dither=Image.Dither.NONE)
    palette = (palette_image.getpalette() or [])[: 3 * free]
    palette += [0] * (3 * free - len(palette))
    for color in reserved:
        palette += list(color)
    palette_image.putpalette(palette)
    base = image.quantize(palette=palette_image, dither=Image.Dither.FLOYDSTEINBERG)
    track, shade = free, [free + 1 + k for k in range(SHADES)]  # posiciones de los colores de la barra
    width = bx1 - bx0 + 1

    def frame(columns):
        """`columns`: lista con el índice de color de cada columna de la barra."""
        f = base.copy()
        draw = ImageDraw.Draw(f)
        start = 0
        for i in range(1, width + 1):
            if i == width or columns[i] != columns[start]:
                draw.rectangle([bx0 + start, by0, bx0 + i - 1, by1], fill=columns[start])
                start = i
        return f

    frames, durations = [], []
    for n in range(FILL_FRAMES):  # 1) se llena
        k = (n + 1) / FILL_FRAMES
        filled = round(width * (1 - (1 - k) ** 2))  # arranca rápido y frena al llegar
        frames.append(frame([shade[0]] * filled + [track] * (width - filled)))
        durations.append(FILL_MS)
    full = [shade[0]] * width
    frames.append(frame(full))  # 2) llena, quieta un momento
    durations.append(HOLD_MS)
    span = width + 2 * BAND
    for _ in range(SWEEPS):  # 3) destellos de izquierda a derecha, con pausas
        for n in range(SWEEP_FRAMES):
            center = -BAND + span * (n + 1) / SWEEP_FRAMES
            columns = []
            for x in range(width):
                d = abs(x - center) / BAND
                columns.append(shade[round((1 - d) ** 1.6 * (SHADES - 1))] if d < 1 else shade[0])
            frames.append(frame(columns))
            durations.append(SWEEP_MS)
        frames.append(frame(full))
        durations.append(PAUSE_FRAMES * PAUSE_MS)
    out = io.BytesIO()
    frames[0].save(out, format="GIF", save_all=True, append_images=frames[1:], duration=durations, loop=0, optimize=False)
    return out.getvalue()
