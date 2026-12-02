"""Tests del asistente. El LLM siempre se simula con unittest.mock."""
from datetime import datetime, timezone
from unittest import TestCase
from unittest.mock import patch

from assistant.explainer import explain
from assistant.parser import parse_query
from core.contracts import (
    Algorithm,
    Context,
    Graph,
    Incident,
    IncidentKind,
    Profile,
    RouteResult,
    RouteStep,
    StationInfo,
)


def make_test_graph() -> Graph:
    names = {
        "talleres": "Talleres",
        "exposicion": "Exposición",
        "sendero": "Sendero",
        "hospital": "Hospital",
        "hospital-metropolitano": "Hospital Metropolitano",
        "general-anaya": "General Anaya",
        "general-i-zaragoza": "General I. Zaragoza",
        "felix-u-gomez": "Félix U. Gómez",
    }
    stations = {
        station_id: StationInfo(station_id, name, 0.0, 0.0, ("L1",), False, True)
        for station_id, name in names.items()
    }
    return Graph(stations=stations, lines={}, edges={})


def make_context(service_open=True, headways=None, incidents=()):
    return Context(when=datetime.now(timezone.utc), service_open=service_open,
                   headways=headways or {}, weather=None, incidents=incidents)


def make_result(steps, total_minutes, transfers, found=True):
    return RouteResult(found=found, steps=steps, total_minutes=total_minutes, transfers=transfers,
                       nodes_expanded=len(steps), algorithm=Algorithm.ASTAR)


DIRECT_ROUTE = (
    RouteStep(station_id="talleres", line_id="L1", minutes=0.0),
    RouteStep(station_id="exposicion", line_id="L1", minutes=8.0),
)


@patch("assistant.llm.is_available", new=lambda: False)
class TestParserSinLLM(TestCase):
    def setUp(self):
        self.graph = make_test_graph()

    def test_basico_con_tilde(self):
        req = parse_query("de Talleres a Exposición", self.graph)
        self.assertEqual(req.origin, "talleres")
        self.assertEqual(req.destination, "exposicion")
        self.assertEqual(req.profile, Profile.FASTEST)

    def test_accesible_hospital(self):
        req = parse_query("Voy en silla de ruedas del Hospital a Sendero", self.graph)
        self.assertEqual(req.origin, "hospital")
        self.assertEqual(req.destination, "sendero")
        self.assertEqual(req.profile, Profile.ACCESSIBLE)

    def test_hospital_metropolitano(self):
        req = parse_query("de Talleres al Hospital Metropolitano", self.graph)
        self.assertEqual(req.origin, "talleres")
        self.assertEqual(req.destination, "hospital-metropolitano")
        self.assertEqual(req.profile, Profile.FASTEST)

    def test_menos_transbordos_abreviatura(self):
        req = parse_query("de Sendero a Félix U. Gómez sin transbordos", self.graph)
        self.assertEqual(req.origin, "sendero")
        self.assertEqual(req.destination, "felix-u-gomez")
        self.assertEqual(req.profile, Profile.FEWEST_TRANSFERS)

    def test_orden_invertido(self):
        req = parse_query("Quiero ir a Exposición desde Talleres", self.graph)
        self.assertEqual(req.origin, "talleres")
        self.assertEqual(req.destination, "exposicion")
        self.assertEqual(req.profile, Profile.FASTEST)

    def test_sin_destino(self):
        with self.assertRaises(ValueError):
            parse_query("Salgo de talleres", self.graph)

    def test_ruta_con_transbordo_e_incidencia(self):
        steps = (
            RouteStep(station_id="talleres", line_id="L1", minutes=0.0),
            RouteStep(station_id="hospital", line_id="L1", minutes=6.0),
            RouteStep(station_id="hospital", line_id="L2", minutes=9.5),
            RouteStep(station_id="sendero", line_id="L2", minutes=14.5),
        )
        delay = Incident(IncidentKind.LINE_DELAY, None, "L2", 8.0, "Retraso en Línea 2")
        context = make_context(headways={"L1": 5.0, "L2": 6.0}, incidents=(delay,))

        text = explain(make_result(steps, 14.5, 1), context, self.graph)
        for expected in ("Talleres", "Sendero", "14.5", "1", "Hospital", "Retraso en Línea 2"):
            self.assertIn(expected, text)

    def test_ruta_sin_transbordos(self):
        context = make_context(headways={"L1": 8.0})
        text = explain(make_result(DIRECT_ROUTE, 8.0, 0), context, self.graph)
        for expected in ("Talleres", "Exposición", "8.0", "sin transbordos"):
            self.assertIn(expected, text)
        self.assertNotIn("Incidencias", text)

    def test_sin_ruta(self):
        result = make_result((), 0.0, 0, found=False)

        text = explain(result, make_context(service_open=False), self.graph)
        self.assertIn("cerrado", text)

        closed = Incident(IncidentKind.STATION_CLOSED, "hospital", None, 0.0, "Estación Hospital cerrada")
        text = explain(result, make_context(incidents=(closed,)), self.graph)
        self.assertIn("No hay una ruta", text)
        self.assertIn("Estación Hospital cerrada", text)


@patch("assistant.llm.is_available", new=lambda: True)
@patch("assistant.llm.complete")
class TestAsistenteConLLM(TestCase):
    def setUp(self):
        self.graph = make_test_graph()

    def test_con_llm_ok(self, mock_complete):
        mock_complete.return_value = (
            '{"origin": "talleres", "destination": "hospital-metropolitano", "profile": "accessible"}'
        )
        req = parse_query("quiero ir al hospital grande en silla", self.graph)
        self.assertEqual(req.origin, "talleres")
        self.assertEqual(req.destination, "hospital-metropolitano")
        self.assertEqual(req.profile, Profile.ACCESSIBLE)

    def test_con_llm_estacion_inventada(self, mock_complete):
        mock_complete.return_value = '{"origin": "talleres", "destination": "narnia", "profile": "fastest"}'
        with self.assertRaises(ValueError):
            parse_query("de Talleres a Sol", self.graph)

    def test_si_llm_falla(self, mock_complete):
        mock_complete.side_effect = RuntimeError("timeout")
        req = parse_query("de Talleres a Exposición", self.graph)
        self.assertEqual(req.origin, "talleres")
        self.assertEqual(req.destination, "exposicion")

    def test_explicar_llm(self, mock_complete):
        result = make_result(DIRECT_ROUTE, 8.0, 0)
        context = make_context(headways={"L1": 8.0})

        mock_complete.return_value = "Ruta directa y rápida."
        self.assertEqual(explain(result, context, self.graph), "Ruta directa y rápida.")

        # Si el LLM falla se usa la plantilla
        mock_complete.side_effect = RuntimeError("caído")
        text = explain(result, context, self.graph)
        self.assertIn("8.0", text)
        self.assertIn("sin transbordos", text)
