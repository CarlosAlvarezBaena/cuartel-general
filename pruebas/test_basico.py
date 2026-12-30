"""Pruebas sin dependencias: python -m unittest discover pruebas"""

import json
import os
import tempfile
import unittest

from cuartel import api, cli, demo, panel
from cuartel.datos import Datos, sello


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

    def test_permisos(self):
        ws = tempfile.mkdtemp()
        self.assertTrue(cli._permisos(ws))
        ruta = os.path.join(ws, ".claude", "settings.json")
        with open(ruta, encoding="utf-8") as fh:
            reglas = json.load(fh)["permissions"]["allow"]
        self.assertIn("PowerShell(cuartel nueva *)", reglas)
        self.assertIn("Bash(cuartel semana)", reglas)
        for no in ("borrar-demo", "importar-asana", "servir", "--por", "cuartel *"):
            self.assertFalse([r for r in reglas if no in r], no)
        with open(ruta, "w", encoding="utf-8") as fh:
            fh.write("{}")
        self.assertFalse(cli._permisos(ws))  # el que ya existe se respeta
        with open(ruta, encoding="utf-8") as fh:
            self.assertEqual(fh.read(), "{}")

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

    def test_la_pagina_se_pone_al_dia(self):
        pagina = os.path.join(self.ws, "panel", "index.html")
        panel.al_dia(self.ws)
        self.assertIn(sello(self.ws), open(pagina, encoding="utf-8").read())
        antes = os.stat(pagina).st_mtime_ns
        panel.al_dia(self.ws)
        self.assertEqual(os.stat(pagina).st_mtime_ns, antes)  # sin cambios, no se rehace
        viejo = sello(self.ws)
        self.a("nueva", {"proyecto": "casa", "titulo": "Recién apuntada"}, por="ia")
        self.assertNotEqual(sello(self.ws), viejo)
        self.assertIn(sello(self.ws), open(pagina, encoding="utf-8").read())
        d = Datos(self.ws)  # un cambio que no regenera la página
        d.tarjetas[-1]["titulo"] = "Cambiada a mano"
        d.guardar()
        panel.al_dia(self.ws)
        self.assertIn("Cambiada a mano", open(pagina, encoding="utf-8").read())


if __name__ == "__main__":
    unittest.main()
