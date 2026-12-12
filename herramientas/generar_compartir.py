"""Genera estatico/img/compartir.png: la imagen de 1200×630 que muestran las redes
sociales y los programas de mensajería al compartir la portada o las páginas generales
del atlas (las fichas usan su cartel). Solo hay que volver a ejecutarlo si cambian
los colores, las fuentes o el texto.

    python herramientas/generar_compartir.py

Necesita Playwright con Chromium (pip install playwright; playwright install chromium).
Lee los colores de las variables :root de estatico/css/estilo.css.
"""
import re
from pathlib import Path

from playwright.sync_api import sync_playwright

RAIZ = Path(__file__).resolve().parent.parent
ESTATICO = RAIZ / "estatico"
DESTINO = ESTATICO / "img" / "compartir.png"


def paleta():
    css = (ESTATICO / "css" / "estilo.css").read_text(encoding="utf-8")
    raiz = re.search(r":root\s*{(.*?)}", css, re.S).group(1)
    return dict(re.findall(r"--([\w-]+):\s*(#[0-9a-fA-F]{6})", raiz))


def html(c):
    fuentes = (ESTATICO / "fuentes").as_uri()
    logo = (ESTATICO / "img" / "logo.svg").as_uri()
    return f"""<!doctype html><html lang="es"><head><meta charset="utf-8"><style>
@font-face {{ font-family: "Literata"; font-weight: 200 900; src: url({fuentes}/literata-latin-wght-normal.woff2); }}
@font-face {{ font-family: "Big Shoulders Display"; font-weight: 800; src: url({fuentes}/big-shoulders-display-latin-800-normal.woff2); }}
html, body {{ margin: 0; }}
.lienzo {{ position: relative; width: 1200px; height: 630px; overflow: hidden; background: {c['hueso']}; color: {c['tinta']};
  display: flex; flex-direction: column; align-items: center; justify-content: center; text-align: center; }}
.logo {{ width: 1000px; height: auto; }}
.raya {{ width: 1000px; height: 4px; background: {c['sangre']}; margin: 46px 0 38px; }}
.lema {{ font-family: "Literata"; font-size: 40px; line-height: 1.3; margin: 0 0 18px; }}
.web {{ font-family: "Big Shoulders Display"; font-weight: 800; font-size: 46px; color: {c['sangre']}; margin: 0; }}
</style></head><body><div class="lienzo">
<img class="logo" src="{logo}" alt="">
<div class="raya"></div>
<p class="lema">Desde 2012 comentando películas de muertos vivientes</p>
<p class="web">cinedezombis.github.io</p>
</div></body></html>"""


def main():
    pagina_html = RAIZ / "herramientas" / "_compartir.html"
    pagina_html.write_text(html(paleta()), encoding="utf-8")
    try:
        with sync_playwright() as p:
            navegador = p.chromium.launch()
            pagina = navegador.new_page(viewport={"width": 1200, "height": 630})
            pagina.goto(pagina_html.as_uri())
            pagina.evaluate("document.fonts.ready")
            pagina.wait_for_timeout(500)
            pagina.locator(".lienzo").screenshot(path=str(DESTINO))
            navegador.close()
    finally:
        pagina_html.unlink(missing_ok=True)
    print(f"Imagen creada: {DESTINO.relative_to(RAIZ)}")


if __name__ == "__main__":
    main()
