// Portada: los enlaces antiguos a una década del atlas (index.html#d1980) llevan ahora a esa década en los índices
(() => {
  if (document.querySelector(".estratos") && /^#d\d{4}$/.test(location.hash)) {
    location.replace("p/indices.html" + location.hash);
  }
})();

// Últimas reseñas: marca como «Nueva» la que se publicó hace menos de 30 días
(() => {
  const hoy = new Date();
  document.querySelectorAll(".ultima[data-publicado]").forEach((li) => {
    const f = new Date(li.dataset.publicado + "T12:00:00");
    if (!isNaN(f) && (hoy - f) / 86400000 <= 30) {
      const t = li.querySelector(".ultima-fecha");
      t.insertAdjacentHTML("afterbegin", '<span class="ultima-nueva">Nueva</span>');
    }
  });
})();

// Portada: el gráfico ya no está arriba del todo, así que los cuadrados empiezan a subir cuando se ve
(() => {
  const estratos = document.querySelector(".estratos");
  if (!estratos || !("IntersectionObserver" in window)) return;
  estratos.setAttribute("data-espera", "");
  const io = new IntersectionObserver((entradas) => {
    if (entradas.some((e) => e.isIntersecting)) { estratos.removeAttribute("data-espera"); io.disconnect(); }
  }, { threshold: 0.25 });
  io.observe(estratos);
})();

// Portada: lectura del gráfico. Al señalar un cuadrado, muestra qué película es.
(() => {
  const lectura = document.querySelector(".lectura");
  const grafico = document.querySelector(".grafico");
  if (!lectura || !grafico) return;
  const ayuda = lectura.innerHTML;
  const manchas = (n) => {
    const s = document.createElement("span");
    s.className = "manchas";
    s.style.setProperty("--n", n);
    s.setAttribute("role", "img");
    s.setAttribute("aria-label", `${n} de 5 manchas de sangre`);
    return s;
  };
  const mostrar = (celda) => {
    lectura.textContent = "";
    const t = document.createElement("strong");
    t.textContent = celda.dataset.titulo;
    lectura.append(t, ` (${celda.dataset.anio})`, manchas(celda.dataset.v));
  };
  const celdas = [...document.querySelectorAll(".celda")];
  // Con el dedo no hay «pasar por encima»: el primer toque en un cuadrado muestra qué
  // película es y el segundo abre su ficha (también hay un enlace en la lectura).
  let puntero = "mouse";
  let elegida = null;
  const soltar = () => { if (elegida) elegida.classList.remove("elegida"); elegida = null; };
  const anotarPuntero = (e) => { puntero = e.pointerType || "mouse"; };
  grafico.addEventListener("pointerover", anotarPuntero);
  grafico.addEventListener("pointerdown", anotarPuntero);
  celdas.forEach((c) => {
    c.addEventListener("mouseenter", () => { if (puntero === "mouse") mostrar(c); });
    c.addEventListener("focus", () => { if (puntero === "mouse") mostrar(c); });
  });
  grafico.addEventListener("click", (e) => {
    const c = e.target.closest(".celda");
    if (!c || puntero === "mouse" || c === elegida) return;
    e.preventDefault();
    soltar();
    elegida = c;
    c.classList.add("elegida");
    mostrar(c);
    const abrir = document.createElement("a");
    abrir.href = c.href;
    abrir.className = "lectura-abrir";
    abrir.textContent = "Abrir la ficha";
    lectura.append(abrir);
  });
  document.addEventListener("click", (e) => {
    if (elegida && !grafico.contains(e.target) && !lectura.contains(e.target)) { soltar(); lectura.innerHTML = ayuda; }
  });
  grafico.addEventListener("mouseleave", () => { if (puntero === "mouse") lectura.innerHTML = ayuda; });
  grafico.addEventListener("focusout", (e) => {
    if (puntero === "mouse" && !grafico.contains(e.relatedTarget)) lectura.innerHTML = ayuda;
  });
})();

// Índices: filtros por título y por valoración, iguales en todas las vistas. Sin dependencias.
(() => {
  const buscar = document.getElementById("buscar");
  if (!buscar) return;
  const normalizar = (t) => t.normalize("NFD").replace(/[̀-ͯ]/g, "").toLowerCase();
  const filas = [...document.querySelectorAll(".catalogo .fila")];
  const grupos = [...document.querySelectorAll(".catalogo .decada")];
  const botones = [...document.querySelectorAll(".filtro-valoracion button")];
  const recuento = document.querySelector(".recuento");
  const sinResultados = document.querySelector(".sin-resultados");
  // Una película puede estar en varios grupos (por ejemplo, una coproducción en varios países):
  // el recuento cuenta películas, no filas.
  const totalPeliculas = new Set(filas.map((f) => f.dataset.id)).size;

  const aplicar = () => {
    const q = normalizar(buscar.value.trim());
    const activas = botones.filter((b) => b.getAttribute("aria-pressed") === "true").map((b) => b.dataset.v);
    const visibles = new Set();
    filas.forEach((f) => {
      const ok = (!q || f.dataset.busca.includes(q)) && (!activas.length || activas.includes(f.dataset.v));
      f.hidden = !ok;
      if (ok) visibles.add(f.dataset.id);
    });
    const filtrando = Boolean(q || activas.length);
    grupos.forEach((d) => {
      const todas = d.querySelectorAll(".fila").length;
      const vis = d.querySelectorAll(".fila:not([hidden])").length;
      d.hidden = vis === 0;
      const total = d.querySelector(".decada-total");
      total.textContent = filtrando ? `${vis} de ${todas} películas` : `${todas} ${todas === 1 ? "película" : "películas"}`;
    });
    const n = visibles.size;
    recuento.textContent = filtrando ? `${n} de ${totalPeliculas} películas` : `${totalPeliculas} películas`;
    sinResultados.hidden = n > 0;
  };

  buscar.addEventListener("input", aplicar);
  botones.forEach((b) => b.addEventListener("click", () => {
    b.setAttribute("aria-pressed", b.getAttribute("aria-pressed") === "true" ? "false" : "true");
    aplicar();
  }));
})();

// Portada: «Una al azar». Cuando el bloque está a punto de verse, descarga azar.json y elige otra película
(() => {
  const zona = document.querySelector(".azar");
  if (!zona || !("IntersectionObserver" in window) || !window.fetch) return;
  const raiz = zona.dataset.raiz || "";
  const enlace = zona.querySelector(".azar-enlace");
  const elegir = async () => {
    try {
      const r = await fetch(raiz + "azar.json");
      if (!r.ok) return;
      const lista = (await r.json()).filter((d) => d.r !== enlace.getAttribute("href").replace(raiz, ""));
      if (!lista.length) return;
      const d = lista[Math.floor(Math.random() * lista.length)];
      enlace.href = raiz + d.r;
      const viejo = enlace.querySelector(".azar-cartel");
      let cartel;
      if (d.c) {
        cartel = document.createElement("img");
        Object.assign(cartel, { className: "azar-cartel", alt: "", src: raiz + "img/carteles/" + d.c, decoding: "async" });
        if (d.w) { cartel.width = d.w; cartel.height = d.h; }
      } else {
        cartel = document.createElement("span");
        cartel.className = "azar-cartel";
      }
      viejo.replaceWith(cartel);
      enlace.querySelector(".azar-titulo").textContent = d.t;
      enlace.querySelector(".azar-anio").textContent = d.a;
      const m = enlace.querySelector(".manchas");
      m.style.setProperty("--n", d.v);
      m.setAttribute("aria-label", d.v + " de 5 manchas de sangre");
      enlace.querySelector(".azar-extracto").textContent = d.e;
    } catch (e) { /* si falla, se queda la del día */ }
  };
  const io = new IntersectionObserver((entradas) => {
    if (entradas.some((e) => e.isIntersecting)) { io.disconnect(); elegir(); }
  }, { rootMargin: "600px 0px" });
  io.observe(zona);
})();
