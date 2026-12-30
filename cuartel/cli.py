"""Órdenes del Cuartel General. Las usas tú y, sobre todo, tu IA (Claude Code, Codex, Gemini CLI…).

    cuartel init                      crea tu Cuartel en esta carpeta (con datos de ejemplo)
    cuartel servir                    abre el panel en tu navegador (http://localhost:8771)
    cuartel estado                    resumen: proyectos, propuestas, en revisión, preguntas
    cuartel semana                    lo que hay esta semana y lo vencido
    cuartel ver ID                    una tarea con todo (descripción, subtareas, comentarios)
    cuartel nueva PROYECTO "título"   tarea nueva (si la crea la IA, entra como propuesta)
    cuartel mover ID ESTADO           propuesta | pendiente | en_curso | esperando | revision | hecha | descartada
    cuartel terminar ID -m "resumen"  la IA ha terminado: pasa a revisión con su resumen
    cuartel preguntar ID "pregunta"   la IA necesita una respuesta para seguir
    cuartel comentar ID "texto"
    cuartel encargos                  lo que te han encargado desde el panel (para la IA)
    cuartel pendiente                 cambios pedidos, preguntas sin contestar y comentarios nuevos (para la IA)
    cuartel proyectos                 lista de proyectos con su ID
    cuartel importar-asana            trae tu Asana (te pide un token)
    cuartel borrar-demo               quita los datos de ejemplo
"""

import argparse
import collections
import getpass
import json
import os
import shutil
import sys
import webbrowser
from datetime import date, timedelta

from . import __version__, api, panel
from .datos import WS, Datos, bloqueo, slug

PLANTILLAS = os.path.join(os.path.dirname(os.path.abspath(__file__)), "plantillas")

# Órdenes que Claude Code puede usar sin pedir permiso cada vez. Fuera, a propósito: borrar-demo, importar-asana,
# servir e init, y `--por` (actuar en nombre de una persona): esas siguen preguntando.
ORDENES_IA = ("estado", "semana", "proyectos", "ver", "encargos", "pendiente", "nueva", "mover", "terminar", "comentar", "preguntar")


def _permisos(ws):
    """Deja .claude/settings.json con los permisos del día a día. Si ya hay uno, no lo toca."""
    destino = os.path.join(ws, ".claude", "settings.json")
    if os.path.exists(destino):
        return False
    os.makedirs(os.path.dirname(destino), exist_ok=True)
    reglas = [f"{h}(cuartel {o}{fin})" for h in ("Bash", "PowerShell") for o in ORDENES_IA for fin in ("", " *")]
    with open(destino, "w", encoding="utf-8") as fh:
        json.dump({"permissions": {"allow": reglas}}, fh, ensure_ascii=False, indent=2)
        fh.write("\n")
    return True


def _pregunta(texto, defecto):
    try:
        r = input(f"{texto} [{defecto}]: ").strip()
    except EOFError:
        r = ""
    return r or defecto


def cmd_init(a):
    ws = os.path.abspath(a.carpeta or WS)
    os.makedirs(ws, exist_ok=True)
    path = os.path.join(ws, "cuartel.json")
    if os.path.exists(path):
        sys.exit(f"Aquí ya hay un Cuartel General ({path}). Para abrirlo: cuartel servir")
    print("Vamos a crear tu Cuartel General. Pulsa Enter para dejar lo que va entre corchetes.\n")
    negocio = a.negocio or (_pregunta("¿Cómo se llama tu negocio?", "Mi negocio") if not a.si else "Mi negocio")
    nombres = a.personas or (_pregunta("¿Quiénes lo vais a usar? (nombres separados por comas)", "Yo") if not a.si else "Yo")
    ia_nombre = a.ia or (_pregunta("¿Cómo quieres llamar a tu IA?", "Mi IA") if not a.si else "Mi IA")
    personas, vistos = [], set()
    for n in [x.strip() for x in nombres.split(",") if x.strip()][:8]:
        pid = slug(n.split()[0]) or "yo"
        while pid in vistos or pid == "ia":
            pid += "2"
        vistos.add(pid)
        personas.append({"id": pid, "nombre": n})
    d = Datos(ws)
    d.config.update({"negocio": negocio, "personas": personas or [{"id": "yo", "nombre": "Yo"}],
                     "ia": {"id": "ia", "nombre": ia_nombre}})
    if not a.vacio:
        from . import demo
        demo.cargar(d)
    with bloqueo(ws):
        d.guardar()
    for nombre in ("AGENTS.md", "CLAUDE.md", "LEEME.md"):
        destino = os.path.join(ws, nombre)
        if not os.path.exists(destino):
            texto = open(os.path.join(PLANTILLAS, nombre), encoding="utf-8").read()
            with open(destino, "w", encoding="utf-8") as fh:
                fh.write(texto.replace("{{IA}}", ia_nombre).replace("{{NEGOCIO}}", negocio))
    skill = os.path.join(ws, ".claude", "skills", "cuartel")
    os.makedirs(skill, exist_ok=True)
    shutil.copy(os.path.join(PLANTILLAS, "SKILL.md"), os.path.join(skill, "SKILL.md"))
    _permisos(ws)
    with open(os.path.join(ws, ".gitignore"), "a", encoding="utf-8") as fh:
        fh.write("panel/\nprivado/\n.cuartel.lock\n")
    panel.generar(Datos(ws))
    print(f"""
¡Listo! Tu Cuartel General está en {ws}

  1. Ábrelo:            cuartel servir
  2. Abre tu IA en esta carpeta (Claude Code, Codex…) y dile:  «Lee AGENTS.md y hazme la entrevista de bienvenida»
  3. Cuando quieras quitar los datos de ejemplo:  cuartel borrar-demo   (o te lo hace tu IA en la entrevista)
""")


def cmd_servir(a):
    from . import servir
    ws = WS
    if not os.path.exists(os.path.join(ws, "cuartel.json")):
        sys.exit("Aquí no hay ningún Cuartel General. Entra en su carpeta o créalo con: cuartel init")
    panel.generar(Datos(ws))
    ip = a.ip or (servir.ip_tailscale() if a.tailscale else "127.0.0.1")
    httpd, url = servir.servir(ws, puerto=a.puerto, ip=ip)
    if not a.no_abrir:
        try:
            webbrowser.open(url)
        except Exception:  # noqa: BLE001
            pass
    try:
        httpd.serve_forever()
    except KeyboardInterrupt:
        print("\nCuartel cerrado. Tus datos están a salvo en cuartel.json.")


def _proyecto(d, q):
    q_ = slug(q)
    for p in d.proyectos:
        if p["id"] == q or p["id"] == q_:
            return p["id"]
    cand = [p for p in d.proyectos if q_ in slug(p["nombre"])]
    if len(cand) == 1:
        return cand[0]["id"]
    sys.exit(f"No sé qué proyecto es «{q}». Mira la lista con: cuartel proyectos")


def cmd_estado(a):
    d = Datos()
    c = collections.Counter(t["estado"] for t in d.tarjetas)
    print(f"{d.config['negocio']} · {len(d.proyectos)} proyectos · " + ", ".join(f"{k} {v}" for k, v in c.items()))
    rev = [t for t in d.tarjetas if t["estado"] == "revision"]
    preg = [t for t in d.tarjetas if t.get("pregunta")]
    if rev:
        print(f"En revisión ({len(rev)}): " + "; ".join(f"{t['id']} {t['titulo'][:50]}" for t in rev[:8]))
    if preg:
        print(f"Preguntas sin contestar ({len(preg)}): " + "; ".join(f"{t['id']} {t['pregunta'][:60]}" for t in preg[:8]))
    for p in d.proyectos:
        n = sum(1 for t in d.tarjetas if t["proyecto"] == p["id"] and t["estado"] == "propuesta")
        if n:
            print(f"  {p['nombre']}: {n} propuestas")


def cmd_semana(a):
    d = Datos()
    hoy = date.today().isoformat()
    fin = (date.today() + timedelta(days=13)).isoformat()
    vivas = [t for t in d.tarjetas if t["estado"] not in ("hecha", "descartada", "propuesta") and t.get("fecha") and t["fecha"] <= fin]
    nombres = {p["id"]: p["nombre"] for p in d.proyectos}
    for t in sorted(vivas, key=lambda t: t["fecha"]):
        marca = "VENCIDA " if t["fecha"] < hoy else ""
        print(f"{t['fecha']} {marca}{t['id']} [{t['estado']}] {t['titulo'][:70]} · {nombres.get(t['proyecto'], '')}"
              + (f" · {d.nombre(t['quien'])}" if t.get("quien") else ""))
    if not vivas:
        print("Nada con fecha en las próximas dos semanas.")


def cmd_proyectos(a):
    d = Datos()
    for g in d.config["grupos"]:
        ps = [p for p in d.proyectos if p["grupo"] == g and not p.get("archivado")]
        if ps:
            print(g)
            for p in ps:
                n = sum(1 for t in d.tarjetas if t["proyecto"] == p["id"] and t["estado"] not in ("hecha", "descartada"))
                print(f"  {p['id']}  {p['nombre']}  ({n} abiertas)")


def cmd_ver(a):
    d = Datos()
    t = d.tarjeta(a.id)
    p = d.proyecto(t["proyecto"])
    print(f"{t['id']} · {p['nombre']} · {t['estado']}" + (f" · fecha {t['fecha']}" if t.get("fecha") else "")
          + (f" · {d.nombre(t['quien'])}" if t.get("quien") else ""))
    print("Título:", t["titulo"])
    if t.get("notas"):
        print("Descripción:", t["notas"])
    for s_ in t.get("sub") or []:
        print(("  [x] " if s_["hecha"] else "  [ ] ") + s_["t"])
    if t["estado"] == "esperando" and t.get("espera"):
        e = t["espera"]
        print(f"Esperando a: {e.get('de') or '?'} · {e.get('motivo') or 'sin motivo'}" + (f" · desde {e['desde']}" if e.get("desde") else ""))
    if t.get("depende"):
        print("Depende de:", ", ".join(t["depende"]))
    for c in t.get("comentarios") or []:
        print(f"  {c['cuando']} {d.nombre(c['por'])}{' (' + c['tipo'] + ')' if c.get('tipo') else ''}: {c['texto']}")


def cmd_encargos(a):
    d = Datos()
    n = 0
    for t in d.tarjetas:
        if t.get("encargo") and t["estado"] not in ("hecha", "descartada", "revision"):
            n += 1
            print(f"{t['id']} [{t['estado']}] {'(cadena) ' if t.get('yolo') else ''}{t['titulo'][:80]}" + (" ⛔ bloqueada" if d.bloqueantes(t) else ""))
    if not n:
        print("No hay encargos pendientes.")


def cmd_pendiente(a):
    d = Datos()
    n = 0
    for t in d.tarjetas:
        ult = (t.get("comentarios") or [{}])[-1]
        if t.get("cambios") or t.get("pregunta") or (ult.get("por") in d.humanos and t["estado"] not in ("hecha", "descartada")):
            n += 1
            motivo = "CAMBIOS PEDIDOS" if t.get("cambios") else "PREGUNTA SIN CONTESTAR" if t.get("pregunta") else "COMENTARIO"
            print(f"{t['id']} [{t['estado']}] {motivo}: {t['titulo'][:70]}")
            if ult:
                print(f"     último: {d.nombre(ult.get('por'))} {ult.get('cuando')}: {ult.get('texto', '')[:200]}")
    if not n:
        print("Nada pendiente para la IA.")


def cmd_cambio(a):
    d = Datos()
    por = a.por or d.ia
    if a.cmd == "terminar":
        accion, datos = "mover", {"id": a.id, "estado": "revision", "resumen": a.resumen}
    elif a.cmd == "comentar":
        accion, datos = "comentar", {"id": a.id, "texto": a.texto}
    elif a.cmd == "preguntar":
        accion, datos = "preguntar", {"id": a.id, "texto": a.texto}
    elif a.cmd == "nueva":
        accion, datos = "nueva", {"proyecto": _proyecto(d, a.proyecto), "titulo": a.titulo, "fecha": a.fecha, "quien": a.quien, "notas": a.notas}
    else:
        accion, datos = "mover", {"id": a.id, "estado": a.estado, "resumen": a.resumen, "motivo": a.motivo}
    try:
        print(api.aplicar(WS, accion, datos, por)["hecho"])
    except api.Error as e:
        sys.exit(str(e))


def cmd_importar_asana(a):
    from . import asana
    token = os.environ.get("ASANA_TOKEN") or getpass.getpass("Pega tu token de Asana (no se ve al escribir y no se guarda): ").strip()
    if not token:
        sys.exit("Sin token no puedo leer tu Asana.")
    with bloqueo(WS):
        d = Datos()
        r = asana.importar(d, token)
        d.guardar()
    panel.generar(Datos())
    print(r)


def cmd_borrar_demo(a):
    from . import demo
    with bloqueo(WS):
        d = Datos()
        np, nt = demo.borrar(d)
        d.anotar(f"Datos de ejemplo borrados ({np} proyectos, {nt} tareas)", d.ia)
        d.guardar()
    panel.generar(Datos())
    print(f"Borrados {np} proyectos y {nt} tareas de ejemplo.")


def cmd_panel(a):
    print(panel.generar())


def main(argv=None):
    ap = argparse.ArgumentParser(prog="cuartel", description="Cuartel General: tu panel de proyectos, en tu ordenador, con tu IA.")
    ap.add_argument("--version", action="version", version=f"Cuartel General {__version__}")
    ap.add_argument("--por", help="Quién hace el cambio (id de una persona o de la IA). Por defecto, la IA")
    sub = ap.add_subparsers(dest="cmd", required=True)
    s = sub.add_parser("init", help="Crear tu Cuartel en esta carpeta")
    s.add_argument("carpeta", nargs="?")
    s.add_argument("--negocio"); s.add_argument("--personas", help="Nombres separados por comas"); s.add_argument("--ia")
    s.add_argument("--vacio", action="store_true", help="Sin datos de ejemplo")
    s.add_argument("--si", action="store_true", help="Sin preguntas (todo por defecto)")
    s = sub.add_parser("servir", help="Abrir el panel")
    s.add_argument("--puerto", type=int, default=8771)
    s.add_argument("--tailscale", action="store_true", help="Escuchar en tu IP de Tailscale (para el móvil)")
    s.add_argument("--ip", help="Escuchar en otra IP (solo si sabes lo que haces)")
    s.add_argument("--no-abrir", action="store_true", help="No abrir el navegador")
    for n in ("estado", "semana", "proyectos", "encargos", "pendiente", "panel", "importar-asana", "borrar-demo"):
        sub.add_parser(n)
    s = sub.add_parser("ver"); s.add_argument("id")
    s = sub.add_parser("nueva"); s.add_argument("proyecto"); s.add_argument("titulo")
    s.add_argument("--fecha"); s.add_argument("--quien"); s.add_argument("--notas")
    s = sub.add_parser("mover"); s.add_argument("id"); s.add_argument("estado"); s.add_argument("-m", "--resumen"); s.add_argument("--motivo")
    s = sub.add_parser("terminar"); s.add_argument("id"); s.add_argument("-m", "--resumen", required=True)
    s = sub.add_parser("comentar"); s.add_argument("id"); s.add_argument("texto")
    s = sub.add_parser("preguntar"); s.add_argument("id"); s.add_argument("texto")
    a = ap.parse_args(argv)
    if a.cmd not in ("init",) and not os.path.exists(os.path.join(WS, "cuartel.json")):
        sys.exit("Aquí no hay ningún Cuartel General. Entra en su carpeta o créalo con: cuartel init")
    try:
        {"init": cmd_init, "servir": cmd_servir, "estado": cmd_estado, "semana": cmd_semana, "proyectos": cmd_proyectos,
         "ver": cmd_ver, "encargos": cmd_encargos, "pendiente": cmd_pendiente, "panel": cmd_panel,
         "importar-asana": cmd_importar_asana, "borrar-demo": cmd_borrar_demo,
         "nueva": cmd_cambio, "mover": cmd_cambio, "terminar": cmd_cambio, "comentar": cmd_cambio, "preguntar": cmd_cambio}[a.cmd](a)
    except SystemExit:
        raise
    except KeyboardInterrupt:
        sys.exit(1)


if __name__ == "__main__":
    main()
