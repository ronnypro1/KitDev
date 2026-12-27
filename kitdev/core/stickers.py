# kitdev/core/stickers.py

"""Conversiones de stickers: imagen -> WEBP, video -> WEBM, animados (TGS) y paquetes."""

import asyncio
import gzip
import json
import os
import random
import importlib.util
import sys
import tempfile
from pathlib import Path

from kitdev.core import ffmpeg as ffm

SIZE = 512  # lado de un sticker
EMOJI_SIZE = 100  # lado de un emoji personalizado
MAX_EMOJI = 128 * 1024
TINY_RATIO = 0.33  # tamaño del contenido de un sticker "tiny" respecto al lienzo
MAX_STATIC = 512 * 1024  # bytes
MAX_VIDEO = 256 * 1024
MAX_TGS = 64 * 1024
MAX_IMAGE_PIXELS = 16_000_000
MAX_IMAGE_INPUT = 32 * 1024 * 1024
STATIC_FORMATS = ["PNG", "JPEG", "WEBP", "GIF"]
VIDEO_SECONDS = 3
_conversion_slots = asyncio.Semaphore(2)

MIME = {"static": "image/webp", "animated": "application/x-tgsticker", "video": "video/webm"}
EXT = {"static": ".webp", "animated": ".tgs", "video": ".webm"}


class StickerError(Exception):
    """No se pudo preparar el sticker. El mensaje es una clave corta para el usuario."""


def has_ffmpeg():
    return ffm.working()


def new_workdir():
    return tempfile.TemporaryDirectory(prefix="kitdev_stk_")


# ---------- imágenes (WEBP) ----------


def static_webp(src, dst, tiny=False, size=SIZE, limit=MAX_STATIC, square=False):
    """Imagen -> sticker WEBP de 512 px (o 512x512 con la imagen pequeña en el centro si tiny).

    Con square=True el lienzo es siempre cuadrado (los emojis son de 100x100 exactos)."""
    try:
        from PIL import Image
    except ImportError as e:
        raise StickerError("no_pillow") from e
    try:
        if os.path.getsize(src) > MAX_IMAGE_INPUT:
            raise ValueError("Image too large")
        with Image.open(src, formats=STATIC_FORMATS) as source:
            if source.width * source.height > MAX_IMAGE_PIXELS:
                raise ValueError("Too many pixels")
            source.seek(0)
            image = source.convert("RGBA")
    except Exception as e:
        raise StickerError("bad_image") from e
    width, height = image.size
    target = round(size * TINY_RATIO) if tiny else size
    scale = target / max(width, height)
    image = image.resize((max(1, round(width * scale)), max(1, round(height * scale))), Image.LANCZOS)
    if tiny or square:
        canvas = Image.new("RGBA", (size, size), (0, 0, 0, 0))
        canvas.paste(image, ((size - image.width) // 2, (size - image.height) // 2), image)
        image = canvas
    for quality in (95, 85, 70, 55, 40):
        image.save(dst, "WEBP", quality=quality, method=4)
        if os.path.getsize(dst) <= limit:
            return
    raise StickerError("too_big")


def webp_to_png(src, dst):
    """Sticker WEBP -> PNG (conserva la transparencia)."""
    try:
        from PIL import Image
    except ImportError as e:
        raise StickerError("no_pillow") from e
    try:
        if os.path.getsize(src) > MAX_IMAGE_INPUT:
            raise ValueError("Image too large")
        with Image.open(src, formats=["WEBP"]) as source:
            if source.width * source.height > MAX_IMAGE_PIXELS:
                raise ValueError("Too many pixels")
            source.seek(0)
            source.convert("RGBA").save(dst, "PNG")
    except Exception as e:
        raise StickerError("bad_image") from e


# ---------- video (WEBM) ----------


async def video_webm(src, dst, tiny=False):
    """Video/GIF -> sticker WEBM (VP9, 3 s, 30 fps, sin audio, máx. 256 KB)."""
    if not await asyncio.to_thread(has_ffmpeg):
        raise StickerError(await asyncio.to_thread(ffm.error_code))
    if tiny:
        box = round(SIZE * TINY_RATIO)
        vf = (
            f"fps=30,scale={box}:{box}:force_original_aspect_ratio=decrease,format=yuva420p,"
            f"pad={SIZE}:{SIZE}:(ow-iw)/2:(oh-ih)/2:color=black@0"
        )
    else:
        vf = f"fps=30,scale={SIZE}:{SIZE}:force_original_aspect_ratio=decrease,format=yuva420p"
    last_error = ""
    for bitrate in (450, 300, 180, 100):
        code, err = await _run(
            "ffmpeg", "-y", "-v", "error", "-i", str(src), "-t", str(VIDEO_SECONDS), "-an",
            "-vf", vf, "-c:v", "libvpx-vp9", "-pix_fmt", "yuva420p", "-b:v", f"{bitrate}k",
            "-auto-alt-ref", "0", "-deadline", "good", "-cpu-used", "4", str(dst),
        )
        if code != 0:
            last_error = err or "ffmpeg"
            continue
        if os.path.getsize(dst) <= MAX_VIDEO:
            return
    raise StickerError("ffmpeg:" + last_error if last_error else "too_big")


# ---------- animados (TGS = Lottie comprimido) ----------


def read_tgs(path):
    try:
        if os.path.getsize(path) > 1024 * 1024:
            raise ValueError("TGS input too large")
        with gzip.open(path, "rb") as f:
            raw = f.read(4 * 1024 * 1024 + 1)
        if len(raw) > 4 * 1024 * 1024:
            raise ValueError("TGS data too large")
        data = json.loads(raw)
    except Exception as e:
        raise StickerError("bad_tgs") from e
    if not isinstance(data, dict) or not isinstance(data.get("layers"), list):
        raise StickerError("bad_tgs")
    return data


def write_tgs(data, path):
    raw = json.dumps(data, separators=(",", ":")).encode()
    packed = gzip.compress(raw, compresslevel=9)
    if len(packed) > MAX_TGS:
        raise StickerError("too_big")
    Path(path).write_bytes(packed)


def lottie_tiny(data, ratio=TINY_RATIO):
    """Encoge la animación entera: una capa nula en el centro hace de "padre" de todas las demás."""
    layers = data["layers"]
    if not layers:
        raise StickerError("bad_tgs")
    width, height = data.get("w", SIZE), data.get("h", SIZE)
    ind = max([layer.get("ind", 0) for layer in layers] + [0]) + 1
    null = {
        "ddd": 0, "ind": ind, "ty": 3, "nm": "KitDev tiny", "sr": 1,
        "ks": {
            "o": {"a": 0, "k": 0},
            "r": {"a": 0, "k": 0},
            "p": {"a": 0, "k": [width / 2, height / 2, 0]},
            "a": {"a": 0, "k": [width / 2, height / 2, 0]},
            "s": {"a": 0, "k": [ratio * 100, ratio * 100, 100]},
        },
        "ao": 0, "ip": data.get("ip", 0), "op": data.get("op", 60), "st": 0, "bm": 0,
    }
    for layer in layers:
        if "parent" not in layer:
            layer["parent"] = ind
    layers.append(null)
    return data


def _is_numbers(value):
    return isinstance(value, list) and value and all(isinstance(x, (int, float)) and not isinstance(x, bool) for x in value)


def lottie_destroy(data, rng=None, strength=1.0):
    """Desordena los valores de los fotogramas clave: la animación queda "rota" pero sigue siendo válida."""
    rng = rng or random.Random()
    changed = [0]

    def jitter(values, spread):
        for i, v in enumerate(values):
            values[i] = round(v * rng.uniform(1 - spread, 1 + spread), 3)
        changed[0] += 1

    def walk(node):
        if isinstance(node, dict):
            if "t" in node and isinstance(node.get("t"), (int, float)):  # fotograma clave
                for key in ("s", "e"):
                    if _is_numbers(node.get(key)):
                        jitter(node[key], 0.7 * strength)
            elif node.get("a") == 0 and _is_numbers(node.get("k")) and len(node["k"]) <= 3:  # valor fijo
                jitter(node["k"], 0.25 * strength)
            for value in node.values():
                walk(value)
        elif isinstance(node, list):
            for item in node:
                walk(item)

    walk(data)
    if not changed[0]:
        raise StickerError("nothing_to_destroy")
    return data


# ---------- a GIF ----------


def has_lottie():
    return importlib.util.find_spec("lottie") is not None and importlib.util.find_spec("cairosvg") is not None


async def _run(*args, timeout=90):
    async with _conversion_slots:
        proc = await asyncio.create_subprocess_exec(
            *args, stdout=asyncio.subprocess.DEVNULL, stderr=asyncio.subprocess.PIPE
        )
        try:
            _, err = await asyncio.wait_for(proc.communicate(), timeout)
        except (asyncio.TimeoutError, asyncio.CancelledError) as exc:
            if proc.returncode is None:
                try:
                    proc.kill()
                except ProcessLookupError:
                    pass
            await proc.communicate()
            if isinstance(exc, asyncio.CancelledError):
                raise
            raise StickerError("timeout") from None
        lines = err.decode(errors="replace").strip().splitlines()
        return proc.returncode, (lines[-1][:150] if lines else "")


async def video_to_gif(src, dst):
    """Sticker de video (WEBM) -> GIF, con transparencia."""
    if not await asyncio.to_thread(has_ffmpeg):
        raise StickerError(await asyncio.to_thread(ffm.error_code))
    vf = (
        "fps=20,scale=512:-1:flags=lanczos,split[a][b];[a]palettegen=reserve_transparent=1[p];"
        "[b][p]paletteuse=alpha_threshold=128"
    )
    # El decodificador por defecto de VP9 descarta la transparencia: se prueba primero libvpx
    for decoder in (["-c:v", "libvpx-vp9"], []):
        code, err = await _run("ffmpeg", "-y", "-v", "error", *decoder, "-i", str(src), "-vf", vf, "-loop", "0", str(dst))
        if code == 0 and os.path.exists(dst):
            return
    raise StickerError("ffmpeg:" + err)


async def tgs_to_gif(src, dst):
    """Sticker animado (TGS) -> GIF. Necesita los paquetes lottie y cairosvg."""
    if not has_lottie():
        raise StickerError("no_lottie")
    script = (
        "import sys\n"
        "from lottie.importers.core import import_tgs\n"
        "from lottie.exporters.gif import export_gif\n"
        "export_gif(import_tgs(sys.argv[1]), sys.argv[2])\n"
    )
    code, err = await _run(sys.executable, "-c", script, str(src), str(dst), timeout=120)
    if code != 0 or not os.path.exists(dst):
        raise StickerError("lottie:" + err)
