// Laboratorio A*: muestra la búsqueda iteración a iteración (con "trace": true)
// y la compara con Dijkstra.

let network = null;
let map = null;
let result = null;   // resultado de A* con la traza
let position = 0;    // iteración que se está mostrando
let timer = null;    // intervalo de "Reproducir" (null si está en pausa)

document.addEventListener("DOMContentLoaded", start);

async function start() {
  const response = await apiStations();
  if (response.status !== 200) {
    showLabMessage("No se han podido cargar las estaciones. " + errorMessage(response), "error");
    return;
  }
  network = response.data;
  map = new MetroMap($("map-svg"), network);

  fillStationSelect($("origin"), network.stations, "sendero");
  fillStationSelect($("destination"), network.stations, "exposicion");

  $("lab-form").addEventListener("submit", onRun);
  $("prev").addEventListener("click", () => goTo(position - 1));
  $("next").addEventListener("click", () => goTo(position + 1));
  $("reset").addEventListener("click", () => { pause(); goTo(0); });
  $("play").addEventListener("click", togglePlay);
  $("speed").addEventListener("input", () => { if (timer) { pause(); play(); } });
}

function stationName(id) {
  const station = network.stations.find((s) => s.id === id);
  return station ? station.name : id;
}

// Un nodo es [estación, línea] -> "Cuauhtémoc (L1)"
function nodeName(node) {
  return stationName(node[0]) + " (" + node[1] + ")";
}

function round(value) {
  return Number(value).toFixed(2);
}

function showLabMessage(text, className) {
  const message = $("lab-message");
  message.textContent = text;
  message.className = className || "empty";
  message.hidden = !text;
}

// Lanzar la búsqueda

async function onRun(event) {
  event.preventDefault();
  pause();
  showLabMessage("");

  const body = {
    origin: $("origin").value,
    destination: $("destination").value,
    profile: $("profile").value,
    when: $("when").value || null,
  };
  if (body.origin === body.destination) {
    showLabMessage("El origen y el destino son la misma estación.", "error");
    return;
  }

  const button = $("run");
  button.disabled = true;
  button.textContent = "Calculando…";

  // De Dijkstra solo hace falta el número de nodos, sin traza
  const [astar, dijkstra] = await Promise.all([
    apiRoute({ ...body, algorithm: "astar", trace: true }),
    apiRoute({ ...body, algorithm: "dijkstra", trace: false }),
  ]);

  button.disabled = false;
  button.textContent = "Ejecutar A*";

  if (astar.status !== 200) {
    showLabMessage(errorMessage(astar), "error");
    return;
  }
  result = astar.data;

  if (result.trace.length === 0) {
    $("player").hidden = true;
    map.clearStates();
    map.clearRoute();
    showLabMessage("No hay ruta posible ahora mismo (puede que el metro esté cerrado o que una estación esté fuera de servicio).", "warning");
    return;
  }
  if (!result.found) {
    showLabMessage("A* ha recorrido todo lo que podía sin llegar al destino: no hay ruta posible.", "warning");
  }

  $("player").hidden = false;
  goTo(0);
  showComparison(result, dijkstra.status === 200 ? dijkstra.data : null);
}

// Controles de reproducción

function goTo(index) {
  if (!result || result.trace.length === 0) return;
  position = Math.max(0, Math.min(index, result.trace.length - 1));
  showStep();
}

function play() {
  if (position >= result.trace.length - 1) position = -1; // vuelve a empezar
  const delay = 1500 / Number($("speed").value);
  timer = setInterval(() => {
    if (position >= result.trace.length - 1) {
      pause();
      return;
    }
    goTo(position + 1);
  }, delay);
  goTo(position + 1);
  $("play").textContent = "⏸ Pausa";
}

function pause() {
  if (timer) clearInterval(timer);
  timer = null;
  $("play").textContent = "▶ Reproducir";
}

function togglePlay() {
  if (!result) return;
  if (timer) pause();
  else play();
}

// Pintar una iteración

function showStep() {
  const step = result.trace[position];
  const last = position === result.trace.length - 1;

  // Si una estación tiene dos nodos gana: actual > abierta > cerrada
  const states = {};
  for (const node of step.closed) states[node[0]] = "closed";
  for (const node of step.open) states[node[0]] = "open";
  states[step.node[0]] = "current";
  map.setStates(states);

  if (last && result.found) map.showRoute(result.steps);
  else map.clearRoute();

  $("counter").textContent = "Iteración " + (position + 1) + " de " + result.trace.length;
  $("prev").disabled = position === 0;
  $("next").disabled = last;

  const panel = $("lab-step");
  panel.textContent = "";
  panel.appendChild(makeElement("h2", "", "Iteración " + (position + 1)));
  panel.appendChild(makeElement("p", "lab-node", nodeName(step.node)));

  // Tabla con g, h y f
  const table = makeElement("table", "values");
  const header = makeElement("tr");
  const values = makeElement("tr");
  for (const [name, value] of [["g", step.g], ["h", step.h], ["f = g + h", step.f]]) {
    header.appendChild(makeElement("th", "", name));
    values.appendChild(makeElement("td", "", round(value)));
  }
  table.append(header, values);
  panel.appendChild(table);

  // Frase que explica la iteración
  let sentence;
  if (last && result.found) {
    sentence = nodeName(step.node) + " es el destino y sale de la lista abierta: la búsqueda termina. "
      + "Coste total: " + round(step.g) + " minutos.";
  } else {
    sentence = "Se expande " + nodeName(step.node) + " porque tiene la f más baja de la lista abierta: "
      + round(step.g) + " + " + round(step.h) + " = " + round(step.f) + ".";
  }
  panel.appendChild(makeElement("p", "lab-sentence", sentence));

  panel.appendChild(makeElement("p", "empty",
    "Lista abierta: " + step.open.length + " nodos · Lista cerrada: " + step.closed.length + " nodos"));

  if (step.open.length > 0) {
    panel.appendChild(makeElement("h3", "", "Siguientes en la lista abierta"));
    const list = makeElement("ol", "open-list");
    for (const node of step.open.slice(0, 6)) {
      list.appendChild(makeElement("li", "", nodeName(node)));
    }
    panel.appendChild(list);
  }
}

// Comparación con Dijkstra

function showComparison(astar, dijkstra) {
  const panel = $("lab-compare");
  panel.textContent = "";
  panel.appendChild(makeElement("h2", "", "A* frente a Dijkstra"));

  if (!dijkstra) {
    panel.appendChild(makeElement("p", "error", "No se ha podido calcular la ruta con Dijkstra."));
    return;
  }

  const table = makeElement("table", "compare");
  const header = makeElement("tr");
  for (const title of ["", "Nodos expandidos", "Tiempo total"]) {
    header.appendChild(makeElement("th", "", title));
  }
  table.appendChild(header);
  for (const [name, data] of [["A*", astar], ["Dijkstra", dijkstra]]) {
    const row = makeElement("tr");
    row.appendChild(makeElement("th", "", name));
    row.appendChild(makeElement("td", "", String(data.nodes_expanded)));
    row.appendChild(makeElement("td", "", data.found ? round(data.total_minutes) + " min" : "sin ruta"));
    table.appendChild(row);
  }
  panel.appendChild(table);

  const saved = dijkstra.nodes_expanded - astar.nodes_expanded;
  let text;
  if (saved > 0) {
    const percent = Math.round((saved / dijkstra.nodes_expanded) * 100);
    text = "Mismo resultado, y A* expande " + saved + " nodos menos (" + percent
      + " % menos). Es lo que aporta la heurística h: dirige la búsqueda hacia el destino.";
  } else {
    text = "En este trayecto los dos expanden los mismos nodos: la heurística no ha podido descartar ninguno.";
  }
  panel.appendChild(makeElement("p", "lab-sentence", text));
}
