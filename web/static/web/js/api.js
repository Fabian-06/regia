// llamadas a la api y utilidades compartidas entre el planificador y el laboratorio

function $(id) {
  return document.getElementById(id);
}

function makeElement(tag, className, text) {
  const element = document.createElement(tag);
  if (className) element.className = className;
  if (text !== undefined) element.textContent = text;
  return element;
}

function getCookie(name) {
  const match = document.cookie.match(new RegExp("(^| )" + name + "=([^;]+)"));
  return match ? decodeURIComponent(match[2]) : null;
}

async function request(url, options) {
  try {
    const response = await fetch(url, options);
    const type = response.headers.get("Content-Type") || "";
    const data = type.includes("application/json") ? await response.json() : null;
    return { status: response.status, data: data };
  } catch (error) {
    return { status: 0, data: null };
  }
}

function postJSON(url, body) {
  return request(url, {
    method: "POST",
    headers: {
      "Content-Type": "application/json",
      "X-CSRFToken": getCookie("csrftoken"),
    },
    body: JSON.stringify(body),
  });
}

function apiStations() { return request("/api/stations/"); }
function apiContext() { return request("/api/context/"); }
function apiRoute(body) { return postJSON("/api/route/", body); }
function apiAssistant(text) { return postJSON("/api/assistant/", { text: text }); }

//texto de error si la api no responde 200
function errorMessage(response) {
  if (response.status === 400 && response.data && response.data.error) {
    return response.data.error;
  }
  return "No se ha podido calcular. Inténtalo de nuevo.";
}

//rellenamos el select ordenando las estaciones por nombre
function fillStationSelect(select, stations, selectedId) {
  const sorted = stations.slice().sort((a, b) => a.name.localeCompare(b.name, "es"));
  select.textContent = "";
  for (const station of sorted) {
    const option = makeElement("option", "", station.name);
    option.value = station.id;
    option.selected = station.id === selectedId;
    select.appendChild(option);
  }
}
