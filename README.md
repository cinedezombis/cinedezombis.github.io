# Atlas del cine de zombis

Películas de zombis comentadas y valoradas de una a cinco manchas de sangre. Las primeras 299 reseñas (de 1932 a 2016) se publicaron en el blog ZombisBlog entre 2012 y 2016; aquí forman una web estática que no depende de ninguna plataforma de blogs y que desde 2026 sigue creciendo. De esas fichas sale también el libro en PDF y EPUB.

Dirección: https://cinedezombis.github.io

## Qué hay aquí

| Carpeta o archivo | Qué contiene |
|---|---|
| `contenido/peliculas/` | Una ficha por película en Markdown: título, año, nota, fecha de publicación, cartel, tráileres, país, género, origen del zombi y el texto de la reseña. |
| `contenido/paginas/` | Las páginas de «Sobre el atlas» (`sobre.md`, `cine.md` y `descartadas.md`) y «Sagas y remakes». Las que llevan `menu` y `orden` en la cabecera forman el desplegable «Sobre el atlas», en ese orden. `lateral` decide qué va en la columna derecha: `indice` (índice «En esta página»), `carteles` (los carteles de cada saga) o `libro` (la cubierta y las descargas del libro). |
| `contenido/descartadas.yml` | Las películas revisadas que no entran en el atlas, con el criterio que las deja fuera. |
| `contenido/retiradas.yml` | Las películas que tuvieron ficha y se descartaron después: su dirección antigua muestra un aviso. |
| `contenido/youtube.yml` | Los episodios de «Novedades de la semana» en YouTube: cada ficha comentada enlaza al momento de su comentario y la portada muestra el último episodio. |
| `estatico/` | Carteles, miniaturas, tipografías, estilos, scripts y el libro ya generado. |
| `plantillas/` | El diseño de cada tipo de página. |
| `build.py` | Genera la web en la carpeta `_site/`. |
| `libro/` | Lo necesario para regenerar el libro (plantilla, cubierta, tipografías). |
| `herramientas/` | Utilidades ocasionales, como la que crea la imagen para compartir en redes. |
| `logo/` | Las imágenes originales del logotipo y del símbolo, y el script que las convierte en `estatico/img/logo.svg` y `estatico/img/simbolo.svg`. |
| `sitio.yml` | La dirección pública de la web, el DOI del libro, el contador de visitas y la cuenta de X. |

Cada reseña conserva la ruta que tenía en el blog original (por ejemplo `/2012/04/1932-white-zombie.html`).

## Publicación

La web se publica en GitHub Pages con GitHub Actions (`.github/workflows/publicar.yml`) cada vez que cambia algo en la rama principal. Para publicarla en otro repositorio:

1. Crear un repositorio público llamado `nombre.github.io` en la cuenta u organización `nombre`.
2. Subir el contenido, incluida la carpeta oculta `.github`.
3. En el repositorio: **Settings → Pages → Build and deployment → Source: GitHub Actions**.
4. Poner la dirección pública en `sitio.yml` (`url`) y, si la web no está en la raíz del dominio, la carpeta en `ruta_base`.

Al publicar cambios, el mismo flujo avisa a Bing, Yandex, Seznam, Naver y Yep por IndexNow de las páginas nuevas, cambiadas o retiradas (`herramientas/indexnow.py`). La clave es el archivo `estatico/<clave>.txt`: no es secreta, el protocolo exige que esté publicada. Google no usa IndexNow; para Google siguen el sitemap y Search Console.

## Añadir una película

1. Copiar `contenido/plantilla-nueva-pelicula.md` en `contenido/peliculas/` con el año y el título en minúsculas, sin tildes y con guiones: `2024-titulo-de-la-pelicula.md`.
2. Rellenar título, año, valoración (1 a 5), fecha y enlace del tráiler, y escribir la reseña debajo.
   Rellenar también `paises`, `generos` y `origenes`, cada uno una lista con el valor principal primero (como mucho tres países y dos géneros u orígenes). Los nombres deben ser los mismos que ya usan las demás fichas: los géneros y los orígenes son listas cerradas, y «Terror» va siempre solo.
3. Subir el cartel a `estatico/img/carteles/` con el mismo nombre que la ficha (`.jpg`, `.png` o `.webp`, de cualquier tamaño). La miniatura y el tamaño adecuado se generan solos.

Al publicarse, la película aparece en el atlas y se actualizan el número de la portada, el gráfico y los índices (por año, título, nota, país, género y origen del zombi). Las reseñas nuevas muestran «Publicada en el atlas el…» en lugar de la referencia a ZombisBlog.

El libro no cambia: es la edición fija de las reseñas de 2012–2016.

## Lo que genera `build.py`

Además de las páginas:

- las miniaturas y los carteles en WebP (los JPG se conservan para compartir en redes);
- el índice del buscador (`buscar.json`) y el canal de novedades (`feed.xml`);
- `sitemap.xml` y `robots.txt`;
- las etiquetas para compartir: cada ficha muestra su cartel y las demás páginas, `estatico/img/compartir.png`;
- los datos estructurados (JSON-LD) de cada reseña.

Los enlaces de «Sagas y remakes» que aparecen en cada ficha salen de las listas de `contenido/paginas/sagas.md`.

La web tiene modo oscuro (paleta «Sala oscura»), que se activa según la preferencia del sistema del lector. Si cambian los colores o las tipografías, la imagen para compartir se vuelve a crear con:

```
python3 herramientas/generar_compartir.py
```

## Estadísticas de visitas

Las visitas se cuentan con GoatCounter, sin cookies ni datos personales. Para desactivar el contador, basta con dejar vacío `goatcounter` en `sitio.yml`.

Debajo de las más leídas, «Una al azar» muestra una película distinta en cada visita: la portada trae una elegida al publicar (cambia cada día) y `atlas.js` la cambia por otra con los datos de `/azar.json`, que solo se descarga cuando el bloque está a punto de verse.

El correo de contacto (`correo` en `sitio.yml`) sale en el pie y donde una página lleve `<!-- correo -->`; en el HTML va sin arroba y `comun.js` lo convierte en enlace.

«Las más leídas este mes» de la portada salen de GoatCounter: al publicar, `herramientas/mas_leidas.py` consulta las fichas más vistas de los últimos 30 días con la clave guardada en el secreto `GOATCOUNTER_TOKEN` del repositorio (una clave de la API de GoatCounter con permiso para leer estadísticas). La web se regenera además cada madrugada para que la lista esté al día. Cada consulta se intenta hasta tres veces (a los 20 segundos y al minuto) y, si GoatCounter responde con un error, su mensaje queda en el registro de la ejecución. Si aun así falla (o falta la clave), se mantiene la lista publicada en `/mas-leidas.json` mientras tenga 7 días o menos; con más, la portada sale sin el bloque. Cuando la lista en uso tiene 2 días o más, la web se publica igual, pero la ejecución de GitHub Actions termina como fallida en el trabajo «avisar» y GitHub manda un correo. Un fallo de un solo día no avisa.

## Películas descartadas

Las películas revisadas que no cumplen los criterios del atlas están en `contenido/descartadas.yml` y aparecen en la página «Películas descartadas», bajo su criterio, y en el buscador. Cada entrada tiene este formato:

```
- grupo: infectados
  titulo: 28 días después
  original: 28 Days Later
  anio: 2002
```

`grupo` es el criterio: `infectados`, `posesiones`, `fantasmas`, `hipnotizados`, `animales`, `mutantes`, `sin-muertos`, `esqueletos`, `cortos`, `documentales`, `animacion` o `musicales`. `titulo` es el título en España y `original`, el original; si coinciden, el original no se muestra. Las definiciones de los criterios están en `contenido/paginas/descartadas.md`; cada criterio lleva debajo de su párrafo la marca `<!-- descartes:nombre -->`, que es el nombre que se usa en `grupo`.

Si una película que ya tenía ficha se descarta después, se borran su ficha y su cartel, se añade a `contenido/descartadas.yml` y se apunta en `contenido/retiradas.yml` con la dirección que tenía (`ruta`), su `titulo`, el `grupo` del criterio y el `motivo`. Así su dirección antigua sigue existiendo, con un aviso y un enlace al criterio en la página de descartadas, y los enlaces de fuera no se rompen; esos avisos no salen en el sitemap y llevan `noindex`. Conviene buscar también las menciones a la película en otras reseñas (`grep -rn "<ruta>" contenido/peliculas`): los enlaces `zb:` a una ficha que ya no existe se quedan en texto plano.

## Episodios de YouTube

Cada episodio de «Novedades de la semana» se apunta en `contenido/youtube.yml` con su número, el código del vídeo (lo que va tras `youtu.be/`), el primer y el último día de la semana que comenta (salen en la portada) y, por cada ficha comentada, el segundo en que empieza su comentario (son los capítulos de la descripción). Su miniatura va en `estatico/img/youtube/<número>.webp`, a 640 × 360. La compilación se detiene si falta la miniatura o si una ficha no existe. El canal se indica en `sitio.yml` (`youtube`); si se deja vacío, desaparecen los enlaces del pie, de la portada y de las fichas.

## Probar la web en local

```
pip install -r requirements.txt
python3 build.py
python3 -m http.server -d _site 8000
```

Y abrir `http://localhost:8000`.

## Regenerar el libro

Hace falta pandoc, XeLaTeX (TeX Live con el paquete de español) y, para la cubierta, Playwright con Chrome:

```
python3 libro/generar_portada.py
python3 libro/generar_libro.py
```

El PDF y el EPUB se guardan en `estatico/libro/`, de donde los toma la web. El DOI, el ISBN y el subtítulo están en `libro/libro.yml` y aparecen en la cubierta, la portada, los créditos y la contraportada.

`generar_portada.py` crea la cubierta (los títulos de todas las películas alrededor del título) y la contraportada (texto de presentación y gráfico del atlas). Los colores salen de las variables del principio de `estatico/css/estilo.css` (paleta «Celuloide»).

## Regenerar el logotipo

Si se cambian las imágenes de `logo/`, el SVG se vuelve a generar con:

```
pip install potracer
python3 logo/vectorizar.py
```

Separa el negro y el rojo de cada imagen y los traza como dos capas; los colores son los de la web, con su versión para el modo oscuro. El icono de la pestaña sigue siendo la mancha (`estatico/img/favicon.svg`), que se distingue mejor a tamaño pequeño.

## Licencias

Los textos tienen licencia CC BY-NC-SA 4.0; los detalles de carteles, tipografías y código están en [LICENCIA.md](LICENCIA.md).
