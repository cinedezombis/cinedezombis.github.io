"""Logotipo y símbolo del atlas: convierte las imágenes originales (logo/original-*.png) en SVG de dos capas.

La capa negra y la roja se trazan por separado con potrace y toman los colores de la web,
con su versión para el modo oscuro. Uso, desde la raíz del repositorio:

    pip install potracer pillow numpy
    python3 logo/vectorizar.py

Escribe estatico/img/logo.svg (cabecera) y estatico/img/simbolo.svg (portada, avatar e icono).
"""
from pathlib import Path

import numpy as np
import potrace
from PIL import Image, ImageFilter

RAIZ = Path(__file__).resolve().parent.parent
# Los mismos colores que --tinta y --sangre en estatico/css/estilo.css (claro y oscuro)
ESTILO = ("<style>.t{fill:#161616}.s{fill:#8a1a12}"
          "@media (prefers-color-scheme: dark){.t{fill:#e7e2d8}.s{fill:#d4442f}}</style>")


def capas(ruta, escala=2):
    im = Image.open(ruta).convert("RGB")
    im = im.resize((im.width * escala, im.height * escala), Image.LANCZOS).filter(ImageFilter.GaussianBlur(0.8))
    a = np.asarray(im).astype(int)
    r, g, b = a[..., 0], a[..., 1], a[..., 2]
    rojo = (r - np.maximum(g, b) > 45) & (r > 70)
    negro = ((r + g + b) / 3 < 115) & ~rojo
    return rojo, negro


def dilatar(m, n):
    return np.asarray(Image.fromarray((m * 255).astype("uint8")).filter(ImageFilter.MaxFilter(2 * n + 1))) > 127


def trazar(mascara, motas=30):
    curvas = potrace.Bitmap(~mascara).trace(turdsize=motas, turnpolicy=potrace.POTRACE_TURNPOLICY_MINORITY,
                                            alphamax=1.0, opticurve=True, opttolerance=0.5)
    f = lambda p: f"{p.x:.0f} {p.y:.0f}"
    partes = []
    for c in curvas:
        partes.append("M" + f(c.start_point))
        for s in c.segments:
            partes.append("L" + f(s.c) + "L" + f(s.end_point) if s.is_corner
                          else "C" + f(s.c1) + " " + f(s.c2) + " " + f(s.end_point))
        partes.append("Z")
    return "".join(partes)


def vectorizar(origen, destino, margen=12):
    rojo, negro = capas(origen)
    ys, xs = np.where(rojo | negro)
    x0, x1, y0, y1 = xs.min() - margen, xs.max() + margen, ys.min() - margen, ys.max() + margen
    # La capa roja se ensancha un poco por debajo de la negra para que no queden rendijas entre ambas
    svg = (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="{x0} {y0} {x1 - x0} {y1 - y0}" '
           f'width="{(x1 - x0) // 2}" height="{(y1 - y0) // 2}">{ESTILO}'
           f'<path class="s" fill-rule="evenodd" d="{trazar(dilatar(rojo, 2))}"/>'
           f'<path class="t" fill-rule="evenodd" d="{trazar(negro)}"/></svg>')
    (RAIZ / destino).write_text(svg, encoding="utf-8")
    print(destino, f"{len(svg) // 1024} KB", (x1 - x0) // 2, "×", (y1 - y0) // 2)


if __name__ == "__main__":
    vectorizar(RAIZ / "logo" / "original-logotipo.png", "estatico/img/logo.svg")
    vectorizar(RAIZ / "logo" / "original-simbolo.png", "estatico/img/simbolo.svg")
