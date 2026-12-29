"""Página del Cuartel General: una sola página (HTML + JS, nada de fuera) en <carpeta>/panel/index.html.

Mete en la página cuartel.json y el historial importado (privado/). Lo que depende del día (Mi semana, vencidas)
lo calcula el navegador.
"""

import json
import os
import re
from datetime import datetime

from .datos import ESTADOS, MODULOS, NOMBRE_ESTADO, PALETA, Datos, sello

PLANTILLA = os.path.join(os.path.dirname(__file__), "panel.html")


def datos_panel(d):
    priv = d.asana()
    return {"sello": d.sello, "generado": datetime.now().strftime("%Y-%m-%dT%H:%M"), "estados": ESTADOS, "nombre_estado": NOMBRE_ESTADO,
            "config": d.config, "humanos": list(d.humanos), "ia": d.config["ia"],
            "modulos": MODULOS, "ajustes": d.ajustes, "orden": d.orden, "paleta": PALETA, "etiquetas": d.etiquetas,
            "servicios": d.servicios, "proyectos": d.proyectos, "tarjetas": [t for t in d.tarjetas if t["estado"] != "descartada"],
            "descartadas": sum(t["estado"] == "descartada" for t in d.tarjetas), "plantillas": d.plantillas,
            "historial_cambios": d.historial[-150:], "tiempos": d.tiempos,
            "deshacer": ({k: v for k, v in d.pila()[-1].items() if k in ("cuando", "por", "hecho")} if d.pila() else None),
            "asana": priv.get("historial", {}), "datos_asana": priv.get("datos", {}), "archivo": priv.get("archivo", []),
            "errores": []}


def generar(d=None):
    d = d or Datos()
    js = json.dumps(datos_panel(d), ensure_ascii=False).replace("</", "<\\/")
    html = open(PLANTILLA, encoding="utf-8").read().replace("/*DATOS*/null", js)
    salida = os.path.join(d.ws, "panel", "index.html")
    os.makedirs(os.path.dirname(salida), exist_ok=True)
    with open(salida + ".tmp", "w", encoding="utf-8") as fh:
        fh.write(html)
    os.replace(salida + ".tmp", salida)
    return salida


def al_dia(ws):
    """Regenera si la página no lleva el sello de los datos de ahora (p. ej. si la IA ha tocado el fichero) o si el programa es más nuevo."""
    salida = os.path.join(ws, "panel", "index.html")
    try:
        vieja = os.path.getmtime(PLANTILLA) > os.path.getmtime(salida)
        m = re.search(r'{"sello": "([^"]*)"', open(salida, encoding="utf-8").read())
        vieja = vieja or not m or m.group(1) != sello(ws)
    except OSError:
        vieja = True
    if vieja:
        generar(Datos(ws))
