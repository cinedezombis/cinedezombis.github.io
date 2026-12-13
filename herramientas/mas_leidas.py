"""Las más leídas del último mes, para la portada.

Consulta en GoatCounter las páginas más vistas de los últimos 30 días y guarda en mas-leidas.json
las fichas de películas, de más a menos vista, con la fecha de la consulta. build.py lo lee, muestra
las seis primeras y publica esas seis (sin el número de visitas) en la web, en /mas-leidas.json.

Si GoatCounter falla, se reutiliza la lista publicada en la web mientras tenga 7 días o menos;
así un fallo pasajero no quita el bloque de la portada. Con más días, la portada sale sin el bloque.

Para enterarse de un fallo que dura: si la lista en uso tiene 2 días o más, o no hay lista, el script
deja un aviso en la salida «aviso» del paso. La publicación sigue adelante, pero después el trabajo
«avisar» marca la ejecución como fallida y GitHub manda un correo. Un fallo de un solo día no avisa.

Necesita una clave de la API de GoatCounter con permiso para leer estadísticas en la variable
de entorno GOATCOUNTER_TOKEN (en GitHub, el secreto del mismo nombre).
"""
import json
import os
import re
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

import yaml

RAIZ = Path(__file__).resolve().parent.parent
SALIDA = RAIZ / "mas-leidas.json"
DIAS = 30
DIAS_RESERVA = 7  # hasta cuántos días se reutiliza la lista publicada si GoatCounter falla
DIAS_AVISO = 2    # con una lista de estos días o más, la ejecución avisa
ESPERAS = (20, 60)  # segundos antes del segundo y del tercer intento, si GoatCounter falla
# Las fichas: las del blog (/2012/04/…html) y las nuevas (/peliculas/…html)
FICHA = re.compile(r"^/(?:\d{4}/\d{2}|peliculas)/[^/]+\.html$")


def consultar_goatcounter(codigo, token):
    """Lista de rutas de fichas, de más a menos vista. Lanza RuntimeError si la consulta falla."""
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
    except urllib.error.HTTPError as e:  # clave caducada, sin permiso, caída de GoatCounter…
        raise RuntimeError(f"GoatCounter respondió {e.code}{explicacion(e)}") from None
    except Exception as e:  # sin red, respuesta que no es JSON…
        raise RuntimeError(f"no se pudo consultar GoatCounter ({e})") from None
    visitas = {}
    for h in datos.get("hits", []):
        ruta = h.get("path", "").split("?")[0]
        if FICHA.match(ruta):
            visitas[ruta] = visitas.get(ruta, 0) + int(h.get("count") or 0)
    return [r for r, n in sorted(visitas.items(), key=lambda x: -x[1]) if n > 0]


def explicacion(error):
    """El texto visible de la página de error de GoatCounter, para saber qué ha pasado."""
    try:
        cuerpo = error.read().decode("utf-8", "replace")
    except Exception:
        return ""
    cuerpo = re.sub(r"(?is)<(style|script|head)[^>]*>.*?</\1>", " ", cuerpo)
    texto = re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", cuerpo)).strip()
    return f" ({texto[:200]})" if texto else ""


def consultar_con_reintentos(codigo, token):
    """Hasta tres intentos: GoatCounter a veces responde un error suelto que se arregla solo."""
    for intento, espera in enumerate((0, *ESPERAS), start=1):
        if espera:
            time.sleep(espera)
        try:
            return consultar_goatcounter(codigo, token)
        except RuntimeError as e:
            print(f"Más leídas: intento {intento} fallido: {e}")
            ultimo = e
    raise ultimo


def lista_publicada(url):
    """La lista que está ahora en la web, o None si no se puede leer."""
    try:
        with urllib.request.urlopen(f"{url}/mas-leidas.json", timeout=30) as r:
            datos = json.load(r)
        date.fromisoformat(datos["actualizada"])
        if not isinstance(datos.get("rutas"), list):
            return None
        return datos
    except Exception:
        return None


def avisar(texto):
    """Deja el aviso en la salida del paso (GitHub Actions) y en el registro."""
    print(f"::warning::{texto}")
    if os.environ.get("GITHUB_OUTPUT"):
        with open(os.environ["GITHUB_OUTPUT"], "a", encoding="utf-8") as f:
            f.write(f"aviso={texto}\n")


def main():
    if SALIDA.exists():
        SALIDA.unlink()
    config = yaml.safe_load((RAIZ / "sitio.yml").read_text(encoding="utf-8")) or {}
    codigo = config.get("goatcounter")
    url = config.get("url", "").rstrip("/")
    if not codigo:
        print("Más leídas: el contador está desactivado; la portada sale sin el bloque.")
        return
    hoy = datetime.now(timezone.utc).date()

    token = os.environ.get("GOATCOUNTER_TOKEN", "").strip()
    try:
        if not token:
            raise RuntimeError("falta la clave GOATCOUNTER_TOKEN")
        rutas = consultar_con_reintentos(codigo, token)
    except RuntimeError as e:
        fallo = str(e)
    else:
        SALIDA.write_text(json.dumps({"actualizada": hoy.isoformat(), "rutas": rutas}, ensure_ascii=False, indent=1),
                          encoding="utf-8")
        print(f"Más leídas: {len(rutas)} fichas entre las 100 páginas más visitadas de los últimos {DIAS} días.")
        return

    # GoatCounter ha fallado: se reutiliza la lista publicada si es reciente
    previa = lista_publicada(url)
    edad = (hoy - date.fromisoformat(previa["actualizada"])).days if previa else None
    if previa and edad <= DIAS_RESERVA:
        SALIDA.write_text(json.dumps(previa, ensure_ascii=False, indent=1), encoding="utf-8")
        print(f"Más leídas: {fallo}. Se mantiene la lista del {previa['actualizada']} "
              f"({edad} {'día' if edad == 1 else 'días'}).")
        if edad >= DIAS_AVISO:
            avisar(f"Las más leídas de la portada llevan {edad} días sin actualizarse: {fallo}. "
                   f"Si sigue así, el bloque desaparecerá de la portada cuando la lista tenga más de {DIAS_RESERVA} días.")
        return
    if previa:
        avisar(f"Las más leídas de la portada han desaparecido: {fallo} y la última lista, del "
               f"{previa['actualizada']}, tiene más de {DIAS_RESERVA} días.")
    else:
        avisar(f"Las más leídas de la portada han desaparecido: {fallo} y no hay ninguna lista anterior.")


if __name__ == "__main__":
    sys.exit(main())
