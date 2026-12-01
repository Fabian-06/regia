// Llamadas a la API. Lo comparten el planificador y el Laboratorio A*.
//
// Cada función devuelve { status, data }: el código HTTP y el JSON de la
// respuesta (o null si la respuesta no trae JSON, como un 403 o un 405).
// Si no hay conexión con el servidor, status vale 0.

function getCookie(name) {
  const match = document.cookie.match(new RegExp("(^| )" + name + "=([^;]+)"));
  return match ? decodeURIComponent(match[2]) : null;
}

async function readResponse(response) {
  let data = null;
  const type = response.headers.get("Content-Type") || "";
  if (type.includes("application/json")) {
    data = await response.json();
  }
  return { status: response.status, data: data };
}

async function getJSON(url) {
  try {
    const response = await fetch(url);
    return await readResponse(response);
  } catch (error) {
    return { status: 0, data: null };
  }
}

async function postJSON(url, body) {
  try {
    const response = await fetch(url, {
      method: "POST",
      headers: {
        "Content-Type": "application/json",
        "X-CSRFToken": getCookie("csrftoken"),
      },
      body: JSON.stringify(body),
    });
    return await readResponse(response);
  } catch (error) {
    return { status: 0, data: null };
  }
}

// Una función por endpoint.
function apiStations() { return getJSON("/api/stations/"); }
function apiContext() { return getJSON("/api/context/"); }
function apiRoute(body) { return postJSON("/api/route/", body); }
function apiAssistant(text) { return postJSON("/api/assistant/", { text: text }); }

// Traduce una respuesta que no es un 200 a un mensaje para el usuario.
function errorMessage(response) {
  if (response.status === 400 && response.data && response.data.error) {
    return response.data.error;
  }
  if (response.status === 501) {
    return "Función pendiente.";
  }
  return "No se ha podido calcular. Inténtalo de nuevo.";
}

// Rellena un <select> con las estaciones, ordenadas por nombre.
function fillStationSelect(select, stations, selectedId) {
  const sorted = stations.slice().sort((a, b) => a.name.localeCompare(b.name, "es"));
  select.textContent = "";
  for (const station of sorted) {
    const option = document.createElement("option");
    option.value = station.id;
    option.textContent = station.name;
    if (station.id === selectedId) option.selected = true;
    select.appendChild(option);
  }
}
