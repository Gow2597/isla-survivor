"""
Divide las laminas de referencia (Gemini) en sus secciones y las organiza en
carpetas por categoria, dejando las laminas completas renombradas en _laminas/.

  assets/referencia/
    _laminas/<nombre-descriptivo>.png        (lamina completa, renombrada)
    <categoria>/<seccion>.png                (recorte de cada seccion)

Las cajas de recorte son fracciones (0..1) leidas sobre una rejilla; son
"razonablemente precisas" por seccion, no recortes pixel-perfect de cada objeto.

Uso:  python scripts/split_refs.py
"""
import glob
import os
from PIL import Image

SRC_GLOB = "assets/Gemini_Generated_Image_*.png"
OUT = "assets/referencia"

# key (token de 6 chars en el nombre original) -> nombre descriptivo de la lamina
SHEETS = {
    "393g9l": "terreno-costa-suelos-flora",
    "y3dgxy": "terreno-mar-orilla",
    "pdn2p6": "personaje-y-terreno-base",
    "crb2un": "fauna-peligros",
    "7mr2nk": "fauna-flora-tropical",
    "ang854": "recursos-herramientas-estructuras",
    "lognou": "recursos-profundidad",
    "esz2ei": "hud-progresion-combate",
    "te41lm": "construccion-sistema",
    "wov5xn": "automatizacion-sistemas",
}

# (key, categoria, nombre, x0, y0, x1, y1)  -- coords en fraccion 0..1
SPLITS = [
    # --- terreno ---
    ("393g9l", "terreno", "costa-interfaz", 0.00, 0.07, 0.49, 1.00),
    ("393g9l", "terreno", "suelos-interior", 0.49, 0.07, 1.00, 0.40),
    ("393g9l", "terreno", "flora-tiles", 0.49, 0.40, 0.78, 1.00),
    ("393g9l", "terreno", "escena-costera", 0.78, 0.40, 1.00, 1.00),
    ("y3dgxy", "terreno", "mar-superficie", 0.00, 0.12, 0.40, 1.00),
    ("y3dgxy", "terreno", "orilla-shoreline", 0.40, 0.30, 1.00, 0.52),
    ("y3dgxy", "terreno", "elementos-costeros", 0.40, 0.55, 0.72, 1.00),
    ("y3dgxy", "terreno", "fondo-oceanico", 0.72, 0.55, 1.00, 1.00),
    ("pdn2p6", "terreno", "terreno-arena-jungla", 0.00, 0.62, 0.60, 1.00),
    ("pdn2p6", "terreno", "paleta-terreno", 0.60, 0.06, 1.00, 1.00),
    # --- personaje ---
    ("pdn2p6", "personaje", "personaje-base", 0.00, 0.06, 0.40, 0.62),
    ("y3dgxy", "personaje", "survivor-mini", 0.40, 0.05, 0.70, 0.30),
    ("ang854", "personaje", "survivor-herramienta", 0.30, 0.04, 0.56, 0.32),
    # --- fauna-flora ---
    ("crb2un", "fauna-flora", "depredadores-costeros", 0.00, 0.08, 0.335, 1.00),
    ("crb2un", "fauna-flora", "peligros-jungla", 0.335, 0.08, 0.665, 1.00),
    ("crb2un", "fauna-flora", "depredadores-pantano", 0.665, 0.08, 1.00, 1.00),
    ("7mr2nk", "fauna-flora", "fauna-interactiva", 0.00, 0.08, 0.42, 0.52),
    ("7mr2nk", "fauna-flora", "flora-cosechable", 0.42, 0.08, 1.00, 0.52),
    ("7mr2nk", "fauna-flora", "variantes-arbol", 0.00, 0.52, 0.62, 1.00),
    ("7mr2nk", "fauna-flora", "escena-jungla", 0.62, 0.52, 1.00, 1.00),
    # --- recursos ---
    ("ang854", "recursos", "recursos-basicos", 0.00, 0.08, 0.30, 1.00),
    ("lognou", "recursos", "profundidad-arbol", 0.00, 0.08, 0.50, 0.55),
    ("lognou", "recursos", "recursos-intermedios", 0.00, 0.55, 0.50, 1.00),
    ("lognou", "recursos", "alga-marina", 0.50, 0.08, 0.78, 0.42),
    ("lognou", "recursos", "iconos-cosechados", 0.50, 0.42, 0.75, 0.60),
    ("lognou", "recursos", "arbol-ambiental", 0.74, 0.40, 1.00, 1.00),
    # --- herramientas / equipo ---
    ("ang854", "herramientas", "herramientas-iniciales", 0.30, 0.34, 0.56, 1.00),
    ("esz2ei", "herramientas", "equipo-tier1", 0.00, 0.30, 0.30, 0.58),
    ("esz2ei", "herramientas", "equipo-tier2", 0.30, 0.30, 0.78, 0.58),
    # --- construccion ---
    ("ang854", "construccion", "estructuras-simples", 0.54, 0.30, 1.00, 1.00),
    ("te41lm", "construccion", "tier1-construccion", 0.00, 0.08, 0.36, 1.00),
    ("te41lm", "construccion", "tier2-construccion", 0.36, 0.08, 0.72, 1.00),
    ("te41lm", "construccion", "especializada", 0.72, 0.08, 1.00, 1.00),
    # --- hud / progresion / combate ---
    ("esz2ei", "hud", "barra-progresion", 0.00, 0.07, 0.30, 0.30),
    ("esz2ei", "hud", "recursos-refinados", 0.30, 0.07, 0.78, 0.30),
    ("esz2ei", "hud", "contador-idle", 0.78, 0.05, 1.00, 0.30),
    ("esz2ei", "hud", "chaleco-armadura", 0.78, 0.30, 1.00, 0.78),
    ("esz2ei", "hud", "combate", 0.00, 0.58, 0.78, 1.00),
    ("esz2ei", "hud", "minimapa", 0.78, 0.78, 1.00, 1.00),
    # --- automatizacion ---
    ("wov5xn", "automatizacion", "recoleccion-automatica", 0.00, 0.08, 0.35, 1.00),
    ("wov5xn", "automatizacion", "logistica-transporte", 0.35, 0.08, 0.68, 1.00),
    ("wov5xn", "automatizacion", "energia-control", 0.68, 0.08, 1.00, 1.00),
]


def find_sources():
    """Mapea key (token de 6 chars) -> ruta de la lamina.

    Prefiere las laminas ya renombradas en _laminas/; si no, cae a los archivos
    originales 'Gemini_Generated_Image_*' en assets/. Asi el script sigue
    funcionando despues de borrar los originales con nombre criptico.
    """
    found = {}
    for key, nice in SHEETS.items():
        renamed = os.path.join(OUT, "_laminas", f"{nice}.png")
        if os.path.exists(renamed):
            found[key] = renamed
    for path in glob.glob(SRC_GLOB):
        token = os.path.basename(path)[23:29]
        found.setdefault(token, path)
    return found


def main():
    sources = find_sources()
    missing = [k for k in SHEETS if k not in sources]
    if missing:
        print("AVISO: no se encontraron laminas para:", missing)

    os.makedirs(os.path.join(OUT, "_laminas"), exist_ok=True)

    # cache de imagenes abiertas
    images = {k: Image.open(p).convert("RGBA") for k, p in sources.items()}

    manifest = {}
    for key, cat, name, x0, y0, x1, y1 in SPLITS:
        if key not in images:
            continue
        im = images[key]
        w, h = im.size
        box = (int(x0 * w), int(y0 * h), int(x1 * w), int(y1 * h))
        crop = im.crop(box)
        cat_dir = os.path.join(OUT, cat)
        os.makedirs(cat_dir, exist_ok=True)
        crop.save(os.path.join(cat_dir, f"{name}.png"))
        manifest.setdefault(cat, []).append(name)

    # mover (renombrar) las laminas completas a _laminas/
    for key, nice in SHEETS.items():
        if key in sources:
            dst = os.path.join(OUT, "_laminas", f"{nice}.png")
            images[key].save(dst)

    # escribir indice
    lines = ["# Indice de referencia\n",
             "Laminas completas en `_laminas/`. Secciones recortadas por categoria.\n"]
    total = 0
    for cat in sorted(manifest):
        lines.append(f"\n## {cat}\n")
        for n in sorted(manifest[cat]):
            lines.append(f"- {n}")
            total += 1
    with open(os.path.join(OUT, "INDICE.md"), "w", encoding="utf-8") as fh:
        fh.write("\n".join(lines) + "\n")

    print(f"Listo: {total} secciones en {len(manifest)} categorias + "
          f"{len(SHEETS)} laminas en _laminas/")


if __name__ == "__main__":
    main()
