"""App instalable (PWA): manifiesto, iconos y service worker.

Los datos siguen en tu ordenador: la app es solo una ventana al mismo panel, así que móvil y ordenador ven siempre
lo mismo. Instalarla como app de verdad (icono, pantalla completa) exige HTTPS en Android y en Chrome de ordenador;
con Tailscale es gratis: `tailscale serve --bg --https=443 http://127.0.0.1:8771`. En el iPhone basta
«Compartir → Añadir a pantalla de inicio».
"""

import json
import os

ICONOS = os.path.join(os.path.dirname(os.path.abspath(__file__)), "iconos")
APP = {"nombre": "Cuartel General", "corto": "Cuartel", "color": "#1f3a5f"}
TAMANOS = (180, 192, 512)


def csp(base):
    """CSP del panel con lo que necesita la PWA: manifiesto, iconos y service worker del mismo sitio."""
    return base.replace("img-src data:", "img-src data: 'self'") + "; manifest-src 'self'; worker-src 'self'"


SIN_CONEXION = """<!doctype html><html lang="es"><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>Sin conexión</title><body style="font:16px system-ui,sans-serif;padding:2rem;max-width:30rem;margin:auto;color:#333">
<h1 style="font-size:1.3rem">No llego a tu Cuartel General</h1>
<p>Comprueba que el ordenador donde está encendido sigue encendido (y Tailscale, si lo abres desde el móvil) y vuelve a intentarlo.</p>
<p><button onclick="location.reload()" style="font:inherit;padding:.5rem 1rem">Reintentar</button></p></body></html>"""

SW = """// Service worker del Cuartel General: no guarda datos (mandan tus ficheros); solo avisa si no hay conexión.
const SIN_CONEXION = %s;
self.addEventListener("install", () => self.skipWaiting());
self.addEventListener("activate", (e) => e.waitUntil(self.clients.claim()));
self.addEventListener("fetch", (e) => {
  if (e.request.mode !== "navigate") return;
  e.respondWith(fetch(e.request).catch(() => new Response(SIN_CONEXION, {headers: {"Content-Type": "text/html; charset=utf-8"}})));
});
"""


def manifiesto():
    iconos = [{"src": f"icono-{t}.png", "sizes": f"{t}x{t}", "type": "image/png", "purpose": p}
              for t in (192, 512) for p in ("any", "maskable")]
    return {"name": APP["nombre"], "short_name": APP["corto"], "lang": "es", "id": "./", "start_url": "./", "scope": "./",
            "display": "standalone", "background_color": APP["color"], "theme_color": APP["color"], "icons": iconos}


def recurso(ruta):
    """(Content-Type, cuerpo, Cache-Control) si `ruta` es un fichero de la app; si no, None. Con o sin el prefijo /cuartel."""
    if ruta.startswith("/cuartel/"):
        ruta = ruta[len("/cuartel"):]
    if ruta == "/manifest.webmanifest":
        return ("application/manifest+json", json.dumps(manifiesto(), ensure_ascii=False).encode(), "no-cache")
    if ruta == "/sw.js":
        return ("text/javascript; charset=utf-8", (SW % json.dumps(SIN_CONEXION)).encode(), "no-cache")
    for t in TAMANOS:
        if ruta == f"/icono-{t}.png":
            try:
                return ("image/png", open(os.path.join(ICONOS, f"cuartel-{t}.png"), "rb").read(), "max-age=86400")
            except OSError:
                return None
    return None
