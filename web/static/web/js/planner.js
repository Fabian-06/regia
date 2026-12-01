// Planificador de rutas. Responsable: persona 5.
//
// La página habla con el servidor solo a través de la API (ver api.js):
//   GET  /api/stations/   estaciones y líneas (mapa y desplegables)
//   GET  /api/context/    hora, clima e incidencias actuales
//   POST /api/route/      calcula una ruta
//   POST /api/assistant/  consulta en lenguaje natural

let network = null; // { stations: [...], lines: [...] } de /api/stations/
let map = null;     // el MetroMap de map.js

function $(id) {
  return document.getElementById(id);
}

document.addEventListener("DOMContentLoaded", start);

async function start() {
  const response = await apiStations();
  if (response.status !== 200) {
    showMessage($("result"), "No se han podido cargar las estaciones. " + errorMessage(response), "error");
    return;
  }
  network = response.data;
  map = new MetroMap($("map-svg"), network);
  drawLegend();

  fillStationSelect($("origin"), network.stations, "talleres");
  fillStationSelect($("destination"), network.stations, "exposicion");

  $("route-form").addEventListener("submit", onCalculate);
  $("swap").addEventListener("click", onSwap);
  $("chat-form").addEventListener("submit", onChat);

  // El estado de la red se actualiza solo cada minuto.
  loadContext();
  setInterval(loadContext, 60000);
}

// ---------------------------------------------------------------------------
// Utilidades
// ---------------------------------------------------------------------------

function stationName(id) {
  const station = network.stations.find((s) => s.id === id);
  return station ? station.name : id;
}

function lineById(id) {
  return network.lines.find((l) => l.id === id);
}

function makeElement(tag, className, text) {
  const element = document.createElement(tag);
  if (className) element.className = className;
  if (text !== undefined) element.textContent = text;
  return element;
}

function showMessage(container, text, className) {
  container.textContent = "";
  container.appendChild(makeElement("p", className || "empty", text));
}

function lineBadge(line) {
  const badge = makeElement("span", "line-badge", line.name);
  badge.style.background = line.color;
  return badge;
}

function drawLegend() {
  const legend = $("map-legend");
  for (const line of network.lines) {
    legend.appendChild(lineBadge(line));
  }
  legend.appendChild(makeElement("span", "legend-transfer", "◯ Transbordo"));
}

// ---------------------------------------------------------------------------
// Estado de la red
// ---------------------------------------------------------------------------

async function loadContext() {
  const response = await apiContext();
  if (response.status !== 200) {
    $("status-time").textContent = "sin conexión";
    return;
  }
  const ctx = response.data;

  // "2026-11-16T08:15:00-06:00": la hora ya viene en hora de Monterrey.
  $("status-time").textContent = ctx.when.substring(11, 16);
  $("status-service").textContent = ctx.service_open ? "Abierto" : "Cerrado";

  if (ctx.weather) {
    const rain = ctx.weather.is_raining ? "lluvia" : "sin lluvia";
    $("status-weather").textContent = Math.round(ctx.weather.temperature_c) + " °C, " + rain;
  } else {
    $("status-weather").textContent = "no disponible";
  }

  if (ctx.incidents.length === 0) {
    $("status-incidents").textContent = "ninguna";
  } else {
    $("status-incidents").textContent = ctx.incidents.map((i) => i.description).join(" · ");
  }
  $("status").classList.toggle("has-incidents", ctx.incidents.length > 0);
}

// ---------------------------------------------------------------------------
// Formulario
// ---------------------------------------------------------------------------

function onSwap() {
  const origin = $("origin").value;
  $("origin").value = $("destination").value;
  $("destination").value = origin;
}

async function onCalculate(event) {
  event.preventDefault();
  const formError = $("form-error");
  formError.hidden = true;

  const origin = $("origin").value;
  const destination = $("destination").value;
  if (origin === destination) {
    formError.textContent = "El origen y el destino son la misma estación.";
    formError.hidden = false;
    return;
  }

  const button = $("calculate");
  button.disabled = true;
  button.textContent = "Calculando…";
  showMessage($("result"), "Calculando la ruta…");

  const response = await apiRoute({
    origin: origin,
    destination: destination,
    profile: $("profile").value,
    when: $("when").value || null,
  });

  button.disabled = false;
  button.textContent = "Calcular ruta";
  showRouteResponse(response, $("when").value);
}

// Trata todos los casos de una respuesta de /api/route/.
function showRouteResponse(response, whenText) {
  if (response.status !== 200) {
    map.clearRoute();
    showMessage($("result"), errorMessage(response), "error");
    return;
  }
  const result = response.data;
  if (!result.found) {
    map.clearRoute();
    showMessage(
      $("result"),
      "No hay ninguna ruta disponible ahora mismo. Puede que el metro esté cerrado o que alguna estación del trayecto esté fuera de servicio.",
      "warning"
    );
    return;
  }
  map.showRoute(result.steps);
  renderItinerary(result, whenText);
}

// ---------------------------------------------------------------------------
// Itinerario
// ---------------------------------------------------------------------------

// Agrupa los pasos en tramos: viajes en una línea y transbordos.
function buildLegs(steps) {
  const legs = [];
  let start = 0;
  for (let i = 1; i < steps.length; i++) {
    if (steps[i].line_id !== steps[i - 1].line_id) {
      if (i - 1 > start) legs.push(rideLeg(steps[start], steps[i - 1]));
      legs.push({ type: "transfer", station: steps[i].station_id, to: lineById(steps[i].line_id) });
      start = i;
    }
  }
  if (steps.length - 1 > start) legs.push(rideLeg(steps[start], steps[steps.length - 1]));
  return legs;
}

// Un tramo en tren. La dirección es la terminal hacia la que se avanza.
function rideLeg(first, last) {
  const line = lineById(first.line_id);
  const ids = line.station_ids;
  const from = ids.indexOf(first.station_id);
  const to = ids.indexOf(last.station_id);
  return {
    type: "ride",
    line: line,
    from: first.station_id,
    to: last.station_id,
    stops: Math.abs(to - from),
    direction: to > from ? ids[ids.length - 1] : ids[0],
  };
}

// Hora de llegada en Monterrey: la salida (o ahora) más el tiempo total.
function arrivalTime(totalMinutes, whenText) {
  if (whenText) {
    // "2026-11-16T08:15": se interpreta como hora de Monterrey.
    const hours = Number(whenText.substring(11, 13));
    const minutes = Number(whenText.substring(14, 16));
    const total = Math.round(hours * 60 + minutes + totalMinutes) % (24 * 60);
    return String(Math.floor(total / 60)).padStart(2, "0") + ":" + String(total % 60).padStart(2, "0");
  }
  const arrival = new Date(Date.now() + totalMinutes * 60000);
  return arrival.toLocaleTimeString("es-MX", {
    hour: "2-digit", minute: "2-digit", hour12: false, timeZone: "America/Monterrey",
  });
}

function renderItinerary(result, whenText) {
  const container = $("result");
  container.textContent = "";

  const summary = makeElement("div", "summary");
  const time = makeElement("p", "summary-time");
  time.append(makeElement("span", "big", String(Math.round(result.total_minutes))), " min");
  summary.appendChild(time);

  const details = makeElement("p", "summary-details");
  const transfers = result.transfers === 0 ? "Sin transbordos"
    : result.transfers === 1 ? "1 transbordo" : result.transfers + " transbordos";
  details.textContent = transfers + " · Llegada hacia las " + arrivalTime(result.total_minutes, whenText);
  summary.appendChild(details);
  container.appendChild(summary);

  const list = makeElement("ol", "itinerary");
  for (const leg of buildLegs(result.steps)) {
    const item = makeElement("li", "leg leg-" + leg.type);
    if (leg.type === "ride") {
      item.style.borderColor = leg.line.color;
      item.appendChild(lineBadge(leg.line));
      item.appendChild(makeElement("span", "leg-direction", " dirección " + stationName(leg.direction)));
      const stops = leg.stops === 1 ? "1 parada" : leg.stops + " paradas";
      item.appendChild(makeElement("p", "leg-text",
        "De " + stationName(leg.from) + " a " + stationName(leg.to) + " · " + stops));
    } else {
      item.appendChild(makeElement("p", "leg-text",
        "Transbordo en " + stationName(leg.station) + " a la " + leg.to.name));
    }
    list.appendChild(item);
  }
  container.appendChild(list);
}

// ---------------------------------------------------------------------------
// Chat con el asistente
// ---------------------------------------------------------------------------

function addChatMessage(text, who) {
  const messages = $("chat-messages");
  messages.appendChild(makeElement("p", "chat-message " + who, text));
  messages.scrollTop = messages.scrollHeight;
}

async function onChat(event) {
  event.preventDefault();
  const input = $("chat-text");
  const text = input.value.trim();
  if (!text) return;

  addChatMessage(text, "user");
  input.value = "";
  const button = $("chat-send");
  button.disabled = true;
  button.textContent = "…";

  const response = await apiAssistant(text);

  button.disabled = false;
  button.textContent = "Enviar";

  if (response.status !== 200) {
    addChatMessage(errorMessage(response), "bot error");
    return;
  }
  const data = response.data;
  addChatMessage(data.explanation, "bot");

  // Se refleja la consulta en el formulario y se dibuja la ruta.
  $("origin").value = data.request.origin;
  $("destination").value = data.request.destination;
  $("profile").value = data.request.profile;
  showRouteResponse({ status: 200, data: data.result }, "");
}
