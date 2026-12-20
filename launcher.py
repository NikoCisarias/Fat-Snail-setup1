# -*- coding: utf-8 -*-
"""
Launcher con actualizaciones automáticas (GitHub Releases) - estética caracol/baba.

Cómo funciona:
  1. Consulta la última release del repo configurado en config.json.
  2. Si el tag es distinto a la versión instalada (juego/version.txt), baja el .zip.
  3. Lo descomprime en la carpeta del juego, borra los archivos que ya no existen
     en la versión nueva y guarda la versión instalada.
  4. Habilita el botón JUGAR.
"""
import datetime
import hashlib
import json
import math
import os
import queue
import random
import shutil
import subprocess
import sys
import threading
import time
import urllib.error
import urllib.request
import zipfile
import tkinter as tk
from tkinter import font as tkfont
from tkinter import messagebox

from PIL import Image, ImageChops, ImageDraw, ImageOps, ImageSequence, ImageTk

# --------------------------------------------------------------------------- #
#  Rutas y configuración
# --------------------------------------------------------------------------- #
FROZEN = getattr(sys, "frozen", False)
APP_DIR = os.path.dirname(sys.executable) if FROZEN else os.path.dirname(os.path.abspath(__file__))
RES_DIR = os.path.join(getattr(sys, "_MEIPASS", APP_DIR), "assets")

DEFAULT_CONFIG = {
    "game_name": "Mi Juego",
    "github_repo": "TU_USUARIO/mi-juego",
    "asset_name": "",          # vacío = usa el primer .zip de la release
    "game_exe": "MiJuego.exe",
    "install_folder": "juego",
    "fecha_prueba": "",        # para probar festividades, ej: "12-25" o "08-21"; vacío = fecha real
    "save_folder": "",         # carpeta de partidas en %LOCALAPPDATA%; vacío = nombre del .exe
    "close_on_play": False,    # False = el launcher se esconde mientras jugás y vuelve al cerrar el juego
    "api_url": "",             # solo para pruebas; vacío = API de GitHub
}


def load_config():
    cfg = dict(DEFAULT_CONFIG)
    path = os.path.join(APP_DIR, "config.json")
    try:
        with open(path, "r", encoding="utf-8") as f:
            cfg.update(json.load(f))
    except FileNotFoundError:
        pass
    except (ValueError, OSError):
        pass
    return cfg


CFG = load_config()
GAME_DIR = os.path.join(APP_DIR, CFG["install_folder"])
VERSION_FILE = os.path.join(GAME_DIR, "version.txt")
MANIFEST_FILE = os.path.join(GAME_DIR, ".launcher_files.json")
UA = "SnailLauncher/1.0"

# --------------------------------------------------------------------------- #
#  Paleta (sacada de tus sprites)
# --------------------------------------------------------------------------- #
BLACK = "#000000"
MOSS = "#516345"       # verde del caracol
MOSS_DARK = "#3f4e36"
PANEL = "#222a1c"      # fondo oscuro de pantano: hace resaltar al caracol
SHELL = "#392319"      # marrón del caparazón
YELLOW = "#e5ef13"     # ojos de $
TAN = "#ffdb92"        # fondo del tutorial
TAN_HI = "#ffeab8"
SLIME = "#a7c957"
SLIME_HI = "#d7ec8a"
DISABLED = "#5d6e50"


# --------------------------------------------------------------------------- #
#  Lógica de actualización (sin interfaz)
# --------------------------------------------------------------------------- #
# --------------------------------------------------------------------------- #
#  Festividades y easter eggs
# --------------------------------------------------------------------------- #
def current_date():
    forced = (os.environ.get("SNAIL_FECHA") or CFG.get("fecha_prueba") or "").strip()
    today = datetime.date.today()
    if forced:
        try:
            m, d = [int(x) for x in forced.split("-")]
            return datetime.date(today.year, m, d)
        except (ValueError, TypeError):
            pass
    return today


def easter_sunday(year):
    a, b, c = year % 19, year // 100, year % 100
    d, e = b // 4, b % 4
    f = (b + 8) // 25
    g = (b - f + 1) // 3
    h = (19 * a + b - d - g + 15) % 30
    i, k = c // 4, c % 4
    l = (32 + 2 * e + 2 * i - h - k) % 7
    m = (a + 11 * h + 22 * l) // 451
    month = (h + l - 7 * m + 114) // 31
    day = (h + l - 7 * m + 114) % 31 + 1
    return datetime.date(year, month, day)


def pixel_image(rows, pal, scale=1):
    """Arma una imagen RGBA a partir de un dibujo en texto. pal: color único o {letra: (r,g,b)}."""
    if isinstance(pal, tuple):
        pal = {"#": pal}
    w, h = max(len(r) for r in rows), len(rows)
    im = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    px = im.load()
    for y, row in enumerate(rows):
        for x, ch in enumerate(row):
            if ch in pal:
                px[x, y] = tuple(pal[ch]) + (255,)
    return im.resize((w * scale, h * scale), Image.NEAREST) if scale != 1 else im


PAL = {"k": (0, 0, 0), "r": (205, 32, 44), "w": (250, 250, 250), "g": (240, 190, 40), "p": (120, 60, 160),
       "o": (240, 140, 30), "m": (235, 110, 150), "h": (225, 40, 75), "y": (250, 230, 60), "b": (70, 150, 230),
       "n": (60, 170, 90)}

ACCESSORIES = {
    "santa": ["..kkk......", ".kwwwk.....", ".kwwwkkk...", "..kkkrrrk..", "....krrrrk.", "...krrrrrk.",
              "..krrrrrrk.", ".kwwwwwwwwk", ".kkkkkkkkkk"],
    "party": ["....k....", "...kyk...", "...kmk...", "..kmmmk..", "..kbbbk..", ".kbbbbbk.", ".kmmmmmk.", "kkkkkkkkk"],
    "crown": ["k...k...k", "kg.kgk.gk", "kgggggggk", "kgrgggbgk", "kgggggggk", "kkkkkkkkk"],
    "witch": ["......kk...", ".....kppk..", ".....kppk..", "....kppppk.", "....kppppk.", "...kppppppk",
              "...kooooook", ".kppppppppk", "kkkkkkkkkkk"],
    "heart": [".kk.kk.", "khhkhhk", "khhhhhk", ".khhhk.", "..khk..", "...k..."],
    "flower": ["..kkk..", ".kmmmk.", "kmmymmk", "kmyyymk", "kmmymmk", ".kmmmk.", "..kkk.."],
    "marigold": ["..kkk..", ".koook.", "koooyok", "kooyyok", "koooyok", ".koook.", "..kkk.."],
    "egg": ["..kk..", ".kbbk.", "kbbbbk", "kmmmmk", "kyyyyk", "kmmmmk", ".kmmk.", "..kk.."],
}

SHAPES = {
    "plus": [".#.", "###", ".#."],
    "dot": ["#"],
    "confetti": ["##", "##"],
    "strip": ["#", "#", "#"],
    "heart": [".#.#.", "#####", "#####", ".###.", "..#.."],
    "egg": [".##.", "####", "####", ".##."],
    "bat": ["#...#", "##.##", "#####", ".#.#."],
}


def detect_holiday(d):
    md = (d.month, d.day)
    e = easter_sunday(d.year)
    if (12, 15) <= md <= (12, 26):
        return dict(msg="¡Feliz Navidad!" if md in ((12, 24), (12, 25)) else "¡Ya casi es Navidad! Ho, ho, ho...",
                    acc="santa", shapes=["plus", "plus", "dot"], colors=[(255, 255, 255), (220, 235, 255)],
                    lights=[(230, 40, 50), (60, 200, 90), (250, 220, 60), (80, 150, 240)], speed=1.0,
                    clicks=["¡Feliz Navidad, caracol!", "Dicen que Papá Noel viaja en caracol.",
                            "Ho ho ho... ¿quién se comió las galletitas?", "Cada copo de nieve es único. Como tu partida."])
    if md >= (12, 27) or md <= (1, 2):
        new_year = md in ((12, 31), (1, 1), (1, 2))
        return dict(msg="¡Feliz año nuevo!" if new_year else "¡Que cierre bien el año!",
                    acc="party", shapes=["confetti", "strip", "dot"],
                    colors=[(250, 230, 60), (235, 110, 150), (70, 150, 230), (60, 200, 90), (240, 140, 30)],
                    lights=[(250, 220, 60), (255, 255, 255), (235, 110, 150)], speed=1.2,
                    clicks=["¡Salud! (con baba).", "Propósito del año: ir un poquito más rápido.", "¡Feliz año nuevo!"])
    if (1, 5) <= md <= (1, 6):
        return dict(msg="¡Feliz día de Reyes!", acc="crown", shapes=["plus"], colors=[(250, 230, 60), (240, 190, 40)],
                    lights=None, speed=0.8,
                    clicks=["Los Reyes Magos llegaron en caracol. Por eso tardaron.", "¿Dejaste los zapatos?"])
    if (2, 13) <= md <= (2, 14):
        return dict(msg="Feliz San Valentín. Los caracoles también aman.", acc="heart", shapes=["heart"],
                    colors=[(225, 40, 75), (235, 110, 150), (255, 170, 190)], lights=[(225, 40, 75), (235, 110, 150)],
                    speed=0.9, clicks=["Te quiero... despacito.", "Amor a primera baba."])
    if e - datetime.timedelta(days=2) <= d <= e + datetime.timedelta(days=1):
        return dict(msg="¡Felices Pascuas!", acc="egg", shapes=["egg"],
                    colors=[(235, 110, 150), (70, 150, 230), (250, 230, 60), (100, 210, 120)], lights=None, speed=0.9,
                    clicks=["¿Encontraste todos los huevos?", "Un caracol conejo... mmm no."])
    if md == (9, 21):
        return dict(msg="¡Feliz primavera!", acc="flower", shapes=["plus", "dot"],
                    colors=[(235, 110, 150), (255, 255, 255), (250, 230, 60)], lights=None, speed=0.8,
                    clicks=["Con tanta lluvia florecieron las hojitas.", "¡Feliz día de la primavera!"])
    if (10, 28) <= md <= (10, 31):
        return dict(msg="¡Feliz Halloween! Buuu...", acc="witch", shapes=["bat", "dot"],
                    colors=[(155, 89, 182), (255, 140, 26)], lights=[(255, 140, 26), (155, 89, 182)], speed=1.0,
                    clicks=["¿Dulce o baba?", "Un caracol embrujado. Qué miedo... lento.", "Buuu."])
    if (11, 1) <= md <= (11, 2):
        return dict(msg="Día de Muertos: un recuerdo para quienes ya no están.", acc="marigold",
                    shapes=["plus"], colors=[(240, 140, 30), (250, 200, 60)], lights=None, speed=0.7,
                    clicks=["Flores de cempasúchil para el camino.", "Hoy se recuerda con cariño."])
    return None


TODAY = None
HOLIDAY = None
RAISIN_DAY = False
RAISIN_INFO = dict(msg="¡Hoy es el Día de la Pasa!",
                   clicks=["Soy una pasa. Una pasa feliz.", "Hoy todo es pasa.", "Ayer era un caracol. ¿O no?",
                           "¿Uva? No, no me recuerdo."])


MUSIC_BY_ACC = {      # canción según la festividad; el resto de los días suena music.mp3
    "santa": "music_holiday.mp3", "party": "music_holiday.mp3", "crown": "music_holiday.mp3",
    "witch": "music_halloween.mp3", "marigold": "music_halloween.mp3",
}


def music_path():
    name = "music.mp3"
    if HOLIDAY and not RAISIN_DAY:
        name = MUSIC_BY_ACC.get(HOLIDAY["acc"], name)
    path = os.path.join(RES_DIR, name)
    return path if os.path.exists(path) else os.path.join(RES_DIR, "music.mp3")


def init_festive():
    global TODAY, HOLIDAY, RAISIN_DAY
    TODAY = current_date()
    RAISIN_DAY = (TODAY.month, TODAY.day) == (8, 21)
    HOLIDAY = None if RAISIN_DAY else detect_holiday(TODAY)


# ---- 21 de agosto: todo es una pasa ----
RAISIN_BODY = (75, 42, 58, 255)
RAISIN_WRINKLE = (44, 22, 38, 255)
RAISIN_LIGHT = (112, 70, 92, 255)


def draw_raisin(size, bbox, kind="idle", frame=0, face=True):
    im = Image.new("RGBA", size, (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    x0, y0, x1, y1 = bbox
    d.ellipse((x0, y0, x1, y1), fill=RAISIN_BODY, outline=(0, 0, 0, 255))
    cx, cy, rx, ry = (x0 + x1) / 2.0, (y0 + y1) / 2.0, (x1 - x0) / 2.0, (y1 - y0) / 2.0
    rng = random.Random(11)
    n = tries = 0
    while n < 9 and tries < 300:
        tries += 1
        px, py = rng.uniform(x0 + 2, x1 - 2), rng.uniform(y0 + 2, y1 - 2)
        if ((px - cx) / rx) ** 2 + ((py - cy) / ry) ** 2 > 0.7:
            continue
        dx, dy = rng.choice([(1, 1), (1, -1), (1, 0), (0, 1)])
        ln = rng.randint(2, 4)
        d.line((px, py, px + dx * ln, py + dy * ln), fill=RAISIN_WRINKLE)
        n += 1
    d.point([(int(cx - rx * 0.5), int(cy - ry * 0.5)), (int(cx - rx * 0.5) + 1, int(cy - ry * 0.5)),
             (int(cx - rx * 0.4), int(cy - ry * 0.6))], fill=RAISIN_LIGHT)
    d.rectangle((int(cx) + 1, y0 - 2, int(cx) + 2, y0), fill=(107, 90, 46, 255))
    if not face:
        return im
    ew = max(1, int(rx / 4.5))
    eh = ew + 1
    ey = int(cy - ry * 0.15)
    off = int(rx * 0.42)
    black, white, yellow = (0, 0, 0, 255), (250, 250, 250, 255), (229, 239, 19, 255)
    for sx in (-1, 1):
        ex = int(cx + sx * off) - ew // 2
        if kind == "reward":      # ojos de $
            d.line((ex - 1, ey + eh // 2, ex + ew, ey + eh // 2), fill=yellow)
            d.line((ex + ew // 2, ey - 1, ex + ew // 2, ey + eh), fill=yellow)
        elif kind == "hide":
            d.line((ex, ey + eh // 2, ex + ew, ey + eh // 2), fill=black)
        else:
            d.rectangle((ex, ey, ex + ew - 1, ey + eh - 1), fill=white)
            d.point((ex + ew - 1, ey + eh - 1), fill=black)
            if kind == "sad":
                d.point((ex, ey + eh + frame % 2), fill=(90, 190, 245, 255))
    my, ci = int(cy + ry * 0.38), int(cx)
    if kind == "eat":
        d.ellipse((ci - 3, my - 2, ci + 3, my + 2 + frame % 2), fill=black)
        d.point([(ci + 6, my + 3 + frame), (ci - 7, my + 4)], fill=RAISIN_LIGHT)
    elif kind == "sad":
        d.line((ci - 2, my, ci + 2, my), fill=black)
        d.point([(ci - 3, my + 1), (ci + 3, my + 1)], fill=black)
    elif kind != "hide":
        d.line((ci - 2, my, ci + 2, my), fill=black)
        d.point([(ci - 3, my - 1), (ci + 3, my - 1)], fill=black)
    return im


_PASA = {}


def load_pasa():
    """Si existe pasa.png (junto al launcher o en assets), se usa en lugar del pixel art de la pasa."""
    if "img" in _PASA:
        return _PASA["img"]
    img = None
    for base in (APP_DIR, RES_DIR):
        path = os.path.join(base, "pasa.png")
        if os.path.exists(path):
            try:
                im = Image.open(path).convert("RGBA")
                if im.split()[3].getextrema()[0] == 255:      # sin transparencia: sacamos el fondo blanco
                    r, g, b, _a = im.split()
                    darkest = ImageChops.darker(ImageChops.darker(r, g), b)
                    im.putalpha(darkest.point(lambda v: 0 if v > 235 else 255))
                box = im.getbbox()
                img = im.crop(box) if box else None
            except (OSError, ValueError):
                img = None
            break
    _PASA["img"] = img
    return img


def pasa_frame(img, box_w, box_h, size, angle=0, dy=0, sx=1.0, sy=1.0):
    w, h = img.size
    k = min(box_w / float(w), box_h / float(h))
    t = img.resize((max(1, int(w * k * sx)), max(1, int(h * k * sy))), Image.LANCZOS)
    if angle:
        t = t.rotate(angle, resample=Image.BICUBIC, expand=True)
    canvas = Image.new("RGBA", size, (0, 0, 0, 0))
    canvas.paste(t, ((size[0] - t.width) // 2, size[1] - t.height - 2 + dy), t)
    return canvas


PASA_LAYOUTS = {
    "idle": [(0, 0, 1, 1), (0, -3, 1, 1.02)],
    "walk": [(-5, 0, 1, 1), (0, -4, 1, 1), (5, 0, 1, 1)],
    "eat": [(0, 0, 1.05, .95), (0, 0, .97, 1.03)],
    "sad": [(0, 2, 1, .97), (0, 3, 1, .95)],
    "reward": [(0, -6, 1, 1), (0, 0, 1.05, .95)],
    "hide": [(0, 0, .6, .6), (0, 0, .6, .6)],
}


def make_raisin_frames(kind):
    pasa = load_pasa()
    if pasa is not None:
        return [pasa_frame(pasa, 112, 104, (128, 128), a, dy, sx, sy) for a, dy, sx, sy in PASA_LAYOUTS[kind]]
    base = (5, 8, 27, 28)
    layouts = {
        "idle": [(0, 0, 0, 0), (0, 1, 0, 0)],
        "walk": [(0, 0, 0, 0), (-1, 1, 0, 0), (1, 1, 1, 0)],
        "eat": [(0, 0, 0, 0), (0, 1, 0, 0)],
        "sad": [(0, 1, 0, 0), (0, 2, 0, 0)],
        "reward": [(0, 0, 0, 0), (0, -1, 0, 0)],
        "hide": [(0, 0, 0, 0), (0, 0, 0, 0)],
    }
    out = []
    for i, (ox, oy, ex, ey) in enumerate(layouts[kind]):
        x0, y0, x1, y1 = base
        bbox = (x0 + ox, y0 + oy, x1 + ox + ex, y1 + ey)
        if kind == "hide":
            bbox = (9, 17, 23, 28)
        img = draw_raisin((32, 32), bbox, kind, i)
        out.append(img.resize((64, 64), Image.NEAREST))
    return out


def make_raisin_coin():
    pasa = load_pasa()
    if pasa is not None:
        return [pasa_frame(pasa, 14, 24, (16, 32), dy=oy) for oy in (0, 1, 0)]
    out = []
    for oy in (0, 1, 0):
        out.append(draw_raisin((16, 32), (2, 10 + oy, 13, 25 + oy), "idle", 0, face=False))
    return out


def make_raisin_banner():
    pasa = load_pasa()
    if pasa is not None:
        bg = Image.new("RGBA", (800, 200), (0, 0, 0, 255))
        big = pasa_frame(pasa, 190, 190, (192, 192))
        bg.paste(big, (304, 4), big)
        small = pasa_frame(pasa, 62, 62, (64, 64))
        for pos in ((50, 110), (150, 30), (230, 125), (560, 20), (640, 115), (720, 40)):
            bg.paste(small, pos, small)
        return bg
    bg = Image.new("RGBA", (800, 200), (0, 0, 0, 255))
    big = draw_raisin((32, 32), (5, 8, 27, 28), "reward").resize((192, 192), Image.NEAREST)
    bg.paste(big, (304, 4), big)
    small = draw_raisin((32, 32), (5, 8, 27, 28), "idle").resize((64, 64), Image.NEAREST)
    for pos in ((50, 110), (150, 30), (230, 125), (560, 20), (640, 115), (720, 40)):
        bg.paste(small, pos, small)
    return bg


_REF = {}


def head_anchor(rgba):
    a = rgba.split()[3]
    w, h = rgba.size
    top = next((y for y in range(h) if a.crop((0, y, w, y + 1)).getbbox()), None)
    if top is None:
        return None
    xs = [x for y in range(top, min(top + 4, h)) for x in range(w) if a.getpixel((x, y)) > 0]
    return top, sum(xs) / float(len(xs))


def put_accessory(rgba, acc):
    """Pega el accesorio sobre la oreja izquierda del gato-caracol, siguiendo el movimiento de la cabeza."""
    if "ref" not in _REF:
        ref = Image.open(os.path.join(RES_DIR, "caracol_quieto.gif")).convert("RGBA")
        _REF["ref"] = head_anchor(ImageOps.mirror(ref))
    cur = head_anchor(rgba)
    if cur is None or cur[0] > 10:        # sin cabeza visible (escondido)
        return rgba
    dy = cur[0] - _REF["ref"][0]
    dx = int(round(cur[1] - _REF["ref"][1]))
    out = rgba.copy()
    out.paste(acc, (28 + dx - acc.width // 2, 14 + dy - acc.height + 1), acc)
    return out


# --------------------------------------------------------------------------- #
#  Lógica de actualización (sin interfaz)
# --------------------------------------------------------------------------- #
class UpdateError(Exception):
    pass


class OfflineError(UpdateError):
    pass


def read_installed_version():
    try:
        with open(VERSION_FILE, "r", encoding="utf-8") as f:
            return f.read().strip()
    except OSError:
        return ""


def game_exe_path():
    """Usa game_exe de config.json; si está vacío o no existe, busca el único .exe de la carpeta."""
    name = (CFG.get("game_exe") or "").strip()
    if name and os.path.exists(os.path.join(GAME_DIR, name)):
        return os.path.join(GAME_DIR, name)
    try:
        exes = [f for f in os.listdir(GAME_DIR)
                if f.lower().endswith(".exe") and not f.lower().startswith(("unins", "crash", "vc_redist"))]
    except OSError:
        exes = []
    if len(exes) == 1:
        return os.path.join(GAME_DIR, exes[0])
    return os.path.join(GAME_DIR, name or "Juego.exe")


def save_dir():
    """Carpeta donde GameMaker guarda las partidas: %LOCALAPPDATA%\\<nombre>. None si el nombre no es seguro."""
    name = (CFG.get("save_folder") or "").strip()
    if not name:
        name = os.path.splitext(os.path.basename(game_exe_path()))[0]
    if not name or name in (".", "..") or any(ch in name for ch in '\\/:*?"<>|'):
        return None
    base = os.environ.get("LOCALAPPDATA") or os.path.join(os.path.expanduser("~"), "AppData", "Local")
    return os.path.join(base, name)


def http_get_json(url):
    req = urllib.request.Request(
        url, headers={"User-Agent": UA, "Accept": "application/vnd.github+json"}
    )
    try:
        with urllib.request.urlopen(req, timeout=15) as r:
            return json.loads(r.read().decode("utf-8"))
    except urllib.error.HTTPError as e:
        if e.code == 404:
            raise UpdateError("No encontré ninguna versión publicada. Revisá github_repo en config.json.")
        if e.code in (403, 429):
            raise UpdateError("GitHub pidió esperar un rato (demasiadas consultas). Probá en unos minutos.")
        raise UpdateError("El servidor respondió con un error (%s)." % e.code)
    except (urllib.error.URLError, OSError):
        raise OfflineError("Sin conexión")
    except ValueError:
        raise UpdateError("Respuesta inválida del servidor.")


def fetch_latest():
    url = CFG.get("api_url") or "https://api.github.com/repos/%s/releases/latest" % CFG["github_repo"]
    data = http_get_json(url)
    wanted = (CFG.get("asset_name") or "").strip()
    asset = None
    for a in data.get("assets") or []:
        if (wanted and a["name"] == wanted) or (not wanted and a["name"].lower().endswith(".zip")):
            asset = a
            break
    if not asset:
        raise UpdateError("La release no tiene ningún archivo .zip adjunto.")
    digest = asset.get("digest") or ""
    return {
        "tag": data["tag_name"],
        "url": asset["browser_download_url"],
        "size": int(asset.get("size") or 0),
        "sha256": digest.split(":", 1)[1] if digest.startswith("sha256:") else None,
    }


def sha256_of(path, on_progress=None):
    h = hashlib.sha256()
    total = os.path.getsize(path) or 1
    done = 0
    with open(path, "rb") as f:
        while True:
            chunk = f.read(1024 * 1024)
            if not chunk:
                break
            h.update(chunk)
            done += len(chunk)
            if on_progress:
                on_progress(done / total)
    return h.hexdigest()


def download(url, dest, size, sha256, on_progress, on_verify):
    """Descarga con reanudación (.part). on_progress(bytes, total, bytes_por_seg)."""
    part = dest + ".part"
    have = os.path.getsize(part) if os.path.exists(part) else 0
    if size and have > size:
        os.remove(part)
        have = 0
    total = size
    if not (size and have == size):
        headers = {"User-Agent": UA}
        if have:
            headers["Range"] = "bytes=%d-" % have
        req = urllib.request.Request(url, headers=headers)
        try:
            with urllib.request.urlopen(req, timeout=20) as r:
                if have and r.status != 206:
                    have = 0
                total = size or (have + int(r.headers.get("Content-Length") or 0))
                t0, base, last = time.time(), have, 0.0
                with open(part, "ab" if have else "wb") as f:
                    while True:
                        chunk = r.read(64 * 1024)
                        if not chunk:
                            break
                        f.write(chunk)
                        have += len(chunk)
                        now = time.time()
                        if now - last > 0.1:
                            on_progress(have, total, (have - base) / max(now - t0, 0.001))
                            last = now
        except urllib.error.HTTPError as e:
            if e.code == 416 and os.path.exists(part):
                os.remove(part)
            raise UpdateError("No pude bajar el archivo (error %s). Probá de nuevo." % e.code)
        except (urllib.error.URLError, OSError):
            raise UpdateError("Se cortó la descarga. Tocá REINTENTAR y sigue donde quedó.")
        if size and have != size:
            raise UpdateError("La descarga quedó incompleta. Tocá REINTENTAR y sigue donde quedó.")
    on_progress(have, total or have, 0)
    if sha256:
        on_verify()
        if sha256_of(part).lower() != sha256.lower():
            os.remove(part)
            raise UpdateError("El archivo bajado está dañado. Tocá REINTENTAR para bajarlo de nuevo.")
    os.replace(part, dest)


def read_manifest():
    try:
        with open(MANIFEST_FILE, "r", encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError):
        return []


def install(zip_path, on_progress):
    """Descomprime encima del juego y limpia archivos que ya no existen."""
    os.makedirs(GAME_DIR, exist_ok=True)
    root = os.path.abspath(GAME_DIR)
    try:
        z = zipfile.ZipFile(zip_path)
    except zipfile.BadZipFile:
        os.remove(zip_path)
        raise UpdateError("El .zip está dañado. Tocá REINTENTAR para bajarlo de nuevo.")
    with z:
        members = [m for m in z.infolist() if not m.is_dir()]
        names = [m.filename.replace("\\", "/") for m in members]
        tops = {n.split("/")[0] for n in names}
        prefix = ""
        if len(tops) == 1 and all("/" in n for n in names):
            prefix = tops.pop() + "/"   # el zip trae todo dentro de una carpeta: la quitamos
        total = sum(m.file_size for m in members) or 1
        done = 0
        new_files = []
        for m, name in zip(members, names):
            rel = name[len(prefix):]
            if not rel:
                continue
            target = os.path.abspath(os.path.join(GAME_DIR, rel))
            if not target.startswith(root + os.sep):
                raise UpdateError("El .zip tiene rutas inseguras.")
            os.makedirs(os.path.dirname(target), exist_ok=True)
            tmp = target + ".new"
            with z.open(m) as src, open(tmp, "wb") as dst:
                while True:
                    chunk = src.read(256 * 1024)
                    if not chunk:
                        break
                    dst.write(chunk)
                    done += len(chunk)
                    on_progress(done / total)
            try:
                os.replace(tmp, target)
            except PermissionError:
                os.remove(tmp)
                raise UpdateError("No pude reemplazar «%s». ¿El juego está abierto? Cerralo y reintentá." % rel)
            new_files.append(rel)
    for rel in set(read_manifest()) - set(new_files):     # archivos viejos que ya no están
        try:
            os.remove(os.path.join(GAME_DIR, rel))
        except OSError:
            pass
    with open(MANIFEST_FILE, "w", encoding="utf-8") as f:
        json.dump(new_files, f)
    on_progress(1.0)


def fmt_bytes(n):
    return "%.1f MB" % (n / 1048576.0)


# --------------------------------------------------------------------------- #
#  Sprites animados (GIF) escalados sin suavizar para mantener el pixel art
# --------------------------------------------------------------------------- #
class Music:
    """Música de fondo en loop usando el reproductor de Windows (MCI). En otros sistemas no hace nada."""
    ALIAS = "snailmusic"

    def __init__(self, path, volume=0.4):
        self.ok = False
        self.muted = False
        self.volume = max(0.0, min(1.0, volume))
        if os.name != "nt" or not os.path.exists(path):
            return
        try:
            import ctypes
            self._mci = ctypes.windll.winmm.mciSendStringW
            self._buf = ctypes.create_unicode_buffer(64)
        except Exception:
            return
        for kind in ('type mpegvideo ', ''):
            if self._cmd('open "%s" %salias %s' % (path, kind, self.ALIAS)) == 0:
                self.ok = True
                break
        if self.ok:
            self._apply_volume()
            self._cmd("play %s from 0" % self.ALIAS)

    def _cmd(self, s):
        return self._mci(s, self._buf, 63, None)

    def _apply_volume(self):
        self._cmd("setaudio %s volume to %d" % (self.ALIAS, 0 if self.muted else int(self.volume * 1000)))

    def set_muted(self, muted):
        self.muted = muted
        if self.ok:
            self._apply_volume()

    def keep_looping(self):
        if not self.ok:
            return
        self._cmd("status %s mode" % self.ALIAS)
        if self._buf.value == "stopped":
            self._cmd("play %s from 0" % self.ALIAS)

    def close(self):
        if self.ok:
            self._cmd("close %s" % self.ALIAS)
            self.ok = False


def load_settings():
    try:
        with open(os.path.join(APP_DIR, "settings.json"), "r", encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError):
        return {}


def save_settings(d):
    try:
        with open(os.path.join(APP_DIR, "settings.json"), "w", encoding="utf-8") as f:
            json.dump(d, f)
    except OSError:
        pass


class Sprite:
    def __init__(self, name, scale=2, mirror=False, slow=1.0, accessory=None, raisin=None):
        if raisin and raisin != "coin" and load_pasa() is not None:
            scale = 1                      # los cuadros de pasa.png ya vienen al tamaño final
        raw = []
        if raisin == "coin":
            raw = [(im, 100) for im in make_raisin_coin()]
        elif raisin:
            raw = [(im, 100) for im in make_raisin_frames(raisin)]
        else:
            im = Image.open(os.path.join(RES_DIR, name))
            for fr in ImageSequence.Iterator(im):
                raw.append((fr.convert("RGBA"), fr.info.get("duration", 100) or 100))
        self.frames, self.delays = [], []
        for rgba, delay in raw:
            if mirror:
                rgba = ImageOps.mirror(rgba)
            if accessory is not None and not raisin:
                rgba = put_accessory(rgba, accessory)
            rgba = rgba.resize((rgba.width * scale, rgba.height * scale), Image.NEAREST)
            self.frames.append(ImageTk.PhotoImage(rgba))
            self.delays.append(max(int(delay * slow), 40))
        self.width = self.frames[0].width()
        self.height = self.frames[0].height()
        self.total = sum(self.delays)

    def frame_at(self, t_ms):
        t = t_ms % self.total
        for img, d in zip(self.frames, self.delays):
            if t < d:
                return img
            t -= d
        return self.frames[-1]


# --------------------------------------------------------------------------- #
#  Interfaz
# --------------------------------------------------------------------------- #
W, H = 900, 610
PT = 205                         # arriba del panel
BAR_X0, BAR_X1 = 60, 840
BAR_Y0, BAR_Y1 = PT + 223, PT + 253

STATES = {
    #  nombre        sprite     fill   ocupado
    "checking":    ("idle",    False, True),
    "downloading": ("walk",    True,  True),
    "installing":  ("eat",     True,  True),
    "ready":       ("idle",    True,  False),
    "updated":     ("reward",  True,  False),
    "offline":     ("idle",    True,  False),
    "error":       ("sad",     False, False),
}


class App:
    def __init__(self):
        self.root = tk.Tk()
        self.root.title(CFG["game_name"])
        self.root.resizable(False, False)
        x = (self.root.winfo_screenwidth() - W) // 2
        y = max((self.root.winfo_screenheight() - H) // 2 - 20, 0)
        self.root.geometry("%dx%d+%d+%d" % (W, H, x, y))
        self.q = queue.Queue()

        fams = set(tkfont.families())
        self.family = next((f for f in ("Comic Sans MS", "Chalkboard SE", "Segoe Print", "Verdana", "DejaVu Sans")
                            if f in fams), "TkDefaultFont")

        self.root.configure(bg=BLACK)
        self.c = tk.Canvas(self.root, width=W, height=H, bg=BLACK, highlightthickness=0)
        self.c.place(relx=0.5, rely=0.5, anchor="center", width=W, height=H)
        self.full = False
        self.game_proc = None
        self.root.bind("<F11>", self.toggle_fullscreen)
        self.root.bind("<Escape>", self.exit_fullscreen)

        self.load_assets()
        self.draw_static()
        self.build_festive()
        self.build_dynamic()

        self.state = "checking"
        self.target = 0.0
        self.disp = 0.0
        self.sprite_name = "idle"
        self.hide_until = 0
        self.last_img = None
        self.t0 = time.time()
        self.worker_running = False

        self.settings = load_settings()
        self.music = Music(music_path(), float(CFG.get("music_volume", 0.4)))
        self.music.set_muted(bool(self.settings.get("muted", False)))
        self.draw_mute_button()
        self.draw_full_button()
        self.root.protocol("WM_DELETE_WINDOW", self.on_close)
        self.root.after(1000, self.music_loop)

        self.set_state("checking", "Buscando novedades...")
        self.tick()
        self.poll()
        self.start_update()

    # ---------------- recursos ---------------- #
    def load_assets(self):
        try:
            self.root.iconphoto(True, tk.PhotoImage(file=os.path.join(RES_DIR, "icon.png")))
        except tk.TclError:
            pass
        if RAISIN_DAY:
            ban = make_raisin_banner()
        else:
            ban = Image.open(os.path.join(RES_DIR, "banner.png")).convert("RGBA").resize((800, 200), Image.NEAREST)
        self.banner = ImageTk.PhotoImage(ban)
        acc = None
        if HOLIDAY:
            acc = pixel_image(ACCESSORIES[HOLIDAY["acc"]], PAL)

        def mk(gif, kind, slow, hat=True):
            if RAISIN_DAY:
                return Sprite(None, mirror=True, slow=slow, raisin=kind)
            return Sprite(gif, mirror=True, slow=slow, accessory=acc if hat else None)

        self.sprites = {
            "idle": mk("caracol_quieto.gif", "idle", 4),
            "walk": mk("caracol_caminando.gif", "walk", 2),
            "hide": mk("caracol_escondido.gif", "hide", 4, hat=False),
            "eat": mk("caracol_quieto_comiendo.gif", "eat", 3),
            "sad": mk("caracol_quieto_sad.gif", "sad", 5),
            "reward": mk("caracol_reward.gif", "reward", 3),
        }
        self.coin = Sprite(None, scale=1, slow=3, raisin="coin") if RAISIN_DAY else Sprite("coin.gif", scale=1, slow=3)

    # ---------------- dibujo ---------------- #
    def F(self, size, bold=True):
        return (self.family, size, "bold" if bold else "normal")

    def text(self, x, y, s, size, color, anchor="w", bold=True):
        sh = self.c.create_text(x + 2, y + 2, text=s, font=self.F(size, bold), fill=BLACK, anchor=anchor)
        tx = self.c.create_text(x, y, text=s, font=self.F(size, bold), fill=color, anchor=anchor)
        return sh, tx

    def set_text(self, pair, s):
        for i in pair:
            self.c.itemconfig(i, text=s)

    def draw_static(self):
        c = self.c
        c.create_image(W // 2, 0, image=self.banner, anchor="n")
        # panel: borde marrón (como el caparazón) + relleno verde caracol
        c.create_rectangle(30, PT, W - 30, H - 15, fill=SHELL, outline="")
        c.create_rectangle(38, PT + 8, W - 38, H - 23, fill=PANEL, outline="")
        for cx, cy in ((30, PT), (W - 38, PT), (30, H - 23), (W - 38, H - 23)):   # esquinas recortadas
            c.create_rectangle(cx, cy, cx + 8, cy + 8, fill=BLACK, outline="")
        # baba que gotea del borde de arriba
        c.create_rectangle(38, PT + 8, W - 38, PT + 22, fill=SLIME, outline="")
        c.create_rectangle(38, PT + 10, W - 38, PT + 13, fill=SLIME_HI, outline="")
        for x, ln in ((70, 22), (150, 40), (214, 16), (330, 34), (426, 20),
                      (524, 46), (612, 18), (704, 36), (792, 24)):
            top = PT + 22
            c.create_rectangle(x, top, x + 12, top + ln, fill=SLIME, outline="")
            c.create_rectangle(x - 3, top + ln - 8, x + 15, top + ln, fill=SLIME, outline="")
            c.create_rectangle(x + 2, top, x + 5, top + ln - 10, fill=SLIME_HI, outline="")
        # barra de progreso (tierra)
        c.create_rectangle(BAR_X0 - 6, BAR_Y0 - 6, BAR_X1 + 6, BAR_Y1 + 6, fill=BLACK, outline="")
        c.create_rectangle(BAR_X0, BAR_Y0, BAR_X1, BAR_Y1, fill=SHELL, outline="")

    def build_dynamic(self):
        c = self.c
        self.title = self.text(60, PT + 62, CFG["game_name"], -26, YELLOW)
        self.status = self.text(60, PT + 98, "", -17, TAN, bold=False)
        self.detail = self.text(60, BAR_Y1 + 28, "", -14, TAN, bold=False)
        # versión + moneda
        self.coin_item = c.create_image(W - 60, PT + 62, image=self.coin.frames[0], anchor="e")
        self.version_txt = self.text(W - 60 - self.coin.width - 10, PT + 62, "", -16, TAN, anchor="e")
        # baba de progreso
        self.fill = c.create_rectangle(BAR_X0, BAR_Y0, BAR_X0, BAR_Y1, fill=SLIME, outline="")
        self.fill_hi = c.create_rectangle(BAR_X0, BAR_Y0 + 4, BAR_X0, BAR_Y0 + 9, fill=SLIME_HI, outline="")
        # caracol
        self.snail = c.create_image(BAR_X0, 0, image=self.sprites["idle"].frames[0], anchor="nw", tags="snail")
        c.tag_bind("snail", "<Button-1>", self.on_snail_click)
        c.tag_bind("snail", "<Enter>", lambda e: c.config(cursor="hand2"))
        c.tag_bind("snail", "<Leave>", lambda e: c.config(cursor=""))
        # botones
        self.btns = {}
        self.make_button("play", 300, BAR_Y1 + 55, 600, BAR_Y1 + 128, "JUGAR", self.on_primary, -28)
        self.make_button("tuto", 60, BAR_Y1 + 73, 240, BAR_Y1 + 110, "Tutorial", self.open_tutorial, -17)
        self.make_button("repair", 640, BAR_Y1 + 55, 840, BAR_Y1 + 91, "Reparar", self.on_repair, -16)
        self.make_button("wipe", 640, BAR_Y1 + 94, 840, BAR_Y1 + 130, "Borrar partidas", self.wipe_saves, -16, fg="#8b1a1a")

    def make_button(self, name, x0, y0, x1, y1, label, command, size, fg=BLACK):
        c, b, tag = self.c, 6, "btn_" + name
        c.create_rectangle(x0, y0, x1, y1, fill=BLACK, outline="", tags=tag)
        inner = c.create_rectangle(x0 + b, y0 + b, x1 - b, y1 - b, fill=TAN, outline="", tags=tag)
        for cx, cy in ((x0, y0), (x1 - b, y0), (x0, y1 - b), (x1 - b, y1 - b)):
            c.create_rectangle(cx, cy, cx + b, cy + b, fill=PANEL, outline="", tags=tag)
        txt = c.create_text((x0 + x1) // 2, (y0 + y1) // 2, text=label, font=self.F(size), fill=fg, tags=tag)
        self.btns[name] = {"inner": inner, "text": txt, "enabled": True, "cmd": command, "fg": fg}

        def enter(_e):
            if self.btns[name]["enabled"]:
                c.itemconfig(inner, fill=TAN_HI)
                c.config(cursor="hand2")

        def leave(_e):
            c.itemconfig(inner, fill=TAN if self.btns[name]["enabled"] else DISABLED)
            c.config(cursor="")

        def click(_e):
            if self.btns[name]["enabled"]:
                self.btns[name]["cmd"]()

        c.tag_bind(tag, "<Enter>", enter)
        c.tag_bind(tag, "<Leave>", leave)
        c.tag_bind(tag, "<Button-1>", click)

    def enable_button(self, name, on, label=None):
        b = self.btns[name]
        b["enabled"] = on
        self.c.itemconfig(b["inner"], fill=TAN if on else DISABLED)
        self.c.itemconfig(b["text"], fill=b["fg"] if on else MOSS_DARK)
        if label:
            self.c.itemconfig(b["text"], text=label)

    # ---------------- estado ---------------- #
    def set_state(self, state, status, detail=""):
        self.state = state
        sprite, show_fill, busy = STATES[state]
        self.sprite_name = sprite
        self.show_fill = show_fill
        self.set_text(self.status, status)
        if not detail and state in ("ready", "updated", "offline") and self.greeting:
            detail = self.greeting
        self.set_text(self.detail, detail)
        installed = read_installed_version()
        self.set_text(self.version_txt, installed if installed else "sin instalar")
        playable = (not busy) and os.path.exists(game_exe_path())
        if playable:
            self.enable_button("play", True, "JUGAR")
        elif state == "error" and not os.path.exists(game_exe_path()):
            self.enable_button("play", True, "REINTENTAR")
        else:
            self.enable_button("play", False, "JUGAR")
        self.enable_button("repair", not busy)
        self.enable_button("wipe", not busy)
        if state in ("ready", "updated", "offline"):
            self.target = 1.0 if os.path.exists(game_exe_path()) else 0.0
        if state == "checking":
            self.target = 0.0
        if state == "updated":
            self.root.after(4500, self.calm_down)

    def calm_down(self):
        if self.state == "updated":
            self.sprite_name = "idle"

    def on_snail_click(self, _e):
        self.hide_until = (time.time() - self.t0) * 1000 + 1600
        if self.click_msgs and not STATES[self.state][2]:
            self.flash(random.choice(self.click_msgs))

    def flash(self, msg):
        prev = self.c.itemcget(self.detail[1], "text")
        self.set_text(self.detail, msg)

        def back():
            if self.c.itemcget(self.detail[1], "text") == msg:
                self.set_text(self.detail, prev)
        self.root.after(3500, back)

    # ---------------- festividades ---------------- #
    def build_festive(self):
        self.greeting, self.click_msgs = "", []
        self.parts, self.lights, self.light_colors, self.part_imgs, self.last_k = [], [], [], [], -1
        h = RAISIN_INFO if RAISIN_DAY else HOLIDAY
        if not h:
            return
        self.greeting, self.click_msgs = h["msg"], h["clicks"]
        if RAISIN_DAY:
            self.root.title("%s - Día de la Pasa" % CFG["game_name"])
            return
        c = self.c
        for _ in range(30):
            rows = SHAPES[random.choice(h["shapes"])]
            img = ImageTk.PhotoImage(pixel_image(rows, random.choice(h["colors"]), 3))
            self.part_imgs.append(img)
            x, y = random.uniform(0, W), random.uniform(-20, H)
            item = c.create_image(x, y, image=img, anchor="nw")
            self.parts.append([item, x, y, random.uniform(1.0, 2.6) * h.get("speed", 1.0), random.uniform(0, 6.28)])
        if h.get("lights"):
            self.light_colors = ["#%02x%02x%02x" % tuple(col) for col in h["lights"]]
            xs = list(range(40, W - 30, 34))
            pts = [(x, PT - 6 + int(5 * math.sin(x / 70.0))) for x in xs]
            c.create_line([v for p in pts for v in p], fill="#101010", width=2)
            for i, (x, y) in enumerate(pts):
                self.lights.append(c.create_rectangle(x - 4, y + 1, x + 4, y + 11, fill=self.light_colors[i % len(self.light_colors)],
                                                      outline="#000000"))

    def update_festive(self, now):
        for p in self.parts:
            p[2] += p[3]
            p[4] += 0.07
            if p[2] > H:
                p[2], p[1] = -12, random.uniform(0, W)
            self.c.coords(p[0], p[1] + 10 * math.sin(p[4]), p[2])
        if self.lights:
            k = int(now // 450)
            if k != self.last_k:
                self.last_k = k
                for i, item in enumerate(self.lights):
                    self.c.itemconfig(item, fill=self.light_colors[(i + k) % len(self.light_colors)])

    def tick(self):
        now = (time.time() - self.t0) * 1000
        self.disp += (self.target - self.disp) * 0.18
        if abs(self.target - self.disp) < 0.002:
            self.disp = self.target
        name = "hide" if now < self.hide_until else self.sprite_name
        sp = self.sprites[name]
        img = sp.frame_at(now)
        if img is not self.last_img:
            self.c.itemconfig(self.snail, image=img)
            self.last_img = img
        sw = self.sprites["idle"].width
        sx = BAR_X0 + self.disp * (BAR_X1 - BAR_X0 - sw)
        self.c.coords(self.snail, sx, BAR_Y0 - sp.height + 18)
        if self.show_fill and self.disp > 0:
            right = min(sx + sw * (0.45 + 0.55 * self.disp), BAR_X1)
            self.c.coords(self.fill, BAR_X0, BAR_Y0, right, BAR_Y1)
            self.c.coords(self.fill_hi, BAR_X0 + 4, BAR_Y0 + 4, max(right - 4, BAR_X0 + 4), BAR_Y0 + 9)
        else:
            self.c.coords(self.fill, BAR_X0, BAR_Y0, BAR_X0, BAR_Y1)
            self.c.coords(self.fill_hi, BAR_X0, BAR_Y0, BAR_X0, BAR_Y0)
        self.c.itemconfig(self.coin_item, image=self.coin.frame_at(now))
        self.update_festive(now)
        self.root.after(40, self.tick)

    # ---------------- hilo de actualización ---------------- #
    def start_update(self, force=False):
        if self.worker_running:
            return
        self.worker_running = True
        self.set_state("checking", "Buscando novedades...")
        threading.Thread(target=self.worker, args=(force,), daemon=True).start()

    def post(self, *msg):
        self.q.put(msg)

    def worker(self, force):
        try:
            if CFG["github_repo"].startswith("TU_USUARIO") and not CFG.get("api_url"):
                raise UpdateError("Falta configurar github_repo en config.json.")
            installed = read_installed_version()
            has_game = os.path.exists(game_exe_path())
            try:
                rel = fetch_latest()
            except OfflineError:
                if has_game:
                    self.post("state", "offline", "Sin conexión. Podés jugar con la versión instalada.", "")
                else:
                    self.post("state", "error", "Necesito internet para bajar el juego la primera vez.", "")
                return
            if has_game and installed == rel["tag"] and not force:
                self.post("state", "ready", "Tu juego está al día. ¡A jugar!", "")
                return

            self.post("state", "downloading", "Bajando la versión %s..." % rel["tag"], "")
            self.post("target", 0.0, True)
            os.makedirs(GAME_DIR, exist_ok=True)
            zip_path = os.path.join(APP_DIR, "_update.zip")

            def on_dl(have, total, speed):
                self.post("progress", have / float(total or 1),
                          "%s / %s   ·   %s/s" % (fmt_bytes(have), fmt_bytes(total), fmt_bytes(speed)))

            def on_verify():
                self.post("detail", "Revisando que el archivo no esté dañado...")

            download(rel["url"], zip_path, rel["size"], rel["sha256"], on_dl, on_verify)

            self.post("state", "installing", "Masticando los archivos nuevos...", "")
            self.post("target", 0.0, True)
            install(zip_path, lambda f: self.post("progress", f, "Instalando... %d%%" % int(f * 100)))
            try:
                os.remove(zip_path)
            except OSError:
                pass
            if not os.path.exists(game_exe_path()):
                raise UpdateError("No encontré el .exe del juego dentro del zip. Poné su nombre en game_exe de config.json.")
            with open(VERSION_FILE, "w", encoding="utf-8") as f:
                f.write(rel["tag"])
            self.post("state", "updated", "¡Listo! Ya tenés la versión %s." % rel["tag"], "")
        except UpdateError as e:
            self.post("state", "error", str(e), "")
        except Exception as e:  # cualquier cosa inesperada
            self.post("state", "error", "Algo salió mal: %s" % e, "")
        finally:
            self.post("done")

    def poll(self):
        try:
            while True:
                msg = self.q.get_nowait()
                kind = msg[0]
                if kind == "state":
                    self.set_state(msg[1], msg[2], msg[3])
                elif kind == "progress":
                    self.target = max(0.0, min(1.0, msg[1]))
                    self.set_text(self.detail, msg[2])
                elif kind == "detail":
                    self.set_text(self.detail, msg[1])
                elif kind == "target":
                    self.target = msg[1]
                    if msg[2]:
                        self.disp = msg[1]      # el caracol vuelve al inicio de golpe
                elif kind == "done":
                    self.worker_running = False
                    self.set_state(self.state, self.c.itemcget(self.status[1], "text"),
                                   self.c.itemcget(self.detail[1], "text"))
        except queue.Empty:
            pass
        self.root.after(50, self.poll)

    # ---------------- música ---------------- #
    def draw_mute_button(self):
        c, x, y = self.c, W - 70, 16
        c.create_rectangle(x, y, x + 48, y + 48, fill=TAN, outline="", tags="mute")
        for cx, cy in ((x, y), (x + 40, y), (x, y + 40), (x + 40, y + 40)):
            c.create_rectangle(cx, cy, cx + 8, cy + 8, fill=BLACK, outline="", tags="mute")
        self.mute_x, self.mute_y = x, y
        self.draw_mute_icon()
        c.tag_bind("mute", "<Button-1>", lambda e: self.toggle_mute())
        c.tag_bind("mute", "<Enter>", lambda e: c.config(cursor="hand2"))
        c.tag_bind("mute", "<Leave>", lambda e: c.config(cursor=""))

    def draw_full_button(self):
        c, x, y = self.c, W - 130, 16
        c.create_rectangle(x, y, x + 48, y + 48, fill=TAN, outline="", tags="full")
        for cx, cy in ((x, y), (x + 40, y), (x, y + 40), (x + 40, y + 40)):
            c.create_rectangle(cx, cy, cx + 8, cy + 8, fill=BLACK, outline="", tags="full")
        for ax, ay, sx, sy in ((10, 10, 1, 1), (38, 10, -1, 1), (10, 38, 1, -1), (38, 38, -1, -1)):
            c.create_rectangle(x + ax, y + ay, x + ax + sx * 12, y + ay + sy * 4, fill=BLACK, outline="", tags="full")
            c.create_rectangle(x + ax, y + ay, x + ax + sx * 4, y + ay + sy * 12, fill=BLACK, outline="", tags="full")
        c.tag_bind("full", "<Button-1>", lambda e: self.toggle_fullscreen())
        c.tag_bind("full", "<Enter>", lambda e: c.config(cursor="hand2"))
        c.tag_bind("full", "<Leave>", lambda e: c.config(cursor=""))

    def toggle_fullscreen(self, _e=None):
        self.full = not self.full
        self.root.attributes("-fullscreen", self.full)

    def exit_fullscreen(self, _e=None):
        if self.full:
            self.toggle_fullscreen()

    def draw_mute_icon(self):
        c, x, y = self.c, self.mute_x, self.mute_y
        c.delete("mute_icon")
        t = ("mute", "mute_icon")
        c.create_rectangle(x + 10, y + 18, x + 18, y + 30, fill=BLACK, outline="", tags=t)
        c.create_polygon(x + 18, y + 18, x + 28, y + 10, x + 28, y + 38, x + 18, y + 30, fill=BLACK, outline="", tags=t)
        if self.music.muted:
            c.create_line(x + 32, y + 18, x + 44, y + 30, fill=SHELL, width=4, tags=t)
            c.create_line(x + 44, y + 18, x + 32, y + 30, fill=SHELL, width=4, tags=t)
        else:
            c.create_rectangle(x + 33, y + 20, x + 36, y + 28, fill=BLACK, outline="", tags=t)
            c.create_rectangle(x + 39, y + 15, x + 42, y + 33, fill=BLACK, outline="", tags=t)

    def toggle_mute(self):
        self.music.set_muted(not self.music.muted)
        self.settings["muted"] = self.music.muted
        save_settings(self.settings)
        self.draw_mute_icon()

    def music_loop(self):
        self.music.keep_looping()
        self.root.after(1000, self.music_loop)

    def on_close(self):
        self.music.close()
        self.root.destroy()

    # ---------------- acciones ---------------- #
    def on_primary(self):
        if self.state == "error" and not os.path.exists(game_exe_path()):
            self.start_update()
        else:
            self.launch()

    def on_repair(self):
        self.start_update(force=True)

    def wipe_saves(self):
        path = save_dir()
        if not path:
            messagebox.showwarning("Borrar partidas", "No sé dónde guarda el juego las partidas.\n"
                                   "Poné el nombre de su carpeta en save_folder de config.json.")
            return
        if not os.path.isdir(path):
            messagebox.showinfo("Borrar partidas", "No encontré partidas guardadas en:\n%s\n\n"
                                "Si el juego guarda en otra carpeta, poné su nombre en save_folder de config.json." % path)
            return
        if not messagebox.askyesno("Borrar partidas",
                                   "Se van a borrar TODAS las partidas guardadas y los ajustes del juego.\n"
                                   "Esto no se puede deshacer.\n\nCarpeta:\n%s\n\n¿Querés continuar?" % path,
                                   icon="warning", default="no"):
            return
        try:
            shutil.rmtree(path)
        except OSError as e:
            messagebox.showerror("Borrar partidas", "No pude borrar las partidas. ¿El juego está abierto?\n\n%s" % e)
            return
        if not self.worker_running:
            self.set_state("ready", "Partidas borradas. Empezás de cero.")

    def launch(self):
        try:
            proc = subprocess.Popen([game_exe_path()], cwd=GAME_DIR)
        except OSError as e:
            self.set_state("error", "No pude abrir el juego: %s" % e)
            return
        self.music.close()
        if CFG.get("close_on_play", False):
            self.root.after(800, self.root.destroy)
            return
        self.game_proc = proc
        self.root.withdraw()                 # se esconde mientras jugás
        self.root.after(1000, self.watch_game)

    def watch_game(self):
        if self.game_proc is not None and self.game_proc.poll() is None:
            self.root.after(1000, self.watch_game)
            return
        self.game_proc = None
        self.music = Music(music_path(), float(CFG.get("music_volume", 0.4)))
        self.music.set_muted(bool(self.settings.get("muted", False)))
        self.draw_mute_icon()
        self.root.deiconify()                # el juego se cerró: vuelve el launcher
        self.root.lift()
        self.root.attributes("-fullscreen", self.full)
        self.start_update()

    def open_tutorial(self):
        if getattr(self, "tut", None) is not None and self.tut.winfo_exists():
            self.tut.lift()
            return
        paths = [p for p in (os.path.join(RES_DIR, "tutorial.png"), os.path.join(RES_DIR, "tutorial_2.png"))
                 if os.path.exists(p)]
        if not paths:
            return
        win = self.tut = tk.Toplevel(self.root)
        win.title("Cómo jugar")
        win.configure(bg=BLACK)
        win.resizable(False, False)
        win.imgs = [ImageTk.PhotoImage(Image.open(p).convert("RGBA")) for p in paths]
        idx = [0]
        lbl = tk.Label(win, image=win.imgs[0], bd=0, bg=BLACK)
        lbl.pack()
        bar = tk.Frame(win, bg=BLACK)
        bar.pack(pady=8)
        page = tk.Label(bar, text="1 / %d" % len(paths), bg=BLACK, fg=TAN, font=self.F(-16))

        def go(d):
            idx[0] = (idx[0] + d) % len(paths)
            lbl.config(image=win.imgs[idx[0]])
            page.config(text="%d / %d" % (idx[0] + 1, len(paths)))

        def btn(t, d):
            return tk.Button(bar, text=t, command=lambda: go(d), bg=TAN, fg=BLACK, activebackground=TAN_HI,
                             relief="flat", bd=0, padx=16, pady=4, font=self.F(-16), cursor="hand2")

        if len(paths) > 1:
            btn("◀ Anterior", -1).pack(side="left", padx=10)
            page.pack(side="left", padx=10)
            btn("Siguiente ▶", 1).pack(side="left", padx=10)

    def run(self):
        self.root.mainloop()


if __name__ == "__main__":
    init_festive()
    App().run()
