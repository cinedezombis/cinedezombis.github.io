"""Logotipo y símbolo del atlas, en SVG, a partir de las imágenes originales de esta carpeta.

- Logotipo (estatico/img/logo.svg): las letras se componen con Anton (la tipografía a la que imita la
  imagen original, licencia OFL), así quedan nítidas a cualquier tamaño; el globo de la «O» y la
  salpicadura de la «i» se trazan desde original-logotipo.png.
- Símbolo (estatico/img/simbolo.svg): se traza entero desde original-simbolo.png.

Los colores son los de la web (--tinta y --sangre), con su versión para el modo oscuro. Uso, desde la raíz:

    pip install potracer uharfbuzz fonttools pillow numpy
    python3 logo/vectorizar.py
"""
import re
from pathlib import Path

import numpy as np
import potrace
import uharfbuzz as hb
from fontTools.pens.boundsPen import BoundsPen
from fontTools.pens.svgPathPen import SVGPathPen
from fontTools.pens.transformPen import TransformPen
from fontTools.ttLib import TTFont
from PIL import Image, ImageFilter

AQUI = Path(__file__).resolve().parent
RAIZ = AQUI.parent
ESTILO = ("<style>.t{fill:#161616}.s{fill:#8a1a12}"
          "@media (prefers-color-scheme: dark){.t{fill:#e7e2d8}.s{fill:#d4442f}}</style>")


# --- Trazado de imágenes -------------------------------------------------------------------------
def capas(ruta, escala=3):
    im = Image.open(ruta).convert("RGB")
    im = im.resize((im.width * escala, im.height * escala), Image.LANCZOS).filter(ImageFilter.GaussianBlur(0.6))
    a = np.asarray(im).astype(int)
    r, g, b = a[..., 0], a[..., 1], a[..., 2]
    rojo = (r - np.maximum(g, b) > 45) & (r > 70)
    negro = ((r + g + b) / 3 < 120) & ~rojo
    return rojo, negro


def dilatar(m, n):
    return np.asarray(Image.fromarray((m * 255).astype("uint8")).filter(ImageFilter.MaxFilter(2 * n + 1))) > 127


def trazar(mascara, escala, dx=0.0, dy=0.0, motas=40):
    """Trazado en coordenadas de la imagen original (sin escalar), desplazado (dx, dy)."""
    curvas = potrace.Bitmap(~mascara).trace(turdsize=motas, turnpolicy=potrace.POTRACE_TURNPOLICY_MINORITY,
                                            alphamax=1.0, opticurve=True, opttolerance=0.4)
    f = lambda p: f"{p.x / escala + dx:.0f} {p.y / escala + dy:.0f}"
    partes = []
    for c in curvas:
        partes.append("M" + f(c.start_point))
        for s in c.segments:
            partes.append("L" + f(s.c) + "L" + f(s.end_point) if s.is_corner
                          else "C" + f(s.c1) + " " + f(s.c2) + " " + f(s.end_point))
        partes.append("Z")
    return "".join(partes)


# --- Letras con Anton ----------------------------------------------------------------------------
FUENTE = AQUI / "Anton-Regular.ttf"
tt = TTFont(FUENTE)
glifos = tt.getGlyphSet()
orden = tt.getGlyphOrder()
hb_font = hb.Font(hb.Face(hb.Blob.from_file_path(str(FUENTE))))
CAP = tt["OS/2"].sCapHeight
ESTRECHO = 0.87   # las letras de la imagen original son algo más estrechas que Anton


def palabra(texto, x, base, alto, alto_y=None):
    """Compone una palabra con su interletraje; devuelve (trazado, x final, caja)."""
    buf = hb.Buffer(); buf.add_str(texto); buf.guess_segment_properties()
    hb.shape(hb_font, buf, {"kern": True})
    sx = alto / CAP * ESTRECHO; sy = (alto_y or alto) / CAP
    pen = SVGPathPen(glifos)
    caja = BoundsPen(glifos)
    for info, pos in zip(buf.glyph_infos, buf.glyph_positions):
        nombre = orden[info.codepoint]
        t = (sx, 0, 0, -sy, x + pos.x_offset * sx, base)
        glifos[nombre].draw(TransformPen(pen, t)); glifos[nombre].draw(TransformPen(caja, t))
        x += pos.x_advance * sx
    return re.sub(r"(\d+\.\d)\d+", r"\1", pen.getCommands()), x, caja.bounds


def logotipo():
    """Reproduce la composición de la imagen original: mismas medidas (en píxeles de la imagen)."""
    escala = 3
    rojo, negro = capas(AQUI / "original-logotipo.png", escala)
    X = lambda v: int(v * escala)
    BASE, ALTO, ALTO_PEQ = 462, 214, 188          # línea base, mayúsculas y «DEL»/«DE» en la imagen original
    trazos, cajas = [], []
    x = 67
    for texto, alto, hueco in [("ATLAS", ALTO, 42), ("DEL", ALTO_PEQ, 38), ("CINE", ALTO, 37), ("DE", ALTO_PEQ, 52), ("Z", ALTO, 0)]:
        d, x, c = palabra(texto, x, BASE, alto); trazos.append(d); cajas.append(c); x += hueco
    # Globo: en la imagen, el aro va de x=1510 a 1708, a 7 px de la Z y de la M
    fin_z = cajas[-1][2]
    dx_globo = fin_z + 7 - 1510
    m_globo = np.zeros_like(negro); m_globo[:, X(1505):X(1713)] = True
    globo_negro = trazar(negro & m_globo, escala, dx_globo)
    zona_roja = np.zeros_like(rojo); zona_roja[:, :X(1850)] = True
    globo_rojo = trazar(dilatar(rojo, 2) & zona_roja, escala, dx_globo)
    x = 1708 + dx_globo + 7 - 78 * ALTO / CAP * ESTRECHO   # la M empieza 7 px después del aro
    d, x, c = palabra("MB", x, BASE, ALTO); trazos.append(d); cajas.append(c)
    # La «i»: el palo, algo más bajo que las mayúsculas (como en la imagen), y la salpicadura encima
    x_i = x
    d, x, c = palabra("I", x, BASE, ALTO, alto_y=183); trazos.append(d); cajas.append(c)
    centro_i = (c[0] + c[2]) / 2
    zona_i = np.zeros_like(rojo); zona_i[:, X(1850):] = True
    salpicadura = trazar(dilatar(rojo, 2) & zona_i, escala, centro_i - 1996)
    d, x, c = palabra("S", x, BASE, ALTO); trazos.append(d); cajas.append(c)
    # Caja total: letras, más lo rojo (de y=191 a 523 en la imagen)
    x0 = min(c[0] for c in cajas) - 12
    x1 = max(c[2] for c in cajas) + 12
    y0, y1 = 191 - 12, 523 + 12
    w, h = x1 - x0, y1 - y0
    return (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="{x0:.0f} {y0} {w:.0f} {h}" width="{w:.0f}" height="{h}">{ESTILO}'
            f'<path class="s" fill-rule="evenodd" d="{globo_rojo}{salpicadura}"/>'
            f'<path class="t" fill-rule="evenodd" d="{globo_negro}"/>'
            f'<path class="t" d="{"".join(trazos)}"/></svg>')


def simbolo():
    escala = 2
    rojo, negro = capas(AQUI / "original-simbolo.png", escala)
    ys, xs = np.where(rojo | negro)
    x0, x1, y0, y1 = xs.min() / escala - 6, xs.max() / escala + 6, ys.min() / escala - 6, ys.max() / escala + 6
    w, h = x1 - x0, y1 - y0
    return (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="{x0:.0f} {y0:.0f} {w:.0f} {h:.0f}" width="{w:.0f}" height="{h:.0f}">{ESTILO}'
            f'<path class="s" fill-rule="evenodd" d="{trazar(dilatar(rojo, 2), escala)}"/>'
            f'<path class="t" fill-rule="evenodd" d="{trazar(negro, escala)}"/></svg>')


if __name__ == "__main__":
    for destino, contenido in [("estatico/img/logo.svg", logotipo()), ("estatico/img/simbolo.svg", simbolo())]:
        (RAIZ / destino).write_text(contenido, encoding="utf-8")
        print(destino, f"{len(contenido) // 1024} KB")
