/* CAR Mapa — frontend em JavaScript puro + Leaflet. A URL da API fica em config.js. */
(function () {
  "use strict";

  const CFG = window.CAR_MAPA_CONFIG;
  const LOCAL = ["localhost", "127.0.0.1", ""].includes(location.hostname);
  const API_URL = (LOCAL ? CFG.API_URL_LOCAL : CFG.API_URL_PRODUCAO).replace(/\/+$/, "");
  const API_CONFIGURADA = !API_URL.includes("SEU-BACKEND");
  const HIST_CHAVE = "carmapa.historico.v1";
  const HIST_MAX = 10;

  // ---------- Validação do CAR (espelha o backend) ---------------------------
  const UF_IBGE = {
    RO: "11", AC: "12", AM: "13", RR: "14", PA: "15", AP: "16", TO: "17", MA: "21", PI: "22",
    CE: "23", RN: "24", PB: "25", PE: "26", AL: "27", SE: "28", BA: "29", MG: "31", ES: "32",
    RJ: "33", SP: "35", PR: "41", SC: "42", RS: "43", MS: "50", MT: "51", GO: "52", DF: "53",
  };
  const FORMATO_EX = "MG-3112109-7709.AEC9.A53A.4BDB.815A.2621.3362.9991";

  /** Retorna {ok:true, canonico} ou {ok:false, msg}. Aceita hash com ou sem pontos. */
  function validarCar(texto) {
    const t = (texto || "").trim().toUpperCase();
    if (!t) return { ok: false, msg: "Digite o número do CAR." };
    const m = t.match(/^([A-Z]{2})-(\d{7})-([0-9A-F.]+)$/);
    if (!m) return { ok: false, msg: "Formato inválido. Use UF-códigoIBGE-hash, ex.: " + FORMATO_EX };
    const hash = m[3];
    const semPontos = hash.replace(/\./g, "");
    const comPontosOk = /^([0-9A-F]{4}\.){7}[0-9A-F]{4}$/.test(hash);
    if (semPontos.length !== 32 || (hash.includes(".") && !comPontosOk))
      return { ok: false, msg: "O código (hash) deve ter 32 caracteres hexadecimais, ex.: " + FORMATO_EX };
    if (!UF_IBGE[m[1]]) return { ok: false, msg: "UF inválida: " + m[1] + "." };
    if (!m[2].startsWith(UF_IBGE[m[1]]))
      return { ok: false, msg: "O código do município " + m[2] + " não pertence à UF " + m[1] + "." };
    return { ok: true, canonico: m[1] + "-" + m[2] + "-" + semPontos };
  }

  // ---------- Elementos -------------------------------------------------------
  const $ = (id) => document.getElementById(id);
  const el = {
    form: $("form"), car: $("car"), buscar: $("buscar"), dica: $("dica"), cold: $("aviso-cold"),
    estado: $("estado"), resultado: $("resultado"), histBox: $("historico-box"), hist: $("historico"),
  };

  // ---------- Mapa --------------------------------------------------------------
  const satelite = L.tileLayer(
    "https://server.arcgisonline.com/ArcGIS/rest/services/World_Imagery/MapServer/tile/{z}/{y}/{x}",
    { maxZoom: 19, attribution: "Imagens © Esri, Maxar, Earthstar Geographics" });
  const ruas = L.tileLayer("https://tile.openstreetmap.org/{z}/{x}/{y}.png",
    { maxZoom: 19, attribution: "© colaboradores do OpenStreetMap" });
  const mapa = L.map("mapa", { layers: [satelite], zoomControl: true }).setView([-15.8, -47.9], 4);
  L.control.layers({ "Satélite": satelite, "Ruas": ruas }, null, { collapsed: false }).addTo(mapa);
  L.control.scale({ imperial: false }).addTo(mapa);
  let camada = null;
  let atual = null; // último resultado da API

  // ---------- Estados da interface ----------------------------------------------
  function mostrarEstado(tipo, texto) {
    el.estado.hidden = false;
    el.estado.className = "estado" + (tipo === "erro" ? " erro" : "");
    el.estado.textContent = "";
    if (tipo === "carregando") {
      const g = document.createElement("span");
      g.className = "giro";
      el.estado.append(g);
    }
    el.estado.append(texto);
  }
  const limparEstado = () => { el.estado.hidden = true; el.estado.textContent = ""; };
  function dica(texto, erro) { el.dica.textContent = texto || ""; el.dica.classList.toggle("erro", !!erro); }

  // ---------- Consulta à API ----------------------------------------------------
  let reqId = 0;
  async function consultar(texto) {
    const v = validarCar(texto);
    el.car.classList.toggle("invalido", !v.ok);
    if (!v.ok) { dica(v.msg, true); return; }
    dica("");
    if (!API_CONFIGURADA) {
      mostrarEstado("erro", "A URL da API ainda não foi configurada. Edite frontend/config.js (API_URL_PRODUCAO).");
      return;
    }

    const meu = ++reqId;
    el.buscar.disabled = true;
    el.resultado.hidden = true;
    el.cold.hidden = false;
    mostrarEstado("carregando", "Buscando o imóvel… se o servidor estiver dormindo, isso pode levar até 1 minuto.");

    const ctl = new AbortController();
    const timer = setTimeout(() => ctl.abort(), CFG.TIMEOUT_MS);
    try {
      const r = await fetch(API_URL + "/api/car/" + encodeURIComponent(v.canonico), { signal: ctl.signal });
      let corpo = null;
      try { corpo = await r.json(); } catch (_) { /* resposta sem JSON */ }
      if (meu !== reqId) return; // uma busca mais nova já foi disparada
      if (!r.ok) { mostrarEstado("erro", mensagemDeErro(r.status, corpo)); return; }
      atual = corpo;
      limparEstado();
      el.cold.hidden = true; // servidor acordado
      desenhar(corpo);
      preencherPainel(corpo);
      salvarHistorico(corpo);
    } catch (e) {
      if (meu !== reqId) return;
      if (e.name === "AbortError")
        mostrarEstado("erro", "A consulta demorou demais e foi cancelada. O servidor pode estar acordando — tente de novo em instantes.");
      else
        mostrarEstado("erro", "Não foi possível falar com o servidor. Ele pode estar fora do ar ou iniciando; aguarde um minuto e tente novamente.");
    } finally {
      clearTimeout(timer);
      if (meu === reqId) el.buscar.disabled = false;
    }
  }

  function mensagemDeErro(status, corpo) {
    const msgApi = corpo && corpo.mensagem;
    if (status === 400) return msgApi || "CAR inválido. Confira o formato.";
    if (status === 404) return "CAR não encontrado. Confira o número — a base pública vai até 31/12/2025, então cadastros mais novos podem não aparecer.";
    if (status === 504) return "O servidor de dados demorou demais para responder. Tente novamente em instantes.";
    if (status === 502) return "A fonte de dados está indisponível no momento. Tente novamente mais tarde.";
    return "Erro inesperado (" + status + "). Tente novamente.";
  }

  // ---------- Desenho e painel -----------------------------------------------------
  function desenhar(d) {
    if (camada) mapa.removeLayer(camada);
    camada = L.geoJSON(d.feature, {
      style: { color: "#ffeb3b", weight: 3, opacity: 1, fillColor: "#ffeb3b", fillOpacity: 0.18 },
    }).addTo(mapa);
    const [minx, miny, maxx, maxy] = d.bbox;
    mapa.fitBounds([[miny, minx], [maxy, maxx]], { padding: [30, 30], maxZoom: 18 });
  }

  const fmtNum = (n, casas) =>
    n == null ? "—" : Number(n).toLocaleString("pt-BR", { maximumFractionDigits: casas, minimumFractionDigits: 0 });
  const textoCentroide = (c) => c.lat.toFixed(6) + ", " + c.lon.toFixed(6);

  function preencherPainel(d) {
    const p = d.feature.properties;
    const set = (id, v) => { $(id).textContent = v == null || v === "" ? "—" : v; };
    set("r-codigo", d.codigo);
    set("r-area", p.area_ha == null ? "—" : fmtNum(p.area_ha, 4) + " ha");
    set("r-municipio", p.municipio);
    set("r-uf", p.uf);
    set("r-status", p.status);
    set("r-tipo", p.tipo);
    set("r-condicao", p.condicao);
    set("r-centroide", textoCentroide(d.centroide));
    $("b-gmaps").href = "https://www.google.com/maps?q=" + d.centroide.lat + "," + d.centroide.lon;
    set("r-fonte", "Fonte: " + (d.fonte === "wfs" ? "WFS do SICAR" : "base pública GeoParquet (dados até 31/12/2025)") +
      (d.cache ? " · resposta em cache" : ""));
    el.resultado.hidden = false;
  }

  // ---------- Downloads / copiar -------------------------------------------------------
  function baixar(nome, conteudo, tipo) {
    const url = URL.createObjectURL(new Blob([conteudo], { type: tipo }));
    const a = document.createElement("a");
    a.href = url; a.download = nome;
    document.body.appendChild(a); a.click(); a.remove();
    setTimeout(() => URL.revokeObjectURL(url), 1000);
  }
  const xml = (s) => String(s == null ? "" : s).replace(/[<>&"']/g, (c) =>
    ({ "<": "&lt;", ">": "&gt;", "&": "&amp;", '"': "&quot;", "'": "&apos;" }[c]));
  const anel = (r) => r.map((c) => c[0] + "," + c[1] + ",0").join(" ");
  function poligonoKml(rings) {
    let s = "<Polygon><outerBoundaryIs><LinearRing><coordinates>" + anel(rings[0]) + "</coordinates></LinearRing></outerBoundaryIs>";
    for (let i = 1; i < rings.length; i++)
      s += "<innerBoundaryIs><LinearRing><coordinates>" + anel(rings[i]) + "</coordinates></LinearRing></innerBoundaryIs>";
    return s + "</Polygon>";
  }
  function paraKml(d) {
    const g = d.feature.geometry, p = d.feature.properties;
    const polys = g.type === "Polygon" ? [g.coordinates] : g.coordinates;
    const geo = polys.length === 1 ? poligonoKml(polys[0])
      : "<MultiGeometry>" + polys.map(poligonoKml).join("") + "</MultiGeometry>";
    const linhas = [["Área (ha)", p.area_ha], ["Município", p.municipio], ["UF", p.uf], ["Status", p.status],
      ["Tipo", p.tipo], ["Condição", p.condicao]]
      .map(([k, v]) => k + ": " + (v == null ? "—" : v)).join("\n");
    return '<?xml version="1.0" encoding="UTF-8"?>\n<kml xmlns="http://www.opengis.net/kml/2.2"><Document>' +
      "<Style id=\"car\"><LineStyle><color>ff3bebff</color><width>3</width></LineStyle>" +
      "<PolyStyle><color>302ebdff</color></PolyStyle></Style>" +
      "<Placemark><name>" + xml(d.codigo) + "</name><description>" + xml(linhas) + "</description>" +
      "<styleUrl>#car</styleUrl>" + geo + "</Placemark></Document></kml>";
  }

  async function copiar(texto) {
    try { await navigator.clipboard.writeText(texto); return true; } catch (_) { /* tenta o plano B */ }
    const t = document.createElement("textarea");
    t.value = texto; t.style.position = "fixed"; t.style.opacity = "0";
    document.body.appendChild(t); t.select();
    let ok = false;
    try { ok = document.execCommand("copy"); } catch (_) { /* sem permissão */ }
    t.remove();
    return ok;
  }

  $("b-geojson").onclick = () => atual && baixar("car-" + atual.codigo + ".geojson",
    JSON.stringify(atual.feature, null, 2), "application/geo+json");
  $("b-kml").onclick = () => atual && baixar("car-" + atual.codigo + ".kml", paraKml(atual),
    "application/vnd.google-earth.kml+xml");
  $("b-copiar").onclick = async () => {
    if (!atual) return;
    const b = $("b-copiar"), orig = b.textContent;
    b.textContent = (await copiar(textoCentroide(atual.centroide))) ? "✔ Copiado!" : "Não foi possível copiar";
    setTimeout(() => { b.textContent = orig; }, 1800);
  };

  // ---------- Histórico (localStorage) -------------------------------------------------------
  function lerHistorico() {
    try { return JSON.parse(localStorage.getItem(HIST_CHAVE)) || []; } catch (_) { return []; }
  }
  function salvarHistorico(d) {
    const p = d.feature.properties;
    const item = { codigo: d.codigo, municipio: p.municipio || "", uf: p.uf || "", area: p.area_ha };
    const lista = [item].concat(lerHistorico().filter((x) => x.codigo !== d.codigo)).slice(0, HIST_MAX);
    try { localStorage.setItem(HIST_CHAVE, JSON.stringify(lista)); } catch (_) { /* cheio/bloqueado */ }
    renderHistorico();
  }
  function renderHistorico() {
    const lista = lerHistorico();
    el.hist.textContent = "";
    el.histBox.hidden = lista.length === 0;
    lista.forEach((it) => {
      const li = document.createElement("li"), b = document.createElement("button"), s = document.createElement("small");
      b.type = "button";
      b.append((it.municipio || "Imóvel") + (it.uf ? "/" + it.uf : "") + (it.area != null ? " · " + fmtNum(it.area, 2) + " ha" : ""));
      s.textContent = it.codigo;
      b.append(s);
      b.onclick = () => { el.car.value = it.codigo; consultar(it.codigo); };
      li.append(b);
      el.hist.append(li);
    });
  }
  $("limpar").onclick = () => { try { localStorage.removeItem(HIST_CHAVE); } catch (_) { /* ignora */ } renderHistorico(); };

  // ---------- Eventos ---------------------------------------------------------------------------
  el.form.addEventListener("submit", (e) => { e.preventDefault(); consultar(el.car.value); });
  el.car.addEventListener("input", () => {
    // só deixa caracteres válidos e coloca em maiúsculas
    const pos = el.car.selectionStart;
    el.car.value = el.car.value.toUpperCase().replace(/[^A-Z0-9.\-]/g, "");
    el.car.setSelectionRange(pos, pos);
    el.car.classList.remove("invalido");
    dica("");
  });
  el.car.addEventListener("paste", () => setTimeout(() => { el.car.value = el.car.value.trim(); }, 0));

  renderHistorico();
  // permite abrir direto um CAR por link: ?car=MG-...  (a busca só roda no clique/enter para evitar surpresas)
  const q = new URLSearchParams(location.search).get("car");
  if (q) el.car.value = q.toUpperCase();
  window.__carmapa = { validarCar, paraKml, API_URL }; // útil para testes
})();
