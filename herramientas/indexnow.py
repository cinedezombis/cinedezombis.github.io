"""Prepara el aviso a IndexNow con las páginas nuevas, cambiadas o retiradas.

IndexNow avisa a Bing, Yandex, Seznam, Naver y Yep en cuanto se publica algo, en lugar de esperar a
que pasen a rastrear la web. Google no lo usa: para Google siguen el sitemap y Search Console.

Se ejecuta en GitHub Actions después de build.py y antes de publicar, cuando la web en vivo todavía
es la versión anterior. Compara el sitemap en vivo con el nuevo de _site/ y se queda con:
- las páginas nuevas;
- las páginas cuya fecha de última modificación (lastmod) ha cambiado: la ficha de una reseña nueva
  y los índices que la recogen, o una ficha con «actualizado» en la cabecera;
- las páginas que han desaparecido, para que los buscadores sepan que ya no existen.

Si el archivo de la clave todavía no está en la web, es la primera vez: se mandan todas las páginas.
Con --todas también se mandan todas.

El resultado es el cuerpo de la petición a IndexNow, en una línea de JSON. En GitHub Actions se deja
en la salida «carga» del paso, y el trabajo «indexnow» lo envía cuando la web ya está publicada. Si no
hay nada que avisar, o no se puede leer la web en vivo, la salida queda vacía y no se envía nada.

La clave no es una contraseña: el protocolo exige que esté publicada en la raíz de la web
(estatico/<clave>.txt, con la clave como único contenido) para demostrar que la web es nuestra.
"""
import json
import os
import re
import sys
import urllib.error
import urllib.request
import xml.etree.ElementTree as ET
from pathlib import Path

import yaml

RAIZ = Path(__file__).resolve().parent.parent
NS = {"s": "http://www.sitemaps.org/schemas/sitemap/0.9"}
MAXIMO = 10000  # direcciones por petición, según el protocolo


def leer_clave():
    for archivo in (RAIZ / "estatico").glob("*.txt"):
        if re.fullmatch(r"[0-9a-f]{32}", archivo.stem) and archivo.read_text(encoding="utf-8").strip() == archivo.stem:
            return archivo.stem
    sys.exit("indexnow: falta el archivo de la clave en estatico/ (<clave>.txt con la clave dentro)")


def paginas(texto):
    """{dirección: lastmod o ''} de un sitemap."""
    raiz = ET.fromstring(texto)
    return {u.findtext("s:loc", namespaces=NS): u.findtext("s:lastmod", default="", namespaces=NS)
            for u in raiz.findall("s:url", NS)}


def descargar(url):
    """Contenido de la dirección, None si da 404. Cualquier otro fallo detiene el script."""
    peticion = urllib.request.Request(url, headers={"User-Agent": "cinedezombis-indexnow"})
    try:
        with urllib.request.urlopen(peticion, timeout=30) as respuesta:
            return respuesta.read().decode("utf-8")
    except urllib.error.HTTPError as error:
        if error.code == 404:
            return None
        raise


def salida(carga):
    linea = f"carga={carga}\n"
    if os.environ.get("GITHUB_OUTPUT"):
        with open(os.environ["GITHUB_OUTPUT"], "a", encoding="utf-8") as f:
            f.write(linea)
    else:
        print(linea, end="")


def main():
    url = yaml.safe_load((RAIZ / "sitio.yml").read_text(encoding="utf-8"))["url"].rstrip("/")
    clave = leer_clave()
    nuevas = paginas((RAIZ / "_site" / "sitemap.xml").read_text(encoding="utf-8"))

    try:
        clave_en_vivo = descargar(f"{url}/{clave}.txt")
        anteriores = None if "--todas" in sys.argv or clave_en_vivo is None else paginas(descargar(f"{url}/sitemap.xml") or "")
    except (urllib.error.URLError, OSError, ET.ParseError) as error:
        print(f"::warning::IndexNow: no se ha podido leer la web en vivo ({error}); no se avisa de nada")
        salida("")
        return

    if anteriores is None:
        lista = list(nuevas)
        print(f"IndexNow: primera vez o --todas, se avisa de las {len(lista)} páginas")
    else:
        cambiadas = [u for u, fecha in nuevas.items() if u not in anteriores or anteriores[u] != fecha]
        retiradas = [u for u in anteriores if u not in nuevas]
        lista = cambiadas + retiradas
        print(f"IndexNow: {len(cambiadas)} páginas nuevas o cambiadas y {len(retiradas)} retiradas")
        for u in lista:
            print("  " + u)

    if not lista:
        salida("")
        return
    carga = {"host": url.split("://", 1)[1].split("/", 1)[0], "key": clave,
             "keyLocation": f"{url}/{clave}.txt", "urlList": lista[:MAXIMO]}
    salida(json.dumps(carga, ensure_ascii=False, separators=(",", ":")))


if __name__ == "__main__":
    main()
