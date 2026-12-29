"""Datos del Cuartel General.

Todo vive en la carpeta de tu Cuartel (la que creaste con `cuartel init`):

- `cuartel.json`: configuración (quiénes sois, cómo se llama tu IA, grupos), proyectos, tareas, plantillas, tiempos,
  etiquetas, servicios y un historial corto de cambios. Es un fichero de texto: puedes leerlo, copiarlo y llevártelo.
- `privado/`: el historial importado (Asana), la pila de deshacer, las copias de seguridad y los informes.
- `encargos.md`: lo que le encargas a tu IA desde el panel.
- `panel/index.html`: la página que se genera (no hace falta tocarla).
"""

import contextlib
import json
import os
import re
import shutil
import time
import unicodedata
from datetime import date, datetime

try:
    import fcntl
except ImportError:  # Windows
    fcntl = None
    import msvcrt

WS = os.path.abspath(os.environ.get("CUARTEL_DIR") or os.getcwd())
ESTADOS = ["propuesta", "pendiente", "en_curso", "esperando", "revision", "hecha"]  # + "descartada", que no se enseña
NOMBRE_ESTADO = {"propuesta": "Propuestas", "pendiente": "Por hacer", "en_curso": "En curso", "esperando": "Stand-by / esperando",
                 "revision": "En revisión", "hecha": "Hecho", "descartada": "Descartada"}
# Funciones que cada persona puede encender o apagar en Ajustes (todas encendidas por defecto)
MODULOS = [("tiempo", "Cronómetro y horas", "Botón de cronómetro, horas en las tareas, pestaña Tiempo y página Tiempo y carga"),
           ("dependencias", "Dependencias", "«Depende de» en las tareas, bloqueos y pestaña Dependencias"),
           ("hitos", "Hitos y repeticiones", "Marcar hitos y tareas que se repiten"),
           ("plantillas", "Plantillas", "Página Plantillas y elegir plantilla al crear un proyecto"),
           ("etiquetas", "Etiquetas y colores", "Página de etiquetas y el filtro «Ver solo»"),
           ("cartera", "Cartera de clientes", "Página Cartera de clientes"),
           ("servicios", "Servicios, precios y altas", "Catálogo de precios y «el cliente ha aceptado»"),
           ("informes", "Informes al cliente", "Botón de informe para el cliente"),
           ("encargos", "Encargos a la IA", "Encargar tareas a tu IA"),
           ("calendario", "Calendario", "Vista calendario"),
           ("archivo", "Archivo e historial", "Archivo, historial importado y rescatar proyectos"),
           ("avisos", "Avisos", "La campana")]
PALETA = {"rojo": "#d03b3b", "naranja": "#eb6834", "amarillo": "#e0a400", "lima": "#7cb342", "verde": "#1baf7a",
          "turquesa": "#14a3a3", "azul": "#2a78d6", "indigo": "#4f5bd5", "morado": "#6250d6", "magenta": "#c2418a",
          "rosa": "#e86fa8", "marron": "#8a6d4c", "gris": "#8a8a85"}
ETIQUETAS = {"Mantenimiento": "azul", "Trabajos puntuales": "naranja", "Hosting y dominio": "gris", "Proyecto web": "verde"}
CONFIG_INICIAL = {
    "negocio": "Mi negocio",
    "personas": [{"id": "yo", "nombre": "Yo"}],
    "ia": {"id": "ia", "nombre": "Mi IA"},
    "grupos": ["Clientes", "Proyectos propios", "Casa y familia"],
    "grupo_clientes": "Clientes",
}


def hoy():
    return date.today().isoformat()


def ahora():
    return datetime.now().strftime("%Y-%m-%dT%H:%M")


def slug(s):
    s = unicodedata.normalize("NFKD", str(s).lower()).encode("ascii", "ignore").decode()
    return re.sub(r"[^a-z0-9]+", "-", s).strip("-")[:48] or "p"


@contextlib.contextmanager
def bloqueo(ws=None, espera=60):
    ws = ws or WS
    os.makedirs(ws, exist_ok=True)
    fh = open(os.path.join(ws, ".cuartel.lock"), "a+")
    fin = time.time() + espera
    while True:
        try:
            if fcntl:
                fcntl.flock(fh, fcntl.LOCK_EX | fcntl.LOCK_NB)
            else:
                fh.seek(0)
                msvcrt.locking(fh.fileno(), msvcrt.LK_NBLCK, 1)
            break
        except (BlockingIOError, OSError):
            if time.time() > fin:
                fh.close()
                raise SystemExit("Ahora mismo hay otro cambio en marcha: prueba en un minuto")
            time.sleep(0.2)
    try:
        yield
    finally:
        if fcntl:
            fcntl.flock(fh, fcntl.LOCK_UN)
        else:
            fh.seek(0)
            msvcrt.locking(fh.fileno(), msvcrt.LK_UNLCK, 1)
        fh.close()


def _escribir_json(path, obj):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path + ".tmp", "w", encoding="utf-8") as fh:
        json.dump(obj, fh, ensure_ascii=False, indent=1, sort_keys=False)
        fh.write("\n")
    os.replace(path + ".tmp", path)


def sello(ws):
    """Marca de los ficheros de datos (fecha y tamaño): si cambia, la página se ha quedado vieja."""
    marcas = []
    for f in (os.path.join(ws, "cuartel.json"), os.path.join(ws, "privado", "asana.json")):
        try:
            st = os.stat(f)
            marcas.append(f"{st.st_mtime_ns:x}.{st.st_size:x}")
        except OSError:
            marcas.append("0")
    return "-".join(marcas)


class Datos:
    def __init__(self, ws=None):
        self.ws = os.path.abspath(ws or WS)
        self.sello = sello(self.ws)  # antes de leer: si cambia mientras tanto, se nota después
        self.path = os.path.join(self.ws, "cuartel.json")
        d = json.load(open(self.path, encoding="utf-8")) if os.path.isfile(self.path) else {}
        self.config = {**CONFIG_INICIAL, **(d.get("config") or {})}
        self.proyectos = d.get("proyectos", [])
        self.tarjetas = d.get("tarjetas", [])
        self.plantillas = d.get("plantillas", [])
        self.historial = d.get("historial", [])
        self.etiquetas = d.get("etiquetas") or [{"nombre": k, "color": v} for k, v in ETIQUETAS.items()]
        self.siguiente = d.get("siguiente", 1)
        self.tiempos = d.get("tiempos", [])  # cronómetro: {id, por, inicio, fin|None, proyecto, tarjeta, nota}
        self.orden = d.get("orden", {})  # orden a mano en el tablero: {proyecto: {columna: [ids]}}
        self.ajustes = d.get("ajustes", {})  # por persona: {"ana": {"modulos": {"tiempo": false}}}
        self.servicios = d.get("servicios", [])
        for s_ in self.servicios:  # que existan las etiquetas que usan los servicios
            if s_.get("etiqueta") and not any(e["nombre"] == s_["etiqueta"] for e in self.etiquetas):
                self.etiquetas.append({"nombre": s_["etiqueta"], "color": "verde"})

    # --- quién es quién ---
    @property
    def humanos(self):
        return tuple(p["id"] for p in self.config["personas"])

    @property
    def ia(self):
        return self.config["ia"]["id"]

    def quien_valido(self, v):
        """Una persona, la IA o varias juntas («ana+luis», «ana+ia»)."""
        partes = (v or "").split("+")
        validos = set(self.humanos) | {self.ia}
        return bool(v) and all(p in validos for p in partes) and len(set(partes)) == len(partes)

    def nombre(self, pid):
        for p in self.config["personas"]:
            if p["id"] == pid:
                return p["nombre"]
        return self.config["ia"]["nombre"] if pid == self.ia else pid

    def guardar(self):
        self.historial = self.historial[-400:]
        _escribir_json(self.path, {"version": 1, "config": self.config, "siguiente": self.siguiente, "proyectos": self.proyectos,
                                   "etiquetas": self.etiquetas, "plantillas": self.plantillas, "tiempos": self.tiempos,
                                   "ajustes": self.ajustes, "orden": self.orden, "servicios": self.servicios,
                                   "tarjetas": self.tarjetas, "historial": self.historial})
        self.sello = sello(self.ws)
        self._copia()

    def _copia(self):
        """Copia de seguridad diaria de cuartel.json (se guardan las últimas 30)."""
        carpeta = os.path.join(self.ws, "privado", "copias")
        destino = os.path.join(carpeta, f"cuartel_{hoy()}.json")
        if os.path.exists(destino):
            return
        os.makedirs(carpeta, exist_ok=True)
        shutil.copy2(self.path, destino)
        viejas = sorted(f for f in os.listdir(carpeta) if f.startswith("cuartel_") and f.endswith(".json"))
        for f in viejas[:-30]:
            os.remove(os.path.join(carpeta, f))

    # --- privado (historial importado) ---
    def asana(self):
        p = os.path.join(self.ws, "privado", "asana.json")
        return json.load(open(p, encoding="utf-8")) if os.path.isfile(p) else {"historial": {}, "archivo": []}

    def guardar_asana(self, obj):
        _escribir_json(os.path.join(self.ws, "privado", "asana.json"), obj)
        self.sello = sello(self.ws)

    # --- deshacer: copia de cuartel.json antes de cada cambio ---
    def _deshacer_path(self):
        return os.path.join(self.ws, "privado", "deshacer.json")

    def pila(self):
        try:
            return json.load(open(self._deshacer_path(), encoding="utf-8"))
        except (OSError, ValueError):
            return []

    def apilar(self, entrada):
        p = (self.pila() + [entrada])[-30:]
        _escribir_json(self._deshacer_path(), p)

    def desapilar(self):
        p = self.pila()
        if not p:
            raise SystemExit("No hay nada que deshacer")
        e = p.pop()
        _escribir_json(self._deshacer_path(), p)
        return e

    def corriendo(self, por):
        return next((x for x in self.tiempos if x["por"] == por and not x.get("fin")), None)

    # --- utilidades ---
    def nuevo_id(self, prefijo="c"):
        i = self.siguiente
        self.siguiente += 1
        return f"{prefijo}{i:04d}"

    def proyecto(self, pid):
        for p in self.proyectos:
            if p["id"] == pid:
                return p
        raise SystemExit(f"No existe el proyecto «{pid}»")

    def tarjeta(self, tid):
        for t in self.tarjetas:
            if t["id"] == tid:
                return t
        raise SystemExit(f"No existe la tarea «{tid}»")

    def plantilla(self, pid):
        for p in self.plantillas:
            if p["id"] == pid:
                return p
        raise SystemExit(f"No existe la plantilla «{pid}»")

    def anotar(self, texto, por, tarjeta=None, proyecto=None):
        self.historial.append({"cuando": ahora(), "por": por, "texto": texto, "tarjeta": tarjeta, "proyecto": proyecto})

    def bloqueantes(self, t):
        ids = {x["id"]: x for x in self.tarjetas}
        return [ids[d] for d in t.get("depende") or [] if d in ids and ids[d]["estado"] not in ("hecha", "descartada")]
