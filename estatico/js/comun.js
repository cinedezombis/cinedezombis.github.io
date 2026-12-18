// Lupa de la cabecera: al abrirla, el cursor va al campo; Escape o un clic fuera la cierran.
(() => {
  const lupa = document.querySelector(".lupa");
  if (!lupa) return;
  const campo = lupa.querySelector("input");
  // Al abrirla se pide ya el índice del buscador, para que la página de resultados lo tenga listo.
  let pedido = false;
  lupa.addEventListener("toggle", () => {
    if (!lupa.open) return;
    campo.focus();
    const indice = lupa.querySelector("form").dataset.indice;
    if (pedido || !indice) return;
    pedido = true;
    const l = document.createElement("link");
    l.rel = "prefetch"; l.href = indice; l.as = "fetch"; l.crossOrigin = "anonymous";
    document.head.append(l);
  });
  document.addEventListener("keydown", (e) => {
    if (e.key === "Escape" && lupa.open) { lupa.open = false; lupa.querySelector("summary").focus(); }
  });
  document.addEventListener("click", (e) => { if (lupa.open && !lupa.contains(e.target)) lupa.open = false; });
})();

// En «Películas descartadas», un enlace a #descartes-… abre la lista de películas de ese criterio.
(() => {
  const abrir = () => {
    const criterio = location.hash.startsWith("#descartes-") && document.getElementById(location.hash.slice(1));
    const lista = criterio && criterio.querySelector("details.descartes");
    if (lista) lista.open = true;
  };
  abrir();
  addEventListener("hashchange", abrir);
})();

// Desplegable «Sobre el atlas»: Escape o un clic fuera lo cierran, y abrirlo cierra la lupa (y al revés).
(() => {
  const submenu = document.querySelector(".submenu");
  const lupa = document.querySelector(".lupa");
  if (!submenu) return;
  submenu.addEventListener("toggle", () => { if (submenu.open && lupa) lupa.open = false; });
  if (lupa) lupa.addEventListener("toggle", () => { if (lupa.open) submenu.open = false; });
  document.addEventListener("keydown", (e) => {
    if (e.key === "Escape" && submenu.open) { submenu.open = false; submenu.querySelector("summary").focus(); }
  });
  document.addEventListener("click", (e) => { if (submenu.open && !submenu.contains(e.target)) submenu.open = false; });
})();

// Volver arriba: se muestra cuando la cabecera ha quedado más de una pantalla por encima.
(() => {
  const boton = document.querySelector(".arriba");
  const cabecera = document.getElementById("arriba");
  if (!boton || !cabecera || !("IntersectionObserver" in window)) return;
  boton.hidden = false;
  const marca = document.createElement("div");
  marca.style.cssText = "position:absolute;top:0;left:0;width:1px;height:150vh;pointer-events:none";
  marca.setAttribute("aria-hidden", "true");
  document.body.style.position ||= "relative";
  document.body.prepend(marca);
  new IntersectionObserver(([e]) => {
    const visible = !e.isIntersecting;
    boton.classList.toggle("visible", visible);
    boton.tabIndex = visible ? 0 : -1;
  }).observe(marca);
  boton.addEventListener("click", (e) => {
    e.preventDefault();
    const suave = !matchMedia("(prefers-reduced-motion: reduce)").matches;
    window.scrollTo({ top: 0, behavior: suave ? "smooth" : "auto" });
    cabecera.querySelector("a").focus({ preventScroll: true });
    history.replaceState(null, "", location.pathname + location.search);
  });
})();

// Las direcciones antiguas de «Sobre el atlas» con ancla (#y-que-otras-no-comento, #descartes-…) llevan a su apartado nuevo.
(() => {
  if (!location.pathname.endsWith("/p/los-zombis.html") || !location.hash) return;
  const ancla = location.hash.slice(1);
  const cine = ["que-es-un-zombi-para-este-atlas", "las-peliculas-de-zombis"];
  const descartes = ["entonces-que-peliculas-comento-aqui", "y-que-otras-no-comento"];
  let destino = null;
  if (cine.includes(ancla)) destino = "el-cine-de-zombis.html#" + ancla;
  else if (ancla.startsWith("etapa-")) destino = "el-cine-de-zombis.html#las-peliculas-de-zombis";
  else if (ancla === "entonces-que-peliculas-comento-aqui") destino = "peliculas-descartadas.html#que-peliculas-comento-aqui";
  else if (descartes.includes(ancla) || ancla.startsWith("descartes-")) destino = "peliculas-descartadas.html#" + ancla;
  if (destino) location.replace(destino);
})();

// Índice «En esta página»: abierto al lado del texto en pantallas anchas y plegado al principio
// en el móvil; marca el apartado que se está leyendo.
(() => {
  const nav = document.querySelector(".indice-pagina");
  if (!nav) return;
  const desplegable = nav.querySelector("details");
  const ancho = matchMedia("(min-width: 761px)");
  const ajustar = () => { desplegable.open = ancho.matches; };
  ajustar();
  ancho.addEventListener("change", ajustar);
  // En pantallas anchas el título no pliega el índice; en el móvil, elegir un apartado lo cierra.
  nav.querySelector("summary").addEventListener("click", (e) => { if (ancho.matches) e.preventDefault(); });
  nav.addEventListener("click", (e) => { if (e.target.closest("a") && !ancho.matches) desplegable.open = false; });

  const enlaces = [...nav.querySelectorAll("a")];
  const destinos = enlaces.map((a) => document.getElementById(decodeURIComponent(a.hash.slice(1))));
  let pendiente = false;
  let elegido = null; // el apartado que se acaba de elegir manda hasta que se vuelva a mover la página a mano
  const poner = (actual) => enlaces.forEach((a, i) => (i === actual ? a.setAttribute("aria-current", "location") : a.removeAttribute("aria-current")));
  const marcar = () => {
    pendiente = false;
    if (elegido !== null) return poner(elegido);
    // El último apartado que ya ha llegado a la parte de arriba; al final de la página, el último que se ve.
    const alFinal = scrollY + innerHeight >= document.documentElement.scrollHeight - 2;
    let actual = 0;
    destinos.forEach((d, i) => {
      if (!d) return;
      const arriba = d.getBoundingClientRect().top;
      if (arriba < 120 || (alFinal && arriba < innerHeight * 0.85)) actual = i;
    });
    poner(actual);
  };
  addEventListener("scroll", () => { if (!pendiente) { pendiente = true; requestAnimationFrame(marcar); } }, { passive: true });
  nav.addEventListener("click", (e) => {
    const a = e.target.closest("a");
    if (!a) return;
    elegido = enlaces.indexOf(a);
    poner(elegido);
    const soltar = () => { elegido = null; };
    ["wheel", "touchmove", "keydown"].forEach((t) => addEventListener(t, soltar, { once: true, passive: true }));
  });
  marcar();
})();

// Correo de contacto: en el HTML va sin arroba («usuario [arroba] dominio») y aquí se convierte en enlace.
(() => {
  document.querySelectorAll("span.correo[data-u][data-d]").forEach((s) => {
    const direccion = s.dataset.u + "@" + s.dataset.d;
    const a = document.createElement("a");
    a.href = "mailto:" + direccion;
    a.textContent = direccion;
    a.className = "correo";
    s.replaceWith(a);
  });
})();

// Cartel de la ficha: al pincharlo se abre ampliado, pero solo si así se va a ver bastante más grande
// (en el móvil casi siempre; en el ordenador, con los carteles de buena resolución).
(() => {
  const boton = document.querySelector(".ficha-cartel-ampliar");
  const dialogo = document.querySelector(".cartel-ampliado");
  if (!boton || !dialogo || !dialogo.showModal) return;
  const cartel = boton.closest("figure").querySelector("img");
  const grande = dialogo.querySelector("img");
  const ancho = +boton.dataset.ancho, alto = +boton.dataset.alto;
  grande.style.setProperty("--ancho", ancho + "px");
  grande.style.setProperty("--proporcion", ancho / alto);
  const comprobar = () => {
    const ampliado = Math.min(ancho, innerWidth * 0.92, innerHeight * 0.88 * ancho / alto);
    boton.hidden = ampliado < cartel.clientWidth * 1.5;
  };
  comprobar();
  addEventListener("resize", comprobar);
  boton.addEventListener("click", () => {
    if (!grande.getAttribute("src")) grande.src = boton.dataset.grande;
    dialogo.showModal();
  });
  // Un clic en cualquier sitio (fondo, cartel o aspa) lo cierra; Escape también, de serie.
  dialogo.addEventListener("click", () => dialogo.close());
})();
