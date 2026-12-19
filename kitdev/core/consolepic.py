# kitdev/core/consolepic.py

"""Imagen y animación de cómo se ve KitDev en la consola al arrancar (logo, versiones, plugins y «activo»).

La animación solo mueve la barra de progreso: se llena y, ya llena, le pasa un destello de luz. Si hay ffmpeg
se hace un MP4 (calidad real, sin límite de colores); siempre se hace también un GIF. Se guardan en
data/cache y solo se vuelven a dibujar cuando cambia algo de lo que muestran (versiones o nº de plugins).
"""

import hashlib
import io
import logging
import shutil
import subprocess
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

from kitdev.core import ffmpeg as ffm
from kitdev.core.banner import ART, BAR_WIDTH, COLORS
from kitdev.core.carbon import FONT_FILES, FONTS_DIR, SYSTEM_FONTS

log = logging.getLogger("kitdev")

RENDER = "3"  # súbelo cuando cambie el dibujo, para que la caché se regenere
CACHE_DIR = Path("data/cache")

FONT_SIZE = 39
PAD = 44  # margen dentro de la ventana
BAR_H = 76  # barra de título

WINDOW = (30, 41, 30)  # verde oscuro, como la consola
BAR = (38, 52, 38)
FG = (178, 205, 130)  # texto normal
DIM = (112, 130, 88)  # texto atenuado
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


def _scene(version, kurigram, python, plugins):
    """Dibuja la consola sin el relleno de la barra. Devuelve (imagen, caja de la barra con coordenadas incluidas)."""
    font = _font()
    ascent, descent = font.getmetrics()
    line = ascent + descent  # alto de celda: así los bloques del logo se tocan entre sí
    cell = font.getlength("M")
    subtitle = (f"Userbot de Telegram modular · v{version}", f"Kurigram {kurigram} · Python {python}")
    progress = f"[{' ' * BAR_WIDTH}]"
    progress_text = f" 100% {plugins} plugins cargados"
    ready_more = "  escuchando mensajes · Ctrl+C para detener"

    columns = max(len(ART[0]), *map(len, subtitle), len(progress + progress_text), len(ready_more))
    rows = 1 + len(ART) + len(subtitle) + 1 + 1 + 2  # blanco, logo, versiones, blanco, progreso, activo (2 líneas)
    width = int(columns * cell) + 2 * PAD
    height = BAR_H + PAD + rows * line + PAD
    width += width % 2  # el vídeo necesita medidas pares
    height += height % 2
    image = Image.new("RGB", (width, height), WINDOW)
    draw = ImageDraw.Draw(image)
    draw.rectangle([0, 0, width, BAR_H], fill=BAR)
    for i, color in enumerate(DOTS):
        cx = PAD + 12 + i * 38
        draw.ellipse([cx - 11, BAR_H // 2 - 11, cx + 11, BAR_H // 2 + 11], fill=color)
    draw.text((width // 2, BAR_H // 2), "python -m kitdev", font=font, fill=DIM, anchor="mm")

    x0, y = PAD, BAR_H + PAD + line  # una línea en blanco antes del logo
    for text, index in zip(ART, COLORS):
        draw.text((x0, y), text, font=font, fill=_xterm(index))
        y += line
    for text in subtitle:
        draw.text((x0, y), text, font=font, fill=DIM)
        y += line
    y += line
    draw.text((x0, y), progress, font=font, fill=BAR_BLUE)
    box = (int(x0 + cell), int(y), int(x0 + cell * (1 + BAR_WIDTH)) - 1, int(y + line) - 1)
    draw.text((x0 + len(progress) * cell, y), progress_text, font=font, fill=FG)
    y += line
    draw.text((x0, y), "●", font=font, fill=GREEN)
    draw.text((x0 + 2 * cell, y), "KitDev activo", font=font, fill=FG)
    y += line
    draw.text((x0, y), ready_more, font=font, fill=FG)
    return image, box


def render_console(version, kurigram, python, plugins):
    """PNG (bytes) de la consola de KitDev ya activo, con la barra llena."""
    image, box = _scene(version, kurigram, python, plugins)
    ImageDraw.Draw(image).rectangle(box, fill=BAR_BLUE)
    out = io.BytesIO()
    image.save(out, "PNG", optimize=True)
    return out.getvalue()


# ---------- animación de la barra ----------

TRACK = (14, 62, 88)  # fondo de la barra mientras se llena
HIGHLIGHT = (205, 242, 255)  # color del destello
SHADES = 10  # tonos entre el azul de la barra y el destello
FILL_FRAMES = 28
FILL_MS = 50
HOLD_MS = 700  # pausa con la barra ya llena antes del primer destello
SWEEP_FRAMES = 30
SWEEP_MS = 50
PAUSE_MS = 650  # barra quieta entre un destello y el siguiente
SWEEPS = 7  # destellos por vuelta (la animación se repite al terminar)
BAND = 56  # semiancho del destello, en píxeles
FPS = 20


def _lerp(a, b, k):
    return tuple(round(x + (y - x) * k) for x, y in zip(a, b))


def _bar_colors():
    """Colores de la barra: el índice 0 es el fondo vacío y del 1 en adelante, del azul al destello."""
    return [TRACK, *(_lerp(BAR_BLUE, HIGHLIGHT, k / (SHADES - 1)) for k in range(SHADES))]


def _timeline(width):
    """[(columnas, milisegundos)]: `columnas` tiene, por cada columna de la barra, un índice de `_bar_colors`."""
    full = [1] * width
    frames = []
    for n in range(FILL_FRAMES):  # 1) se llena
        k = (n + 1) / FILL_FRAMES
        filled = round(width * (1 - (1 - k) ** 2))  # arranca rápido y frena al llegar
        frames.append(([1] * filled + [0] * (width - filled), FILL_MS))
    frames.append((full, HOLD_MS))  # 2) llena, quieta un momento
    span = width + 2 * BAND
    for _ in range(SWEEPS):  # 3) destellos de izquierda a derecha, con pausas
        for n in range(SWEEP_FRAMES):
            center = -BAND + span * (n + 1) / SWEEP_FRAMES
            columns = []
            for x in range(width):
                d = abs(x - center) / BAND
                columns.append(1 + round((1 - d) ** 1.6 * (SHADES - 1)) if d < 1 else 1)
            frames.append((columns, SWEEP_MS))
        frames.append((full, PAUSE_MS))
    return frames


def _runs(columns):
    """Tramos de columnas contiguas con el mismo color: [(inicio, fin_incluido, índice)]."""
    runs, start = [], 0
    for i in range(1, len(columns) + 1):
        if i == len(columns) or columns[i] != columns[start]:
            runs.append((start, i - 1, columns[start]))
            start = i
    return runs


def render_console_gif(version, kurigram, python, plugins):
    """GIF (bytes): solo la barra se mueve; el resto de la consola queda quieto."""
    image, (bx0, by0, bx1, by1) = _scene(version, kurigram, python, plugins)
    bar = _bar_colors()
    # Paleta de 256 colores: los de la imagen + los de la barra (reservados) + los que la reducción apagaría
    reserved = [*bar, *DOTS, GREEN, FG, DIM, BAR_BLUE]
    free = 256 - len(reserved)
    palette_image = image.quantize(colors=free, method=Image.Quantize.MEDIANCUT, dither=Image.Dither.NONE)
    palette = (palette_image.getpalette() or [])[: 3 * free]
    palette += [0] * (3 * free - len(palette))
    for color in reserved:
        palette += list(color)
    palette_image.putpalette(palette)
    base = image.quantize(palette=palette_image, dither=Image.Dither.NONE)  # colores planos: sin ruido de tramado
    index = [free + i for i in range(len(bar))]

    frames, durations = [], []
    for columns, ms in _timeline(bx1 - bx0 + 1):
        frame = base.copy()
        draw = ImageDraw.Draw(frame)
        for a, b, color in _runs(columns):
            draw.rectangle([bx0 + a, by0, bx0 + b, by1], fill=index[color])
        frames.append(frame)
        durations.append(ms)
    out = io.BytesIO()
    frames[0].save(out, format="GIF", save_all=True, append_images=frames[1:], duration=durations, loop=0, optimize=False)
    return out.getvalue()


def render_console_mp4(version, kurigram, python, plugins):
    """MP4 H.264 (bytes), sin sonido: lo mismo que el GIF pero con todos los colores. Necesita ffmpeg."""
    ffmpeg = shutil.which("ffmpeg")
    if not ffmpeg:
        raise RuntimeError("ffmpeg no está instalado")
    image, (bx0, by0, bx1, by1) = _scene(version, kurigram, python, plugins)
    bar = _bar_colors()
    CACHE_DIR.mkdir(parents=True, exist_ok=True)
    target = CACHE_DIR / "consola-render.mp4.tmp"
    command = [
        ffmpeg, "-y", "-v", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{image.width}x{image.height}",
        "-r", str(FPS), "-i", "-", "-an", "-c:v", "libx264", "-preset", "medium", "-crf", "14", "-tune", "animation",
        "-profile:v", "high", "-pix_fmt", "yuv420p", "-movflags", "+faststart", "-f", "mp4", str(target),
    ]
    proc = subprocess.Popen(command, stdin=subprocess.PIPE, stderr=subprocess.PIPE)
    try:
        for columns, ms in _timeline(bx1 - bx0 + 1):
            frame = image.copy()
            draw = ImageDraw.Draw(frame)
            for a, b, color in _runs(columns):
                draw.rectangle([bx0 + a, by0, bx0 + b, by1], fill=bar[color])
            data = frame.tobytes()
            for _ in range(max(1, round(ms * FPS / 1000))):  # el vídeo va a velocidad fija: se repiten los cuadros
                proc.stdin.write(data)
        proc.stdin.close()
        error = proc.stderr.read().decode(errors="replace").strip()
        if proc.wait(timeout=180) != 0:
            raise RuntimeError(f"ffmpeg falló: {error[-300:]}")
        return target.read_bytes()
    except BrokenPipeError:
        raise RuntimeError(f"ffmpeg se cerró: {proc.stderr.read().decode(errors='replace').strip()[-300:]}") from None
    finally:
        if proc.poll() is None:
            proc.kill()
        target.unlink(missing_ok=True)


# ---------- caché ----------


def _valid(path, kind):
    try:
        head = path.read_bytes()[:12]
    except OSError:
        return False
    return head[:6] == b"GIF89a" if kind == "gif" else head[4:8] == b"ftyp"


def get_animations(version, kurigram, python, plugins):
    """[(nombre, bytes)] de mejor a peor: MP4 (si hay ffmpeg) y GIF.

    Se guardan en data/cache y se reutilizan mientras no cambien las versiones, los plugins ni el dibujo.
    """
    args = (version, kurigram, python, plugins)
    key = hashlib.sha1("|".join([RENDER, *map(str, args)]).encode()).hexdigest()[:12]
    CACHE_DIR.mkdir(parents=True, exist_ok=True)
    for old in CACHE_DIR.glob("consola-*"):  # lo de versiones anteriores ya no sirve
        if key not in old.name:
            old.unlink(missing_ok=True)
    result = []
    for kind, render in (("mp4", render_console_mp4), ("gif", render_console_gif)):
        path = CACHE_DIR / f"consola-{key}.{kind}"
        if not _valid(path, kind):
            if kind == "mp4" and not ffm.working():
                ffm.warn_once(" Se usa el GIF de la consola.")  # si no hay ffmpeg, calla; si está roto, lo explica una vez
                continue
            try:
                data = render(*args)
            except Exception as e:
                log.warning("No se pudo dibujar la animación %s de la consola: %s", kind.upper(), e)
                continue
            temp = path.with_suffix(f".{kind}.tmp")
            temp.write_bytes(data)
            temp.replace(path)  # así nunca queda un archivo a medias en la caché
        result.append((f"kitdev-consola.{kind}", path.read_bytes()))
    return result
