const ASPECTOS = ["Comida", "Servicio", "Precio", "Ambiente", "General"];
const POLARIDADES = ["negativo", "neutral", "positivo"];
const NOMBRES_POLARIDAD = { negativo: "Negativa", neutral: "Neutral", positivo: "Positiva" };
const NOMBRES_PLURAL = { negativo: "negativas", neutral: "neutrales", positivo: "positivas" };
const COLORES_PUNTAJE = [[214, 69, 69], [217, 162, 27], [47, 158, 107]];
const ICONOS = {
  Comida: '<path d="M7 3v8a2 2 0 002 2v8M5 3v5a2 2 0 002 2h0M9 3v5a2 2 0 01-2 2M17 3c-1.7 0-3 2.2-3 5s1.3 4 3 4v9" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"/>',
  Servicio: '<path d="M4 17h16M6 17a6 6 0 0112 0M12 8v3M10 8h4M3 20h18" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"/>',
  Precio: '<path d="M12 3v18M16.5 7.5C16 6 14.3 5 12 5c-2.8 0-4.5 1.4-4.5 3.3 0 4.2 9 2.4 9 6.9 0 2-1.9 3.3-4.5 3.3-2.5 0-4.2-1.1-4.7-2.8" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round"/>',
  Ambiente: '<path d="M9 18h6M10 21h4M12 3a6 6 0 00-3.5 10.9c.6.5 1 1.2 1 2.1h5c0-.9.4-1.6 1-2.1A6 6 0 0012 3z" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"/>',
  General: '<path d="M12 3.5l2.6 5.3 5.9.9-4.3 4.1 1 5.8-5.2-2.7-5.2 2.7 1-5.8-4.3-4.1 5.9-.9z" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linejoin="round"/>',
};
const RESENAS_MUESTRA = [
  "Me gustó la comida, pero el servicio fue pésimo. Tardaron casi una hora en traer los platos.",
  "Los tacos al pastor riquísimos y la salsa verde increíble. El lugar es pequeño pero muy acogedor.",
  "Muy caro para lo que sirven, las porciones son pequeñas. La atención fue amable.",
  "El mesero nunca regresó a la mesa y tuvimos que pedir la cuenta tres veces. No vuelvo.",
  "Excelente relación calidad precio, todo delicioso y el personal muy atento 😍",
  "La música estaba demasiado fuerte y no se podía platicar. La comida bien, sin más.",
  "Un sitio estupendo para ir con amigos, buen ambiente y precios razonables.",
  "La carne llegó fría y el postre estaba seco. Una decepción.",
];
const FRASES_EJEMPLO = [
  "Me gustó la comida, pero el servicio fue pésimo",
  "Tardaron mucho en traer la cuenta",
  "Muy caro para lo que sirven",
  "El lugar es precioso y la música agradable",
  "Los camareros fueron muy amables y la paella deliciosa",
  "No lo recomiendo para nada",
];
const POR_PAGINA = 12;

class InterfazResumidor {
  constructor() {
    this.ultimoAnalisis = null;
    this.resenasVisibles = POR_PAGINA;
    this.metricasCargadas = false;
    this.contadorEstrellas = 0;
    this.conectarEventos();
    this.cargarEjemplos();
    this.pintarFrasesEjemplo();
    this.abrirDesdeDireccion();
  }

  abrirDesdeDireccion() {
    //Con ?vista=frase&frase=texto se abre esa pestana con la frase ya analizada
    const parametros = new URLSearchParams(location.search);
    if (parametros.get("vista")) this.cambiarVista(parametros.get("vista"));
    if (parametros.get("frase")) {
      this.$("#texto-frase").value = parametros.get("frase");
      this.analizarFrase();
    }
  }

  $(selector) {
    return document.querySelector(selector);
  }

  escapar(texto) {
    return String(texto).replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" })[c]);
  }

  colorPuntaje(puntaje) {
    //Interpola de rojo (1) a ambar (3) a verde (5)
    const t = Math.min(Math.max((puntaje - 1) / 4, 0), 1) * 2;
    const [a, b] = t <= 1 ? [COLORES_PUNTAJE[0], COLORES_PUNTAJE[1]] : [COLORES_PUNTAJE[1], COLORES_PUNTAJE[2]];
    const f = t <= 1 ? t : t - 1;
    return `rgb(${a.map((v, i) => Math.round(v + (b[i] - v) * f)).join(",")})`;
  }

  estrellas(puntaje, grande = false) {
    let html = `<span class="estrellas${grande ? " grande" : ""}" aria-label="${puntaje.toFixed(1)} de 5">`;
    for (let i = 0; i < 5; i++) {
      const relleno = Math.min(Math.max(puntaje - i, 0), 1) * 100;
      const id = `estrella-${this.contadorEstrellas++}`;
      html += `<svg viewBox="0 0 24 24"><defs><linearGradient id="${id}"><stop offset="${relleno}%" stop-color="var(--estrella)"/><stop offset="${relleno}%" stop-color="var(--borde)"/></linearGradient></defs><path d="M12 2.8l2.8 5.8 6.3.9-4.6 4.4 1.1 6.3L12 17.2l-5.6 3 1.1-6.3L2.9 9.5l6.3-.9z" fill="url(#${id})"/></svg>`;
    }
    return html + "</span>";
  }

  icono(aspecto) {
    return `<svg viewBox="0 0 24 24" aria-hidden="true">${ICONOS[aspecto]}</svg>`;
  }

  async pedir(url, opciones = {}) {
    const respuesta = await fetch(url, opciones);
    const datos = await respuesta.json().catch(() => ({}));
    if (!respuesta.ok) throw new Error(datos.detail || `Error ${respuesta.status}`);
    return datos;
  }

  conectarEventos() {
    document.querySelectorAll(".pestana").forEach((b) => b.addEventListener("click", () => this.cambiarVista(b.dataset.vista)));
    document.querySelectorAll(".segmento").forEach((b) => b.addEventListener("click", () => this.cambiarEntrada(b.dataset.entrada)));
    this.$("#boton-muestra").addEventListener("click", () => {
      this.$("#texto-resenas").value = RESENAS_MUESTRA.join("\n");
      this.$("#nombre-lugar").value = "Restaurante de muestra";
    });
    this.$("#boton-analizar-texto").addEventListener("click", () => this.analizarTextoPegado());
    this.$("#archivo-csv").addEventListener("change", (e) => e.target.files[0] && this.analizarCsv(e.target.files[0]));
    const zona = this.$("#zona-archivo");
    zona.addEventListener("dragover", (e) => { e.preventDefault(); zona.classList.add("encima"); });
    zona.addEventListener("dragleave", () => zona.classList.remove("encima"));
    zona.addEventListener("drop", (e) => {
      e.preventDefault();
      zona.classList.remove("encima");
      if (e.dataTransfer.files[0]) this.analizarCsv(e.dataTransfer.files[0]);
    });
    this.$("#filtro-aspecto").innerHTML += ASPECTOS.map((a) => `<option value="${a}">${a}</option>`).join("");
    this.$("#filtro-aspecto").addEventListener("change", () => this.pintarResenas(true));
    this.$("#filtro-polaridad").addEventListener("change", () => this.pintarResenas(true));
    this.$("#boton-mas-resenas").addEventListener("click", () => { this.resenasVisibles += POR_PAGINA; this.pintarResenas(); });
    this.$("#boton-frase").addEventListener("click", () => this.analizarFrase());
    this.$("#texto-frase").addEventListener("keydown", (e) => e.key === "Enter" && this.analizarFrase());
  }

  cambiarVista(nombre) {
    document.querySelectorAll(".pestana").forEach((b) => b.classList.toggle("activa", b.dataset.vista === nombre));
    document.querySelectorAll(".vista").forEach((v) => v.classList.toggle("activa", v.id === `vista-${nombre}`));
    window.scrollTo({ top: 0 });
    if (nombre === "resultados" && !this.metricasCargadas) this.cargarMetricas();
  }

  cambiarEntrada(nombre) {
    document.querySelectorAll(".segmento").forEach((b) => b.classList.toggle("activo", b.dataset.entrada === nombre));
    document.querySelectorAll(".panel-entrada").forEach((p) => p.classList.toggle("activo", p.id === `entrada-${nombre}`));
  }

  mostrarEstado(mensaje, esError = false) {
    const estado = this.$("#estado-analisis");
    estado.classList.remove("oculto");
    estado.classList.toggle("error", esError);
    estado.innerHTML = esError ? this.escapar(mensaje) : `<div class="girador"></div><span>${this.escapar(mensaje)}</span>`;
  }

  async cargarEjemplos() {
    const lista = this.$("#lista-ejemplos");
    try {
      const ejemplos = await this.pedir("/api/ejemplos");
      lista.innerHTML = "";
      ejemplos.forEach((ejemplo) => {
        const boton = document.createElement("button");
        boton.className = "ejemplo";
        boton.innerHTML = `<strong>${this.escapar(ejemplo.nombre)}</strong><span>${ejemplo.resenas.length} reseñas</span>`;
        boton.addEventListener("click", () => {
          document.querySelectorAll(".ejemplo").forEach((b) => b.classList.remove("activo"));
          boton.classList.add("activo");
          this.analizar(ejemplo.resenas, ejemplo.nombre, ejemplo.origen);
        });
        lista.appendChild(boton);
      });
      //Con ?ejemplo=Nombre en la direccion se abre ese lugar directamente
      const pedido = new URLSearchParams(location.search).get("ejemplo");
      const indice = ejemplos.findIndex((e) => e.nombre === pedido);
      if (indice >= 0) lista.children[indice].click();
    } catch (error) {
      lista.innerHTML = `<span class="pista">No se pudieron cargar los ejemplos: ${this.escapar(error.message)}</span>`;
    }
  }

  analizarTextoPegado() {
    const resenas = this.$("#texto-resenas").value.split("\n").map((l) => l.trim()).filter(Boolean);
    if (!resenas.length) {
      this.mostrarEstado("Escribe al menos una reseña.", true);
      return;
    }
    this.analizar(resenas, this.$("#nombre-lugar").value.trim() || "Reseñas pegadas", "Texto pegado");
  }

  async analizar(resenas, nombre, origen) {
    this.mostrarEstado(`Analizando ${resenas.length} reseñas…`);
    try {
      const datos = await this.pedir("/api/analizar", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ resenas }),
      });
      this.pintarAnalisis(datos, nombre, origen);
    } catch (error) {
      this.mostrarEstado(error.message, true);
    }
  }

  async analizarCsv(archivo) {
    this.mostrarEstado(`Leyendo ${archivo.name}…`);
    const formulario = new FormData();
    formulario.append("archivo", archivo);
    try {
      const datos = await this.pedir("/api/analizar-csv", { method: "POST", body: formulario });
      this.pintarAnalisis(datos, archivo.name.replace(/\.[^.]+$/, ""), "Archivo CSV");
    } catch (error) {
      this.mostrarEstado(error.message, true);
    }
  }

  pintarAnalisis(datos, nombre, origen) {
    this.ultimoAnalisis = datos;
    this.$("#estado-analisis").classList.add("oculto");
    this.$("#resultado").classList.remove("oculto");
    this.$("#resultado-nombre").textContent = nombre;
    this.$("#resultado-origen").textContent = origen;
    this.$("#resultado-resumen").textContent = datos.resumen;
    this.$("#cifra-resenas").textContent = datos.resenas.length;
    this.$("#cifra-oraciones").textContent = datos.numOraciones;
    this.$("#cifra-menciones").textContent = ASPECTOS.reduce((s, a) => s + datos.aspectos[a].menciones, 0);
    const global = datos.puntajeGlobal;
    const anillo = this.$("#anillo-global");
    anillo.style.setProperty("--valor", global === null ? 0 : ((global - 1) / 4) * 100);
    anillo.style.setProperty("--color", global === null ? "var(--borde)" : this.colorPuntaje(global));
    this.$("#puntaje-global").textContent = global === null ? "–" : global.toFixed(1);
    this.$("#estrellas-global").innerHTML = global === null ? "" : this.estrellas(global, true);
    this.pintarAspectos(datos);
    this.pintarResenas(true);
    this.$("#resultado").scrollIntoView({ behavior: "smooth", block: "start" });
  }

  pintarAspectos(datos) {
    this.$("#rejilla-aspectos").innerHTML = ASPECTOS.map((aspecto) => {
      const valor = datos.aspectos[aspecto];
      const cabecera = `<div class="aspecto-cabecera"><div class="icono-aspecto">${this.icono(aspecto)}</div><h3>${aspecto}</h3></div>`;
      if (valor.puntaje === null) {
        return `<div class="tarjeta aspecto sin-datos">${cabecera}<span class="aspecto-menciones">Sin menciones</span></div>`;
      }
      const total = POLARIDADES.reduce((s, p) => s + valor.conteo[p], 0) || 1;
      const barras = POLARIDADES.filter((p) => valor.conteo[p] > 0)
        .map((p) => `<div style="width:${(valor.conteo[p] / total) * 100}%;background:var(--${p})" title="${valor.conteo[p]} ${NOMBRES_PLURAL[p]}"></div>`).join("");
      const leyenda = POLARIDADES.map((p) => `<span style="--punto:var(--${p})">${valor.conteo[p]}</span>`).join("");
      const citas = datos.citas[aspecto] || {};
      const htmlCitas = ["positiva", "negativa"].filter((t) => citas[t])
        .map((t) => `<p class="cita ${t}">“${this.escapar(this.recortar(citas[t], 90))}”</p>`).join("");
      return `<div class="tarjeta aspecto">
        ${cabecera}
        <div class="aspecto-puntaje"><strong style="color:${this.colorPuntaje(valor.puntaje)}">${valor.puntaje.toFixed(1)}</strong><span>de 5</span></div>
        ${this.estrellas(valor.puntaje)}
        <span class="aspecto-menciones">${valor.menciones} menciones en ${valor.resenas} reseñas</span>
        <div class="distribucion">${barras}</div>
        <div class="leyenda">${leyenda}</div>
        ${htmlCitas}
      </div>`;
    }).join("");
  }

  recortar(texto, maximo) {
    return texto.length > maximo ? `${texto.slice(0, maximo - 1)}…` : texto;
  }

  pintarResenas(reiniciar = false) {
    if (!this.ultimoAnalisis) return;
    if (reiniciar) this.resenasVisibles = POR_PAGINA;
    const aspecto = this.$("#filtro-aspecto").value;
    const polaridad = this.$("#filtro-polaridad").value;
    const coincide = (d) => (!aspecto || d.aspecto === aspecto) && (!polaridad || d.polaridad === polaridad);
    const filtradas = this.ultimoAnalisis.resenas
      .map((r, i) => ({ ...r, numero: i + 1 }))
      .filter((r) => (!aspecto && !polaridad) || r.oraciones.some((o) => o.aspectos.some(coincide)));
    const lista = this.$("#lista-resenas");
    if (!filtradas.length) {
      lista.innerHTML = '<p class="pista">Ninguna reseña coincide con el filtro.</p>';
    } else {
      lista.innerHTML = filtradas.slice(0, this.resenasVisibles).map((r) => this.htmlResena(r)).join("");
    }
    this.$("#boton-mas-resenas").classList.toggle("oculto", filtradas.length <= this.resenasVisibles);
    lista.querySelectorAll(".chip").forEach((chip) => chip.addEventListener("click", () => this.alternarAtencion(chip)));
  }

  htmlResena(resena) {
    const oraciones = resena.oraciones.map((oracion, j) => {
      const chips = oracion.aspectos.length
        ? oracion.aspectos.map((d, k) => `<button class="chip ${d.polaridad}" data-resena="${resena.numero - 1}" data-oracion="${j}" data-deteccion="${k}">${d.aspecto} · ${d.puntaje.toFixed(1)}</button>`).join("")
        : '<span class="chip-vacio">Sin aspectos detectados</span>';
      return `<div class="oracion"><p class="oracion-texto" id="oracion-${resena.numero - 1}-${j}">${this.escapar(oracion.texto)}</p><div class="chips">${chips}</div></div>`;
    }).join("");
    return `<div class="resena"><div class="resena-cabecera">Reseña ${resena.numero} · ${resena.numPalabras} palabras</div>${oraciones}</div>`;
  }

  alternarAtencion(chip) {
    const { resena, oracion, deteccion } = chip.dataset;
    const datos = this.ultimoAnalisis.resenas[resena].oraciones[oracion];
    const destino = this.$(`#oracion-${resena}-${oracion}`);
    const yaActivo = chip.classList.contains("seleccionado");
    chip.parentElement.querySelectorAll(".chip").forEach((c) => c.classList.remove("seleccionado"));
    if (yaActivo) {
      destino.textContent = datos.texto;
      return;
    }
    chip.classList.add("seleccionado");
    destino.innerHTML = this.resaltar(datos.texto, datos.tokens, datos.aspectos[deteccion].atencion);
  }

  resaltar(texto, tokens, pesos) {
    //Varias palabras pueden compartir un mismo fragmento del texto original; se queda el peso mayor
    const fragmentos = new Map();
    tokens.forEach((t, i) => {
      const clave = `${t.inicio}-${t.fin}`;
      const peso = pesos[i] || 0;
      if (!fragmentos.has(clave) || fragmentos.get(clave).peso < peso) fragmentos.set(clave, { ...t, peso });
    });
    const ordenados = [...fragmentos.values()].sort((a, b) => a.inicio - b.inicio);
    const maximo = Math.max(...ordenados.map((f) => f.peso), 1e-9);
    let html = "";
    let cursor = 0;
    ordenados.forEach((f) => {
      html += this.escapar(texto.slice(cursor, f.inicio));
      //Las palabras con atencion casi nula se dejan sin color para no ensuciar la lectura
      const relativo = f.peso / maximo;
      const intensidad = relativo < 0.25 ? 0 : Math.round(relativo * relativo * 85);
      html += `<span class="palabra" style="background:color-mix(in srgb, var(--acento) ${intensidad}%, transparent);${intensidad > 55 ? "color:#fff" : ""}" title="atención ${(f.peso * 100).toFixed(1)}%">${this.escapar(texto.slice(f.inicio, f.fin))}</span>`;
      cursor = f.fin;
    });
    return html + this.escapar(texto.slice(cursor));
  }

  pintarFrasesEjemplo() {
    const contenedor = this.$("#ejemplos-frase");
    FRASES_EJEMPLO.forEach((frase) => {
      const boton = document.createElement("button");
      boton.textContent = frase;
      boton.addEventListener("click", () => {
        this.$("#texto-frase").value = frase;
        this.analizarFrase();
      });
      contenedor.appendChild(boton);
    });
  }

  async analizarFrase() {
    const texto = this.$("#texto-frase").value.trim();
    const destino = this.$("#resultado-frase");
    if (!texto) return;
    destino.innerHTML = '<div class="estado"><div class="girador"></div><span>Analizando…</span></div>';
    try {
      const datos = await this.pedir("/api/oracion", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ texto }),
      });
      destino.innerHTML = this.htmlFrase(datos);
    } catch (error) {
      destino.innerHTML = `<div class="estado error">${this.escapar(error.message)}</div>`;
    }
  }

  htmlFrase(datos) {
    const barras = ASPECTOS.map((a) => {
      const p = datos.probAspectos[a];
      const detectado = datos.aspectos.some((d) => d.aspecto === a);
      return `<div class="barra-aspecto"><span>${a}</span><div class="pista-barra"><div class="relleno${detectado ? " detectado" : ""}" style="width:${p * 100}%"></div><div class="umbral" style="left:${datos.umbrales[a] * 100}%" title="umbral ${datos.umbrales[a]}"></div></div><strong>${(p * 100).toFixed(0)}%</strong></div>`;
    }).join("");
    const detalles = datos.aspectos.length ? datos.aspectos.map((d) => `
      <div class="detalle-aspecto">
        <div class="detalle-cabecera"><span class="icono-aspecto">${this.icono(d.aspecto)}</span><h3>${d.aspecto}</h3>
          <span class="chip estatico ${d.polaridad}">${NOMBRES_POLARIDAD[d.polaridad]} · ${d.puntaje.toFixed(1)} de 5</span>${this.estrellas(d.puntaje)}</div>
        ${d.clausula ? `<p class="pista">Calificado con la cláusula «${this.escapar(d.clausula.trim().replace(/[\s,;:]+$/, ""))}».</p>` : ""}
        <span class="sobretitulo">Atención del clasificador de sentimiento</span>
        <p class="texto-atencion">${this.resaltar(datos.texto, datos.tokens, d.atencion)}</p>
        <span class="sobretitulo">Atención del detector para «${d.aspecto}»</span>
        <p class="texto-atencion">${this.resaltar(datos.texto, datos.tokens, d.atencionDeteccion)}</p>
        <div class="probabilidades">${POLARIDADES.map((p) => `<div class="probabilidad"><strong style="color:var(--${p})">${(d.probabilidades[p] * 100).toFixed(1)}%</strong><span>${NOMBRES_POLARIDAD[p]}</span></div>`).join("")}</div>
      </div>`).join("")
      : '<p class="pista">Ningún aspecto supera su umbral.</p>';
    return `<div class="tarjeta"><h2>Aspectos detectados</h2><p class="pista">La línea vertical marca el umbral de cada aspecto.</p><div class="barras-aspectos">${barras}</div>${detalles}</div>`;
  }

  comparar(valor, base, menorEsMejor = false, sufijo = "") {
    const diferencia = valor - base;
    const mejor = menorEsMejor ? diferencia < 0 : diferencia > 0;
    const signo = diferencia > 0 ? "+" : "";
    return `<span class="comparacion ${mejor ? "mejor" : "peor"}">${signo}${diferencia.toFixed(menorEsMejor ? 2 : 1)}${sufijo} vs línea base</span>`;
  }

  porcentaje(valor) {
    return (valor * 100).toFixed(1);
  }

  async cargarMetricas() {
    const destino = this.$("#contenido-resultados");
    try {
      const m = await this.pedir("/api/metricas");
      this.metricasCargadas = true;
      destino.innerHTML = [this.htmlMetricasDetector(m.detector), this.htmlMetricasSentimiento(m.sentimiento),
        this.htmlMetricasAgregacion(m.agregacion), this.htmlEntrenamiento(m)].join("");
    } catch (error) {
      destino.innerHTML = `<div class="estado error">${this.escapar(error.message)}</div>`;
    }
  }

  htmlMetricasDetector(d) {
    const filas = ASPECTOS.map((a) => {
      const v = d.porAspecto[a];
      return `<tr><td>${a}</td><td>${this.porcentaje(v.precision)}%</td><td>${this.porcentaje(v.recall)}%</td><td><strong>${this.porcentaje(v.f1)}%</strong></td><td>${v.soporte}</td></tr>`;
    }).join("");
    return `<div class="tarjeta"><h2>1 · Detector de aspectos</h2><p class="pista">881 oraciones de prueba.</p>
      <div class="rejilla-metricas">
        <div class="metrica"><small>F1 micro</small><strong>${this.porcentaje(d.f1Micro)}%</strong>${this.comparar(d.f1Micro * 100, d.lineaBase.f1Micro * 100, false, " pts")}</div>
        <div class="metrica"><small>F1 macro</small><strong>${this.porcentaje(d.f1Macro)}%</strong>${this.comparar(d.f1Macro * 100, d.lineaBase.f1Macro * 100, false, " pts")}</div>
        <div class="metrica"><small>Exactitud por etiqueta</small><strong>${this.porcentaje(d.exactitudPorEtiqueta)}%</strong><small>cada par oración-aspecto</small></div>
        <div class="metrica"><small>Oración completa correcta</small><strong>${this.porcentaje(d.exactitudOracionCompleta)}%</strong><small>los 5 aspectos a la vez</small></div>
      </div>
      <table class="tabla"><thead><tr><th>Aspecto</th><th>Precisión</th><th>Recall</th><th>F1</th><th>Soporte</th></tr></thead><tbody>${filas}</tbody></table>
      <p class="nota">Línea base: TF-IDF de unigramas y bigramas con regresión logística, un clasificador por aspecto.</p></div>`;
  }

  htmlMetricasSentimiento(s) {
    const filas = POLARIDADES.map((p) => {
      const v = s.porClase[p];
      return `<tr><td>${NOMBRES_POLARIDAD[p]}</td><td>${this.porcentaje(v.precision)}%</td><td>${this.porcentaje(v.recall)}%</td><td><strong>${this.porcentaje(v.f1)}%</strong></td><td>${v.soporte}</td></tr>`;
    }).join("");
    const maximo = Math.max(...s.matrizConfusion.flat());
    let matriz = '<div class="cabecera">real \\ pred.</div>' + POLARIDADES.map((p) => `<div class="cabecera">${NOMBRES_POLARIDAD[p]}</div>`).join("");
    s.matrizConfusion.forEach((fila, i) => {
      matriz += `<div class="cabecera">${NOMBRES_POLARIDAD[POLARIDADES[i]]}</div>`;
      matriz += fila.map((v) => {
        const intensidad = Math.round((v / maximo) * 85);
        return `<div style="background:color-mix(in srgb, var(--acento) ${intensidad}%, transparent);${intensidad > 45 ? "color:#fff" : ""}">${v}</div>`;
      }).join("");
    });
    return `<div class="tarjeta"><h2>2 · Sentimiento por aspecto</h2><p class="pista">${s.matrizConfusion.flat().reduce((a, b) => a + b, 0)} opiniones de prueba.</p>
      <div class="rejilla-metricas">
        <div class="metrica"><small>Exactitud</small><strong>${this.porcentaje(s.exactitud)}%</strong>${this.comparar(s.exactitud * 100, s.lineaBase.exactitud * 100, false, " pts")}</div>
        <div class="metrica"><small>F1 macro</small><strong>${this.porcentaje(s.f1Macro)}%</strong>${this.comparar(s.f1Macro * 100, s.lineaBase.f1Macro * 100, false, " pts")}</div>
        <div class="metrica"><small>Siempre «positivo»</small><strong>${this.porcentaje(s.exactitudClaseMayoritaria)}%</strong><small>exactitud de la clase mayoritaria</small></div>
      </div>
      <div class="dos-columnas" style="margin-top:1rem">
        <table class="tabla" style="margin-top:0"><thead><tr><th>Polaridad</th><th>Precisión</th><th>Recall</th><th>F1</th><th>Soporte</th></tr></thead><tbody>${filas}</tbody></table>
        <div><span class="sobretitulo">Matriz de confusión</span><div class="matriz">${matriz}</div></div>
      </div>
      <p class="nota">La clase neutral es escasa (menos del 5 % de los ejemplos de entrenamiento) y es la más difícil para cualquier modelo.</p></div>`;
  }

  htmlMetricasAgregacion(g) {
    const puntos = g.detalle.flatMap((l) => Object.entries(l.aspectos).map(([a, v]) => ({ lugar: l.lugar, aspecto: a, ...v })));
    const escala = (v) => 20 + ((v - 1) / 4) * 260;
    const circulos = puntos.map((p) => `<circle cx="${escala(p.referencia)}" cy="${300 - escala(p.estimado)}" r="5" fill="${this.colorPuntaje(p.estimado)}" fill-opacity=".75"><title>${this.escapar(p.lugar)} · ${p.aspecto}: real ${p.referencia}, estimado ${p.estimado}</title></circle>`).join("");
    const marcas = [1, 2, 3, 4, 5].map((v) => `<text x="${escala(v)}" y="296" font-size="10" text-anchor="middle" fill="currentColor">${v}</text><text x="8" y="${304 - escala(v)}" font-size="10" fill="currentColor">${v}</text>`).join("");
    const grafica = `<svg viewBox="0 0 300 310" style="max-width:340px;width:100%;color:var(--texto-suave)"><rect x="20" y="20" width="260" height="260" fill="none" stroke="var(--borde)"/><line x1="20" y1="280" x2="280" y2="20" stroke="var(--texto-suave)" stroke-dasharray="4 4"/>${marcas}${circulos}</svg>`;
    return `<div class="tarjeta"><h2>3 · Calificación por restaurante</h2><p class="pista">Comparada con las etiquetas humanas de SemEval agregadas con la misma fórmula.</p>
      <div class="dos-columnas">
        <div>
          <div class="rejilla-metricas">
            <div class="metrica"><small>MAE (escala 1 a 5)</small><strong>${g.mae.toFixed(2)}</strong>${this.comparar(g.mae, g.maeLineaBase, true)}</div>
            <div class="metrica"><small>Evaluado sobre</small><strong>${g.lugaresEvaluados}</strong><small>restaurantes (${g.paresEvaluados} pares restaurante-aspecto)</small></div>
          </div>
          <p class="nota">Línea base: dar a cada aspecto su promedio de entrenamiento. Solo restaurantes con al menos ${g.minimoResenas} reseñas.</p>
        </div>
        <div><span class="sobretitulo">Real (x) contra estimado (y)</span>${grafica}</div>
      </div></div>`;
  }

  htmlEntrenamiento(m) {
    const e = m.entrenamiento;
    const d = m.datos;
    return `<div class="tarjeta"><h2>4 · Datos y entrenamiento</h2><p class="pista">SemEval-2016 Tarea 5, restaurantes en español.</p>
      <div class="rejilla-metricas">
        <div class="metrica"><small>Oraciones</small><strong class="chico">${d.oracionesEntrenamiento} / ${d.oracionesValidacion} / ${d.oracionesPrueba}</strong><small>entrenamiento / validación / prueba</small></div>
        <div class="metrica"><small>Vocabulario</small><strong>${d.tamVocabulario}</strong><small>palabras con 2 o más apariciones</small></div>
        <div class="metrica"><small>Parámetros</small><strong class="chico">${(e.parametrosDetector / 1000).toFixed(0)}k · ${(e.parametrosSentimiento / 1000).toFixed(0)}k</strong><small>detector · sentimiento</small></div>
        <div class="metrica"><small>Épocas</small><strong>${e.epocasDetector} · ${e.epocasSentimiento}</strong><small>con parada temprana</small></div>
      </div>
      <img class="figura" src="/api/curvas" alt="Curvas de pérdida de entrenamiento y validación"></div>`;
  }
}

new InterfazResumidor();
