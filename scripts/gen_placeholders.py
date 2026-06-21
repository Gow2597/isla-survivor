"""
Genera el arte pixel art del juego (tileset + personaje) de forma determinista.
No es arte "a mano" en Aseprite, pero ya tiene sombreado, textura y variantes
para que la isla se vea viva. Reemplazar estos PNG por arte final no requiere
tocar el codigo: se mantienen los tamanos (16x16) y el orden de frames.

Tileset (strip horizontal de 16x16, indices usados por IslandScene):
  0 agua A      1 agua B (animacion)   2 arena
  3 pasto       4 pasto con flores
  5 arbol       6 pino                 7 arbusto    8 roca

Uso:  python scripts/gen_placeholders.py
"""
import math
from PIL import Image, ImageDraw

TILE = 16
OUT_TILES = "public/assets/tileset.png"
OUT_SURVIVOR = "public/assets/survivor.png"
OUT_ICONS = "public/assets/icons.png"
OUT_ISO_TILES = "public/assets/iso_tiles.png"
OUT_ISO_OBJECTS = "public/assets/iso_objects.png"


def hash01(x: int, y: int, seed: int = 0) -> float:
    """Ruido determinista 0..1 a partir de coordenadas (textura estable)."""
    n = (x * 374761393 + y * 668265263 + seed * 0x9E3779B1) & 0xFFFFFFFF
    n = (n ^ (n >> 13)) * 1274126177 & 0xFFFFFFFF
    return ((n ^ (n >> 16)) & 0xFFFF) / 0xFFFF


def lerp(a, b, t):
    return tuple(int(a[i] + (b[i] - a[i]) * t) for i in range(len(a)))


# ----------------------------------------------------------------------------
# Tiles del terreno (fondo opaco)
# ----------------------------------------------------------------------------

def draw_grass(px, ox, flowers=False):
    base = (78, 154, 82, 255)
    dark = (60, 130, 66, 255)
    light = (104, 178, 100, 255)
    for y in range(TILE):
        for x in range(TILE):
            r = hash01(ox + x, y, 11)
            c = base
            if r < 0.14:
                c = dark
            elif r > 0.88:
                c = light
            px[ox + x, y] = c
    # algunas briznas mas oscuras (lineas verticales cortas)
    for i in range(5):
        bx = int(hash01(ox, i, 7) * (TILE - 2)) + 1
        by = int(hash01(ox, i, 23) * (TILE - 4)) + 1
        px[ox + bx, by] = dark
        px[ox + bx, by + 1] = dark
    if flowers:
        spots = [(3, 4, (250, 240, 120, 255)), (10, 6, (240, 240, 250, 255)),
                 (6, 11, (235, 110, 130, 255)), (12, 12, (250, 240, 120, 255))]
        for fx, fy, col in spots:
            px[ox + fx, fy] = col
            # 4 petalos
            px[ox + fx - 1, fy] = lerp(col, (255, 255, 255, 255), 0.3)
            px[ox + fx + 1, fy] = lerp(col, (255, 255, 255, 255), 0.3)
            px[ox + fx, fy - 1] = lerp(col, (255, 255, 255, 255), 0.3)
            px[ox + fx, fy + 1] = lerp(col, (255, 255, 255, 255), 0.3)


def draw_sand(px, ox):
    base = (228, 206, 148, 255)
    dark = (206, 182, 124, 255)
    light = (240, 224, 176, 255)
    for y in range(TILE):
        for x in range(TILE):
            r = hash01(ox + x, y, 31)
            c = base
            if r < 0.16:
                c = dark
            elif r > 0.9:
                c = light
            px[ox + x, y] = c
    # un par de piedritas
    for i in range(3):
        sx = int(hash01(ox, i, 41) * (TILE - 2)) + 1
        sy = int(hash01(ox, i, 53) * (TILE - 2)) + 1
        px[ox + sx, sy] = (180, 158, 110, 255)


def draw_water(px, ox, frame):
    deep = (40, 96, 164, 255)
    mid = (56, 122, 192, 255)
    hi = (126, 184, 226, 255)
    phase = frame * 3.1
    for y in range(TILE):
        for x in range(TILE):
            # ondas diagonales suaves que se desplazan con el frame
            v = math.sin((x * 0.9 + y * 0.5 + phase) * 0.8)
            c = deep
            if v > 0.86:
                c = hi
            elif v > 0.35:
                c = mid
            px[ox + x, y] = c


# ----------------------------------------------------------------------------
# Decoraciones (fondo transparente, se dibujan encima del pasto)
# ----------------------------------------------------------------------------

def draw_tree(draw: ImageDraw.ImageDraw, ox):
    trunk = (104, 70, 42, 255)
    trunk_d = (74, 48, 28, 255)
    leaf = (52, 132, 64, 255)
    leaf_d = (36, 104, 50, 255)
    leaf_h = (96, 178, 92, 255)
    outline = (28, 64, 36, 255)
    # tronco
    draw.rectangle([ox + 7, 10, ox + 8, 15], fill=trunk)
    draw.line([ox + 8, 10, ox + 8, 15], fill=trunk_d)
    # copa: varios circulos solapados con contorno
    blobs = [(8, 6, 6), (5, 7, 4), (11, 7, 4)]
    for cx, cy, r in blobs:
        draw.ellipse([ox + cx - r, cy - r, ox + cx + r, cy + r], fill=leaf, outline=outline)
    # sombra abajo-derecha
    draw.ellipse([ox + 7, 7, ox + 13, 12], fill=leaf_d)
    # brillo arriba-izquierda
    draw.ellipse([ox + 3, 2, ox + 8, 7], fill=leaf_h)


def draw_pine(draw: ImageDraw.ImageDraw, ox):
    trunk = (104, 70, 42, 255)
    green = (44, 116, 62, 255)
    green_d = (32, 92, 50, 255)
    outline = (24, 60, 36, 255)
    draw.rectangle([ox + 7, 13, ox + 8, 15], fill=trunk)
    # 3 capas triangulares
    layers = [(2, 14, 13, 9), (3, 10, 12, 6), (4, 6, 11, 3)]
    for x0, y0, x1, y1 in layers:
        draw.polygon([(ox + (x0 + x1) // 2, y1), (ox + x0, y0), (ox + x1, y0)],
                     fill=green, outline=outline)
        draw.polygon([(ox + (x0 + x1) // 2 + 1, y1 + 1), (ox + (x0 + x1) // 2 + 3, y0),
                      (ox + x1, y0)], fill=green_d)


def draw_bush(draw: ImageDraw.ImageDraw, ox):
    green = (66, 142, 72, 255)
    green_d = (48, 116, 60, 255)
    green_h = (98, 172, 92, 255)
    outline = (30, 80, 42, 255)
    draw.ellipse([ox + 3, 7, ox + 13, 15], fill=green, outline=outline)
    draw.ellipse([ox + 6, 5, ox + 12, 12], fill=green, outline=outline)
    draw.ellipse([ox + 7, 11, ox + 12, 15], fill=green_d)
    draw.ellipse([ox + 4, 7, ox + 7, 10], fill=green_h)


def draw_rock(draw: ImageDraw.ImageDraw, ox):
    gray = (146, 146, 154, 255)
    gray_d = (108, 108, 118, 255)
    gray_h = (188, 188, 196, 255)
    outline = (70, 70, 80, 255)
    draw.ellipse([ox + 2, 7, ox + 13, 15], fill=gray, outline=outline)
    draw.ellipse([ox + 8, 10, ox + 13, 15], fill=gray_d)
    draw.ellipse([ox + 4, 8, ox + 8, 11], fill=gray_h)


def draw_palm(draw: ImageDraw.ImageDraw, ox):
    trunk = (150, 110, 64, 255)
    trunk_d = (112, 80, 44, 255)
    frond = (52, 140, 70, 255)
    frond_d = (36, 108, 54, 255)
    coco = (96, 64, 40, 255)
    outline = (28, 60, 36, 255)
    # tronco curvo
    draw.line([ox + 8, 15, ox + 7, 6], fill=trunk, width=2)
    draw.line([ox + 8, 15, ox + 7, 6], fill=trunk_d)
    # cocos
    draw.ellipse([ox + 5, 5, ox + 7, 7], fill=coco)
    draw.ellipse([ox + 8, 5, ox + 10, 7], fill=coco)
    # frondas (hojas que salen de la copa)
    draw.line([ox + 7, 5, ox + 1, 7], fill=frond, width=2)
    draw.line([ox + 7, 5, ox + 14, 7], fill=frond, width=2)
    draw.line([ox + 7, 5, ox + 3, 1], fill=frond_d, width=2)
    draw.line([ox + 7, 5, ox + 12, 1], fill=frond_d, width=2)
    draw.ellipse([ox + 5, 3, ox + 9, 7], fill=frond, outline=outline)


def draw_berry(draw: ImageDraw.ImageDraw, ox):
    green = (66, 142, 72, 255)
    green_d = (48, 116, 60, 255)
    outline = (30, 80, 42, 255)
    berry = (224, 64, 86, 255)
    berry_h = (250, 130, 140, 255)
    draw.ellipse([ox + 3, 7, ox + 13, 15], fill=green, outline=outline)
    draw.ellipse([ox + 6, 5, ox + 12, 12], fill=green, outline=outline)
    draw.ellipse([ox + 7, 11, ox + 12, 15], fill=green_d)
    # bayas rojas
    for bx, by in [(5, 9), (9, 7), (11, 11), (7, 13)]:
        draw.ellipse([ox + bx, by, ox + bx + 2, by + 2], fill=berry)
        draw.point((ox + bx, by), fill=berry_h)


# ----------------------------------------------------------------------------
# Construccion del tileset
# ----------------------------------------------------------------------------

TILE_COUNT = 11
tileset = Image.new("RGBA", (TILE * TILE_COUNT, TILE), (0, 0, 0, 0))
tpx = tileset.load()
tdraw = ImageDraw.Draw(tileset)

draw_water(tpx, 0 * TILE, frame=0)   # 0 agua A
draw_water(tpx, 1 * TILE, frame=1)   # 1 agua B
draw_sand(tpx, 2 * TILE)             # 2 arena
draw_grass(tpx, 3 * TILE)            # 3 pasto
draw_grass(tpx, 4 * TILE, flowers=True)  # 4 pasto + flores
draw_tree(tdraw, 5 * TILE)           # 5 arbol
draw_pine(tdraw, 6 * TILE)           # 6 pino
draw_bush(tdraw, 7 * TILE)           # 7 arbusto
draw_rock(tdraw, 8 * TILE)           # 8 roca
draw_palm(tdraw, 9 * TILE)           # 9 palmera (fuente de madera/coco)
draw_berry(tdraw, 10 * TILE)         # 10 arbusto de bayas (fibra/comida)

tileset.save(OUT_TILES)


# ----------------------------------------------------------------------------
# Iconos (16x16, fondo transparente) para el HUD y los botones de construccion.
# Indices usados por IslandScene (ICON):
#   recursos:     0 madera  1 piedra  2 fibra  3 cuerda  4 comida
#   herramientas: 5 hacha   6 pico    7 lanza
#   estructuras:  8 fogata  9 refugio 10 telar 11 almacen
# ----------------------------------------------------------------------------

def ic_madera(d, ox):
    wood = (150, 104, 58, 255)
    wood_d = (112, 76, 42, 255)
    ring = (180, 140, 96, 255)
    outline = (70, 46, 26, 255)
    d.rectangle([ox + 2, 6, ox + 13, 11], fill=wood, outline=outline)
    d.ellipse([ox + 1, 6, ox + 5, 11], fill=ring, outline=outline)
    d.ellipse([ox + 2, 7, ox + 4, 10], fill=wood_d)
    d.line([ox + 9, 6, ox + 9, 11], fill=wood_d)


def ic_piedra(d, ox):
    gray = (150, 150, 158, 255)
    gray_d = (110, 110, 120, 255)
    gray_h = (192, 192, 200, 255)
    outline = (66, 66, 76, 255)
    d.polygon([(ox + 3, 12), (ox + 5, 5), (ox + 11, 5), (ox + 13, 12)],
              fill=gray, outline=outline)
    d.polygon([(ox + 8, 12), (ox + 11, 5), (ox + 13, 12)], fill=gray_d)
    d.polygon([(ox + 5, 5), (ox + 8, 5), (ox + 6, 8)], fill=gray_h)


def ic_fibra(d, ox):
    tan = (200, 178, 110, 255)
    tan_d = (164, 142, 84, 255)
    green = (120, 168, 90, 255)
    for sx, col in [(4, tan), (7, green), (10, tan_d), (6, tan), (9, green)]:
        d.line([ox + sx, 14, ox + sx - 1, 3], fill=col, width=1)
    d.line([ox + 3, 14, ox + 12, 13], fill=tan_d)


def ic_cuerda(d, ox):
    rope = (174, 132, 78, 255)
    rope_d = (132, 96, 54, 255)
    outline = (88, 62, 34, 255)
    d.ellipse([ox + 3, 4, ox + 13, 14], fill=rope, outline=outline)
    d.ellipse([ox + 6, 7, ox + 10, 11], fill=(0, 0, 0, 0))
    d.ellipse([ox + 6, 7, ox + 10, 11], outline=outline)
    for a in range(4, 13, 2):
        d.line([ox + a, 4, ox + a - 1, 14], fill=rope_d)


def ic_comida(d, ox):
    # coco partido
    husk = (110, 74, 46, 255)
    husk_d = (84, 56, 34, 255)
    meat = (244, 238, 224, 255)
    outline = (60, 40, 24, 255)
    d.ellipse([ox + 3, 4, ox + 13, 14], fill=husk, outline=outline)
    d.ellipse([ox + 5, 6, ox + 11, 12], fill=meat)
    d.point((ox + 7, 8), fill=husk_d)
    d.point((ox + 9, 9), fill=husk_d)


def ic_hacha(d, ox):
    handle = (146, 100, 56, 255)
    head = (170, 172, 180, 255)
    head_d = (120, 122, 132, 255)
    outline = (60, 60, 70, 255)
    d.line([ox + 5, 14, ox + 10, 3], fill=handle, width=2)
    d.polygon([(ox + 8, 2), (ox + 13, 4), (ox + 11, 8), (ox + 7, 6)],
              fill=head, outline=outline)
    d.polygon([(ox + 13, 4), (ox + 11, 8), (ox + 12, 6)], fill=head_d)


def ic_pico(d, ox):
    handle = (146, 100, 56, 255)
    head = (150, 152, 160, 255)
    outline = (60, 60, 70, 255)
    d.line([ox + 8, 14, ox + 8, 5], fill=handle, width=2)
    d.arc([ox + 2, 1, ox + 14, 11], 200, 340, fill=head, width=2)
    d.line([ox + 2, 5, ox + 4, 4], fill=outline)
    d.line([ox + 14, 5, ox + 12, 4], fill=outline)


def ic_lanza(d, ox):
    shaft = (150, 108, 62, 255)
    tip = (180, 188, 196, 255)
    tip_d = (120, 130, 140, 255)
    outline = (60, 60, 70, 255)
    d.line([ox + 5, 14, ox + 10, 4], fill=shaft, width=1)
    d.polygon([(ox + 11, 1), (ox + 13, 6), (ox + 9, 6)], fill=tip, outline=outline)
    d.polygon([(ox + 11, 1), (ox + 13, 6), (ox + 11, 6)], fill=tip_d)


def ic_fogata(d, ox):
    log = (132, 92, 52, 255)
    log_d = (98, 66, 38, 255)
    flame = (244, 150, 40, 255)
    flame_h = (250, 224, 90, 255)
    outline = (70, 46, 26, 255)
    d.line([ox + 3, 13, ox + 13, 11], fill=log, width=2)
    d.line([ox + 3, 11, ox + 13, 13], fill=log_d, width=2)
    d.polygon([(ox + 8, 2), (ox + 11, 9), (ox + 5, 9)], fill=flame, outline=outline)
    d.polygon([(ox + 8, 5), (ox + 10, 9), (ox + 6, 9)], fill=flame_h)


def ic_refugio(d, ox):
    leaf = (60, 140, 74, 255)
    leaf_d = (44, 110, 58, 255)
    post = (140, 98, 56, 255)
    outline = (30, 70, 40, 255)
    d.line([ox + 4, 14, ox + 4, 9], fill=post, width=1)
    d.line([ox + 12, 14, ox + 12, 9], fill=post, width=1)
    d.polygon([(ox + 8, 2), (ox + 14, 9), (ox + 2, 9)], fill=leaf, outline=outline)
    d.polygon([(ox + 8, 2), (ox + 14, 9), (ox + 8, 9)], fill=leaf_d)


def ic_telar(d, ox):
    wood = (146, 104, 60, 255)
    wood_d = (110, 78, 44, 255)
    cloth = (210, 196, 150, 255)
    d.rectangle([ox + 2, 3, ox + 3, 14], fill=wood)
    d.rectangle([ox + 12, 3, ox + 13, 14], fill=wood)
    d.rectangle([ox + 2, 3, ox + 13, 4], fill=wood_d)
    for yy in (7, 9, 11):
        d.line([ox + 3, yy, ox + 12, yy], fill=cloth)


def ic_almacen(d, ox):
    wood = (158, 116, 70, 255)
    wood_d = (120, 86, 50, 255)
    outline = (78, 54, 30, 255)
    d.rectangle([ox + 3, 5, ox + 13, 14], fill=wood, outline=outline)
    d.line([ox + 3, 9, ox + 13, 9], fill=wood_d)
    d.line([ox + 8, 5, ox + 8, 14], fill=wood_d)
    d.line([ox + 3, 5, ox + 13, 5], fill=(196, 160, 110, 255))


def ic_tablon(d, ox):
    # tablones refinados apilados (más claros que la madera bruta)
    light = (196, 158, 104, 255)
    light_d = (164, 128, 80, 255)
    outline = (96, 66, 38, 255)
    d.rectangle([ox + 2, 5, ox + 13, 7], fill=light, outline=outline)
    d.rectangle([ox + 2, 8, ox + 13, 10], fill=light_d, outline=outline)
    d.rectangle([ox + 2, 11, ox + 13, 13], fill=light, outline=outline)


def ic_cobre(d, ox):
    # pepita/mineral de cobre (naranja con veta)
    cu = (210, 120, 60, 255)
    cu_h = (244, 168, 104, 255)
    cu_d = (158, 84, 42, 255)
    outline = (96, 50, 26, 255)
    d.polygon([(ox + 4, 11), (ox + 6, 5), (ox + 11, 6), (ox + 12, 12)], fill=cu, outline=outline)
    d.polygon([(ox + 9, 6), (ox + 12, 12), (ox + 10, 12)], fill=cu_d)
    d.line([ox + 6, 8, ox + 9, 9], fill=cu_h)


def ic_banco_trabajo(d, ox):
    wood = (150, 104, 58, 255)
    wood_d = (112, 76, 42, 255)
    metal = (170, 172, 180, 255)
    outline = (78, 52, 28, 255)
    d.rectangle([ox + 2, 6, ox + 14, 8], fill=wood, outline=outline)  # tablero
    d.rectangle([ox + 3, 8, ox + 4, 14], fill=wood_d)  # patas
    d.rectangle([ox + 12, 8, ox + 13, 14], fill=wood_d)
    d.rectangle([ox + 6, 3, ox + 7, 6], fill=metal)  # herramienta
    d.polygon([(ox + 9, 3), (ox + 12, 4), (ox + 10, 6)], fill=metal)


def ic_mina_cobre(d, ox):
    rock = (132, 132, 140, 255)
    rock_d = (98, 98, 108, 255)
    cu = (214, 124, 64, 255)
    handle = (146, 100, 56, 255)
    metal = (180, 182, 190, 255)
    outline = (70, 70, 80, 255)
    d.ellipse([ox + 2, 7, ox + 13, 15], fill=rock, outline=outline)
    d.ellipse([ox + 8, 10, ox + 12, 14], fill=rock_d)
    d.ellipse([ox + 4, 9, ox + 6, 11], fill=cu)  # veta de cobre
    d.line([ox + 9, 2, ox + 6, 7], fill=handle, width=2)  # pico
    d.line([ox + 5, 2, ox + 11, 4], fill=metal, width=2)


def ic_choza(d, ox):
    wall = (158, 120, 74, 255)
    wall_d = (124, 92, 56, 255)
    roof = (96, 150, 78, 255)
    roof_d = (70, 120, 58, 255)
    outline = (60, 44, 26, 255)
    d.rectangle([ox + 4, 8, ox + 12, 14], fill=wall, outline=outline)  # pared
    d.rectangle([ox + 7, 10, ox + 9, 14], fill=wall_d)  # puerta
    d.polygon([(ox + 2, 8), (ox + 8, 2), (ox + 14, 8)], fill=roof, outline=outline)  # techo
    d.polygon([(ox + 8, 2), (ox + 14, 8), (ox + 8, 8)], fill=roof_d)


ICON_DRAWERS = [
    ic_madera, ic_piedra, ic_fibra, ic_cuerda, ic_comida,
    ic_hacha, ic_pico, ic_lanza,
    ic_fogata, ic_refugio, ic_telar, ic_almacen,
    ic_tablon, ic_cobre, ic_banco_trabajo, ic_mina_cobre, ic_choza,
]

icons = Image.new("RGBA", (TILE * len(ICON_DRAWERS), TILE), (0, 0, 0, 0))
idraw = ImageDraw.Draw(icons)
for i, fn in enumerate(ICON_DRAWERS):
    fn(idraw, i * TILE)
icons.save(OUT_ICONS)


# ----------------------------------------------------------------------------
# Arte ISOMÉTRICO
#   iso_tiles.png:   tiles diamante 32x16 (suelo). Frames: 0 aguaA 1 aguaB
#                    2 arena 3 pasto 4 pasto-flores
#   iso_objects.png: objetos verticales 32x48 (billboards), base en (16,40).
#                    Frames: 0 palma 1 arbol 2 pino 3 arbusto 4 bayas 5 roca
# ----------------------------------------------------------------------------

ISO_W, ISO_H = 32, 16
OBJ_W, OBJ_H = 32, 48


def diamond_metric(x, y, w=ISO_W, h=ISO_H):
    return abs((x + 0.5) - w / 2) / (w / 2) + abs((y + 0.5) - h / 2) / (h / 2)


def iso_ground(px, ox, base, dark, light, seed, water_frame=None):
    """Rellena un diamante 32x16 con textura; corners quedan transparentes."""
    for y in range(ISO_H):
        for x in range(ISO_W):
            m = diamond_metric(x, y)
            if m > 1.0:
                continue
            if water_frame is not None:
                v = math.sin(x * 0.6 + y * 1.1 + water_frame * 3.0)
                if v > 0.8:
                    c = light
                elif v > 0.2:
                    c = lerp(base, light, 0.4)
                else:
                    c = base
            else:
                r = hash01(ox + x, y, seed)
                c = base
                if r < 0.16:
                    c = dark
                elif r > 0.86:
                    c = light
            if m > 0.84:  # borde más oscuro para definir el tile
                c = lerp(c, (0, 0, 0, 255), 0.18)
            px[ox + x, y] = c


def iso_foam(px, ox):
    """Agua de orilla: base de agua + anillo claro de espuma cerca del borde."""
    base = (60, 130, 190, 255)
    foam = (200, 226, 240, 255)
    foam_d = (150, 196, 224, 255)
    for y in range(ISO_H):
        for x in range(ISO_W):
            m = diamond_metric(x, y)
            if m > 1.0:
                continue
            if m > 0.72:
                c = foam if hash01(ox + x, y, 5) > 0.4 else foam_d
            else:
                c = base
            px[ox + x, y] = c


ISO_TILE_COUNT = 8
iso_tiles = Image.new("RGBA", (ISO_W * ISO_TILE_COUNT, ISO_H), (0, 0, 0, 0))
itpx = iso_tiles.load()
iso_ground(itpx, 0 * ISO_W, (48, 110, 178, 255), (38, 92, 156, 255), (122, 182, 226, 255), 0, water_frame=0)
iso_ground(itpx, 1 * ISO_W, (48, 110, 178, 255), (38, 92, 156, 255), (122, 182, 226, 255), 0, water_frame=1)
iso_ground(itpx, 2 * ISO_W, (228, 206, 148, 255), (204, 182, 124, 255), (240, 224, 176, 255), 31)
iso_ground(itpx, 3 * ISO_W, (82, 158, 86, 255), (60, 130, 66, 255), (108, 182, 104, 255), 11)
iso_ground(itpx, 4 * ISO_W, (82, 158, 86, 255), (60, 130, 66, 255), (108, 182, 104, 255), 11)
iso_foam(itpx, 5 * ISO_W)  # 5 espuma/orilla
iso_ground(itpx, 6 * ISO_W, (60, 132, 70, 255), (44, 106, 56, 255), (84, 158, 84, 255), 17)  # 6 pasto frondoso
iso_ground(itpx, 7 * ISO_W, (150, 120, 80, 255), (124, 98, 64, 255), (176, 146, 104, 255), 23)  # 7 tierra/claro
# flores en el tile 4 (centro del diamante)
idraw2 = ImageDraw.Draw(iso_tiles)
for fx, fy, col in [(12, 6, (250, 240, 120, 255)), (18, 8, (240, 240, 250, 255)),
                    (15, 10, (235, 110, 130, 255)), (20, 6, (250, 240, 120, 255))]:
    ox4 = 4 * ISO_W
    idraw2.point((ox4 + fx, fy), fill=col)
    idraw2.point((ox4 + fx - 1, fy), fill=lerp(col, (255, 255, 255, 255), 0.4))
    idraw2.point((ox4 + fx + 1, fy), fill=lerp(col, (255, 255, 255, 255), 0.4))
iso_tiles.save(OUT_ISO_TILES)


def obj_shadow(d, ox):
    d.ellipse([ox + 5, 36, ox + 27, 45], fill=(0, 0, 0, 70))


def obj_tree(d, ox):
    obj_shadow(d, ox)
    trunk = (104, 70, 42, 255); trunk_d = (74, 48, 28, 255)
    leaf = (50, 130, 64, 255); leaf_d = (34, 102, 48, 255); leaf_h = (96, 178, 92, 255)
    outline = (26, 62, 34, 255)
    d.rectangle([ox + 14, 26, ox + 18, 41], fill=trunk)
    d.line([ox + 18, 26, ox + 18, 41], fill=trunk_d)
    for cx, cy, r in [(16, 16, 11), (9, 21, 7), (23, 21, 7), (16, 25, 8)]:
        d.ellipse([ox + cx - r, cy - r, ox + cx + r, cy + r], fill=leaf, outline=outline)
    d.ellipse([ox + 14, 20, ox + 26, 30], fill=leaf_d)
    d.ellipse([ox + 7, 9, ox + 16, 18], fill=leaf_h)


def obj_palm(d, ox):
    obj_shadow(d, ox)
    trunk = (150, 110, 64, 255); trunk_d = (112, 80, 44, 255)
    frond = (52, 142, 72, 255); frond_d = (36, 108, 54, 255)
    coco = (96, 64, 40, 255); outline = (28, 60, 36, 255)
    d.line([ox + 16, 41, ox + 14, 12], fill=trunk, width=3)
    d.line([ox + 16, 41, ox + 14, 12], fill=trunk_d, width=1)
    d.ellipse([ox + 11, 11, ox + 14, 14], fill=coco)
    d.ellipse([ox + 15, 11, ox + 18, 14], fill=coco)
    d.line([ox + 14, 11, ox + 2, 14], fill=frond, width=2)
    d.line([ox + 14, 11, ox + 28, 14], fill=frond, width=2)
    d.line([ox + 14, 11, ox + 6, 3], fill=frond_d, width=2)
    d.line([ox + 14, 11, ox + 24, 3], fill=frond_d, width=2)
    d.line([ox + 14, 11, ox + 16, 1], fill=frond, width=2)
    d.ellipse([ox + 11, 8, ox + 17, 14], fill=frond, outline=outline)


def obj_pine(d, ox):
    obj_shadow(d, ox)
    trunk = (104, 70, 42, 255); green = (44, 116, 62, 255)
    green_d = (32, 92, 50, 255); outline = (24, 60, 36, 255)
    d.rectangle([ox + 14, 38, ox + 18, 42], fill=trunk)
    layers = [(4, 40, 28, 28), (6, 30, 26, 18), (8, 20, 24, 8), (10, 12, 22, 2)]
    for x0, y0, x1, y1 in layers:
        midx = (x0 + x1) // 2
        d.polygon([(ox + midx, y1), (ox + x0, y0), (ox + x1, y0)], fill=green, outline=outline)
        d.polygon([(ox + midx + 1, y1 + 1), (ox + midx + 3, y0), (ox + x1, y0)], fill=green_d)


def obj_bush(d, ox):
    obj_shadow(d, ox)
    green = (66, 142, 72, 255); green_d = (48, 116, 60, 255)
    green_h = (98, 172, 92, 255); outline = (30, 80, 42, 255)
    d.ellipse([ox + 4, 26, ox + 28, 43], fill=green, outline=outline)
    d.ellipse([ox + 11, 20, ox + 25, 36], fill=green, outline=outline)
    d.ellipse([ox + 15, 32, ox + 26, 43], fill=green_d)
    d.ellipse([ox + 7, 26, ox + 14, 33], fill=green_h)


def obj_berry(d, ox):
    obj_bush(d, ox)
    berry = (224, 64, 86, 255); berry_h = (250, 130, 140, 255)
    for bx, by in [(10, 30), (18, 24), (22, 34), (14, 38), (24, 28)]:
        d.ellipse([ox + bx, by, ox + bx + 3, by + 3], fill=berry)
        d.point((ox + bx + 1, by + 1), fill=berry_h)


def obj_rock(d, ox):
    obj_shadow(d, ox)
    gray = (146, 146, 154, 255); gray_d = (108, 108, 118, 255)
    gray_h = (188, 188, 196, 255); outline = (70, 70, 80, 255)
    d.ellipse([ox + 4, 26, ox + 28, 43], fill=gray, outline=outline)
    d.ellipse([ox + 17, 32, ox + 28, 43], fill=gray_d)
    d.ellipse([ox + 8, 28, ox + 16, 34], fill=gray_h)


ISO_OBJECTS = [obj_palm, obj_tree, obj_pine, obj_bush, obj_berry, obj_rock]
iso_objects = Image.new("RGBA", (OBJ_W * len(ISO_OBJECTS), OBJ_H), (0, 0, 0, 0))
iodraw = ImageDraw.Draw(iso_objects)
for i, fn in enumerate(ISO_OBJECTS):
    fn(iodraw, i * OBJ_W)
iso_objects.save(OUT_ISO_OBJECTS)


# ----------------------------------------------------------------------------
# Survivor spritesheet: 4 filas (down, left, right, up) x 4 frames
# ----------------------------------------------------------------------------

FRAMES = 4
ROWS = ["down", "left", "right", "up"]
sheet = Image.new("RGBA", (TILE * FRAMES, TILE * len(ROWS)), (0, 0, 0, 0))
sdraw = ImageDraw.Draw(sheet)

skin = (236, 188, 148, 255)
skin_d = (200, 150, 110, 255)
shirt = (70, 130, 104, 255)
shirt_d = (50, 100, 80, 255)
pants = (70, 64, 96, 255)
hair = (96, 64, 40, 255)
outline = (32, 28, 30, 255)

for row_i, direction in enumerate(ROWS):
    for f in range(FRAMES):
        ox, oy = f * TILE, row_i * TILE
        bob = 1 if f % 2 == 1 else 0
        step = 1 if f in (1, 3) else 0
        # cabeza
        sdraw.ellipse([ox + 5, oy + 2 + bob, ox + 10, oy + 7 + bob], fill=skin, outline=outline)
        sdraw.rectangle([ox + 5, oy + 2 + bob, ox + 10, oy + 3 + bob], fill=hair)
        # ojos segun direccion
        if direction == "down":
            sdraw.point((ox + 6, oy + 5 + bob), fill=outline)
            sdraw.point((ox + 9, oy + 5 + bob), fill=outline)
        elif direction == "left":
            sdraw.point((ox + 6, oy + 5 + bob), fill=outline)
        elif direction == "right":
            sdraw.point((ox + 9, oy + 5 + bob), fill=outline)
        # torso
        sdraw.rectangle([ox + 5, oy + 7 + bob, ox + 10, oy + 12 + bob], fill=shirt, outline=outline)
        sdraw.line([ox + 10, oy + 8 + bob, ox + 10, oy + 11 + bob], fill=shirt_d)
        # brazos (oscilan al caminar)
        sdraw.rectangle([ox + 4, oy + 8 + bob - step, ox + 4, oy + 10 + bob - step], fill=skin_d)
        sdraw.rectangle([ox + 11, oy + 8 + bob + step, ox + 11, oy + 10 + bob + step], fill=skin_d)
        # piernas (alternan paso)
        lift_l = 1 if f == 1 else 0
        lift_r = 1 if f == 3 else 0
        sdraw.rectangle([ox + 6, oy + 13 + bob - lift_l, ox + 7, oy + 15 + bob - lift_l], fill=pants)
        sdraw.rectangle([ox + 8, oy + 13 + bob - lift_r, ox + 9, oy + 15 + bob - lift_r], fill=pants)

sheet.save(OUT_SURVIVOR)

print(
    f"Arte generado: {OUT_TILES} ({TILE_COUNT} tiles), "
    f"{OUT_ICONS} ({len(ICON_DRAWERS)} iconos), "
    f"{OUT_ISO_TILES} ({ISO_TILE_COUNT} tiles iso), "
    f"{OUT_ISO_OBJECTS} ({len(ISO_OBJECTS)} objetos iso) y {OUT_SURVIVOR}"
)
