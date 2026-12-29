"""Servidor del Cuartel General: entrega la página, la app instalable (PWA) y recibe los cambios (POST /api).

Por defecto escucha SOLO en tu ordenador (127.0.0.1): nadie de fuera llega. Para abrirlo desde el móvil, la forma
recomendada es Tailscale (`cuartel servir --tailscale`): escucha en la IP privada de Tailscale y solo atiende a tus
dispositivos. Nunca escucha en 0.0.0.0.

Contra otras webs abiertas en el mismo navegador: solo JSON, con la cabecera X-Panel (obliga a una comprobación previa
que este servidor nunca aprueba) y, si el navegador manda Origin, tiene que ser el mismo sitio.
"""

import ipaddress
import json
import os
import re
import subprocess
import sys
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlsplit

from . import pwa
from .datos import sello

PUERTO = 8771
CABECERAS = {
    "Content-Type": "text/html; charset=utf-8",
    "Cache-Control": "no-store",
    "X-Robots-Tag": "noindex, nofollow",
    "X-Content-Type-Options": "nosniff",
    "Referrer-Policy": "no-referrer",
    "Content-Security-Policy": pwa.csp("default-src 'none'; script-src 'unsafe-inline'; style-src 'unsafe-inline'; "
                                       "img-src data:; font-src data:; connect-src 'self'; base-uri 'none'; form-action 'none'; frame-ancestors 'none'"),
}
TAILNET = ipaddress.ip_network("100.64.0.0/10")
RUTAS = ("/", "/index.html", "/cuartel", "/cuartel/", "/cuartel/index.html")
RUTAS_API = ("/api", "/cuartel/api")
MAX_CUERPO = 128 * 1024


def origen_valido(origen, host):
    """Sin Origin (curl, la línea de órdenes) vale. Con Origin: el mismo sitio, localhost o tu red de Tailscale."""
    if not origen:
        return True
    nombre = urlsplit(origen).hostname or ""
    if host and nombre == (urlsplit("//" + host).hostname or ""):
        return True
    if nombre in ("localhost", "127.0.0.1") or nombre.endswith(".ts.net"):
        return True
    try:
        return ipaddress.ip_address(nombre) in TAILNET
    except ValueError:
        return False


def ip_tailscale(espera=300):
    """IPv4 de Tailscale de esta máquina; espera hasta `espera` segundos (al arrancar el ordenador puede tardar)."""
    fin = time.time() + espera
    while True:
        try:
            ip = subprocess.run(["tailscale", "ip", "-4"], capture_output=True, text=True, timeout=10).stdout.split()[0]
            if ipaddress.ip_address(ip) in TAILNET:
                return ip
        except (OSError, IndexError, ValueError, subprocess.TimeoutExpired):
            pass
        if time.time() > fin:
            sys.exit("No encuentro la IP de Tailscale. ¿Está Tailscale instalado y encendido?")
        time.sleep(10)


def servir(ws, puerto=PUERTO, ip="127.0.0.1"):
    from . import api, panel
    pagina = os.path.join(ws, "panel", "index.html")
    ip_srv = ipaddress.ip_address(ip)
    if ip_srv.is_unspecified:
        sys.exit("Por seguridad, el Cuartel no escucha en 0.0.0.0. Usa 127.0.0.1 (solo este ordenador) o --tailscale.")
    privada = ip_srv.is_private and not ip_srv.is_loopback and ip_srv not in TAILNET  # IP de tu wifi, si la pediste a propósito

    def permitido(cliente):
        c = ipaddress.ip_address(cliente)
        return c.is_loopback or c in TAILNET or (privada and c.is_private)

    class Panel(BaseHTTPRequestHandler):
        server_version = "cuartel"
        sys_version = ""

        def do_GET(self):
            if not permitido(self.client_address[0]):
                return self._error(403, "Solo desde tus dispositivos")
            ruta = self.path.split("?")[0]
            if ruta in ("/sello", "/cuartel/sello"):  # la página pregunta cada pocos segundos si hay cambios
                return self._json(200, {"sello": sello(ws)})
            r = pwa.recurso(ruta)
            if r:
                return self._fichero(*r)
            m = re.match(r"^(?:/cuartel)?/informe/([a-z0-9-]+_\d{4}-\d{2}-\d{2}\.html)$", ruta)
            if m:
                f = os.path.join(ws, "privado", "informes", m.group(1))
                if not os.path.isfile(f):
                    return self._error(404, "No existe")
                cuerpo = open(f, "rb").read()
                self.send_response(200)
                self.send_header("Content-Type", "text/html; charset=utf-8")
                self.send_header("Cache-Control", "no-store")
                self.send_header("X-Content-Type-Options", "nosniff")
                self.send_header("Content-Security-Policy", "default-src 'none'; style-src 'unsafe-inline'; script-src 'unsafe-inline'")
                self.send_header("Content-Length", str(len(cuerpo)))
                self.end_headers()
                return self.wfile.write(cuerpo)
            if ruta not in RUTAS:
                return self._error(404, "No existe")
            try:
                panel.al_dia(ws)  # si tu IA ha cambiado cuartel.json, se regenera antes
            except Exception as e:  # noqa: BLE001 — mejor la página de antes que ninguna
                sys.stderr.write(f"{time.strftime('%Y-%m-%d %H:%M:%S')} no se pudo regenerar: {type(e).__name__}: {e}\n")
            try:
                cuerpo = open(pagina, "rb").read()
            except OSError:
                return self._error(503, "El panel aún no está generado: cuartel panel")
            self.send_response(200)
            for k, v in CABECERAS.items():
                self.send_header(k, v)
            self.send_header("Content-Length", str(len(cuerpo)))
            self.end_headers()
            self.wfile.write(cuerpo)

        def do_POST(self):
            if not permitido(self.client_address[0]):
                return self._error(403, "Solo desde tus dispositivos")
            if self.path.split("?")[0] not in RUTAS_API:
                return self._error(404, "No existe")
            if self.headers.get("X-Panel") != "1" or not (self.headers.get("Content-Type") or "").startswith("application/json"):
                return self._error(400, "Petición no válida")
            if not origen_valido(self.headers.get("Origin"), self.headers.get("Host")):
                return self._error(403, "Desde otra web, no")
            try:
                largo = int(self.headers.get("Content-Length") or 0)
            except ValueError:
                largo = -1
            if not 0 < largo <= MAX_CUERPO:
                return self._error(413, "Petición demasiado grande")
            try:
                p = json.loads(self.rfile.read(largo))
                r = api.aplicar(ws, str(p.get("accion")), p.get("datos") or {}, p.get("por"))
            except (ValueError, AttributeError):
                return self._json(400, {"ok": False, "error": "Petición mal formada"})
            except api.Error as e:
                return self._json(400, {"ok": False, "error": str(e)})
            except Exception as e:  # noqa: BLE001 — que el panel diga algo y quede en el registro
                sys.stderr.write(f"{time.strftime('%Y-%m-%d %H:%M:%S')} error en /api: {type(e).__name__}: {e}\n")
                return self._json(500, {"ok": False, "error": "Algo ha fallado; mira lo que pone la ventana donde arrancaste el Cuartel"})
            sys.stderr.write(f"{time.strftime('%Y-%m-%d %H:%M:%S')} {p.get('por')}: {r['hecho']}\n")
            self._json(200, r)

        def _json(self, codigo, obj):
            cuerpo = json.dumps(obj, ensure_ascii=False).encode()
            self.send_response(codigo)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Cache-Control", "no-store")
            self.send_header("X-Content-Type-Options", "nosniff")
            self.send_header("Content-Length", str(len(cuerpo)))
            self.end_headers()
            self.wfile.write(cuerpo)

        def _fichero(self, tipo, cuerpo, cache):
            self.send_response(200)
            self.send_header("Content-Type", tipo)
            self.send_header("Cache-Control", cache)
            self.send_header("X-Content-Type-Options", "nosniff")
            self.send_header("Content-Length", str(len(cuerpo)))
            self.end_headers()
            self.wfile.write(cuerpo)

        def do_HEAD(self):
            self.send_response(405)
            self.end_headers()

        def _error(self, codigo, texto):
            cuerpo = texto.encode()
            self.send_response(codigo)
            self.send_header("Content-Type", "text/plain; charset=utf-8")
            self.send_header("Content-Length", str(len(cuerpo)))
            self.end_headers()
            self.wfile.write(cuerpo)

        def log_message(self, fmt, *args):
            pass  # sin ruido: solo se apuntan los cambios y los errores

    class Servidor(ThreadingHTTPServer):
        def handle_error(self, request, client_address):
            pass  # el navegador abre y cierra conexiones de más (precarga)

    httpd = Servidor((ip, puerto), Panel)
    url = f"http://{'localhost' if ip_srv.is_loopback else ip}:{puerto}/"
    print(f"Tu Cuartel General está en {url}  (para pararlo: Ctrl+C)", flush=True)
    return httpd, url
