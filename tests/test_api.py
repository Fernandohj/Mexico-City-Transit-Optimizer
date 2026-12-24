import unittest
from unittest.mock import patch

from fastapi import HTTPException

from src.api import main as api


class TestApiREST(unittest.TestCase):
    def test_health_endpoint(self):
        res = api.health_check()
        self.assertEqual(res["status"], "ok")
        self.assertTrue(res["datos_cargados"])
        self.assertEqual(res["sistemas"], 9)
        self.assertGreaterEqual(res["lineas"], 165)

    def test_red_completa_incluye_sistemas_pois_y_creador(self):
        res = api.obtener_red_completa()
        self.assertEqual(len(res["sistemas"]), 9)
        self.assertIn("METRO", res["lineas"])
        self.assertIn("PUMABUS", res["lineas"])
        self.assertIn("RTP", res["lineas"])
        self.assertEqual(len(res["lineas"]["RTP"]), 114)
        self.assertGreaterEqual(len(res["lugares_interes"]), 30)
        self.assertIn("linkedin", res["creador"])

    def test_buscar_por_poi_y_estacion(self):
        res = api.buscar_estaciones_y_lugares(q="aeropuerto", limit=8)
        self.assertGreaterEqual(len(res["pois"]), 1)
        self.assertEqual(res["pois"][0]["estacion"], "Terminal Aérea")

        res_est = api.buscar_estaciones_y_lugares(q="bellas artes", limit=8)
        self.assertGreaterEqual(len(res_est["estaciones"]), 2)

    def test_calcular_ruta_multimodal_y_whatsapp(self):
        req = api.RutaRequest(
            origen=api.NodoEstacion(estacion="Observatorio", sistema="METRO", linea="L1"),
            destino=api.NodoEstacion(estacion="Universidad", sistema="METRO", linea="L3"),
            prioridad="rapida",
        )
        res = api.calcular_ruta(req)
        self.assertEqual(res["costo_mxn"], 5)
        self.assertGreater(res["tiempo_min"], 20)
        self.assertGreater(len(res["camino_detallado"]), 5)
        self.assertIn("*Ruta CDMX*", res["texto_whatsapp"])
        self.assertIn("Observatorio", res["texto_whatsapp"])

    def test_calcular_ruta_suburbano_tarifa_por_distancia(self):
        req_corto = api.RutaRequest(
            origen=api.NodoEstacion(estacion="Buenavista", sistema="SUBURBANO", linea="SUB1"),
            destino=api.NodoEstacion(estacion="Tlalnepantla", sistema="SUBURBANO", linea="SUB1"),
        )
        res_corto = api.calcular_ruta(req_corto)
        self.assertEqual(res_corto["costo_mxn"], 11.5)

        req_medio = api.RutaRequest(
            origen=api.NodoEstacion(estacion="Buenavista", sistema="SUBURBANO", linea="SUB1"),
            destino=api.NodoEstacion(estacion="Cuautitlán", sistema="SUBURBANO", linea="SUB1"),
        )
        res_medio = api.calcular_ruta(req_medio)
        self.assertEqual(res_medio["costo_mxn"], 26.5)

    def test_calcular_ruta_con_rango_cerrado_y_exclusion(self):
        req = api.RutaRequest(
            origen=api.NodoEstacion(estacion="Tacubaya", sistema="METRO", linea="L9"),
            destino=api.NodoEstacion(estacion="Pantitlán", sistema="METRO", linea="L1"),
            rangos_cerrados=[
                api.RangoCerrado(sistema="METRO", linea="L1", inicio="Observatorio", fin="Balderas")
            ],
            sistemas_excluidos=["TROLEBUS"],
            max_caminata_transbordo_m=350,
        )
        res = api.calcular_ruta(req)
        self.assertEqual(res["costo_mxn"], 5)
        for paso in res["camino_detallado"]:
            self.assertNotEqual(paso["sistema"], "TROLEBUS")

    def test_error_cuando_sistema_origen_esta_excluido(self):
        req = api.RutaRequest(
            origen=api.NodoEstacion(estacion="Observatorio", sistema="METRO", linea="L1"),
            destino=api.NodoEstacion(estacion="Universidad", sistema="METRO", linea="L3"),
            sistemas_excluidos=["METRO"],
        )
        with self.assertRaises(HTTPException) as ctx:
            api.calcular_ruta(req)
        self.assertEqual(ctx.exception.status_code, 400)

    def test_cercanas_y_ruta_con_pines(self):
        cercanas = api.obtener_estaciones_cercanas(lat=19.3358, lon=-99.1775, limit=5)
        self.assertGreaterEqual(len(cercanas["estaciones"]), 3)

        req = api.RutaRequest(
            origen_pin=api.PinUbicacion(lat=19.3358, lon=-99.1775, nombre="Casa"),
            destino_pin=api.PinUbicacion(lat=19.4270, lon=-99.1677, nombre="Trabajo"),
            prioridad="rapida",
        )
        res = api.calcular_ruta(req)
        self.assertFalse(res["es_caminata_directa"])
        self.assertIsNotNone(res["acceso_pie"])
        self.assertIsNotNone(res["egreso_pie"])
        self.assertEqual(res["camino_detallado"][0]["sistema"], "WALK")
        self.assertEqual(res["camino_detallado"][-1]["sistema"], "WALK")
        self.assertIn("Casa", res["texto_whatsapp"])
        self.assertIn("Trabajo", res["texto_whatsapp"])

    def test_ruta_con_ecobici_mock_gbfs(self):
        mock_payload = {
            "en_vivo": True,
            "actualizado_en": 1700000000.0,
            "total": 2,
            "estaciones": [
                {"id": "10", "nombre": "CE-10 Reforma", "lat": 19.4270, "lon": -99.1676, "capacidad": 20, "bicis_disponibles": 7, "puertos_libres": 13, "activa": True},
                {"id": "20", "nombre": "CE-20 Chapultepec", "lat": 19.4209, "lon": -99.1763, "capacidad": 20, "bicis_disponibles": 5, "puertos_libres": 15, "activa": True},
            ],
        }
        with patch("src.core.ecobici_gbfs.obtener_cicloestaciones", return_value=mock_payload):
            eco = api.obtener_estado_ecobici()
            self.assertTrue(eco["en_vivo"])
            self.assertEqual(eco["total"], 2)

            req = api.RutaRequest(
                origen_pin=api.PinUbicacion(lat=19.4270, lon=-99.1676, nombre="Ángel"),
                destino_pin=api.PinUbicacion(lat=19.4209, lon=-99.1763, nombre="Chapultepec"),
                prioridad="rapida",
                usar_ecobici=True,
            )
            res = api.calcular_ruta(req)
            self.assertTrue(res["usa_ecobici"])
            self.assertEqual(res["costo_mxn"], 0)
            self.assertEqual(res["segmentos"][0]["sistema"], "ECOBICI")
            self.assertIn("Ecobici", res["texto_whatsapp"])

    def test_ruta_con_traza_peatonal_en_calles_reales(self):
        traza_simulada = [
            [19.2869, -99.1518],
            [19.2882, -99.1525],
            [19.2901, -99.1552],
            [19.29128, -99.1586],
        ]
        mock_calle = {
            "coords": traza_simulada,
            "distancia_m": 1920,
            "tiempo_min": 25.6,
        }
        with patch("src.core.rutas_calles.obtener_ruta_calle", return_value=mock_calle):
            req = api.RutaRequest(
                origen=api.NodoEstacion(
                    estacion="C. C. Metro Constitución de 1917 - Cetram Constitución de 1917 Anden B",
                    sistema="RTP",
                    linea="RTP-57-C",
                ),
                destino_pin=api.PinUbicacion(lat=19.29128, lon=-99.1586, nombre="INER"),
                prioridad="rapida",
            )
            res = api.calcular_ruta(req)
            self.assertIsNotNone(res["egreso_pie"])
            self.assertEqual(res["egreso_pie"]["distancia_m"], 1920)
            self.assertEqual(res["egreso_pie"]["tiempo_min"], 25.6)
            self.assertEqual(res["egreso_pie"]["geometria"], traza_simulada)
            self.assertEqual(res["camino_detallado"][-1]["traza"], traza_simulada)
            self.assertTrue(res["camino_detallado"][-1]["es_caminata"])


if __name__ == "__main__":
    unittest.main()
