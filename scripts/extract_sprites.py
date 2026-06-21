"""
Pipeline de extracción de sprites: recorta objetos/frames de las láminas de
referencia, les quita el fondo (uniforme) por flood-fill desde los bordes y los
recorta al contenido. Produce assets transparentes listos para implementar.

Salida:
  public/assets/sprites/objects/<nombre>.png   (objetos del mundo)
  public/assets/sprites/survivor_<anim>.png     (tiras de animación uniformes)
  public/assets/sprites/survivor.json           (metadatos: celda y nº de frames)

Uso:  python scripts/extract_sprites.py
"""
import json
import os
from collections import deque
from PIL import Image

OUT_OBJ = "public/assets/sprites/objects"
OUT_SUR = "public/assets/sprites"
CHAR_SHEET = "assets/referencia/_laminas/personaje-animacion.png"


# ---------------------------------------------------------------- utilidades
def detect_bg(im):
    """Color de fondo = el más común en el anillo de borde (robusto)."""
    from collections import Counter
    w, h = im.size
    px = im.load()
    c = Counter()
    for x in range(w):
        for y in (0, 1, h - 2, h - 1):
            c[px[x, y][:3]] += 1
    for y in range(h):
        for x in (0, 1, w - 2, w - 1):
            c[px[x, y][:3]] += 1
    return c.most_common(1)[0][0]


def remove_bg(im, tol=28):
    """Vuelve transparente el fondo conectado a los bordes (flood-fill)."""
    im = im.convert("RGBA")
    w, h = im.size
    px = im.load()
    bg = detect_bg(im)

    def is_bg(c):
        return all(abs(c[i] - bg[i]) <= tol for i in range(3))

    seen = bytearray(w * h)
    dq = deque()
    for x in range(w):
        dq.append((x, 0)); dq.append((x, h - 1))
    for y in range(h):
        dq.append((0, y)); dq.append((w - 1, y))
    while dq:
        x, y = dq.popleft()
        if x < 0 or y < 0 or x >= w or y >= h:
            continue
        idx = y * w + x
        if seen[idx]:
            continue
        seen[idx] = 1
        r, g, b, a = px[x, y]
        if not is_bg((r, g, b)):
            continue
        px[x, y] = (r, g, b, 0)
        dq.append((x + 1, y)); dq.append((x - 1, y))
        dq.append((x, y + 1)); dq.append((x, y - 1))
    return im


def trim(im):
    bbox = im.getbbox()
    return im.crop(bbox) if bbox else im


def keep_largest(im, alpha_thr=8):
    """Conserva solo el mayor grupo conectado de píxeles opacos (quita
    fragmentos sueltos como restos de objetos vecinos)."""
    im = im.convert("RGBA")
    w, h = im.size
    px = im.load()
    label = [0] * (w * h)
    comps = []  # (size, [indices])
    cur = 0
    for sy in range(h):
        for sx in range(w):
            i0 = sy * w + sx
            if label[i0] or px[sx, sy][3] <= alpha_thr:
                continue
            cur += 1
            stack = [(sx, sy)]
            members = []
            label[i0] = cur
            while stack:
                x, y = stack.pop()
                members.append(y * w + x)
                for nx, ny in ((x + 1, y), (x - 1, y), (x, y + 1), (x, y - 1)):
                    if 0 <= nx < w and 0 <= ny < h:
                        j = ny * w + nx
                        if not label[j] and px[nx, ny][3] > alpha_thr:
                            label[j] = cur
                            stack.append((nx, ny))
            comps.append((len(members), members))
    if not comps:
        return im
    comps.sort(key=lambda c: c[0], reverse=True)
    keep = set(comps[0][1])
    for sy in range(h):
        for sx in range(w):
            if (sy * w + sx) not in keep:
                r, g, b, _ = px[sx, sy]
                px[sx, sy] = (r, g, b, 0)
    return im


# ---------------------------------------------------------------- objetos
OBJECTS = [
    ("arbol", "assets/referencia/recursos/profundidad-arbol.png", (0.02, 0.14, 0.34, 0.90)),
    ("palma", "assets/referencia/recursos/recursos-basicos.png", (0.00, 0.10, 1.00, 0.80)),
    ("roca", "assets/referencia/terreno/elementos-costeros.png", (0.20, 0.28, 0.64, 1.00)),
    ("bayas", "assets/referencia/recursos/recursos-basicos.png", (0.66, 0.72, 1.00, 1.00)),
]


def extract_objects():
    os.makedirs(OUT_OBJ, exist_ok=True)
    out = []
    for name, src, (x0, y0, x1, y1) in OBJECTS:
        im = Image.open(src).convert("RGBA")
        w, h = im.size
        crop = im.crop((int(x0 * w), int(y0 * h), int(x1 * w), int(y1 * h)))
        crop = trim(keep_largest(remove_bg(crop)))
        crop.save(f"{OUT_OBJ}/{name}.png")
        out.append((name, crop.size))
    return out


# ---------------------------------------------------------------- personaje
ANIM_NAMES = ["idle", "front", "side", "chop", "hurt"]


def nonwhite_row(px, w, y, thr=235):
    return sum(1 for x in range(0, w, 2) if min(px[x, y]) < thr)


def nonwhite_col(px, x, y0, y1, thr=235):
    return sum(1 for y in range(y0, y1, 2) if min(px[x, y]) < thr)


def detect_bands(px, w, h):
    rows = [1 if nonwhite_row(px, w, y) > 6 else 0 for y in range(h)]
    bands, s = [], None
    for y in range(h):
        if rows[y] and s is None:
            s = y
        elif not rows[y] and s is not None:
            if y - s > 40:
                bands.append((s, y))
            s = None
    if s is not None and h - s > 40:
        bands.append((s, h))
    return bands


def detect_runs(px, w, y0, y1):
    cols = [1 if nonwhite_col(px, x, y0, y1) > 3 else 0 for x in range(w)]
    runs, s = [], None
    for x in range(w):
        if cols[x] and s is None:
            s = x
        elif not cols[x] and s is not None:
            if x - s > 8:
                runs.append((s, x))
            s = None
    if s is not None:
        runs.append((s, w))
    return runs


def extract_character():
    sheet = Image.open(CHAR_SHEET).convert("RGB")
    w, h = sheet.size
    px = sheet.load()
    bands = detect_bands(px, w, h)
    if len(bands) != len(ANIM_NAMES):
        print(f"AVISO: {len(bands)} bandas detectadas, esperaba {len(ANIM_NAMES)}")

    rgba = sheet.convert("RGBA")
    anims = []  # (name, [frame Image trimmed])
    for i, (y0, y1) in enumerate(bands):
        name = ANIM_NAMES[i] if i < len(ANIM_NAMES) else f"anim{i}"
        frames = []
        for (cx0, cx1) in detect_runs(px, w, y0, y1):
            fr = rgba.crop((cx0, y0, cx1, y1))
            fr = trim(remove_bg(fr, tol=22))  # fondo blanco
            if fr.width > 4 and fr.height > 4:
                frames.append(fr)
        anims.append((name, frames))

    # celda uniforme global (consistencia de tamaño del personaje)
    cell_w = max(fr.width for _, frs in anims for fr in frs)
    cell_h = max(fr.height for _, frs in anims for fr in frs)
    cell_w += 4
    cell_h += 4

    os.makedirs(OUT_SUR, exist_ok=True)
    meta = {"cellW": cell_w, "cellH": cell_h, "anims": {}}
    for name, frames in anims:
        strip = Image.new("RGBA", (cell_w * len(frames), cell_h), (0, 0, 0, 0))
        for fi, fr in enumerate(frames):
            ox = fi * cell_w + (cell_w - fr.width) // 2  # centrado horizontal
            oy = cell_h - fr.height                       # alineado abajo (pies)
            strip.alpha_composite(fr, (ox, oy))
        strip.save(f"{OUT_SUR}/survivor_{name}.png")
        meta["anims"][name] = len(frames)
    with open(f"{OUT_SUR}/survivor.json", "w", encoding="utf-8") as fh:
        json.dump(meta, fh, indent=2)
    return meta


# ---------------------------------------------------------------- UI (HUD)
OUT_UI = "public/assets/sprites/ui"

# Textura de madera limpia (espiga) del panel vacío de la lámina HUD. El resto
# de piezas tienen texto/contenido incrustado; esta zona es madera pura y sirve
# como fondo (nine-slice) de todo el HUD; el borde se dibuja por código.
# (name, src, box_frac, remove_bg?) — para texturas remove_bg=False (es opaca).
HUD = "assets/referencia/_laminas/hud-barras-inventario.png"
UI = [
    ("wood", HUD, (0.092, 0.355, 0.178, 0.475), False),
]


def extract_ui():
    os.makedirs(OUT_UI, exist_ok=True)
    out = []
    for name, src, (x0, y0, x1, y1), rm in UI:
        im = Image.open(src).convert("RGBA")
        w, h = im.size
        crop = im.crop((int(x0 * w), int(y0 * h), int(x1 * w), int(y1 * h)))
        if rm:
            crop = trim(keep_largest(remove_bg(crop)))
        crop.save(f"{OUT_UI}/{name}.png")
        out.append((name, crop.size))
    return out


if __name__ == "__main__":
    objs = extract_objects()
    print("Objetos:", objs)
    meta = extract_character()
    print("Personaje:", meta)
    ui = extract_ui()
    print("UI:", ui)
