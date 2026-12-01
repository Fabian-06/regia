"""Tests de la API. Responsable: persona 6.

El clima se sustituye por None con unittest.mock para que los tests no
dependan de internet.
"""
import json
from unittest.mock import patch

from django.test import TestCase
from django.urls import reverse

from conditions.models import NetworkIncident


def post_json(client, name, data):
    """Envía un POST con cuerpo JSON a la ruta con ese nombre."""
    return client.post(reverse(name), data=json.dumps(data), content_type="application/json")


class TestHealth(TestCase):
    def test_health_responde_ok(self):
        response = self.client.get(reverse("api:health"))
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["status"], "ok")


class TestStations(TestCase):
    def test_devuelve_estaciones_y_lineas(self):
        response = self.client.get(reverse("api:stations"))
        self.assertEqual(response.status_code, 200)
        data = response.json()
        self.assertEqual(len(data["stations"]), 38)
        self.assertEqual(len(data["lines"]), 3)
        self.assertNotIn("edges", data)

    def test_cada_estacion_tiene_sus_campos(self):
        data = self.client.get(reverse("api:stations")).json()
        estacion = data["stations"][0]
        for campo in ("id", "name", "lat", "lon", "line_ids", "underground", "has_elevator"):
            self.assertIn(campo, estacion)


@patch("conditions.context.fetch_weather", return_value=None)
class TestContext(TestCase):
    def test_devuelve_un_context(self, _clima):
        response = self.client.get(reverse("api:context"))
        self.assertEqual(response.status_code, 200)
        data = response.json()
        for campo in ("when", "service_open", "headways", "weather", "incidents"):
            self.assertIn(campo, data)

    def test_incluye_las_incidencias_activas(self, _clima):
        NetworkIncident.objects.create(
            kind="line_delay", line_id="L2", extra_minutes=4, description="Retraso L2"
        )
        data = self.client.get(reverse("api:context")).json()
        self.assertEqual(len(data["incidents"]), 1)
        self.assertEqual(data["incidents"][0]["line_id"], "L2")


# Una hora de servicio fija (lunes a mediodía) para que el test no dependa
# de cuándo se ejecuta.
HORA = "2026-11-16T12:00:00-06:00"


@patch("conditions.context.fetch_weather", return_value=None)
class TestRoute(TestCase):
    def test_ruta_sin_transbordo(self, _clima):
        response = post_json(self.client, "api:route", {
            "origin": "talleres", "destination": "exposicion", "when": HORA,
        })
        self.assertEqual(response.status_code, 200)
        data = response.json()
        self.assertTrue(data["found"])
        self.assertEqual(data["transfers"], 0)
        self.assertEqual(data["steps"][0]["station_id"], "talleres")
        self.assertEqual(data["steps"][-1]["station_id"], "exposicion")
        self.assertEqual(data["algorithm"], "astar")
        self.assertEqual(data["trace"], [])

    def test_ruta_con_transbordo(self, _clima):
        data = post_json(self.client, "api:route", {
            "origin": "sendero", "destination": "hospital-metropolitano", "when": HORA,
        }).json()
        self.assertTrue(data["found"])
        self.assertGreaterEqual(data["transfers"], 1)

    def test_con_traza(self, _clima):
        data = post_json(self.client, "api:route", {
            "origin": "talleres", "destination": "central", "when": HORA, "trace": True,
        }).json()
        self.assertEqual(len(data["trace"]), data["nodes_expanded"])
        # Los nodos salen en JSON como listas [estación, línea].
        self.assertEqual(len(data["trace"][0]["node"]), 2)

    def test_astar_y_dijkstra_mismo_coste(self, _clima):
        cuerpo = {"origin": "sendero", "destination": "exposicion", "when": HORA}
        a = post_json(self.client, "api:route", {**cuerpo, "algorithm": "astar"}).json()
        d = post_json(self.client, "api:route", {**cuerpo, "algorithm": "dijkstra"}).json()
        self.assertEqual(d["algorithm"], "dijkstra")
        self.assertAlmostEqual(a["total_minutes"], d["total_minutes"])
        self.assertLessEqual(a["nodes_expanded"], d["nodes_expanded"])

    def test_estacion_cerrada_no_es_error(self, _clima):
        NetworkIncident.objects.create(
            kind="station_closed", station_id="exposicion", description="Cerrada"
        )
        response = post_json(self.client, "api:route", {
            "origin": "talleres", "destination": "exposicion", "when": HORA,
        })
        self.assertEqual(response.status_code, 200)
        self.assertFalse(response.json()["found"])

    def test_errores_devuelven_400(self, _clima):
        casos = [
            {},
            {"origin": "talleres"},
            {"origin": "no-existe", "destination": "exposicion"},
            {"origin": "talleres", "destination": "exposicion", "profile": "rapidisimo"},
            {"origin": "talleres", "destination": "exposicion", "algorithm": "bfs"},
            {"origin": "talleres", "destination": "exposicion", "when": "ayer"},
        ]
        for cuerpo in casos:
            with self.subTest(cuerpo=cuerpo):
                response = post_json(self.client, "api:route", cuerpo)
                self.assertEqual(response.status_code, 400)
                self.assertIn("error", response.json())

    def test_cuerpo_que_no_es_json(self, _clima):
        response = self.client.post(
            reverse("api:route"), data="esto no es json", content_type="application/json"
        )
        self.assertEqual(response.status_code, 400)

    def test_route_no_admite_get(self, _clima):
        response = self.client.get(reverse("api:route"))
        self.assertEqual(response.status_code, 405)


@patch("conditions.context.fetch_weather", return_value=None)
@patch("assistant.llm.is_available", return_value=False)
class TestAssistant(TestCase):
    def test_frase_valida(self, _llm, _clima):
        response = post_json(self.client, "api:assistant", {"text": "de Talleres a Exposición"})
        self.assertEqual(response.status_code, 200)
        data = response.json()
        self.assertEqual(data["request"]["origin"], "talleres")
        self.assertEqual(data["request"]["destination"], "exposicion")
        self.assertIn("found", data["result"])
        self.assertTrue(data["explanation"])

    def test_frase_sin_destino_devuelve_400(self, _llm, _clima):
        response = post_json(self.client, "api:assistant", {"text": "quiero ir a algún sitio"})
        self.assertEqual(response.status_code, 400)
        self.assertIn("error", response.json())

    def test_sin_texto_devuelve_400(self, _llm, _clima):
        response = post_json(self.client, "api:assistant", {})
        self.assertEqual(response.status_code, 400)
