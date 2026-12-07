"""Las más leídas del último mes, para la portada.

Consulta en GoatCounter las páginas más vistas de los últimos 30 días y guarda en mas-leidas.json
las fichas de películas, de más a menos vista. build.py lo lee y muestra las cinco primeras.

Necesita una clave de la API de GoatCounter con permiso para leer estadísticas en la variable
de entorno GOATCOUNTER_TOKEN (en GitHub, el secreto del mismo nombre). Si falta la clave o la
consulta falla, no escribe nada y la portada sale sin el bloque: la publicación nunca se detiene por esto.
"""
import json
import os
import re
import sys
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime, timedelta, timezone
from pathlib import Path

import yaml

RAIZ = Path(__file__).resolve().parent.parent
SALIDA = RAIZ / "mas-leidas.json"
DIAS = 30
# Las fichas: las del blog (/2012/04/…html) y las nuevas (/peliculas/…html)
FICHA = re.compile(r"^/(?:\d{4}/\d{2}|peliculas)/[^/]+\.html$")


def main():
    if SALIDA.exists():
        SALIDA.unlink()
    token = os.environ.get("GOATCOUNTER_TOKEN", "").strip()
    codigo = (yaml.safe_load((RAIZ / "sitio.yml").read_text(encoding="utf-8")) or {}).get("goatcounter")
    if not token or not codigo:
        print("Más leídas: sin clave de GoatCounter; la portada sale sin el bloque.")
        return
    ahora = datetime.now(timezone.utc).replace(minute=0, second=0, microsecond=0)
    parametros = urllib.parse.urlencode({
        "start": (ahora - timedelta(days=DIAS)).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "end": ahora.strftime("%Y-%m-%dT%H:%M:%SZ"),
        "limit": 100,
    })
    peticion = urllib.request.Request(
        f"https://{codigo}.goatcounter.com/api/v0/stats/hits?{parametros}",
        headers={"Authorization": f"Bearer {token}", "Accept": "application/json"},
    )
    try:
        with urllib.request.urlopen(peticion, timeout=30) as r:
            datos = json.load(r)
    except urllib.error.HTTPError as e:  # clave caducada, sin permiso, cambio en la API…
        detalle = e.read()[:300].decode("utf-8", "replace").replace("\n", " ")
        print(f"Más leídas: GoatCounter respondió {e.code} ({detalle}); la portada sale sin el bloque.")
        return
    except Exception as e:  # sin red…
        print(f"Más leídas: no se pudo consultar GoatCounter ({e}); la portada sale sin el bloque.")
        return
    visitas = {}
    for h in datos.get("hits", []):
        ruta = h.get("path", "").split("?")[0]
        if FICHA.match(ruta):
            visitas[ruta] = visitas.get(ruta, 0) + int(h.get("count") or 0)
    lista = [{"ruta": r, "visitas": n} for r, n in sorted(visitas.items(), key=lambda x: -x[1]) if n > 0]
    SALIDA.write_text(json.dumps(lista, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"Más leídas: {len(lista)} fichas con visitas en los últimos {DIAS} días.")


if __name__ == "__main__":
    sys.exit(main())
