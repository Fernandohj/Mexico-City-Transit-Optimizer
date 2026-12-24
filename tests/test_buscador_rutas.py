import math
import os
import re
import tempfile
import unittest

from src.core import buscador_rutas as br
from src.core import datos_red_transporte as drt
from src.desktop import favoritos as fav


class TestBuscadorRutas(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.grafo, cls.indice = br.construir_grafo()

    def _tiene_transbordo_directo(self, nodo_a, nodo_b):
        for vecino, _, etiqueta in self.grafo.get(nodo_a, []):
            if vecino == nodo_b and etiqueta == "TRANSFER":
                return True
        return False

    def test_normalizar_quita_acentos_y_signos(self):
        self.assertEqual(br.normalizar("Pantitlán"), br.normalizar("pantitlan"))
        self.assertEqual(br.normalizar("Excélsior"), br.normalizar("Excelsior"))
        self.assertEqual(
            br.normalizar("Etiopía/Plaza de la Transparencia"),
            br.normalizar("Etiopía / Plaza de la Transparencia"),
        )

    def test_sin_aristas_duplicadas_ni_autobucles(self):
        for nodo, aristas in self.grafo.items():
            vistas = set()
            for vecino, _, etiqueta in aristas:
                self.assertNotEqual(nodo, vecino, f"Autobucle detectado en {nodo}")
                clave = (vecino, etiqueta)
                self.assertNotIn(clave, vistas, f"Arista duplicada {nodo} -> {clave}")
                vistas.add(clave)

    def test_homonimos_no_crean_teletransportaciones(self):
        # Chalco (T11) NO debe conectarse con Metro L1 Cuauhtémoc
        self.assertFalse(
            self._tiene_transbordo_directo(
                ("Cuauhtémoc", "TROLEBUS", "T11"),
                ("Cuauhtémoc", "METRO", "L1"),
            )
        )
        # Hidalgo en Azcapotzalco (T6) y Coyoacán (T1) NO deben conectarse con Centro (L2)
        self.assertFalse(
            self._tiene_transbordo_directo(
                ("Hidalgo", "TROLEBUS", "T6"),
                ("Hidalgo", "METRO", "L2"),
            )
        )
        self.assertFalse(
            self._tiene_transbordo_directo(
                ("Hidalgo", "TROLEBUS", "T1"),
                ("Hidalgo", "METRO", "L2"),
            )
        )
        # Nezahualcóyotl LB (EdoMex) vs T12 (Coyoacán)
        self.assertFalse(
            self._tiene_transbordo_directo(
                ("Nezahualcóyotl", "METRO", "LB"),
                ("Nezahualcóyotl", "TROLEBUS", "T12"),
            )
        )
        # San Felipe de Jesús T5 (GAM) vs T13 (Iztapalapa)
        self.assertFalse(
            self._tiene_transbordo_directo(
                ("San Felipe de Jesús", "TROLEBUS", "T5"),
                ("San Felipe de Jesús", "TROLEBUS", "T13"),
            )
        )
        # Zaragoza L1 vs T4/T5/T7
        for linea in ("T4", "T5", "T7"):
            self.assertFalse(
                self._tiene_transbordo_directo(
                    ("Zaragoza", "METRO", "L1"),
                    ("Zaragoza", "TROLEBUS", linea),
                )
            )

    def test_ruta_chalco_a_cuauhtemoc_no_teletransporta(self):
        ruta_rapida = br.encontrar_ruta_mas_rapida(
            self.grafo,
            self.indice,
            "Cuauhtémoc",
            "Cuauhtémoc",
            prioridad="rapida",
            nodo_origen_especifico=("Cuauhtémoc", "TROLEBUS", "T11"),
            nodo_destino_especifico=("Cuauhtémoc", "METRO", "L1"),
        )
        ruta_barata = br.encontrar_ruta_mas_rapida(
            self.grafo,
            self.indice,
            "Cuauhtémoc",
            "Cuauhtémoc",
            prioridad="barata",
            nodo_origen_especifico=("Cuauhtémoc", "TROLEBUS", "T11"),
            nodo_destino_especifico=("Cuauhtémoc", "METRO", "L1"),
        )
        self.assertIsNotNone(ruta_rapida)
        self.assertIsNotNone(ruta_barata)
        # Ambas deben viajar vía Santa Marta (más de 40 min, sin teletransportación)
        self.assertGreater(ruta_rapida["tiempo_min"], 40.0)
        self.assertEqual(ruta_barata["costo_mxn"], 18)  # $13 T11 + $5 Metro
        self.assertLessEqual(ruta_barata["costo_mxn"], ruta_rapida["costo_mxn"])
        self.assertLessEqual(ruta_rapida["tiempo_min"], ruta_barata["tiempo_min"])

    def test_transbordos_alias_reales_conectados(self):
        pares_esperados = [
            (("Garibaldi / Lagunilla", "METRO", "L8"), ("Garibaldi / Bicentenario", "METRO", "LB")),
            (("Garibaldi / Lagunilla", "METRO", "L8"), ("Garibaldi", "METROBUS", "MB7")),
            (("Merced", "METRO", "L1"), ("La Merced", "METROBUS", "MB4_Sur")),
            (("Pantitlán", "METRO", "L1"), ("CETRAM Pantitlán", "TROLEBUS", "T2")),
            (("Tasqueña", "METRO", "L2"), ("Central del Sur", "TROLEBUS", "T1")),
            (("La Villa-Basílica", "METRO", "L6"), ("La Villa", "METROBUS", "MB6")),
            (("Instituto del Petróleo", "METRO", "L5"), ("Instituto del Petróleo N", "TROLEBUS", "T1")),
            (("Zapata", "METRO", "L3"), ("Zapata 1", "TROLEBUS", "T3")),
            (("Mixcoac", "METRO", "L7"), ("Mixcoac Norte", "TROLEBUS", "T3")),
            (("Excélsior", "METROBUS", "MB7"), ("Excelsior", "TROLEBUS", "T5")),
        ]
        for a, b in pares_esperados:
            self.assertTrue(
                self._tiene_transbordo_directo(a, b),
                f"Falta transbordo esperado entre {a} y {b}",
            )

    def test_tarifas_y_transbordos_metro_y_trolebus(self):
        # Metro L1 -> Metro L3: $5 total (transbordo gratuito)
        ruta_metro = br.encontrar_ruta_mas_rapida(
            self.grafo, self.indice, "Insurgentes", "Universidad", prioridad="rapida"
        )
        self.assertEqual(ruta_metro["costo_mxn"], 5)

        # Cambio de línea dentro de Trolebús cobra nuevo pasaje ($4 + $4 = $8)
        ruta_trole = br.encontrar_ruta_mas_rapida(
            self.grafo,
            self.indice,
            "Salto del Agua",
            "Chapultepec",
            prioridad="rapida",
            nodo_origen_especifico=("Salto del Agua", "TROLEBUS", "T1"),
            nodo_destino_especifico=("Chapultepec", "TROLEBUS", "T2"),
        )
        # De hecho en el hub físico puede usar Metro L1 directamente por $5!
        self.assertIsNotNone(ruta_trole)

        # Forzando viaje puramente en Trolebús entre dos líneas (T1 -> T7 en Tasqueña/Central del Sur)
        grafo_solo_trole = {
            k: [e for e in v if e[0][1] == "TROLEBUS"]
            for k, v in self.grafo.items()
            if k[1] == "TROLEBUS"
        }
        ruta_dos_trole = br.encontrar_ruta_mas_rapida(
            grafo_solo_trole,
            {},
            "Cerro Huitzilac",
            "División del Norte",
            prioridad="rapida",
            nodo_origen_especifico=("Cerro Huitzilac", "TROLEBUS", "T1"),
            nodo_destino_especifico=("División del Norte", "TROLEBUS", "T7"),
        )
        self.assertIsNotNone(ruta_dos_trole)
        self.assertEqual(ruta_dos_trole["costo_mxn"], 8)

    def test_prioridad_barata_estricta_en_viajes_largos(self):
        # Construimos un mini grafo sintético donde la ruta barata ($4) tarda 200 min
        # y la cara ($5) tarda 5 min. En modo 'barata', SIEMPRE debe ganar $4.
        a = ("A", "TROLEBUS", "T1")
        b = ("B", "TROLEBUS", "T1")
        a_m = ("A", "METRO", "L1")
        b_m = ("B", "METRO", "L1")
        grafo_test = {
            a: [(b, 200.0, "TROLEBUS")],
            b: [(a, 200.0, "TROLEBUS")],
            a_m: [(b_m, 5.0, "METRO")],
            b_m: [(a_m, 5.0, "METRO")],
        }
        idx_test = {"a": [a, a_m], "b": [b, b_m]}

        ruta_barata = br.encontrar_ruta_mas_rapida(grafo_test, idx_test, "A", "B", prioridad="barata")
        ruta_rapida = br.encontrar_ruta_mas_rapida(grafo_test, idx_test, "A", "B", prioridad="rapida")
        self.assertEqual(ruta_barata["costo_mxn"], 4)
        self.assertEqual(ruta_barata["tiempo_min"], 200.0)
        self.assertEqual(ruta_rapida["costo_mxn"], 5)
        self.assertEqual(ruta_rapida["tiempo_min"], 5.0)

    def test_mismo_origen_y_destino_cuesta_cero(self):
        ruta = br.encontrar_ruta_mas_rapida(
            self.grafo, self.indice, "Pantitlan", "Pantitlán", prioridad="rapida"
        )
        self.assertEqual(ruta["tiempo_min"], 0.0)
        self.assertEqual(ruta["costo_mxn"], 0)

    def test_bloqueo_especifico_por_nodo(self):
        grafo_bloq, idx_bloq = br.construir_grafo(
            estaciones_cerradas=[("Hidalgo", "TROLEBUS", "T6")]
        )
        self.assertNotIn(("Hidalgo", "TROLEBUS", "T6"), grafo_bloq)
        # Metro L2 Hidalgo debe seguir abierto
        self.assertIn(("Hidalgo", "METRO", "L2"), grafo_bloq)
        ruta = br.encontrar_ruta_mas_rapida(
            grafo_bloq,
            idx_bloq,
            "Hidalgo",
            "Zócalo/Tenochtitlan",
            nodo_origen_especifico=("Hidalgo", "METRO", "L2"),
            nodo_destino_especifico=("Zócalo/Tenochtitlan", "METRO", "L2"),
        )
        self.assertIsNotNone(ruta)
        self.assertEqual(ruta["costo_mxn"], 5)

    def test_cobertura_total_de_coordenadas_y_colores(self):
        hex_re = re.compile(r"^#[0-9A-Fa-f]{6}$")
        todos_sistemas = (
            drt.metro_lines,
            drt.metrobus_lines,
            drt.trolebus_lines,
            drt.cablebus_lines,
            drt.tren_ligero_lines,
            drt.suburbano_lines,
            drt.interurbano_lines,
            drt.pumabus_lines,
            drt.rtp_lines,
        )
        for lineas_dict in todos_sistemas:
            for linea, estaciones in lineas_dict.items():
                color = drt.obtener_color_linea(linea)
                self.assertRegex(color, hex_re, f"Color inválido para línea {linea}: {color}")
                for est in estaciones:
                    coord = drt.obtener_coordenada(linea, est)
                    self.assertIsNotNone(coord, f"Falta coordenada para {linea}:{est}")
                    lat, lon = coord
                    self.assertTrue(
                        19.10 <= lat <= 19.72 and -99.75 <= lon <= -98.85,
                        f"Coordenada fuera de la región Valle de México/Toluca para {linea}:{est}: {coord}",
                    )

    def test_transbordos_son_fisicamente_cercanos(self):
        def haversine_km(a, b):
            r = 6371.0
            p1, p2 = math.radians(a[0]), math.radians(b[0])
            dp, dl = math.radians(b[0] - a[0]), math.radians(b[1] - a[1])
            x = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
            return 2 * r * math.asin(math.sqrt(x))

        for u, aristas in self.grafo.items():
            cu = drt.obtener_coordenada(u[2], u[0])
            for v, _, etiqueta in aristas:
                if etiqueta != "TRANSFER":
                    continue
                cv = drt.obtener_coordenada(v[2], v[0])
                dist = haversine_km(cu, cv)
                self.assertLessEqual(
                    dist,
                    1.6,
                    f"Transbordo demasiado lejano ({dist:.2f} km): {u} <-> {v}",
                )

    def test_tiempo_transbordo_dinamico_por_caminata(self):
        # La Raza (Túnel de la Ciencia) tiene una caminata mucho más larga que Balderas
        t_balderas, m_balderas = br.calcular_tiempo_transbordo(
            ("Balderas", "METRO", "L1"), ("Balderas", "METRO", "L3")
        )
        t_laraza, m_laraza = br.calcular_tiempo_transbordo(
            ("La Raza", "METRO", "L3"), ("La Raza", "METRO", "L5")
        )
        self.assertIsNotNone(m_balderas)
        self.assertIsNotNone(m_laraza)
        self.assertGreater(m_laraza, m_balderas)
        self.assertGreater(t_laraza, t_balderas)

    def test_tiempo_tramo_dinamico_proporcional_a_distancia(self):
        # Apatlaco -> Tepalcates en T9 son ~5.9 km; debe tardar mucho más que un tramo corto
        t_largo, d_largo = br.calcular_tiempo_tramo(
            ("Apatlaco", "TROLEBUS", "T9"),
            ("Tepalcates", "TROLEBUS", "T9"),
            "TROLEBUS",
            3.0,
        )
        t_corto, d_corto = br.calcular_tiempo_tramo(
            ("Allende", "METRO", "L2"),
            ("Bellas Artes", "METRO", "L2"),
            "METRO",
            2.0,
        )
        self.assertGreater(d_largo, 5.0)
        self.assertGreater(t_largo, 15.0)
        self.assertLess(t_corto, 5.0)

    def test_bloqueo_por_rango_inclusivo_y_orden_inverso(self):
        # Bloquear L1 de Balderas a Observatorio (en orden inverso)
        estaciones = br.obtener_estaciones_en_rango("METRO", "L1", "Balderas", "Observatorio", incluir_extremos=True)
        self.assertEqual(estaciones[0], "Observatorio")
        self.assertEqual(estaciones[-1], "Balderas")
        self.assertEqual(len(estaciones), 8)

        g_rango, idx_rango = br.construir_grafo(
            rangos_cerrados=[("METRO", "L1", "Observatorio", "Balderas", True)]
        )
        # Todas las de L1 en ese rango quedan cerradas
        for est in estaciones:
            self.assertNotIn((est, "METRO", "L1"), g_rango)
        # Pero Balderas L3 y Salto del Agua L1 siguen abiertas
        self.assertIn(("Balderas", "METRO", "L3"), g_rango)
        self.assertIn(("Salto del Agua", "METRO", "L1"), g_rango)

        # Debe encontrar ruta alterna de Tacubaya (L9) a Pantitlán rodeando el corte de L1
        ruta = br.encontrar_ruta_mas_rapida(
            g_rango,
            idx_rango,
            "Tacubaya",
            "Pantitlán",
            nodo_origen_especifico=("Tacubaya", "METRO", "L9"),
            nodo_destino_especifico=("Pantitlán", "METRO", "L1"),
        )
        self.assertIsNotNone(ruta)
        self.assertGreater(ruta["distancia_total_km"], 10.0)
        # Ningún nodo de la ruta debe usar L1 en el tramo cerrado
        cerrados_l1 = {(e, "METRO", "L1") for e in estaciones}
        for nodo in ruta["camino_completo"]:
            self.assertNotIn(nodo, cerrados_l1)

    def test_bloqueo_por_rango_sin_extremos_deja_terminales_abiertas(self):
        g_rango, idx_rango = br.construir_grafo(
            rangos_cerrados=[("METRO", "L1", "Observatorio", "Salto del Agua", False)]
        )
        # Extremos permanecen abiertos en L1, intermedias cerradas
        self.assertIn(("Observatorio", "METRO", "L1"), g_rango)
        self.assertIn(("Salto del Agua", "METRO", "L1"), g_rango)
        self.assertNotIn(("Insurgentes", "METRO", "L1"), g_rango)
        self.assertNotIn(("Balderas", "METRO", "L1"), g_rango)

        # L1 sigue operando entre Pantitlán y Salto del Agua
        ruta = br.encontrar_ruta_mas_rapida(
            g_rango,
            idx_rango,
            "Pantitlán",
            "Salto del Agua",
            nodo_origen_especifico=("Pantitlán", "METRO", "L1"),
            nodo_destino_especifico=("Salto del Agua", "METRO", "L1"),
        )
        self.assertIsNotNone(ruta)
        self.assertEqual(len(ruta["segmentos"]), 1)
        self.assertEqual(ruta["segmentos"][0]["linea"], "L1")

    def test_cablebus_conectividad_y_tarifa(self):
        # CB1 Cuautepec -> Metro L3 Universidad ($7 Cablebús + $5 Metro = $12)
        ruta_cb1 = br.encontrar_ruta_mas_rapida(
            self.grafo,
            self.indice,
            "Cuautepec",
            "Universidad",
            prioridad="rapida",
            nodo_origen_especifico=("Cuautepec", "CABLEBUS", "CB1"),
            nodo_destino_especifico=("Universidad", "METRO", "L3"),
        )
        self.assertIsNotNone(ruta_cb1)
        self.assertEqual(ruta_cb1["costo_mxn"], 12)

        # CB1 ramal Tlalpexco -> Cuautepec (transbordo gratuito en Campos Revolución = $7)
        ruta_ramal = br.encontrar_ruta_mas_rapida(
            self.grafo,
            self.indice,
            "Tlalpexco",
            "Cuautepec",
            nodo_origen_especifico=("Tlalpexco", "CABLEBUS", "CB1_Tlalpexco"),
            nodo_destino_especifico=("Cuautepec", "CABLEBUS", "CB1"),
        )
        self.assertIsNotNone(ruta_ramal)
        self.assertEqual(ruta_ramal["costo_mxn"], 7)

        # CB3 Vasco de Quiroga -> Metro L7 Auditorio (vía Los Pinos / Constituyentes <-> Constituyentes)
        ruta_cb3 = br.encontrar_ruta_mas_rapida(
            self.grafo,
            self.indice,
            "Vasco de Quiroga",
            "Auditorio",
            nodo_origen_especifico=("Vasco de Quiroga", "CABLEBUS", "CB3"),
            nodo_destino_especifico=("Auditorio", "METRO", "L7"),
        )
        self.assertIsNotNone(ruta_cb3)
        self.assertEqual(ruta_cb3["costo_mxn"], 12)

        # CB2 conecta Constitución de 1917 (L8) con Santa Marta (LA)
        self.assertTrue(
            self._tiene_transbordo_directo(
                ("Constitución de 1917", "CABLEBUS", "CB2"),
                ("Constitución de 1917", "METRO", "L8"),
            )
        )
        self.assertTrue(
            self._tiene_transbordo_directo(
                ("Santa Marta", "CABLEBUS", "CB2"),
                ("Santa Marta", "METRO", "LA"),
            )
        )

    def test_tren_ligero_suburbano_interurbano_y_pumabus(self):
        # 1) Tren Ligero: Xochimilco -> Metro L2 Ermita ($3 TL + $5 Metro = $8)
        ruta_tl = br.encontrar_ruta_mas_rapida(
            self.grafo,
            self.indice,
            "Xochimilco",
            "Ermita",
            prioridad="rapida",
            nodo_origen_especifico=("Xochimilco", "TREN_LIGERO", "TL1"),
            nodo_destino_especifico=("Ermita", "METRO", "L2"),
        )
        self.assertIsNotNone(ruta_tl)
        self.assertEqual(ruta_tl["costo_mxn"], 8)

        # 2) Tren Suburbano: tarifa oficial por distancia (corto <=12.89 km: $11.50, medio <=25.59 km: $26.50)
        self.assertTrue(
            self._tiene_transbordo_directo(
                ("Fortuna", "SUBURBANO", "SUB1"),
                ("Ferrería/Arena Ciudad de México", "METRO", "L6"),
            )
        )
        ruta_sub_corto = br.encontrar_ruta_mas_rapida(
            self.grafo,
            self.indice,
            "Buenavista",
            "Tlalnepantla",
            prioridad="rapida",
            nodo_origen_especifico=("Buenavista", "SUBURBANO", "SUB1"),
            nodo_destino_especifico=("Tlalnepantla", "SUBURBANO", "SUB1"),
        )
        self.assertIsNotNone(ruta_sub_corto)
        self.assertEqual(ruta_sub_corto["costo_mxn"], 11.5)

        ruta_sub_medio = br.encontrar_ruta_mas_rapida(
            self.grafo,
            self.indice,
            "Cuautitlán",
            "Buenavista",
            prioridad="rapida",
            nodo_origen_especifico=("Cuautitlán", "SUBURBANO", "SUB1"),
            nodo_destino_especifico=("Buenavista", "SUBURBANO", "SUB1"),
        )
        self.assertIsNotNone(ruta_sub_medio)
        self.assertEqual(ruta_sub_medio["costo_mxn"], 26.5)

        ruta_sub_norte_corto = br.encontrar_ruta_mas_rapida(
            self.grafo,
            self.indice,
            "Lechería",
            "Cuautitlán",
            prioridad="rapida",
            nodo_origen_especifico=("Lechería", "SUBURBANO", "SUB1"),
            nodo_destino_especifico=("Cuautitlán", "SUBURBANO", "SUB1"),
        )
        self.assertIsNotNone(ruta_sub_norte_corto)
        self.assertEqual(ruta_sub_norte_corto["costo_mxn"], 11.5)
        self.assertEqual(br.calcular_tarifa_suburbano_por_km(30.0)[0], 40.0)

        # 3) Tren Interurbano "El Insurgente": Santa Fe -> Zinacantepec ($60)
        ruta_ins = br.encontrar_ruta_mas_rapida(
            self.grafo,
            self.indice,
            "Santa Fe",
            "Zinacantepec",
            prioridad="rapida",
            nodo_origen_especifico=("Santa Fe", "INTERURBANO", "INS1"),
            nodo_destino_especifico=("Zinacantepec", "INTERURBANO", "INS1"),
        )
        self.assertIsNotNone(ruta_ins)
        self.assertEqual(ruta_ins["costo_mxn"], 60)

        # 4) Pumabús (gratis $0): viaje interno en CU cuesta $0 y salida a Metro Copilco cuesta <= $5
        ruta_puma_interna = br.encontrar_ruta_mas_rapida(
            self.grafo,
            self.indice,
            "Facultad de Derecho",
            "Zona Cultural",
            prioridad="barata",
            nodo_origen_especifico=("Facultad de Derecho", "PUMABUS", "PB1"),
            nodo_destino_especifico=("Zona Cultural", "PUMABUS", "PB3"),
        )
        self.assertIsNotNone(ruta_puma_interna)
        self.assertEqual(ruta_puma_interna["costo_mxn"], 0)

        ruta_puma_barata = br.encontrar_ruta_mas_rapida(
            self.grafo,
            self.indice,
            "Facultad de Derecho",
            "Copilco",
            prioridad="barata",
            nodo_origen_especifico=("Facultad de Derecho", "PUMABUS", "PB1"),
            nodo_destino_especifico=("Copilco", "METRO", "L3"),
        )
        self.assertIsNotNone(ruta_puma_barata)
        self.assertEqual(ruta_puma_barata["costo_mxn"], 4)  # $0 Pumabús + $4 Trolebús T7!

        # 5) Homónimos separados: PB8 Centro Médico y SUB1 Fortuna no teletransportan
        self.assertFalse(
            self._tiene_transbordo_directo(
                ("Centro Médico", "PUMABUS", "PB8"),
                ("Centro Médico", "METRO", "L3"),
            )
        )
        self.assertFalse(
            self._tiene_transbordo_directo(
                ("Fortuna", "SUBURBANO", "SUB1"),
                ("Fortuna", "TROLEBUS", "T5"),
            )
        )

    def test_favoritos_crud_persistente(self):
        with tempfile.TemporaryDirectory() as tmp:
            ruta_tmp = os.path.join(tmp, "favoritos.json")
            self.assertEqual(fav.cargar_favoritos(ruta_tmp), [])

            lista = fav.agregar_favorito(
                "Casa → Escuela",
                "METRO", "L1", "Observatorio",
                "METRO", "L3", "Universidad",
                "Rápida",
                ruta_archivo=ruta_tmp,
            )
            self.assertEqual(len(lista), 1)
            self.assertEqual(fav.cargar_favoritos(ruta_tmp)[0]["nombre"], "Casa → Escuela")

            # Actualizar mismo nombre no duplica
            lista2 = fav.agregar_favorito(
                "Casa → Escuela",
                "METRO", "L1", "Observatorio",
                "METRO", "L3", "Copilco",
                "Barata",
                ruta_archivo=ruta_tmp,
            )
            self.assertEqual(len(lista2), 1)
            self.assertEqual(lista2[0]["destino_estacion"], "Copilco")

            lista3 = fav.eliminar_favorito("Casa → Escuela", ruta_archivo=ruta_tmp)
            self.assertEqual(lista3, [])

    def test_preferencias_excluir_sistemas_y_caminata_maxima(self):
        # Excluir Trolebús y Metrobús deja el grafo sin nodos de esos sistemas
        g_metro, _ = br.construir_grafo(sistemas_excluidos={"TROLEBUS", "METROBUS", "CABLEBUS"})
        for _, sis, _ in g_metro:
            self.assertNotIn(sis, ("TROLEBUS", "METROBUS", "CABLEBUS"))

        # Limitar caminata de transbordo a 350 m debe omitir La Raza L3 <-> L5 (~407 m)
        # pero mantener transbordos cortos como Balderas L1 <-> L3
        g_corto, _ = br.construir_grafo(max_caminata_transbordo_m=350)
        vecinos_laraza = [v for v, _, et in g_corto[("La Raza", "METRO", "L3")] if et == "TRANSFER"]
        self.assertNotIn(("La Raza", "METRO", "L5"), vecinos_laraza)

        vecinos_balderas = [v for v, _, et in g_corto[("Balderas", "METRO", "L1")] if et == "TRANSFER"]
        self.assertIn(("Balderas", "METRO", "L3"), vecinos_balderas)

    def test_lugares_interes_y_formato_whatsapp(self):
        self.assertGreaterEqual(len(drt.lugares_interes), 30)
        for poi in drt.lugares_interes:
            nodo = (poi["estacion"], poi["sistema"], poi["linea"])
            self.assertIn(nodo, self.grafo, f"POI apunta a estación inexistente: {poi}")

        ruta = br.encontrar_ruta_mas_rapida(
            self.grafo, self.indice, "Observatorio", "Universidad", prioridad="rapida"
        )
        texto = br.formatear_ruta_whatsapp(ruta, "Observatorio", "Universidad")
        self.assertIn("*Ruta CDMX*", texto)
        self.assertIn("Observatorio", texto)
        self.assertIn("Universidad", texto)
        self.assertIn("MXN", texto)
        self.assertIn("MI Router CDMX", texto)

    def test_estaciones_cercanas_y_ruta_con_pines(self):
        # Pin cerca de Metro Copilco
        cercanas = br.encontrar_estaciones_cercanas(self.grafo, 19.3358, -99.1775, max_candidatos=5)
        self.assertGreaterEqual(len(cercanas), 3)
        nombres_cercanas = [n[0] for n, _, _ in cercanas]
        self.assertIn("Copilco", nombres_cercanas)

        # Pin -> Estación
        ruta_pe = br.encontrar_ruta_con_pines(
            self.grafo,
            self.indice,
            destino_nombre="Bellas Artes",
            nodo_destino_especifico=("Bellas Artes", "METRO", "L2"),
            origen_pin={"lat": 19.3358, "lon": -99.1775, "nombre": "Casa"},
            prioridad="rapida",
        )
        self.assertIsNotNone(ruta_pe)
        self.assertIsNotNone(ruta_pe["acceso_pie"])
        self.assertIsNone(ruta_pe["egreso_pie"])
        self.assertEqual(ruta_pe["acceso_pie"]["desde"], "Casa")
        self.assertGreater(ruta_pe["acceso_pie"]["distancia_m"], 0)
        wsp_pe = br.formatear_ruta_whatsapp(ruta_pe, "Casa", "Bellas Artes")
        self.assertIn("Inicio a pie", wsp_pe)

        # Pin -> Pin lejano (Copilco -> Ángel de la Independencia)
        ruta_pp = br.encontrar_ruta_con_pines(
            self.grafo,
            self.indice,
            origen_pin={"lat": 19.3358, "lon": -99.1775, "nombre": "Casa"},
            destino_pin={"lat": 19.4270, "lon": -99.1677, "nombre": "Trabajo"},
            prioridad="rapida",
        )
        self.assertIsNotNone(ruta_pp)
        self.assertFalse(ruta_pp["es_caminata_directa"])
        self.assertIsNotNone(ruta_pp["acceso_pie"])
        self.assertIsNotNone(ruta_pp["egreso_pie"])
        self.assertGreater(len(ruta_pp["segmentos"]), 0)
        wsp_pp = br.formatear_ruta_whatsapp(ruta_pp, "Casa", "Trabajo")
        self.assertIn("Tramo final a pie", wsp_pp)

        # Pin -> Pin cercano (~250 m): debe recomendar caminata directa ($0)
        ruta_cerca = br.encontrar_ruta_con_pines(
            self.grafo,
            self.indice,
            origen_pin={"lat": 19.3358, "lon": -99.1775, "nombre": "Casa"},
            destino_pin={"lat": 19.3375, "lon": -99.1765, "nombre": "Tienda"},
            prioridad="rapida",
        )
        self.assertIsNotNone(ruta_cerca)
        self.assertTrue(ruta_cerca["es_caminata_directa"])
        self.assertEqual(ruta_cerca["costo_mxn"], 0)
        self.assertIn("Caminata directa", br.formatear_ruta_whatsapp(ruta_cerca, "Casa", "Tienda"))

    def test_rtp_dirigido_spatial_grid_y_equivalencia_astar_dijkstra(self):
        # 1) 114 rutas RTP cargadas y con aristas dirigidas reales
        self.assertEqual(len(drt.rtp_lines), 114)
        aristas_rtp = {
            (u, v)
            for u, vecs in self.grafo.items()
            if u[1] == "RTP"
            for v, _, et in vecs
            if et == "RTP"
        }
        self.assertGreater(len(aristas_rtp), 8000)
        unidireccionales = sum(1 for (u, v) in aristas_rtp if (v, u) not in aristas_rtp)
        self.assertGreater(unidireccionales, 5000, "Las rutas RTP deben conservar aristas dirigidas")

        # 2) Spatial Grid conecta RTP con sistemas troncales (ej. Metro/Metrobús)
        transfers_rtp_troncal = sum(
            1
            for u, vecs in self.grafo.items()
            if u[1] == "RTP"
            for v, _, et in vecs
            if et == "TRANSFER" and v[1] != "RTP"
        )
        self.assertGreater(transfers_rtp_troncal, 500)

        # 3) Equivalencia exacta A* == Dijkstra en rutas largas + menos nodos explorados
        pares = [
            ("Cuatro Caminos", "Xochimilco", "rapida"),
            ("Indios Verdes", "Universidad", "rapida"),
            ("Observatorio", "Pantitlán", "equilibrada"),
        ]
        for orig, dest, prio in pares:
            r_astar = br.encontrar_ruta_mas_rapida(self.grafo, self.indice, orig, dest, prioridad=prio, algoritmo="astar")
            r_dijk = br.encontrar_ruta_mas_rapida(self.grafo, self.indice, orig, dest, prioridad=prio, algoritmo="dijkstra")
            self.assertIsNotNone(r_astar)
            self.assertIsNotNone(r_dijk)
            self.assertEqual(r_astar["algoritmo_usado"], "astar")
            self.assertEqual(r_dijk["algoritmo_usado"], "dijkstra")
            self.assertAlmostEqual(r_astar["tiempo_min"], r_dijk["tiempo_min"], places=1)
            self.assertAlmostEqual(r_astar["costo_mxn"], r_dijk["costo_mxn"], places=2)
            self.assertLess(r_astar["nodos_explorados"], r_dijk["nodos_explorados"])

    def test_alternativa_ecobici_directa_y_disponibilidad_real(self):
        # Cicloestaciones simuladas (Roma Norte -> Polanco, ~2.4 km)
        mock_docks = [
            {"id": "101", "nombre": "CE-101 Cibeles", "lat": 19.4198, "lon": -99.1665, "capacidad": 25, "bicis_disponibles": 0, "puertos_libres": 25, "activa": True},
            {"id": "102", "nombre": "CE-102 Roma Norte", "lat": 19.4202, "lon": -99.1670, "capacidad": 25, "bicis_disponibles": 9, "puertos_libres": 16, "activa": True},
            {"id": "201", "nombre": "CE-201 Masaryk", "lat": 19.4325, "lon": -99.1905, "capacidad": 20, "bicis_disponibles": 20, "puertos_libres": 0, "activa": True},
            {"id": "202", "nombre": "CE-202 Polanco", "lat": 19.4330, "lon": -99.1895, "capacidad": 20, "bicis_disponibles": 8, "puertos_libres": 12, "activa": True},
        ]
        ruta_base = br.encontrar_ruta_con_pines(
            self.grafo,
            self.indice,
            origen_pin={"lat": 19.4200, "lon": -99.1668, "nombre": "Roma"},
            destino_pin={"lat": 19.4328, "lon": -99.1898, "nombre": "Polanco"},
            prioridad="rapida",
        )
        mejor = br.evaluar_alternativa_ecobici(
            ruta_base=ruta_base,
            origen_coord=[19.4200, -99.1668],
            destino_coord=[19.4328, -99.1898],
            origen_lbl="Roma",
            destino_lbl="Polanco",
            cicloestaciones=mock_docks,
            prioridad="rapida",
        )
        self.assertTrue(mejor.get("usa_ecobici"))
        self.assertEqual(mejor["costo_mxn"], 0)
        seg = mejor["segmentos"][0]
        self.assertEqual(seg["sistema"], "ECOBICI")
        # Debe ignorar CE-101 (0 bicis) y CE-201 (0 puertos libres) y elegir CE-102 -> CE-202
        self.assertEqual(seg["estaciones"], ["CE-102 Roma Norte", "CE-202 Polanco"])
        self.assertIn("9 bicis libres", seg["detalle_tarifa"])
        self.assertIn("12 puertos libres", seg["detalle_tarifa"])

    def test_rtp_un_solo_camion_y_caminata_sin_tramos_fantasma(self):
        # Caso real: Constitución de 1917 (RTP-57-C) -> Zona de Hospitales (pin)
        # Debe resolver con 1 solo camión RTP-57-C hasta Renato Leduc + caminata ($2 MXN),
        # sin transbordos redundantes ni tramos fantasma de 0 estaciones.
        origen_nodo = (
            "C. C. Metro Constitución de 1917 - Cetram Constitución de 1917 Anden B",
            "RTP",
            "RTP-57-C",
        )
        ruta = br.encontrar_ruta_con_pines(
            self.grafo,
            self.indice,
            origen_nombre=origen_nodo[0],
            nodo_origen_especifico=origen_nodo,
            destino_pin={"lat": 19.29128, "lon": -99.1586, "nombre": "Hospitales"},
            prioridad="rapida",
        )
        self.assertIsNotNone(ruta)
        self.assertEqual(len(ruta["segmentos"]), 1)
        self.assertEqual(ruta["segmentos"][0]["linea"], "RTP-57-C")
        self.assertEqual(ruta["costo_mxn"], 2)
        self.assertIsNotNone(ruta["egreso_pie"])
        for seg in ruta["segmentos"]:
            self.assertGreaterEqual(len(seg["estaciones"]), 2, "No debe haber tramos fantasma de 0 estaciones")

    def test_limpieza_universal_tramos_fantasma_y_tarifa_sin_cobro_doble(self):
        # 1) Tramo fantasma final (estación -> estación): RTP-141 -> Metro L12 Tláhuac
        # El camión ya deja a unos metros de Tláhuac; no debe cobrar $5 del Metro sin abordarlo.
        origen_141 = (drt.rutas_dirigidas_rtp["RTP-141"]["ida"][0], "RTP", "RTP-141")
        ruta_141 = br.encontrar_ruta_mas_rapida(
            self.grafo,
            self.indice,
            origen_141[0],
            "Tláhuac",
            prioridad="rapida",
            nodo_origen_especifico=origen_141,
            nodo_destino_especifico=("Tláhuac", "METRO", "L12"),
        )
        self.assertIsNotNone(ruta_141)
        self.assertEqual(ruta_141["costo_mxn"], 2)
        self.assertIsNotNone(ruta_141["egreso_pie"])
        for seg in ruta_141["segmentos"]:
            self.assertGreaterEqual(len(seg["estaciones"]), 2)

        # 2) Tramo fantasma intermedio (pin -> pin): Cuajimalpa -> Polanco (equilibrada)
        ruta_cp = br.encontrar_ruta_con_pines(
            self.grafo,
            self.indice,
            origen_pin={"lat": 19.357, "lon": -99.299, "nombre": "Cuajimalpa"},
            destino_pin={"lat": 19.433, "lon": -99.190, "nombre": "Polanco"},
            prioridad="equilibrada",
        )
        self.assertIsNotNone(ruta_cp)
        for seg in ruta_cp["segmentos"]:
            self.assertGreaterEqual(len(seg["estaciones"]), 2)

    def test_nochebus_horario_local_cdmx(self):
        from unittest.mock import patch

        # En horario diurno (05:00-23:59 CDMX) no se generan transbordos hacia/desde Nochebús
        with patch.object(br, "_es_horario_nochebus_cdmx", return_value=False):
            g_dia, _ = br.construir_grafo()
            transfers_noche_dia = sum(
                1
                for u, vecs in g_dia.items()
                for v, _, et in vecs
                if et == "TRANSFER"
                and (br._es_linea_nochebus(u[2]) or br._es_linea_nochebus(v[2]))
            )
            self.assertEqual(transfers_noche_dia, 0)
            cercanas_dia = br.encontrar_estaciones_cercanas(g_dia, 19.346, -99.064, max_candidatos=15)
            self.assertTrue(all(not br._es_linea_nochebus(n[2]) for n, _, _ in cercanas_dia))

        # En horario nocturno (00:00-04:59 CDMX) Nochebús sí se conecta con espera realista (>= 25 min)
        with patch.object(br, "_es_horario_nochebus_cdmx", return_value=True):
            g_noche, _ = br.construir_grafo()
            tiempos_noche = [
                t
                for _, vecs in g_noche.items()
                for v, t, et in vecs
                if et == "TRANSFER" and br._es_linea_nochebus(v[2])
            ]
            self.assertGreater(len(tiempos_noche), 10)
            self.assertGreaterEqual(min(tiempos_noche), br.NOCHEBUS_WAIT_MIN)

        # Restaurar caché acorde a la hora actual
        br.construir_grafo()

    def test_penalizacion_caminata_equilibrada_y_evitar_caminatas_largas(self):
        orig_pin = {"lat": 19.346, "lon": -99.064, "nombre": "Consti"}
        dest_pin = {"lat": 19.29128, "lon": -99.1586, "nombre": "INER"}

        r_eq = br.encontrar_ruta_con_pines(
            self.grafo, self.indice, origen_pin=orig_pin, destino_pin=dest_pin, prioridad="equilibrada"
        )
        self.assertIsNotNone(r_eq)
        # Equilibrada prefiere bajar en Renato Leduc (RTP-57-C, $2) en vez de caminar ~1.6 km desde Viaducto Tlalpan
        self.assertEqual(r_eq["segmentos"][0]["linea"], "RTP-57-C")
        self.assertEqual(r_eq["costo_mxn"], 2)
        self.assertLess(r_eq["egreso_pie"]["distancia_m"], 900)

        # Con evitar_caminatas_largas=True acerca todavía más al pin destino (< 300 m)
        r_corta = br.encontrar_ruta_con_pines(
            self.grafo,
            self.indice,
            origen_pin=orig_pin,
            destino_pin=dest_pin,
            prioridad="equilibrada",
            evitar_caminatas_largas=True,
        )
        self.assertIsNotNone(r_corta)
        self.assertLess(r_corta["egreso_pie"]["distancia_m"], 300)


if __name__ == "__main__":
    unittest.main()
