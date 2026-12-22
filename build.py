#!/usr/bin/env python3
"""Genera la web estática del Atlas del cine de zombis en la carpeta _site/.

Uso:  python3 build.py

Lee las fichas de contenido/peliculas/*.md y las páginas de contenido/paginas/*.md,
aplica las plantillas de plantillas/ y copia estatico/ tal cual.
"""
import json
import random
import math
from collections import Counter
import re
import shutil
import sys
import unicodedata
from datetime import date
from pathlib import Path
from urllib.parse import quote_plus

import markdown
import yaml
from jinja2 import Environment, FileSystemLoader, select_autoescape
from markupsafe import Markup

RAIZ = Path(__file__).resolve().parent
SALIDA = RAIZ / "_site"
CONFIG = yaml.safe_load((RAIZ / "sitio.yml").read_text(encoding="utf-8"))

MESES = ["enero", "febrero", "marzo", "abril", "mayo", "junio", "julio",
         "agosto", "septiembre", "octubre", "noviembre", "diciembre"]
PAGINAS_FIJAS = {"/p/los-zombis.html", "/p/sagas.html", "/p/las-mejores.html", "/p/peliculas-comentadas.html"}


def leer(ruta):
    texto = ruta.read_text(encoding="utf-8")
    _, cabecera, cuerpo = texto.split("---\n", 2)
    return yaml.safe_load(cabecera), cuerpo.strip()


def normalizar(texto):
    texto = unicodedata.normalize("NFD", texto)
    return "".join(c for c in texto if unicodedata.category(c) != "Mn").lower()


def comillas(texto):
    """Comillas tipográficas en los títulos: "X" y ''X'' pasan a “X”."""
    texto = re.sub(r"''(.+?)''", r"“\1”", texto)
    return re.sub(r'"(.+?)"', r"“\1”", texto)


def fecha_larga(iso):
    d = date.fromisoformat(str(iso))
    return f"{d.day} de {MESES[d.month - 1]} de {d.year}"


def semana_texto(desde, hasta):
    """«del 6 al 12 de diciembre de 2026», «del 29 de noviembre al 5 de diciembre de 2026»…"""
    d, h = date.fromisoformat(str(desde)), date.fromisoformat(str(hasta))
    if d.year != h.year:
        return f"del {fecha_larga(d)} al {fecha_larga(h)}"
    if d.month != h.month:
        return f"del {d.day} de {MESES[d.month - 1]} al {fecha_larga(h)}"
    return f"del {d.day} al {fecha_larga(h)}"


MESES_CORTOS = ["ene.", "feb.", "mar.", "abr.", "may.", "jun.", "jul.", "ago.", "sept.", "oct.", "nov.", "dic."]


def fecha_corta(iso):
    d = date.fromisoformat(str(iso))
    return f"{d.day} {MESES_CORTOS[d.month - 1]} {d.year}"


def prefijo(ruta_salida):
    """Prefijo relativo desde una página hasta la raíz del sitio ('', '../', '../../')."""
    profundidad = ruta_salida.strip("/").count("/")
    return "../" * profundidad


def ancla(texto, separador="-"):
    """Identificador de un título para enlazarlo con #: sin tildes, en minúsculas y con guiones."""
    return re.sub(r"[^a-z0-9]+", separador, normalizar(texto)).strip(separador)


def md_a_html(texto, raiz, anclas=False):
    """Markdown a HTML; los enlaces zb:/ruta apuntan a otras páginas del propio archivo.
    Con anclas=True, cada título recibe un id (para enlazar, por ejemplo, a una saga concreta)."""
    def enlace(m):
        etiqueta, ruta = m.group(1), m.group(2)
        base, almohadilla, ancla_destino = ruta.partition("#")   # admite zb:/p/sagas.html#zombi-falsa-saga
        if base in RUTAS or base in PAGINAS_FIJAS:
            return f"[{etiqueta}]({raiz}{base.lstrip('/')}{almohadilla}{ancla_destino})"
        return etiqueta
    texto = re.sub(r"\[([^\]]+)\]\(zb:([^)]+)\)", enlace, texto)
    extensiones = ["smarty"]
    if anclas:
        from markdown.extensions.toc import TocExtension
        extensiones.append(TocExtension(slugify=ancla, toc_depth="2-3"))
    return markdown.markdown(texto, extensions=extensiones, output_format="html")


# --- Datos ---------------------------------------------------------------
CARTELES = RAIZ / "estatico" / "img" / "carteles"


def video_desde_url(url):
    """Convierte el enlace de un tráiler (YouTube, Internet Archive u otra web) en una entrada de vídeo."""
    url = url.strip()
    m = re.search(r"(?:youtube\.com/(?:watch\?v=|shorts/|embed/)|youtu\.be/)([A-Za-z0-9_-]{11})", url)
    if m:
        return {"etiqueta": "Tráiler", "youtube": m.group(1)}
    m = re.search(r"archive\.org/details/([^/?#]+)", url)
    if m:
        return {"etiqueta": "Tráiler", "archive": m.group(1)}
    dominio = re.sub(r"^www\.", "", re.sub(r"^https?://", "", url).split("/")[0])
    return {"etiqueta": "Tráiler", "url": url, "fuente": dominio}


PELICULAS = []
for archivo in sorted((RAIZ / "contenido" / "peliculas").glob("*.md")):
    meta, cuerpo = leer(archivo)
    meta["cuerpo"] = cuerpo
    meta["titulo"] = comillas(meta["titulo"])
    meta["id"] = archivo.stem
    meta["decada"] = meta["anio"] // 10 * 10
    meta["busca"] = normalizar(" ".join([meta["titulo"], *meta.get("etiquetas", [])]))
    meta["orden"] = normalizar(meta["titulo"])
    meta.setdefault("etiquetas", [])
    # Índices por país, género y origen del zombi (listas; la primera entrada es la principal)
    for campo in ("paises", "generos", "origenes"):
        meta[campo] = list(meta.get(campo) or [])
    # Dirección de la ficha: las del blog conservan la suya; las nuevas van en /peliculas/
    meta["ruta"] = meta.get("ruta") or f"/peliculas/{archivo.stem}.html"
    # Cartel: el indicado o, si no se indica, una imagen con el mismo nombre que la ficha
    if not meta.get("cartel"):
        for ext in (".jpg", ".jpeg", ".png", ".webp"):
            if (CARTELES / f"{archivo.stem}{ext}").exists():
                meta["cartel"] = f"{archivo.stem}{ext}"
                break
    meta["cartel_origen"] = meta.get("cartel")
    # Tráiler escrito como enlace (trailer: https://...) en las fichas nuevas
    if meta.get("trailer") and isinstance(meta["trailer"], str):
        meta["videos"] = [video_desde_url(meta["trailer"])] + list(meta.get("videos") or [])
    for v in meta.get("videos") or []:
        if v.get("youtube"):
            v["url"], v["fuente"] = f"https://www.youtube.com/watch?v={v['youtube']}", "YouTube"
        elif v.get("archive"):
            v["url"], v["fuente"] = f"https://archive.org/details/{v['archive']}", "Internet Archive"
    videos = meta.get("videos") or []
    meta["trailer"] = next((v for v in videos if v["etiqueta"].startswith("Tráiler")), None)
    meta["otros_videos"] = [v for v in videos if v is not meta["trailer"]]
    busqueda = re.sub(r"[“”\"]", "", meta["titulo"]) + f" {meta['anio']} tráiler"
    meta["busqueda_trailer"] = "https://www.youtube.com/results?search_query=" + quote_plus(busqueda)
    # Las reseñas hasta 2016 vienen del blog; las posteriores se escribieron ya para el atlas
    meta["del_blog"] = bool(meta.get("publicado")) and str(meta["publicado"]) <= "2016-12-31"
    PELICULAS.append(meta)

PELICULAS.sort(key=lambda p: (p["anio"], p["orden"]))

# Episodios de «Novedades de la semana» en YouTube: cada ficha comentada enlaza al momento de su comentario
EPISODIOS = yaml.safe_load((RAIZ / "contenido" / "youtube.yml").read_text(encoding="utf-8")) or []
_por_id = {p["id"]: p for p in PELICULAS}
for ep in EPISODIOS:
    ep["url"] = f"https://youtu.be/{ep['video']}"
    ep["semana_texto"] = semana_texto(*ep["semana"])
    ep["peliculas"] = []
    for ficha, segundo in ep["fichas"].items():
        if ficha not in _por_id:
            sys.exit(f"youtube.yml: el episodio {ep['numero']} cita «{ficha}», que no es ninguna ficha")
        _por_id[ficha]["comentario_video"] = {"url": f"{ep['url']}?t={int(segundo)}", "episodio": ep["numero"]}
        ep["peliculas"].append(_por_id[ficha])
    if not (RAIZ / "estatico" / "img" / "youtube" / f"{ep['numero']}.webp").exists():
        sys.exit(f"youtube.yml: falta la miniatura estatico/img/youtube/{ep['numero']}.webp")
ULTIMO_EPISODIO = max(EPISODIOS, key=lambda e: e["numero"]) if EPISODIOS else None
# Vídeos especiales del canal: la portada muestra el último junto al último episodio semanal
_ruta_especiales = RAIZ / "contenido" / "youtube-especiales.yml"
ESPECIALES = (yaml.safe_load(_ruta_especiales.read_text(encoding="utf-8")) or []) if _ruta_especiales.exists() else []
for es in ESPECIALES:
    es["url"] = f"https://youtu.be/{es['video']}"
    for ficha, segundo in (es.get("fichas") or {}).items():
        if ficha not in _por_id:
            sys.exit(f"youtube-especiales.yml: el especial {es['numero']} cita «{ficha}», que no es ninguna ficha")
        _por_id[ficha].setdefault("comentario_especiales", []).append(
            {"url": f"{es['url']}?t={int(segundo)}", "numero": es["numero"], "titulo": es["titulo"]})
    if not (RAIZ / "estatico" / "img" / "youtube" / f"especial-{es['numero']}.webp").exists():
        sys.exit(f"youtube-especiales.yml: falta la miniatura estatico/img/youtube/especial-{es['numero']}.webp")
ULTIMO_ESPECIAL = max(ESPECIALES, key=lambda e: e["numero"]) if ESPECIALES else None
RUTAS = {p["ruta"] for p in PELICULAS}
for i, p in enumerate(PELICULAS):
    p["anterior"] = PELICULAS[i - 1] if i > 0 else None
    p["siguiente"] = PELICULAS[i + 1] if i < len(PELICULAS) - 1 else None

# Sagas y remakes: cada película sabe en qué apartados de la página de sagas aparece
for p in PELICULAS:
    p["sagas"] = []
_por_ruta = {p["ruta"]: p for p in PELICULAS}
_sagas_md = (RAIZ / "contenido" / "paginas" / "sagas.md").read_text(encoding="utf-8")
for bloque in re.split(r"^## ", _sagas_md, flags=re.M)[1:]:
    cabecera, _, resto = bloque.partition("\n")
    titulo, _, tipo = cabecera.strip().rpartition(" - ")
    saga = {"titulo": titulo or cabecera.strip(), "tipo": tipo.lower() if titulo else "", "id": ancla(cabecera.strip())}
    for ruta in re.findall(r"^- .*?\(zb:([^)]+)\)", resto, flags=re.M):
        if ruta in _por_ruta and saga not in _por_ruta[ruta]["sagas"]:
            _por_ruta[ruta]["sagas"].append(saga)

# Películas relacionadas (bloque al pie de cada ficha). Puntuación por afinidad:
# misma saga, una cita a la otra en su texto, y etiquetas compartidas (origen, género, país),
# pesando más las etiquetas raras que las comunes («Vudú» dice más que «Terror» o «Estados Unidos»).
# Se descartan la anterior y la siguiente, que ya salen en la navegación.
N_RELACIONADAS = 4
AFINIDAD_MINIMA = 2.5   # por debajo (solo el país o «Terror»), el parecido es demasiado vago para proponerla
# Para que haya variedad, cada motivo cubre en principio dos huecos como mucho (la saga y las citas, todos);
# si así no se llenan, se completa con las siguientes que sí se parecen
_TOPE_MOTIVO = {"De la misma saga": 4, "Citada en la reseña": 4, "Su reseña la menciona": 4}
_df = Counter()
for p in PELICULAS:
    _df.update({("o", x) for x in p["origenes"]} | {("g", x) for x in p["generos"]} | {("p", x) for x in p["paises"]})
_peso_tipo = {"o": 1.6, "g": 1.0, "p": 0.5}
def _peso(etiqueta):
    return _peso_tipo[etiqueta[0]] * math.log(len(PELICULAS) / _df[etiqueta])
for p in PELICULAS:
    p["_etiquetas"] = {("o", x) for x in p["origenes"]} | {("g", x) for x in p["generos"]} | {("p", x) for x in p["paises"]}
    p["_citas"] = {_por_ruta[r]["id"] for r in re.findall(r"\(zb:([^)#]+)", p["cuerpo"]) if r in _por_ruta} - {p["id"]}
    p["_sagas"] = {s["id"] for s in p["sagas"]}
_NOMBRE_TIPO = {"o": "Origen", "g": "Género", "p": "País"}
for p in PELICULAS:
    vecinos = {p["id"]} | {x["id"] for x in (p["anterior"], p["siguiente"]) if x}
    candidatas = []
    for q in PELICULAS:
        if q["id"] in vecinos:
            continue
        puntos, motivos = 0.0, []
        if p["_sagas"] & q["_sagas"]:
            puntos += 12; motivos.append((12, "De la misma saga"))
        if q["id"] in p["_citas"] or p["id"] in q["_citas"]:
            puntos += 8; motivos.append((8, "Citada en la reseña" if q["id"] in p["_citas"] else "Su reseña la menciona"))
        for e in p["_etiquetas"] & q["_etiquetas"]:
            w = _peso(e); puntos += w; motivos.append((w, f"{_NOMBRE_TIPO[e[0]]}: {e[1]}"))
        afinidad = puntos
        d = abs(p["anio"] - q["anio"])
        puntos += 0.6 if d <= 5 else 0.3 if d <= 15 else 0   # algo de cercanía en el tiempo
        puntos += 0.3 * q["valoracion"]                     # y, entre parecidas, las mejor valoradas
        if afinidad >= AFINIDAD_MINIMA:
            candidatas.append((round(puntos, 3), q["valoracion"], -d, q["id"], q, max(motivos)[1]))
    candidatas.sort(key=lambda c: c[:4], reverse=True)
    elegidas, usados = [], Counter()
    for c in candidatas:
        if usados[c[5]] < _TOPE_MOTIVO.get(c[5], 2):
            elegidas.append(c); usados[c[5]] += 1
        if len(elegidas) == N_RELACIONADAS:
            break
    for c in candidatas:
        if len(elegidas) == N_RELACIONADAS:
            break
        if c not in elegidas:
            elegidas.append(c)
    elegidas.sort(key=lambda c: c[:4], reverse=True)
    p["relacionadas"] = [{"p": c[4], "motivo": c[5]} for c in elegidas]

ANIO_MIN = PELICULAS[0]["anio"] // 10 * 10
ANIO_MAX = PELICULAS[-1]["anio"]
COLUMNAS = []
for anio in range(ANIO_MIN, ANIO_MAX + 1):
    del_anio = sorted((p for p in PELICULAS if p["anio"] == anio), key=lambda p: (-p["valoracion"], p["orden"]))
    COLUMNAS.append({"anio": anio, "peliculas": del_anio})
MAX_POR_ANIO = max(len(c["peliculas"]) for c in COLUMNAS)
# En móvil el gráfico se parte en dos filas, por la década que deja las dos mitades más parecidas
CORTE_GRAFICO = min(range(10, len(COLUMNAS), 10), key=lambda n: abs(n - len(COLUMNAS) / 2))

# Últimas reseñas publicadas (blog o atlas), de la más reciente a la más antigua
ULTIMAS = sorted((p for p in PELICULAS if p.get("publicado")), key=lambda p: (str(p["publicado"]), p["id"]), reverse=True)
# Más leídas del último mes: la publicación consulta GoatCounter (herramientas/mas_leidas.py) y deja aquí
# {"actualizada": "AAAA-MM-DD", "rutas": ["/peliculas/….html", …]}, de más a menos vista.
# Si el archivo no está, la portada no muestra el bloque.
MAS_LEIDAS = []
LEIDAS_FECHA = None
_leidas = RAIZ / "mas-leidas.json"
if _leidas.exists():
    _datos_leidas = json.loads(_leidas.read_text(encoding="utf-8"))
    LEIDAS_FECHA = _datos_leidas["actualizada"]
    for _ruta in _datos_leidas["rutas"]:
        if _ruta in _por_ruta and len(MAS_LEIDAS) < 6:
            MAS_LEIDAS.append(_por_ruta[_ruta])

DECADAS = []
for d in range(ANIO_MIN, ANIO_MAX + 1, 10):
    DECADAS.append({"decada": d, "peliculas": [p for p in PELICULAS if p["decada"] == d]})

# Índices: cada vista ordena las mismas películas de una forma. La primera es la que abre el menú.
# Las de título y nota conservan las direcciones del blog para que no se rompan los enlaces antiguos.
VISTAS = [
    {"id": "anio", "nombre": "Por año", "ruta": "/p/indices.html",
     "desc": f"De {PELICULAS[0]['anio']} a {ANIO_MAX}, década a década."},
    {"id": "titulo", "nombre": "Por título", "ruta": "/p/peliculas-comentadas.html",
     "desc": "De la A a la Z."},
    {"id": "nota", "nombre": "Por nota", "ruta": "/p/las-mejores.html",
     "desc": "De cinco a una mancha de sangre."},
    {"id": "pais", "nombre": "Por país", "ruta": "/p/por-pais.html",
     "desc": f"Los {len({x for p in PELICULAS for x in p['paises']})} países que las han producido."},
    {"id": "genero", "nombre": "Por género", "ruta": "/p/por-genero.html",
     "desc": "El terror y todo lo que se mezcla con él."},
    {"id": "origen", "nombre": "Por origen", "ruta": "/p/por-origen.html",
     "desc": "Qué levanta a los muertos, del vudú a los virus."},
]
# Orden de los orígenes: de los primeros que usó el cine a los más recientes, y al final los que no se explican
ORIGENES = {
    "Vudú": "Los muertos se levantan por los ritos, los sacerdotes o las pociones del vudú.",
    "Magia y maldiciones": "Hechizos, ritos satánicos, invocaciones, pactos, amuletos, maldiciones o lugares mágicos "
                           "devuelven la vida a los muertos.",
    "Fuerzas del más allá": "El muerto vuelve por sí solo, sin que nadie lo reviva: por venganza, por amor o porque "
                            "se abren las puertas del infierno.",
    "Ciencia y experimentos": "Alguien reanima cadáveres a propósito con un suero, la electricidad, una máquina o una fórmula.",
    "Química y radiación": "Una fuga, unos residuos tóxicos, un gas, la radiación o una droga levantan a los muertos.",
    "Virus y contagios": "Un virus, una bacteria o una plaga que pasa de unos a otros, aunque haya salido de un laboratorio.",
    "Del espacio": "Extraterrestres, meteoritos o energía y radiación llegadas del espacio.",
    "Fenómenos naturales": "Un fenómeno de la naturaleza, como un rayo o una tormenta.",
    "Sin explicación": "La película no da ninguna causa, o solo la sugiere sin confirmarla.",
}

GENEROS = {
    "Acción": "Las peleas, los tiroteos y las persecuciones mueven la historia. Incluye las artes marciales.",
    "Aventuras": "Viajes, expediciones o búsquedas de tesoros en lugares exóticos. Incluye el péplum.",
    "Bélico": "Ambientadas en una guerra o un conflicto armado que pesa en la historia y no es solo un decorado.",
    "Ciencia ficción": "La historia gira en torno a avances científicos imaginados, el espacio, los extraterrestres "
                       "o un futuro inventado.",
    "Comedia": "Buscan sobre todo la risa: comedias de terror, parodias y sátiras.",
    "Criminal": "Giran en torno a un crimen, su investigación o el mundo del hampa: policíacas, de gánsteres o cine negro.",
    "Drama": "Conflictos personales con peso emocional, como la familia, el duelo o los problemas sociales, tratados en serio.",
    "Erótico": "El contenido sensual o sexual es uno de sus principales atractivos.",
    "Romance": "Una historia de amor es el eje de la película.",
    "Suspense": "Se sostienen sobre un enigma o una intriga que mantiene la tensión hasta que se resuelve. "
                "Incluye el misterio y el espionaje.",
    "Terror": "Buscan asustar y ningún otro género domina la historia. Las que mezclan el terror con otro género "
              "están en ese otro.",
}

def id_grupo(prefijo, nombre):
    """Ancla de un grupo de los índices: «pais-estados-unidos», «origen-del-espacio»…"""
    return f"{prefijo}-{ancla(nombre)}"


def agrupar(campo, prefijo, definiciones=None):
    """Grupos de un índice por un campo de lista: cada película va en todos sus valores, por año dentro de cada uno.
    Con definiciones, los grupos siguen su orden y cada uno lleva la suya bajo el nombre."""
    grupos = {}
    for p in PELICULAS:
        for valor in p[campo]:
            grupos.setdefault(valor, []).append(p)
    if definiciones:
        sueltos = set(grupos) - set(definiciones)
        assert not sueltos, f"Valores de «{campo}» sin definición: {sorted(sueltos)}"
    claves = list(definiciones) if definiciones else sorted(grupos, key=normalizar)
    return [{"id": id_grupo(prefijo, k), "nombre": k, "peliculas": grupos[k],
             "definicion": (definiciones or {}).get(k)} for k in claves if k in grupos]


# Datos de la columna derecha de la ficha: cada valor enlaza con su grupo en el índice correspondiente
for _p in PELICULAS:
    _p["datos"] = [
        {"id": pre, "etiqueta": e1 if len(vs) == 1 else e2, "valores": [(v, f"{ruta.lstrip('/')}#{id_grupo(pre, v)}") for v in vs]}
        for e1, e2, ruta, pre, vs in (
            ("País", "Países", "/p/por-pais.html", "pais", _p["paises"]),
            ("Género", "Géneros", "/p/por-genero.html", "genero", _p["generos"]),
            ("Origen del zombi", "Origen del zombi", "/p/por-origen.html", "origen", _p["origenes"]))
        if vs]

LIBRO = None
carpeta_libro = RAIZ / "estatico" / "libro"
if carpeta_libro.exists():
    pdf = next(carpeta_libro.glob("*.pdf"), None)
    epub = next(carpeta_libro.glob("*.epub"), None)
    if pdf or epub:
        LIBRO = {"pdf": pdf.name if pdf else None, "epub": epub.name if epub else None,
                 "pdf_mb": round(pdf.stat().st_size / 1e6, 1) if pdf else None,
                 "epub_mb": round(epub.stat().st_size / 1e6, 1) if epub else None}

# --- Plantillas ----------------------------------------------------------
entorno = Environment(loader=FileSystemLoader(RAIZ / "plantillas"),
                      autoescape=select_autoescape(["html"]), trim_blocks=True, lstrip_blocks=True)
entorno.filters["fecha"] = fecha_larga
entorno.filters["fecha_corta"] = fecha_corta
import hashlib
VERSION = hashlib.sha1(b"".join((RAIZ / "estatico" / f).read_bytes() for f in ("css/estilo.css", "js/atlas.js", "js/comun.js", "js/buscar.js"))).hexdigest()[:8]
PAGINAS = [leer(f) for f in sorted((RAIZ / "contenido" / "paginas").glob("*.md"))]
PAGINAS_FIJAS |= {meta["ruta"] for meta, _ in PAGINAS}
# Apartados de «Sobre el atlas»: las páginas con «menu» en la cabecera, en el orden que marca «orden».
SOBRE = sorted(({"menu": m["menu"], "desc": m.get("menu_desc"), "ruta": m["ruta"], "orden": m.get("orden", 99)}
                for m, _ in PAGINAS if m.get("menu")),
               key=lambda x: x["orden"])
# Dónde seguir las novedades además del RSS (pie y portada)
CANALES = ([{"nombre": "X", "icono": "x", "url": f"https://x.com/{CONFIG['x']}"}] if CONFIG.get("x") else []) + \
          ([{"nombre": "Bluesky", "icono": "bluesky", "url": f"https://bsky.app/profile/{CONFIG['bluesky']}"}] if CONFIG.get("bluesky") else []) + \
          ([{"nombre": "YouTube", "icono": "youtube", "url": f"https://www.youtube.com/{CONFIG['youtube']}"}] if CONFIG.get("youtube") else [])
comunes = {"canales": CANALES, "config": CONFIG, "libro": LIBRO, "total": len(PELICULAS), "version": VERSION,
           "primera": PELICULAS[0], "anio_min": PELICULAS[0]["anio"], "anio_max": ANIO_MAX, "sobre": SOBRE}


URL = CONFIG.get("url", "").rstrip("/")
AUTOR = "Miguel Ángel Gómez Ruiz"
# Imagen por defecto al compartir una página (herramientas/generar_compartir.py)
# El nombre lleva la huella de la imagen (compartir-xxxxxxxx.png): así las redes y WhatsApp la vuelven a leer
# cuando cambia, sin depender de un «?v=» en la dirección, que algunos lectores de enlaces ignoran o rechazan
COMPARTIR_ARCHIVO = "compartir-" + hashlib.sha1((RAIZ / "estatico" / "img" / "compartir.png").read_bytes()).hexdigest()[:8] + ".png"
COMPARTIR = {"url": f"{URL}/img/{COMPARTIR_ARCHIVO}", "ancho": 1200, "alto": 630, "tarjeta": "summary_large_image",
             "alt": "Atlas del cine de zombis: el logotipo, con la O convertida en un globo terráqueo manchado de sangre"}
MAPA = []  # (dirección, fecha de última modificación o None) de cada página, para sitemap.xml


def escribir(ruta_salida, plantilla, lastmod=None, **datos):
    raiz = prefijo(ruta_salida)
    datos.setdefault("canonica", f"{URL}/{ruta_salida.lstrip('/')}" if URL else "")
    datos.setdefault("compartir", COMPARTIR)
    if datos["canonica"]:
        MAPA.append((datos["canonica"], lastmod))
    html = entorno.get_template(plantilla).render(raiz=raiz, **comunes, **datos)
    destino = SALIDA / ruta_salida.lstrip("/")
    destino.parent.mkdir(parents=True, exist_ok=True)
    destino.write_text(html, encoding="utf-8")


def preparar_imagenes():
    """Prepara las versiones web de cada cartel sin tocar los originales:
    - miniatura JPG de 112×168 (últimas reseñas de la portada),
    - miniatura WebP de 84×126 (filas del atlas y resultados del buscador),
    - cartel WebP de hasta 560×840 para la ficha; el JPG se queda para compartir en redes.
    Las que ya están en estatico/img se copian tal cual; aquí solo se crean las que faltan."""
    from PIL import Image
    mini_dir = SALIDA / "img" / "miniaturas"
    cart_dir = SALIDA / "img" / "carteles"
    mini_dir.mkdir(parents=True, exist_ok=True)
    for p in PELICULAS:
        if not p.get("cartel_origen"):
            p["cartel"] = p["miniatura"] = p["miniatura_webp"] = p["cartel_webp"] = None
            continue
        origen = CARTELES / p["cartel_origen"]
        base = Path(p["cartel_origen"]).stem
        p["miniatura"], p["miniatura_webp"], p["cartel_webp"] = f"{base}.jpg", f"{base}.webp", f"{base}.webp"
        original = origen.suffix.lower() != ".jpg"
        imagen = None
        if not (mini_dir / p["miniatura"]).exists():
            imagen = imagen or Image.open(origen).convert("RGB")
            mini = imagen.copy(); mini.thumbnail((112, 168))
            mini.save(mini_dir / p["miniatura"], "JPEG", quality=80, optimize=True)
        if not (mini_dir / p["miniatura_webp"]).exists():
            imagen = imagen or Image.open(origen).convert("RGB")
            mini = imagen.copy(); mini.thumbnail((84, 126), Image.LANCZOS)
            mini.save(mini_dir / p["miniatura_webp"], "WEBP", quality=78, method=6)
        if not p.get("cartel_tamano") or original:
            imagen = imagen or Image.open(origen).convert("RGB")
            grande = imagen.copy(); grande.thumbnail((560, 840))
            grande.save(cart_dir / f"{base}.jpg", "JPEG", quality=84, optimize=True, progressive=True)
            p["cartel"], p["cartel_tamano"] = f"{base}.jpg", list(grande.size)
        if not (cart_dir / p["cartel_webp"]).exists() or original:
            imagen = imagen or Image.open(origen).convert("RGB")
            grande = imagen.copy(); grande.thumbnail((560, 840), Image.LANCZOS)
            grande.save(cart_dir / p["cartel_webp"], "WEBP", quality=80, method=6)
        # Cartel ampliado (al pincharlo en la ficha): el original hasta 1000×1500 si es mayor que el de la ficha;
        # si no, el mismo WebP de la ficha. comun.js solo ofrece ampliarlo si se va a ver bastante más grande.
        with Image.open(origen) as cab:
            ancho, alto = cab.size
        if ancho > 560 or alto > 840:
            amp_dir = cart_dir / "grandes"; amp_dir.mkdir(exist_ok=True)
            if not (amp_dir / p["cartel_webp"]).exists():
                imagen = imagen or Image.open(origen).convert("RGB")
                amp = imagen.copy(); amp.thumbnail((1000, 1500), Image.LANCZOS)
                amp.save(amp_dir / p["cartel_webp"], "WEBP", quality=82, method=6)
            with Image.open(amp_dir / p["cartel_webp"]) as cab:
                p["cartel_grande"] = [f"grandes/{p['cartel_webp']}", *cab.size]
        else:
            p["cartel_grande"] = [p["cartel_webp"], ancho, alto]


def preparar_cubierta():
    """Miniatura de la cubierta del libro para el pie de página."""
    portada = RAIZ / "libro" / "portada.png"
    if not LIBRO or not portada.exists():
        return
    from PIL import Image
    imagen = Image.open(portada).convert("RGB")
    grande = imagen.copy()
    imagen.thumbnail((200, 320))
    imagen.save(SALIDA / "img" / "libro-cubierta.jpg", "JPEG", quality=82, optimize=True)
    LIBRO["cubierta"], LIBRO["cubierta_tamano"] = "libro-cubierta.jpg", imagen.size
    # Al doble de tamaño, para la columna lateral de «Sobre el atlas» en pantallas de alta densidad
    grande.thumbnail((400, 640), Image.LANCZOS)
    grande.save(SALIDA / "img" / "libro-cubierta-grande.jpg", "JPEG", quality=80, optimize=True)
    LIBRO["cubierta_grande"] = "libro-cubierta-grande.jpg"


def escribir_canal(cuantas=20):
    """Canal Atom (feed.xml) con las últimas reseñas, para quien quiera seguir las novedades."""
    from xml.sax.saxutils import escape
    base = CONFIG.get("url", "").rstrip("/")
    entradas = []
    for p in ULTIMAS[:cuantas]:
        url = f"{base}{p['ruta']}"
        fecha = f"{p['publicado']}T12:00:00Z"
        resumen = re.sub(r"[\[\]*]|\(zb:[^)]*\)|\([^)]*https?://[^)]*\)", "", p["cuerpo"]).split("\n")[0][:400]
        entradas.append(
            f"<entry><title>{escape(p['titulo'])} ({p['anio']})</title><link href=\"{escape(url)}\"/>"
            f"<id>{escape(url)}</id><published>{fecha}</published><updated>{fecha}</updated>"
            f"<summary>{escape(resumen)}</summary></entry>")
    actualizado = f"{ULTIMAS[0]['publicado']}T12:00:00Z" if ULTIMAS else "2016-12-31T12:00:00Z"
    xml = ('<?xml version="1.0" encoding="utf-8"?>\n<feed xmlns="http://www.w3.org/2005/Atom" xml:lang="es">'
           f"<title>Atlas del cine de zombis</title><subtitle>Últimas películas comentadas</subtitle>"
           f'<link href="{escape(base)}/"/><link rel="self" href="{escape(base)}/feed.xml"/><id>{escape(base)}/</id>'
           f"<updated>{actualizado}</updated><author><name>Miguel Ángel Gómez Ruiz</name></author>"
           + "".join(entradas) + "</feed>\n")
    (SALIDA / "feed.xml").write_text(xml, encoding="utf-8")


def escribir_indice_busqueda():
    """buscar.json: título, otros títulos y texto plano de cada reseña, y títulos de las descartadas."""
    import html as html_mod
    docs = []
    for p in PELICULAS:
        html_texto = re.sub(r"</(p|li|h\d|blockquote)>|<br\s*/?>", " ", md_a_html(p["cuerpo"], ""))
        plano = re.sub(r"<[^>]+>", "", html_texto)
        plano = re.sub(r"\s+", " ", html_mod.unescape(plano)).strip()
        docs.append({"t": p["titulo"], "a": p["anio"], "v": p["valoracion"], "r": p["ruta"].lstrip("/"),
                     "m": p.get("miniatura_webp") or "", "o": " · ".join(p.get("etiquetas") or []), "x": plano})
    # Las descartadas solo se buscan por título y llevan al criterio que las deja fuera.
    descartadas = (RAIZ / "contenido" / "paginas" / "descartadas.md").read_text(encoding="utf-8")
    criterios = {g: n for n, g in re.findall(r"\*\*([^*]+?)\.\*\*[^\n]*\n\n<!-- descartes:([\w-]+) -->", descartadas)}
    for p in DESCARTES:
        original = p.get("original") or ""
        docs.append({"t": p["titulo"], "a": p.get("anio") or "s. f.", "r": f"p/peliculas-descartadas.html#descartes-{p['grupo']}",
                     "o": original if normalizar(original) != normalizar(p["titulo"]) else "",
                     "d": criterios[p["grupo"]], "x": ""})
    datos = json.dumps(docs, ensure_ascii=False, separators=(",", ":"))
    (SALIDA / "buscar.json").write_text(datos, encoding="utf-8")
    # La dirección lleva la huella del contenido: cambia solo cuando cambia alguna reseña.
    comunes["indice"] = "buscar.json?v=" + hashlib.sha1(datos.encode()).hexdigest()[:8]


def correo_html():
    """El correo de contacto, sin la arroba en el HTML: comun.js lo convierte en un enlace mailto."""
    correo = (CONFIG.get("correo") or "").strip()
    if "@" not in correo:
        return ""
    usuario, dominio = correo.split("@", 1)
    return (f'<span class="correo" data-u="{usuario}" data-d="{dominio}">{usuario} [arroba] {dominio}</span>')


comunes["correo_html"] = Markup(correo_html())


def resumen(texto, limite=155, parrafos=1):
    """Los primeros párrafos (uno, salvo que se pidan más) en texto plano, cortados en una palabra y con puntos
    suspensivos si no caben."""
    # Las direcciones pueden llevar paréntesis dentro, como las de Wikipedia: …/Little_Monsters_(2019_film)
    plano = re.sub(r"[\[\]*_]|\(zb:[^)]*\)|\(\s*<?https?://(?:[^()\s]|\([^()\s]*\))*>?\s*\)", "", texto)
    trozos = [" ".join(t.split()) for t in plano.strip().split("\n") if t.strip()]
    plano = " ".join(trozos[:parrafos])
    if len(plano) <= limite:
        return plano
    return plano[:limite].rsplit(" ", 1)[0].rstrip(" ,;:.") + "…"


def json_ld(datos):
    """Bloque JSON-LD listo para incrustar en un <script>."""
    return json.dumps(datos, ensure_ascii=False, separators=(",", ":")).replace("</", "<\\/")


def datos_ficha(p, canonica):
    """Datos estructurados de una ficha: una reseña (Review) de una película (Movie)."""
    pelicula = {"@type": "Movie", "name": p["titulo"], "dateCreated": str(p["anio"])}
    if p.get("etiquetas"):
        pelicula["alternateName"] = p["etiquetas"]
    if p.get("cartel"):
        pelicula["image"] = f"{URL}/img/carteles/{p['cartel']}"
    if p.get("paises"):
        pelicula["countryOfOrigin"] = [{"@type": "Country", "name": x} for x in p["paises"]]
    if p.get("generos"):
        pelicula["genre"] = p["generos"]
    resena = {"@context": "https://schema.org", "@type": "Review", "url": canonica, "inLanguage": "es",
              "name": f"{p['titulo']} ({p['anio']})", "itemReviewed": pelicula,
              "reviewRating": {"@type": "Rating", "ratingValue": p["valoracion"], "bestRating": 5, "worstRating": 1},
              "author": {"@type": "Person", "name": AUTOR, "url": f"{URL}/p/los-zombis.html"},
              "isPartOf": {"@type": "WebSite", "name": "Atlas del cine de zombis", "url": f"{URL}/"}}
    if p.get("publicado"):
        resena["datePublished"] = str(p["publicado"])
    return json_ld(resena)


def escribir_mapa():
    """sitemap.xml con todas las páginas públicas, y robots.txt que lo anuncia."""
    from xml.sax.saxutils import escape
    lineas = ['<?xml version="1.0" encoding="UTF-8"?>', '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">']
    for direccion, fecha in MAPA:
        extra = f"<lastmod>{fecha}</lastmod>" if fecha else ""
        lineas.append(f"  <url><loc>{escape(direccion)}</loc>{extra}</url>")
    lineas.append("</urlset>")
    (SALIDA / "sitemap.xml").write_text("\n".join(lineas) + "\n", encoding="utf-8")
    (SALIDA / "robots.txt").write_text(f"User-agent: *\nAllow: /\n\nSitemap: {URL}/sitemap.xml\n", encoding="utf-8")


DESCARTES = yaml.safe_load((RAIZ / "contenido" / "descartadas.yml").read_text(encoding="utf-8"))


def lista_descartes(grupo):
    """Películas descartadas por un criterio de «Sobre el atlas»: título en España y año, y debajo el original."""
    from html import escape
    pelis = sorted((p for p in DESCARTES if p["grupo"] == grupo),
                   key=lambda p: (p.get("anio") or 9999, normalizar(p["titulo"])))
    if not pelis:
        return ""
    filas = "".join(
        f'<li><span class="descarte-titulo">{escape(p["titulo"])}</span>'
        f' <span class="descarte-anio">{p.get("anio") or "s. f."}</span>'
        + (f'<span class="descarte-original">{escape(p["original"])}</span>'
           if p.get("original") and normalizar(p["original"]) != normalizar(p["titulo"]) else "")
        + "</li>"
        for p in pelis)
    n = len(pelis)
    texto = "película descartada" if n == 1 else "películas descartadas"
    return (f'<details class="descartes"><summary>{n} {texto}</summary>'
            f'<ul class="descartes-lista">{filas}</ul></details>')


CRITERIO = re.compile(r"<p>(<strong>[^<]+</strong>(?:(?!</?p>).)*)</p>\s*<!-- descartes:([\w-]+) -->", re.S)


def criterios_descarte(html):
    """Une cada criterio («**Nombre.** Definición.») con su lista de películas descartadas."""
    return CRITERIO.sub(lambda m: (f'<div class="criterio" id="descartes-{m.group(2)}">'
                                   f'<p>{m.group(1)}</p>{lista_descartes(m.group(2))}</div>'), html)


def sin_etiquetas(html):
    return re.sub(r"<[^>]+>", "", html).strip()


def indice_pagina(html):
    """«En esta página»: los apartados (h2) y, dentro de cada uno, sus subapartados (h3) o criterios de descarte."""
    indice = []
    for h2, t2, h3, t3, crit, tc in re.findall(
            r'<h2 id="([^"]+)">(.*?)</h2>|<h3 id="([^"]+)">(.*?)</h3>'
            r'|<div class="criterio" id="([^"]+)"><p><strong>(.*?)</strong>', html, flags=re.S):
        if h2:
            indice.append((h2, sin_etiquetas(t2), []))
        elif indice:
            indice[-1][2].append((h3 or crit, sin_etiquetas(t3 or tc).rstrip(".")))
    return indice


def indice_sagas(html):
    """«Sagas y remakes»: índice plegable tras la introducción, con el año de la primera película y el tipo de cada serie."""
    partes = re.split(r"(?=<h2[ >])", html)
    filas = []
    for parte in partes[1:]:
        m = re.match(r'<h2 id="([^"]+)">(.*?)</h2>', parte, flags=re.S)
        if not m:
            continue
        nombre, _, tipo = sin_etiquetas(m.group(2)).rpartition(" - ")
        anio = re.search(r"<li>(?:(?!</li>).)*?\((\d{4})\)", parte, flags=re.S)
        filas.append(f'<li><a href="#{m.group(1)}"><span class="indice-sagas-titulo">{nombre or tipo}</span>'
                     + (f' <span class="indice-sagas-anio">{anio.group(1)}</span>' if anio else "")
                     + (f'<span class="indice-sagas-tipo">{tipo}</span>' if nombre else "") + "</a></li>")
    if not filas:
        return html
    indice = (f'<details class="descartes indice-sagas"><summary>Índice de las {len(filas)} sagas y remakes</summary>'
              f'<ol class="indice-sagas-lista">{"".join(filas)}</ol></details>')
    return partes[0] + indice + "".join(partes[1:])


def carteles_sagas(html, raiz):
    """«Sagas y remakes»: cada saga en un bloque con los carteles de sus películas a la derecha.
    Los carteles repiten los enlaces de la lista, así que quedan fuera del tabulador y de los lectores de pantalla."""
    from PIL import Image
    por_ruta = {p["ruta"].lstrip("/"): p for p in PELICULAS}
    carpeta = SALIDA / "img" / "medianas"
    carpeta.mkdir(parents=True, exist_ok=True)

    def cartel(p):
        if not p.get("cartel_origen"):
            return None
        nombre = Path(p["cartel_origen"]).stem + ".webp"
        destino = carpeta / nombre
        if not destino.exists():
            imagen = Image.open(CARTELES / p["cartel_origen"]).convert("RGB")
            imagen.thumbnail((240, 360), Image.LANCZOS)
            imagen.save(destino, "WEBP", quality=78, method=6)
        with Image.open(destino) as imagen:
            return nombre, *imagen.size

    partes = re.split(r"(?=<h2[ >])", html)
    salida = [partes[0]]
    for parte in partes[1:]:
        imagenes = []
        for href in re.findall(r'<li>(?:(?!</li>).)*?<a href="([^"]+)"', parte, flags=re.S):
            p = por_ruta.get(re.sub(r"^(\.\./)+", "", href))
            datos = p and cartel(p)
            if datos:
                nombre, ancho, alto = datos
                imagenes.append(f'<a href="{href}" tabindex="-1"><img src="{raiz}img/medianas/{nombre}" '
                                f'width="{ancho}" height="{alto}" alt="" loading="lazy" decoding="async"></a>')
        clase = "saga-carteles saga-carteles--3" if len(imagenes) > 4 else "saga-carteles"
        bloque = f'<div class="{clase}" aria-hidden="true">{"".join(imagenes)}</div>' if imagenes else ""
        salida.append(f'<div class="saga"><div class="saga-texto">{parte}</div>{bloque}</div>')
    return "".join(salida)


def construir():
    if SALIDA.exists():
        shutil.rmtree(SALIDA)
    shutil.copytree(RAIZ / "estatico", SALIDA)
    preparar_imagenes()
    preparar_cubierta()
    escribir_canal()
    escribir_indice_busqueda()

    ultima_fecha = str(ULTIMAS[0]["publicado"]) if ULTIMAS else None
    # «Una al azar»: la portada trae una elegida al construir (cambia cada día) y atlas.js la cambia por otra
    # en cada visita con los datos de azar.json, que solo se descarga cuando el bloque está a punto de verse
    (SALIDA / "azar.json").write_text(json.dumps(
        [{"t": p["titulo"], "a": p["anio"], "r": p["ruta"].lstrip("/"), "v": p["valoracion"], "c": p["cartel_webp"],
          "w": p["cartel_tamano"][0] if p.get("cartel_tamano") else None,
          "h": p["cartel_tamano"][1] if p.get("cartel_tamano") else None,
          "e": resumen(p["cuerpo"], 420, parrafos=2)} for p in PELICULAS],
        ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    azar = random.Random(date.today().isoformat()).choice(PELICULAS) if PELICULAS else None
    escribir("index.html", "inicio.html", seccion="atlas", columnas=COLUMNAS, max_por_anio=MAX_POR_ANIO,
             ultimas=ULTIMAS[:7], extracto=resumen(ULTIMAS[0]["cuerpo"], 240) if ULTIMAS else "",
             episodio=ULTIMO_EPISODIO if CONFIG.get("youtube") else None,
             especial=ULTIMO_ESPECIAL if CONFIG.get("youtube") else None, listas=CONFIG.get("youtube_listas") or {},
             corte=CORTE_GRAFICO, vistas=VISTAS, mas_leidas=MAS_LEIDAS,
             azar=azar, azar_extracto=resumen(azar["cuerpo"], 420, parrafos=2) if azar else "",
             titulo_pagina="Atlas del cine de zombis",
             # Fija, sin cifras ni años: los buscadores la guardan durante semanas y así no se queda vieja
             descripcion="Desde 2012 comentando películas de muertos vivientes: reseñas de cine de zombis valoradas de "
                         "una a cinco manchas de sangre y ordenadas por año, país, género y origen del zombi.",
             lastmod=ultima_fecha,
             jsonld=json_ld({"@context": "https://schema.org", "@type": "WebSite", "name": "Atlas del cine de zombis",
                             "url": f"{URL}/", "inLanguage": "es", "author": {"@type": "Person", "name": AUTOR},
                             "sameAs": [c["url"] for c in CANALES],
                             "potentialAction": {"@type": "SearchAction",
                                                 "target": {"@type": "EntryPoint", "urlTemplate": f"{URL}/p/buscar.html?q={{search_term_string}}"},
                                                 "query-input": "required name=search_term_string"}}))

    for p in PELICULAS:
        raiz = prefijo(p["ruta"])
        canonica = f"{URL}{p['ruta']}"
        compartir = COMPARTIR
        if p.get("cartel"):
            ancho, alto = p.get("cartel_tamano") or (None, None)
            compartir = {"url": f"{URL}/img/carteles/{p['cartel']}", "ancho": ancho, "alto": alto,
                         "tarjeta": "summary", "alt": f"Cartel de {p['titulo']}"}
        escribir(p["ruta"], "pelicula.html", seccion="", p=p, texto=md_a_html(p["cuerpo"], raiz),
                 titulo_pagina=f"{p['titulo']} ({p['anio']}). Atlas del cine de zombis",
                 descripcion=resumen(p["cuerpo"]), canonica=canonica, compartir=compartir, og_tipo="article",
                 lastmod=str(p.get("actualizado") or p.get("publicado") or "") or None,
                 jsonld=datos_ficha(p, canonica))

    for meta, cuerpo in PAGINAS:
        seccion = "sagas" if "sagas" in meta["ruta"] else "sobre"
        html_pagina = criterios_descarte(md_a_html(cuerpo, prefijo(meta["ruta"]), anclas=True))
        html_pagina = html_pagina.replace("<!-- correo -->", correo_html())
        lateral = meta.get("lateral")  # columna derecha: «indice», «carteles» (sagas) o «libro»
        if lateral == "carteles":
            html_pagina = carteles_sagas(indice_sagas(html_pagina), prefijo(meta["ruta"]))
        escribir(meta["ruta"], "pagina.html", seccion=seccion, meta=meta, ruta_actual=meta["ruta"],
                 texto=html_pagina, lateral=lateral,
                 apartados=indice_pagina(html_pagina) if lateral == "indice" else None,
                 titulo_pagina=f"{meta['titulo']}. Atlas del cine de zombis",
                 descripcion=meta.get("descripcion") or resumen(cuerpo))

    # Fichas retiradas del atlas: su dirección antigua lleva a las descartadas (ver contenido/retiradas.yml)
    from html import escape as esc
    for r in yaml.safe_load((RAIZ / "contenido" / "retiradas.yml").read_text(encoding="utf-8")) or []:
        raiz_r = prefijo(r["ruta"])
        texto = (f'<p>{esc(r["motivo"])}</p><p><a href="{raiz_r}p/peliculas-descartadas.html#descartes-{r["grupo"]}">'
                 f'Ver las películas descartadas</a> o volver a la <a href="{raiz_r or "./"}">portada del atlas</a>.</p>')
        escribir(r["ruta"], "pagina.html", canonica="", noindex=True, seccion="sobre", ruta_actual=None,
                 meta={"titulo": f'{r["titulo"]} ya no está en el atlas'}, texto=texto, lateral=None, apartados=None,
                 titulo_pagina=f'{r["titulo"]}: película descartada. Atlas del cine de zombis', descripcion=r["motivo"])

    total = len(PELICULAS)
    por_anio = [{"id": f"d{d['decada']}", "nombre": d["decada"], "antes": "Años ", "peliculas": d["peliculas"]}
                for d in DECADAS if d["peliculas"]]
    letras = {}
    for p in sorted(PELICULAS, key=lambda p: (p["orden"], p["anio"])):
        inicial = p["orden"][0].upper() if p["orden"][0].isalpha() else "#"
        letras.setdefault(inicial, []).append(p)
    por_titulo = [{"id": f"letra-{l}", "nombre": l, "peliculas": ps} for l, ps in letras.items()]
    por_nota = [{"id": f"nota-{v}", "nombre": v, "despues": " mancha" if v == 1 else " manchas",
                 "peliculas": [p for p in PELICULAS if p["valoracion"] == v]} for v in (5, 4, 3, 2, 1)]
    datos_vistas = {
        "anio": dict(grupos=por_anio, etiqueta_saltos="Ir a una década", titulo_lista="Las películas por décadas",
                     entradilla=f"Las {total} películas por año de estreno, de {PELICULAS[0]['anio']} a {ANIO_MAX}.",
                     titulo_pagina="Películas por año. Atlas del cine de zombis",
                     descripcion="Todas las películas del atlas por año de estreno, década a década."),
        "titulo": dict(grupos=por_titulo, etiqueta_saltos="Ir a una letra", titulo_lista="Las películas de la A a la Z",
                       entradilla=f"Las {total} películas por orden alfabético del título con el que aparecen en el atlas.",
                       titulo_pagina="Películas por título. Atlas del cine de zombis",
                       descripcion="Todas las películas del atlas, por orden alfabético."),
        "nota": dict(grupos=por_nota, etiqueta_saltos="Ir a una nota", titulo_lista="Las películas por nota",
                     entradilla=f"Las {total} películas según mi nota, de cinco a una mancha de sangre. "
                                "Puntuar es algo muy personal: influyen los gustos y la experiencia de cada espectador.",
                     titulo_pagina="Películas por nota. Atlas del cine de zombis",
                     descripcion="Todas las películas del atlas según su nota, de cinco a una mancha de sangre."),
    }
    por_pais = agrupar("paises", "pais")
    datos_vistas["pais"] = dict(
        grupos=por_pais, nombres_texto=True, etiqueta_saltos="Ir a un país", titulo_lista="Las películas por país",
        entradilla=f"Las {total} películas según su país de producción. Las coproducciones aparecen en cada uno de sus países.",
        titulo_pagina="Películas por país. Atlas del cine de zombis",
        descripcion="Todas las películas del atlas según su país de producción.")
    datos_vistas["genero"] = dict(
        grupos=agrupar("generos", "genero", GENEROS), nombres_texto=True, etiqueta_saltos="Ir a un género",
        titulo_lista="Las películas por género",
        entradilla=f"Las {total} películas según su género. Casi todas son de terror; las que lo mezclan con otro "
                   "género, como la comedia o la acción, aparecen en ese otro, y las que mezclan dos, en los dos.",
        titulo_pagina="Películas por género. Atlas del cine de zombis",
        descripcion="Todas las películas del atlas según su género: terror, comedia, acción, ciencia ficción…")
    datos_vistas["origen"] = dict(
        grupos=agrupar("origenes", "origen", ORIGENES), nombres_texto=True, etiqueta_saltos="Ir a un origen",
        titulo_lista="Las películas por origen del zombi",
        entradilla=f"Las {total} películas según lo que levanta a los muertos, del vudú de los años treinta a los virus "
                   "de hoy. Las que combinan dos orígenes aparecen en los dos.",
        titulo_pagina="Películas por origen del zombi. Atlas del cine de zombis",
        descripcion="Todas las películas del atlas según el origen de sus zombis: vudú, magia, ciencia, virus…")
    for v in VISTAS:
        escribir(v["ruta"], "indices.html", seccion="indices", vistas=VISTAS, vista=v["id"],
                 lastmod=ultima_fecha, **datos_vistas[v["id"]])

    escribir("/p/buscar.html", "buscar.html", seccion="buscar",
             titulo_pagina="Buscar en las reseñas. Atlas del cine de zombis",
             descripcion="Busca cualquier palabra en las reseñas del atlas: títulos, directores, actores, países o lo que quieras.")

    escribir("404.html", "404.html", seccion="", titulo_pagina="Página no encontrada. Atlas del cine de zombis",
             descripcion="", canonica="")
    escribir_mapa()
    shutil.copyfile(RAIZ / "estatico" / "img" / "compartir.png", SALIDA / "img" / COMPARTIR_ARCHIVO)
    if MAS_LEIDAS:
        # Copia de las seis de la portada, sin visitas: si GoatCounter falla, la próxima publicación la reutiliza
        (SALIDA / "mas-leidas.json").write_text(json.dumps(
            {"actualizada": LEIDAS_FECHA, "rutas": [p["ruta"] for p in MAS_LEIDAS]}, ensure_ascii=False), encoding="utf-8")
    print(f"Web generada en {SALIDA.relative_to(RAIZ)}/: {len(PELICULAS)} películas.")


if __name__ == "__main__":
    construir()
