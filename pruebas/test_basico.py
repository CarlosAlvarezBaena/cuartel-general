"""Pruebas sin dependencias: python -m unittest discover pruebas"""

import os
import tempfile
import unittest

from cuartel import api, demo
from cuartel.datos import Datos


class Basico(unittest.TestCase):
    def setUp(self):
        self.ws = tempfile.mkdtemp()
        d = Datos(self.ws)
        d.config.update({"negocio": "Prueba", "personas": [{"id": "ana", "nombre": "Ana"}, {"id": "luis", "nombre": "Luis"}],
                         "ia": {"id": "ia", "nombre": "Robin"}})
        demo.cargar(d)
        d.guardar()

    def a(self, accion, datos, por="ana"):
        return api.aplicar(self.ws, accion, datos, por)

    def test_reglas_de_la_ia(self):
        prop = next(t for t in Datos(self.ws).tarjetas if t["estado"] == "propuesta")
        with self.assertRaises(api.Error):
            self.a("mover", {"id": prop["id"], "estado": "pendiente"}, por="ia")
        r = self.a("nueva", {"proyecto": "casa", "titulo": "Algo"}, por="ia")
        nueva = Datos(self.ws).tarjetas[-1]
        self.assertEqual(nueva["estado"], "propuesta", r)
        self.a("mover", {"id": nueva["id"], "estado": "pendiente"})
        with self.assertRaises(api.Error):
            self.a("mover", {"id": nueva["id"], "estado": "revision"}, por="ia")  # sin resumen
        self.a("mover", {"id": nueva["id"], "estado": "revision", "resumen": "Hecho"}, por="ia")
        with self.assertRaises(api.Error):
            self.a("mover", {"id": nueva["id"], "estado": "hecha"}, por="ia")
        self.a("mover", {"id": nueva["id"], "estado": "hecha"})

    def test_desconocido_y_deshacer(self):
        with self.assertRaises(api.Error):
            self.a("nueva", {"proyecto": "casa", "titulo": "x"}, por="pepe")
        n = len(Datos(self.ws).tarjetas)
        self.a("nueva", {"proyecto": "casa", "titulo": "Para deshacer"})
        self.a("deshacer", {})
        self.assertEqual(len(Datos(self.ws).tarjetas), n)

    def test_repeticion_y_borrar_demo(self):
        t = next(t for t in Datos(self.ws).tarjetas if t.get("repetir") == "mes")
        self.a("mover", {"id": t["id"], "estado": "hecha"})
        self.assertTrue(any(x.get("origen") == f"repetición de {t['id']}" for x in Datos(self.ws).tarjetas))
        d = Datos(self.ws)
        demo.borrar(d)
        d.guardar()
        self.assertEqual(Datos(self.ws).proyectos, [])
        self.assertTrue(os.path.isdir(os.path.join(self.ws, "privado", "copias")))


if __name__ == "__main__":
    unittest.main()
