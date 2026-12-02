// Mapa de la red en SVG, dibujado con las coordenadas reales de cada estación.
// Lo usan el planificador y el laboratorio.

const SVG_NS = "http://www.w3.org/2000/svg";
const MAP_WIDTH = 800;
const MAP_HEIGHT = 720;
const MAP_MARGIN = 70;

function svgElement(tag, attributes) {
  const element = document.createElementNS(SVG_NS, tag);
  for (const name in attributes) {
    element.setAttribute(name, attributes[name]);
  }
  return element;
}

class MetroMap {
  constructor(svg, data) {
    this.svg = svg;
    this.stations = {};
    this.lines = {};
    for (const station of data.stations) this.stations[station.id] = station;
    for (const line of data.lines) this.lines[line.id] = line;
    this.points = this.project(data.stations);
    this.draw();
  }

  // Pasa latitud/longitud a coordenadas del SVG. La longitud se multiplica
  // por el coseno de la latitud para que el mapa no salga deformado.
  project(stations) {
    const lats = stations.map((s) => s.lat);
    const lons = stations.map((s) => s.lon);
    const minLat = Math.min(...lats), maxLat = Math.max(...lats);
    const minLon = Math.min(...lons), maxLon = Math.max(...lons);
    const factor = Math.cos((((minLat + maxLat) / 2) * Math.PI) / 180);

    const width = (maxLon - minLon) * factor;
    const height = maxLat - minLat;
    const scale = Math.min(
      (MAP_WIDTH - 2 * MAP_MARGIN) / width,
      (MAP_HEIGHT - 2 * MAP_MARGIN) / height
    );
    const offsetX = (MAP_WIDTH - width * scale) / 2;
    const offsetY = (MAP_HEIGHT - height * scale) / 2;

    const points = {};
    for (const s of stations) {
      points[s.id] = {
        x: offsetX + (s.lon - minLon) * factor * scale,
        y: offsetY + (maxLat - s.lat) * scale,
      };
    }
    return points;
  }

  linePoints(stationIds) {
    return stationIds.map((id) => this.points[id].x + "," + this.points[id].y).join(" ");
  }

  draw() {
    this.svg.textContent = "";
    this.svg.setAttribute("viewBox", "0 0 " + MAP_WIDTH + " " + MAP_HEIGHT);

    this.networkLayer = svgElement("g", { class: "map-network" });
    this.routeLayer = svgElement("g", { class: "map-route" });
    this.stationLayer = svgElement("g", { class: "map-stations" });
    this.svg.append(this.networkLayer, this.routeLayer, this.stationLayer);

    // Una polilínea por cada línea
    for (const line of Object.values(this.lines)) {
      this.networkLayer.appendChild(svgElement("polyline", {
        points: this.linePoints(line.station_ids),
        stroke: line.color,
        class: "map-line",
      }));
    }

    // Un círculo y un nombre por estación
    this.circles = {};
    for (const station of Object.values(this.stations)) {
      const p = this.points[station.id];
      const isTransfer = station.line_ids.length > 1;
      const group = svgElement("g", { class: "map-station" + (isTransfer ? " transfer" : "") });

      const circle = svgElement("circle", { cx: p.x, cy: p.y, r: isTransfer ? 9 : 6 });
      const title = svgElement("title", {});
      title.textContent = station.name + " (" + station.line_ids.join(", ") + ")";
      circle.appendChild(title);

      const label = this.makeLabel(station, p, isTransfer);

      group.append(circle, label);
      this.stationLayer.appendChild(group);
      this.circles[station.id] = group;
    }
  }

  // Coloca el nombre para que no se pise con otros: encima en los
  // transbordos, inclinado en tramos horizontales y si no a un lado.
  makeLabel(station, p, isTransfer) {
    const neighbors = this.neighbors(station.id).map((id) => this.points[id]);
    let attributes;

    if (isTransfer) {
      const below = neighbors.length < 2 * station.line_ids.length;
      attributes = { x: p.x, y: below ? p.y + 28 : p.y - 16, "text-anchor": "middle" };
    } else if (this.isFlat([p].concat(neighbors))) {
      attributes = {
        x: p.x + 6, y: p.y + 16,
        transform: "rotate(50 " + (p.x + 6) + " " + (p.y + 16) + ")",
      };
    } else if (neighbors.some((n) => n.x > p.x && Math.abs(n.y - p.y) < 20)) {
      attributes = { x: p.x - 12, y: p.y + 4, "text-anchor": "end" };
    } else {
      attributes = { x: p.x + 12, y: p.y + 4 };
    }

    const label = svgElement("text", attributes);
    label.textContent = station.name;
    return label;
  }

  // Estaciones de al lado en todas sus líneas
  neighbors(stationId) {
    const result = [];
    for (const line of Object.values(this.lines)) {
      const ids = line.station_ids;
      const i = ids.indexOf(stationId);
      if (i > 0) result.push(ids[i - 1]);
      if (i !== -1 && i < ids.length - 1) result.push(ids[i + 1]);
    }
    return result;
  }

  // True si los puntos están casi a la misma altura
  isFlat(points) {
    const xs = points.map((n) => n.x);
    const ys = points.map((n) => n.y);
    const dx = Math.max(...xs) - Math.min(...xs);
    const dy = Math.max(...ys) - Math.min(...ys);
    return dx > 3 * dy;
  }

  // Pinta la ruta encima del mapa y atenúa el resto
  showRoute(steps) {
    this.clearRoute();
    if (!steps || steps.length === 0) return;
    this.svg.classList.add("has-route");

    for (let i = 0; i < steps.length - 1; i++) {
      const a = steps[i];
      const b = steps[i + 1];
      if (a.station_id === b.station_id) continue; // transbordo
      const line = this.lines[a.line_id];
      this.routeLayer.appendChild(svgElement("polyline", {
        points: this.linePoints([a.station_id, b.station_id]),
        stroke: line ? line.color : "#333",
        class: "map-route-segment",
      }));
    }
    for (const step of steps) {
      this.circles[step.station_id].classList.add("on-route");
    }
    this.circles[steps[0].station_id].classList.add("route-origin");
    this.circles[steps[steps.length - 1].station_id].classList.add("route-destination");
  }

  clearRoute() {
    this.svg.classList.remove("has-route");
    this.routeLayer.textContent = "";
    for (const group of Object.values(this.circles)) {
      group.classList.remove("on-route", "route-origin", "route-destination");
    }
  }

  // Laboratorio: states es { idEstacion: "current" | "open" | "closed" }
  setStates(states) {
    this.clearStates();
    for (const id in states) {
      if (this.circles[id]) this.circles[id].classList.add("state-" + states[id]);
    }
  }

  clearStates() {
    for (const group of Object.values(this.circles)) {
      group.classList.remove("state-current", "state-open", "state-closed");
    }
  }
}
