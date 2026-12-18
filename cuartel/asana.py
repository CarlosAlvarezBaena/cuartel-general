"""Importar tu Asana al Cuartel General (de una vez; volver a importarlo solo añade lo que falte).

- Necesitas un token personal de Asana: Asana → foto de perfil → Ajustes → Aplicaciones → Herramientas de
  desarrollador → «Crear token». Se usa solo para leer y no se guarda en ningún sitio.
- NO se trae ninguna nota ni descripción de tarea (mucha gente guarda contraseñas ahí): solo nombres, secciones,
  fechas, responsables y subtareas.
- Proyectos con movimiento en los últimos 12 meses → proyectos del Cuartel. Sus tareas abiertas entran como
  PROPUESTAS (tú decides cuáles siguen vivas) y lo hecho, a su historial.
- El resto → al Archivo, con su historial: se busca y se puede rescatar o convertir en plantilla.
"""

import json
import time
import urllib.error
import urllib.parse
import urllib.request
from datetime import date, timedelta

from .datos import ahora, slug

API = "https://app.asana.com/api/1.0"
TF = "name,completed,completed_at,created_at,due_on,assignee.name,memberships.section.name,num_subtasks"


def _get(token, ruta, **q):
    out = []
    q.setdefault("limit", 100)
    while True:
        url = API + ruta + "?" + urllib.parse.urlencode(q)
        for _ in range(6):
            try:
                with urllib.request.urlopen(urllib.request.Request(url, headers={"Authorization": "Bearer " + token}), timeout=60) as r:
                    d = json.load(r)
                break
            except urllib.error.HTTPError as e:
                if e.code == 429:
                    time.sleep(int(e.headers.get("Retry-After", 30)))
                    continue
                if e.code == 401:
                    raise SystemExit("Asana no acepta ese token. Crea uno nuevo y vuelve a probar.") from None
                if e.code in (403, 404):
                    return out
                raise
        data = d["data"]
        if isinstance(data, dict):
            return data
        out += data
        sig = d.get("next_page")
        if not sig:
            return out
        q["offset"] = sig["offset"]


def _seccion(t):
    m = t.get("memberships") or []
    return ((m[0].get("section") or {}).get("name") or "").strip() if m else ""


def importar(d, token, avisar=print):
    personas = {p["nombre"].split()[0].lower(): p["id"] for p in d.config["personas"]}
    priv = d.asana()
    priv.setdefault("historial", {})
    priv.setdefault("archivo", [])
    ya = {p.get("asana_gid") for p in d.proyectos} | {a.get("asana_gid") for a in priv["archivo"]}
    limite = (date.today() - timedelta(days=365)).isoformat()
    nuevos = archivados = propuestas = 0
    for w in _get(token, "/workspaces", opt_fields="name"):
        proyectos = _get(token, "/projects", workspace=w["gid"], opt_fields="name,archived,created_at")
        avisar(f"{w['name']}: {len(proyectos)} proyectos")
        for pr in proyectos:
            if pr["gid"] in ya:
                continue
            tareas = _get(token, "/tasks", project=pr["gid"], opt_fields=TF)
            for t in tareas:
                t["subtasks"] = _get(token, f"/tasks/{t['gid']}/subtasks", opt_fields="name,completed") if t.get("num_subtasks") else []
            hist = []
            for t in tareas:
                if not t["name"].strip():
                    continue
                quien = personas.get(((t.get("assignee") or {}).get("name") or "").split(" ")[0].lower())
                hist.append({"t": t["name"].strip(), "hecha": bool(t["completed"]), "cuando": (t.get("completed_at") or t["created_at"])[:10],
                             "seccion": _seccion(t), "quien": quien, "asana": pr["name"], "vence": t.get("due_on"),
                             "sub": [{"t": s["name"].strip(), "hecha": bool(s["completed"])} for s in t["subtasks"] if s["name"].strip()]})
            ultima = max([h["cuando"] for h in hist] + [pr["created_at"][:10]])
            activo = not pr.get("archived") and ultima >= limite and any(not h["hecha"] for h in hist)
            if activo:
                base = slug(pr["name"])
                pid, i = base, 2
                while any(p["id"] == pid for p in d.proyectos):
                    pid, i = f"{base}-{i}", i + 1
                d.proyectos.append({"id": pid, "nombre": pr["name"], "tipo": "propio", "grupo": d.config["grupos"][0], "servicios": "",
                                    "etiquetas": [], "asana": [pr["name"]], "asana_hist": [], "asana_gid": pr["gid"],
                                    "nota": "Importado de Asana: cámbialo de grupo en «Datos» si no va aquí.", "favorito": False,
                                    "orden": 900 + len(d.proyectos), "creado": ahora(), "por": d.ia})
                priv["historial"][pid] = hist
                for h in hist:
                    if h["hecha"]:
                        continue
                    d.tarjetas.append({"id": d.nuevo_id("c"), "proyecto": pid, "titulo": h["t"], "estado": "propuesta", "quien": h["quien"],
                                       "fecha": h["vence"], "notas": None, "sub": h["sub"], "origen": "asana",
                                       "asana": {"proyecto": pr["name"], "seccion": h["seccion"], "creada": h["cuando"], "vence": h["vence"]},
                                       "creada": ahora(), "por": d.ia})
                    propuestas += 1
                nuevos += 1
            else:
                aid = "asana-" + pr["gid"]
                priv["archivo"].append({"id": aid, "nombre": pr["name"], "asana_gid": pr["gid"], "asana": [pr["name"]],
                                        "motivo": f"Sin movimiento desde {ultima[:7]}" if not pr.get("archived") else "Archivado en Asana"})
                priv["historial"][aid] = hist
                archivados += 1
    d.guardar_asana(priv)
    d.anotar(f"Importado de Asana: {nuevos} proyectos con {propuestas} propuestas y {archivados} al archivo", d.ia)
    return f"{nuevos} proyectos nuevos ({propuestas} tareas abiertas como propuestas) y {archivados} al archivo"
