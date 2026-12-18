"""Cambios desde el panel (POST /api) y desde la línea de órdenes. Todo dentro del bloqueo de cuartel.json.

Reglas (las de Kanvas): solo una persona aprueba una propuesta y da algo por hecho; la IA deja lo suyo en revisión con
un resumen. Lo bloqueado por una dependencia no se empieza ni se termina.
"""

import os
from datetime import datetime, timedelta

from . import panel
from .datos import ESTADOS, MODULOS, PALETA, Datos, ahora, bloqueo, slug

ESTADOS_OK = ESTADOS + ["descartada"]
SIN_DESHACER = ("tiempo_empezar", "tiempo_parar", "ajustes")  # el cronómetro se corrige editando la entrada
REPETIR = {"semana": 7, "mes": 1, "trimestre": 3, "año": 12}
TIPOS = ("único", "mes", "año", "hora", "pack")


class Error(Exception):
    """Lo que se le enseña tal cual a quien usa el panel."""


def _deshacer(ws, por):
    d = Datos(ws)
    e = d.desapilar()
    with open(d.path + ".tmp", "w", encoding="utf-8") as fh:
        fh.write(e["json"])
    os.replace(d.path + ".tmp", d.path)
    if e.get("cola"):  # quitar el encargo de encargos.md si aún no se ha hecho
        path = _cola_path(ws)
        if os.path.isfile(path):
            lineas = open(path, encoding="utf-8").read().split("\n")
            lineas = [l for l in lineas if not (l.startswith("- [ ] ") and f"| id:{e['cola']} |" in l)]
            with open(path + ".tmp", "w", encoding="utf-8") as fh:
                fh.write("\n".join(lineas))
            os.replace(path + ".tmp", path)
    d = Datos(ws)
    d.anotar(f"Deshecho: {e['hecho']} (era de {d.nombre(e['por'])})", por)
    d.guardar()
    return "Deshecho: " + e["hecho"]


def _txt(v, campo, largo, obligatorio=False):
    if v is None or (isinstance(v, str) and not v.strip()):
        if obligatorio:
            raise Error(f"Falta {campo}")
        return None
    if not isinstance(v, str):
        raise Error(f"{campo}: tiene que ser texto")
    v = v.strip() if campo == "notas" else " ".join(v.split())
    if len(v) > largo:
        raise Error(f"{campo}: demasiado largo (máximo {largo})")
    return v


def _fecha(v):
    v = _txt(v, "fecha", 10)
    if v and not (len(v) == 10 and v[4] == "-" and v[7] == "-" and v.replace("-", "").isdigit()):
        raise Error("fecha: AAAA-MM-DD")
    return v


def _hist_t(t, texto, por):
    t.setdefault("hist", []).append({"cuando": ahora(), "por": por, "texto": texto})


def _tarjetas_de_plantilla(d, pl, pid, por, inicio=None):
    n = 0
    base = datetime.strptime(inicio, "%Y-%m-%d") if inicio else None
    for x in pl["tareas"]:
        fecha = (base + timedelta(days=int(x["dia"]))).strftime("%Y-%m-%d") if base and x.get("dia") is not None else None
        d.tarjetas.append({"id": d.nuevo_id("c"), "proyecto": pid, "titulo": x["t"], "estado": "pendiente",
                           "quien": x.get("quien") if d.quien_valido(x.get("quien")) else None,
                           "fecha": fecha, "notas": None, "sub": [{"t": s, "hecha": False} for s in x.get("sub", [])],
                           "hito": x.get("hito") or None, "horas_est": x.get("horas"),
                           "origen": f"plantilla {pl['nombre']}", "creada": ahora(), "por": por})
        n += 1
    return n


def _siguiente_repeticion(d, t, por):
    base = datetime.strptime(t.get("fecha") or ahora()[:10], "%Y-%m-%d")
    if t["repetir"] == "semana":
        f = base + timedelta(days=7)
    else:
        meses = REPETIR[t["repetir"]]
        y, m = divmod(base.month - 1 + meses, 12)
        dia = min(base.day, [31, 29 if (base.year + y) % 4 == 0 else 28, 31, 30, 31, 30, 31, 31, 30, 31, 30, 31][m])
        f = base.replace(year=base.year + y, month=m + 1, day=dia)
    nueva = {k: t.get(k) for k in ("proyecto", "titulo", "quien", "notas", "repetir", "hito", "horas_est")}
    nueva.update({"id": d.nuevo_id("c"), "estado": "pendiente", "fecha": f.strftime("%Y-%m-%d"),
                  "sub": [{"t": s["t"], "hecha": False} for s in t.get("sub") or []], "origen": f"repetición de {t['id']}",
                  "creada": ahora(), "por": por})
    d.tarjetas.append(nueva)
    return nueva


def _nuevo_proyecto(d, nombre, grupo, por, tipo=None, servicios="", etiquetas=None, nota=None):
    if grupo not in d.config["grupos"]:
        raise Error(f"Grupo «{grupo}» no vale")
    base = slug(nombre)
    pid, i = base, 2
    ids = {p["id"] for p in d.proyectos}
    while pid in ids:
        pid, i = f"{base}-{i}", i + 1
    p = {"id": pid, "nombre": nombre, "tipo": tipo or ("cliente" if grupo == d.config["grupo_clientes"] else "propio"), "grupo": grupo,
         "servicios": servicios, "etiquetas": etiquetas or [], "asana": [], "asana_hist": [],
         "nota": nota, "favorito": False, "orden": 500 + len(d.proyectos), "creado": ahora(), "por": por}
    d.proyectos.append(p)
    return p


def aplicar(ws, accion, datos, por):
    if not isinstance(datos, dict):
        raise Error("Faltan los datos")
    try:
        with bloqueo(ws, espera=25):
            d = Datos(ws)
            if por not in d.humanos and por != d.ia:
                raise Error("¿Quién eres? Elígelo arriba")
            if accion == "deshacer":
                hecho = _deshacer(ws, por)
                panel.generar(Datos(ws))
                return {"ok": True, "hecho": hecho}
            crudo = open(d.path, encoding="utf-8").read() if os.path.isfile(d.path) else None
            hecho = _aplicar(d, accion, datos, por)
            d.guardar()
            if crudo is not None and accion not in SIN_DESHACER and hecho not in ("Sin cambios", "Orden guardado"):
                d.apilar({"cuando": ahora(), "por": por, "hecho": hecho, "json": crudo, **({"cola": d.cola_id} if getattr(d, "cola_id", None) else {})})
            panel.generar(d)
        return {"ok": True, "hecho": hecho}
    except SystemExit as e:
        raise Error(str(e)) from None


def _solo_personas(d, por, texto="Esto lo hace una persona, no la IA"):
    if por not in d.humanos:
        raise Error(texto)


def _guardar_orden(d, x):
    ctx, col, ids = x.get("ctx"), x.get("estado"), x.get("orden")
    if not isinstance(ids, list) or not ctx or not col:
        return False
    ids = [str(i)[:80] for i in ids if i][:400]
    caja = d.orden.setdefault(str(ctx)[:60], {})
    if caja.get(col) == ids:
        return False
    caja[str(col)[:40]] = ids
    return True


def _aplicar(d, accion, x, por):
    ia = d.ia
    if accion == "mover":
        t = d.tarjeta(x.get("id"))
        v = x.get("estado")
        if v not in ESTADOS_OK:
            raise Error(f"Estado «{v}» no vale")
        if t["estado"] == "propuesta" and v not in ("propuesta", "descartada") and por not in d.humanos:
            raise Error("Es una propuesta: solo una persona la aprueba")
        if v == "hecha" and por not in d.humanos and not (t.get("yolo") and not t.get("yolo_final")):
            raise Error("Solo una persona da algo por hecho; la IA lo deja en revisión")
        if v in ("en_curso", "hecha", "revision"):
            bl = d.bloqueantes(t)
            if bl:
                raise Error("Bloqueada: antes hay que terminar «" + "», «".join(b["titulo"][:40] for b in bl) + "»")
        if v == "revision" and por == ia and not _txt(x.get("resumen"), "resumen", 4000):
            raise Error("Para pasar a revisión, la IA deja un resumen de lo que ha hecho")
        antes = t["estado"]
        t["estado"] = v
        if v == "esperando":
            t["espera"] = {"de": x.get("de") if x.get("de") in ("cliente", "tercero", "nosotros") else "cliente",
                           "motivo": _txt(x.get("motivo"), "motivo", 300), "desde": ahora()[:10]}
        elif antes == "esperando":
            t.pop("espera", None)
        if x.get("resumen"):
            _comentar(t, x["resumen"], por, "resumen")
        if v == "hecha":
            t["hecha_el"] = ahora()[:10]
            t.pop("encargo", None)
            if t.get("repetir") and antes != "hecha":
                nueva = _siguiente_repeticion(d, t, por)
                _hist_t(t, f"se repite: nueva para el {nueva['fecha']}", por)
        _hist_t(t, f"{antes} → {v}", por)
        d.anotar(f"«{t['titulo'][:60]}»: {antes} → {v}", por, tarjeta=t["id"], proyecto=t["proyecto"])
        return f"«{t['titulo'][:50]}» → {v}"
    if accion == "arrastrar":  # cambiar de columna (con las reglas de «mover») y/o de orden
        t = d.tarjeta(x.get("id"))
        hecho = None
        if x.get("estado") and x["estado"] != t["estado"]:
            hecho = _aplicar(d, "mover", x, por)
        ordenado = _guardar_orden(d, x)
        return hecho or ("Orden guardado" if ordenado else "Sin cambios")
    if accion == "comentar":
        t = d.tarjeta(x.get("id"))
        _comentar(t, x.get("texto"), por)
        if por in d.humanos and t.get("pregunta"):
            t["pregunta"] = None  # contestada
        d.anotar(f"Comentario en «{t['titulo'][:50]}»", por, tarjeta=t["id"], proyecto=t["proyecto"])
        return "Comentario guardado"
    if accion == "pedir_cambios":
        t = d.tarjeta(x.get("id"))
        if t["estado"] not in ("propuesta", "revision"):
            raise Error("Solo se piden cambios en una propuesta o en algo que está en revisión")
        _comentar(t, x.get("texto"), por, "cambios")
        t["cambios"] = True
        if t["estado"] == "revision":
            t["estado"] = "pendiente"
        d.anotar(f"Pide cambios en «{t['titulo'][:50]}»", por, tarjeta=t["id"], proyecto=t["proyecto"])
        return f"Cambios pedidos: {d.nombre(ia)} los verá"
    if accion == "preguntar":  # la IA necesita una respuesta para seguir
        t = d.tarjeta(x.get("id"))
        t["pregunta"] = _txt(x.get("texto"), "pregunta", 1000, True)
        _comentar(t, t["pregunta"], por, "pregunta")
        d.anotar(f"Pregunta en «{t['titulo'][:50]}»", por, tarjeta=t["id"], proyecto=t["proyecto"])
        return "Pregunta hecha"
    if accion in ("tiempo_empezar", "tiempo_parar", "tiempo_nuevo", "tiempo_editar", "tiempo_borrar"):
        return _tiempo(d, accion, x, por)
    if accion == "propuestas":  # aprobar o descartar todas las de un proyecto
        p = d.proyecto(x.get("proyecto"))
        v = "pendiente" if x.get("que") == "aprobar" else "descartada"
        _solo_personas(d, por)
        n = 0
        for t in d.tarjetas:
            if t["proyecto"] == p["id"] and t["estado"] == "propuesta":
                t["estado"] = v
                _hist_t(t, f"propuesta → {v} (todas)", por)
                n += 1
        d.anotar(f"{p['nombre']}: {n} propuestas → {v}", por, proyecto=p["id"])
        return f"{n} propuestas {'aprobadas' if v == 'pendiente' else 'descartadas'}"
    if accion == "editar":
        t = d.tarjeta(x.get("id"))
        c = x.get("campos") or {}
        for k, v in c.items():
            if k == "titulo":
                t["titulo"] = _txt(v, "título", 300, obligatorio=True)
            elif k == "notas":
                t["notas"] = _txt(v, "notas", 4000)
            elif k == "fecha":
                t["fecha"] = _fecha(v)
            elif k == "quien":
                v = _txt(v, "quien", 60)
                if v and not d.quien_valido(v):
                    raise Error(f"quien: «{v}» no vale")
                t["quien"] = v
            elif k == "proyecto":
                t["proyecto"] = d.proyecto(v)["id"]
            elif k == "horas_est":
                t["horas_est"] = _horas(v)
            elif k == "repetir":
                if v not in REPETIR and v not in (None, ""):
                    raise Error("Repetir: semana, mes, trimestre o año")
                t["repetir"] = v or None
                if v and not t.get("fecha"):
                    t["fecha"] = ahora()[:10]
            elif k == "hito":
                t["hito"] = bool(v) or None
            elif k == "depende":
                v = [y for y in (v or []) if isinstance(y, str)]
                ids = {y["id"] for y in d.tarjetas}
                for y in v:
                    if y not in ids or y == t["id"]:
                        raise Error(f"No existe la tarea «{y}»")
                t["depende"] = v or None
                if _ciclo(d, t["id"]):
                    t["depende"] = None
                    raise Error("Eso haría un círculo de dependencias")
            else:
                raise Error(f"El campo «{k}» no se cambia desde el panel")
        if por == ia and t.get("cambios"):
            t["cambios"] = False  # la IA ha rehecho la propuesta
        _hist_t(t, "editada: " + ", ".join(c), por)
        return f"«{t['titulo'][:50]}» guardada"
    if accion == "sub":
        t = d.tarjeta(x.get("id"))
        i = x.get("i")
        if x.get("nueva"):
            t.setdefault("sub", []).append({"t": _txt(x.get("nueva"), "subtarea", 300, True), "hecha": False})
            return "Subtarea añadida"
        if not isinstance(i, int) or not 0 <= i < len(t.get("sub") or []):
            raise Error("Esa subtarea no existe")
        t["sub"][i]["hecha"] = bool(x.get("hecha"))
        return "Subtarea " + ("hecha" if t["sub"][i]["hecha"] else "abierta")
    if accion == "nueva":
        p = d.proyecto(x.get("proyecto"))
        estado = x.get("estado") or ("pendiente" if por in d.humanos else "propuesta")
        if estado not in ESTADOS:
            raise Error("Estado no válido")
        if por not in d.humanos and estado != "propuesta":
            estado = "propuesta"  # lo que crea la IA por su cuenta entra como propuesta
        t = {"id": d.nuevo_id("c"), "proyecto": p["id"], "titulo": _txt(x.get("titulo"), "título", 300, True), "estado": estado,
             "quien": x.get("quien") if d.quien_valido(x.get("quien")) else None, "fecha": _fecha(x.get("fecha")),
             "notas": _txt(x.get("notas"), "notas", 4000), "sub": [], "origen": "panel", "creada": ahora(), "por": por}
        d.tarjetas.append(t)
        d.anotar(f"Nueva en {p['nombre']}: «{t['titulo'][:60]}»", por, tarjeta=t["id"], proyecto=p["id"])
        return f"Tarea creada en {p['nombre']} ({t['id']})"
    if accion == "proyecto_nuevo":
        nombre = _txt(x.get("nombre"), "nombre", 80, True)
        p = _nuevo_proyecto(d, nombre, x.get("grupo") or d.config["grupo_clientes"], por,
                            servicios=_txt(x.get("servicios"), "servicios", 200) or "")
        n = 0
        if x.get("plantilla"):
            pl = d.plantilla(x["plantilla"])
            n = _tarjetas_de_plantilla(d, pl, p["id"], por, _fecha(x.get("inicio")))
            if pl.get("etiqueta"):
                p["etiquetas"].append(pl["etiqueta"])
        d.anotar(f"Proyecto nuevo «{nombre}»" + (f" con {n} tareas de plantilla" if n else ""), por, proyecto=p["id"])
        return f"Proyecto «{nombre}» creado ({p['id']})" + (f" con {n} tareas" if n else "")
    if accion == "proyecto_editar":
        p = d.proyecto(x.get("id"))
        for k, v in (x.get("campos") or {}).items():
            if k == "favorito":
                p["favorito"] = bool(v)
            elif k == "grupo":
                if v not in d.config["grupos"]:
                    raise Error("Grupo no válido")
                p["grupo"] = v
            elif k == "nombre":
                p["nombre"] = _txt(v, "nombre", 80, True)
            elif k == "servicios":
                p["servicios"] = _txt(v, "servicios", 200) or ""
            elif k == "nota":
                p["nota"] = _txt(v, "nota", 600)
            elif k == "color":
                if v not in PALETA and v is not None:
                    raise Error("Color no válido")
                p["color"] = v
            elif k == "etiquetas":
                if not isinstance(v, list):
                    raise Error("etiquetas: lista")
                v = [_txt(y, "etiqueta", 30, True) for y in v]
                for y in v:
                    if not any(e["nombre"] == y for e in d.etiquetas):
                        d.etiquetas.append({"nombre": y, "color": "gris"})
                p["etiquetas"] = list(dict.fromkeys(v))
            elif k == "orden":
                p["orden"] = int(v)
            elif k == "archivado":
                p["archivado"] = bool(v) or None
            elif k == "semaforo":
                if not isinstance(v, dict) or v.get("color") not in ("verde", "amarillo", "rojo", None):
                    raise Error("Semáforo: verde, amarillo o rojo")
                p["semaforo"] = {"color": v.get("color"), "nota": _txt(v.get("nota"), "nota", 300), "cuando": ahora()[:10], "por": por} if v.get("color") else None
            elif k == "renovacion":
                p["renovacion"] = _fecha(v)
            elif k == "cobro":
                p["cobro"] = _txt(v, "cobro", 200)
            else:
                raise Error(f"El campo «{k}» no se cambia desde el panel")
        return f"«{p['nombre']}» guardado"
    if accion == "etiqueta":  # crear, cambiar color, renombrar o borrar una etiqueta
        nombre = _txt(x.get("nombre"), "etiqueta", 30, True)
        e = next((y for y in d.etiquetas if y["nombre"] == nombre), None)
        if x.get("borrar"):
            if not e:
                raise Error("No existe esa etiqueta")
            d.etiquetas.remove(e)
            for p in d.proyectos:
                if nombre in (p.get("etiquetas") or []):
                    p["etiquetas"].remove(nombre)
            return f"Etiqueta «{nombre}» borrada"
        if not e:
            e = {"nombre": nombre, "color": "gris"}
            d.etiquetas.append(e)
        if x.get("color"):
            if x["color"] not in PALETA:
                raise Error("Color no válido")
            e["color"] = x["color"]
        nuevo = _txt(x.get("nuevo_nombre"), "etiqueta", 30)
        if nuevo and nuevo != nombre:
            if any(y["nombre"] == nuevo for y in d.etiquetas):
                raise Error("Ya hay una etiqueta con ese nombre")
            e["nombre"] = nuevo
            for p in d.proyectos:
                p["etiquetas"] = [nuevo if y == nombre else y for y in p.get("etiquetas") or []]
        if "orden" in x:
            d.etiquetas.remove(e)
            d.etiquetas.insert(max(0, min(int(x["orden"]), len(d.etiquetas))), e)
        return f"Etiqueta «{e['nombre']}» guardada"
    if accion == "rescatar":
        priv = d.asana()
        a = next((y for y in priv.get("archivo", []) if y["id"] == x.get("archivo")), None)
        if not a:
            raise Error("No encuentro ese proyecto en el archivo")
        nombre = _txt(x.get("nombre"), "nombre", 80) or a["nombre"]
        p = _nuevo_proyecto(d, nombre, x.get("grupo") or d.config["grupo_clientes"], por, nota=f"Rescatado del archivo: {a['nombre']}")
        p["asana_hist"] = a.get("asana", [])
        priv.setdefault("historial", {})[p["id"]] = priv.get("historial", {}).get(a["id"], [])
        vistos, n = set(), 0
        for h in priv["historial"][p["id"]]:
            if h.get("dato") or h["t"] in vistos or h.get("hecha"):
                continue
            vistos.add(h["t"])
            d.tarjetas.append({"id": d.nuevo_id("c"), "proyecto": p["id"], "titulo": h["t"], "estado": "pendiente", "quien": None,
                               "fecha": None, "notas": None, "sub": [{"t": s["t"], "hecha": False} for s in h.get("sub", [])],
                               "origen": f"rescatado de {a['nombre']}", "creada": ahora(), "por": por})
            n += 1
        d.guardar_asana(priv)
        d.anotar(f"Rescatado «{a['nombre']}» como «{nombre}» ({n} tareas por hacer)", por, proyecto=p["id"])
        return f"«{nombre}» rescatado con {n} tareas por hacer"
    if accion == "guardar_plantilla":
        nombre = _txt(x.get("nombre"), "nombre", 80, True)
        tareas = []
        if x.get("proyecto"):
            p = d.proyecto(x["proyecto"])
            vistos = set()
            for t in d.tarjetas:
                if t["proyecto"] == p["id"] and t["estado"] != "descartada" and t["titulo"] not in vistos:
                    vistos.add(t["titulo"])
                    tareas.append({"t": t["titulo"], "sub": [s["t"] for s in t.get("sub") or []]})
            origen = p["nombre"]
        else:
            priv = d.asana()
            a = next((y for y in priv.get("archivo", []) if y["id"] == x.get("archivo")), None)
            if not a:
                raise Error("No encuentro ese proyecto")
            vistos = set()
            for h in priv.get("historial", {}).get(a["id"], []):
                if not h.get("dato") and h["t"] not in vistos:
                    vistos.add(h["t"])
                    tareas.append({"t": h["t"], "sub": [s["t"] for s in h.get("sub", [])]})
            origen = a["nombre"]
        if not tareas:
            raise Error("Ese proyecto no tiene tareas que copiar")
        pid = "pl-" + slug(nombre)
        if any(p["id"] == pid for p in d.plantillas):
            raise Error("Ya hay una plantilla con ese nombre")
        d.plantillas.append({"id": pid, "nombre": nombre, "origen": origen, "etiqueta": x.get("etiqueta"), "tareas": tareas,
                             "creada": ahora(), "por": por})
        d.anotar(f"Plantilla nueva «{nombre}» desde {origen}", por)
        return f"Plantilla «{nombre}» guardada ({len(tareas)} tareas)"
    if accion == "plantilla_tarea":  # editar, añadir, borrar o mover una tarea de una plantilla
        pl = d.plantilla(x.get("id"))
        i = x.get("i")
        if x.get("nueva"):
            pl["tareas"].append({"t": _txt(x["nueva"], "tarea", 300, True), "sub": []})
            return "Tarea añadida a la plantilla"
        if not isinstance(i, int) or not 0 <= i < len(pl["tareas"]):
            raise Error("Esa tarea de la plantilla no existe")
        if x.get("borrar"):
            pl["tareas"].pop(i)
            return "Tarea quitada de la plantilla"
        if x.get("mover") in (-1, 1):
            j = i + x["mover"]
            if 0 <= j < len(pl["tareas"]):
                pl["tareas"][i], pl["tareas"][j] = pl["tareas"][j], pl["tareas"][i]
            return "Orden cambiado"
        tt = pl["tareas"][i]
        c = x.get("campos") or {}
        if "t" in c:
            tt["t"] = _txt(c["t"], "tarea", 300, True)
        if "dia" in c:
            tt["dia"] = None if c["dia"] in (None, "") else int(c["dia"])
        if "hito" in c:
            tt["hito"] = bool(c["hito"]) or None
        if "horas" in c:
            tt["horas"] = _horas(c["horas"])
        if "quien" in c:
            tt["quien"] = c["quien"] if d.quien_valido(c["quien"]) else None
        return "Plantilla guardada"
    if accion == "quitar_plantilla":
        pl = d.plantilla(x.get("id"))
        d.plantillas.remove(pl)
        d.anotar(f"Plantilla quitada: «{pl['nombre']}»", por)
        return f"Plantilla «{pl['nombre']}» quitada"
    if accion == "ajustes":  # funciones encendidas o apagadas, por persona
        _solo_personas(d, por, "Los ajustes son de cada persona")
        m = x.get("modulos") or {}
        validos = {k for k, _, _ in MODULOS}
        if not isinstance(m, dict) or any(k not in validos for k in m):
            raise Error("Función desconocida")
        d.ajustes.setdefault(por, {}).setdefault("modulos", {}).update({k: bool(v) for k, v in m.items()})
        return "Ajustes guardados"
    if accion == "servicio":  # catálogo de servicios y precios
        sid = x.get("id")
        s_ = next((y for y in d.servicios if y["id"] == sid), None)
        if x.get("borrar"):
            if not s_:
                raise Error("No existe ese servicio")
            d.servicios.remove(s_)
            return f"Servicio «{s_['nombre']}» quitado"
        if not s_:
            nombre = _txt((x.get("campos") or {}).get("nombre"), "nombre", 120, True)
            s_ = {"id": slug(nombre), "area": "Otros", "nombre": nombre, "precio": None, "tipo": "único", "desde": False, "etiqueta": None,
                  "plantilla": None, "nota": None, "fuente": f"panel ({d.nombre(por)}, {ahora()[:10]})"}
            if any(y["id"] == s_["id"] for y in d.servicios):
                raise Error("Ya hay un servicio con ese nombre")
            d.servicios.append(s_)
        for k, v in (x.get("campos") or {}).items():
            if k in ("nombre", "area", "nota"):
                s_[k] = _txt(v, k, 200, k != "nota")
            elif k == "precio":
                try:
                    s_[k] = None if v in (None, "") else round(float(str(v).replace(",", ".")), 2)
                except ValueError:
                    raise Error("Precio: un número") from None
            elif k == "tipo":
                if v not in TIPOS:
                    raise Error("Tipo: único, mes, año, hora o pack")
                s_[k] = v
            elif k == "desde":
                s_[k] = bool(v)
            elif k == "etiqueta":
                s_[k] = _txt(v, k, 30)
            elif k == "plantilla":
                if v and not any(p["id"] == v for p in d.plantillas):
                    raise Error("No existe esa plantilla")
                s_[k] = v or None
            else:
                raise Error(f"El campo «{k}» no se cambia")
        return f"Servicio «{s_['nombre']}» guardado"
    if accion == "alta_cliente":
        return _alta_cliente(d, x, por)
    if accion == "informe":
        from .informe import informe
        p = d.proyecto(x.get("proyecto"))
        desde, hasta = _fecha(x.get("desde")) or ahora()[:8] + "01", _fecha(x.get("hasta")) or ahora()[:10]
        inf = informe(d, p, desde, hasta, bool(x.get("horas")), por)
        p.setdefault("informes", []).append(inf)
        d.anotar(f"Informe de {p['nombre']} ({desde} → {hasta})", por, proyecto=p["id"])
        return "Informe listo"
    if accion == "encargar":
        return _encargar(d, x, por)
    raise Error(f"No sé hacer «{accion}»")


def _alta_cliente(d, x, por):
    """El cliente acepta: proyecto con sus servicios (etiquetas y plantillas) y tareas para la ficha y la factura."""
    _solo_personas(d, por, "El alta la hace una persona")
    nombre = _txt(x.get("nombre"), "nombre", 80, True)
    elegidos = []
    for y in x.get("servicios") or []:
        s_ = next((z for z in d.servicios if z["id"] == y.get("id")), None)
        if not s_:
            raise Error(f"No existe el servicio «{y.get('id')}»")
        precio = y.get("precio", s_.get("precio"))
        precio = None if precio in (None, "") else round(float(str(precio).replace(",", ".")), 2)
        elegidos.append({"id": s_["id"], "nombre": s_["nombre"], "precio": precio, "tipo": s_["tipo"], "unidades": int(y.get("unidades") or 1)})
    if not elegidos:
        raise Error("Elige al menos un servicio")
    inicio = _fecha(x.get("inicio")) or ahora()[:10]
    existente = next((p for p in d.proyectos if p["id"] == x.get("proyecto")), None)
    p = existente or _nuevo_proyecto(d, nombre, d.config["grupo_clientes"], por, tipo="cliente")
    p["tipo"] = "cliente"
    servs = [next(z for z in d.servicios if z["id"] == e["id"]) for e in elegidos]
    p["etiquetas"] = list(dict.fromkeys((p.get("etiquetas") or []) + [s_["etiqueta"] for s_ in servs if s_.get("etiqueta")]))
    for e in p["etiquetas"]:
        if not any(y["nombre"] == e for y in d.etiquetas):
            d.etiquetas.append({"nombre": e, "color": "verde"})
    p["servicios"] = " · ".join(e["nombre"] for e in elegidos)
    total_unico = sum(e["precio"] * e["unidades"] for e in elegidos if e["precio"] and e["tipo"] in ("único", "pack", "hora"))
    p["alta"] = {"cuando": ahora(), "por": por, "inicio": inicio, "servicios": elegidos, "email": _txt(x.get("email"), "email", 120),
                 "razon_social": _txt(x.get("razon_social"), "razón social", 120), "total_unico": round(total_unico, 2)}
    n = 0
    for pid in dict.fromkeys(s_["plantilla"] for s_ in servs if s_.get("plantilla")):
        pl = next((y for y in d.plantillas if y["id"] == pid), None)
        if pl:
            n += _tarjetas_de_plantilla(d, pl, p["id"], por, inicio)
    for titulo, quien in (("Ficha del cliente: apuntar sus datos, servicios y precios aceptados", d.ia),
                          ("Factura o proforma: prepararla con los servicios aceptados y enviarla", por)):
        d.tarjetas.append({"id": d.nuevo_id("c"), "proyecto": p["id"], "titulo": titulo, "estado": "pendiente", "quien": quien, "fecha": inicio,
                           "notas": None, "sub": [], "origen": "alta de cliente", "creada": ahora(), "por": por})
    d.anotar(f"Alta de cliente: {p['nombre']} ({p['servicios']})", por, proyecto=p["id"])
    return f"Alta de {p['nombre']}: proyecto con {n} tareas de plantilla"


def _cadena(d, t):
    """La tarea y todo lo que necesita (dependencias abiertas), en orden de ejecución."""
    ids = {y["id"]: y for y in d.tarjetas}
    orden, vistos = [], set()

    def visitar(y):
        if y["id"] in vistos:
            return
        vistos.add(y["id"])
        for dep in y.get("depende") or []:
            if dep in ids and ids[dep]["estado"] not in ("hecha", "descartada"):
                visitar(ids[dep])
        orden.append(y)
    visitar(t)
    return orden


def _encargar(d, x, por):
    """Encarga a la IA una tarea (o la tarea y todo lo que necesita: el YOLO de Kanvas). Queda en encargos.md."""
    _solo_personas(d, por, "Los encargos los hace una persona")
    ia = d.ia
    t = d.tarjeta(x.get("id"))
    if t["estado"] in ("propuesta", "hecha", "descartada"):
        raise Error("Solo se encarga algo aprobado y sin terminar")
    cadena = _cadena(d, t) if x.get("cadena") else [t]
    for y in cadena:
        if y["estado"] == "propuesta":
            y["estado"] = "pendiente"
        y["quien"] = ia if not y.get("quien") else (y["quien"] if ia in y["quien"].split("+") else y["quien"] + "+" + ia)
        y["encargo"] = {"cuando": ahora(), "por": por, "raiz": t["id"]}
        y["yolo"] = len(cadena) > 1 or None
        y["yolo_final"] = (y is t and len(cadena) > 1) or None
    p = d.proyecto(t["proyecto"])
    lista = "; ".join(f"{y['id']} «{y['titulo'][:60]}»" for y in cadena)
    texto = (f"Proyecto «{p['nombre']}»: hacer {'en este orden ' if len(cadena) > 1 else ''}{lista}. "
             f"Lee cada una con `cuartel ver ID`. "
             + (f"Las intermedias, al acabarlas: `cuartel mover ID hecha -m 'qué has hecho'`. La última ({t['id']}): " if len(cadena) > 1 else "Al acabar: ")
             + f"`cuartel terminar {t['id']} -m 'qué has hecho y dónde está'` (queda en revisión). "
             f"Si te falta algo: `cuartel preguntar ID '…'` y para. Encargado por {d.nombre(por)}.")
    nota = _txt(x.get("nota"), "nota", 600)
    if nota:
        texto += f" Indicaciones: {nota}"
    _a_cola(d.ws, f"cg-{t['id']}", texto.replace("\n", " "))
    d.cola_id = f"cg-{t['id']}"
    for y in cadena:
        _hist_t(y, f"encargada a {d.nombre(ia)}", por)
    d.anotar(f"Encargo a {d.nombre(ia)}: {lista}", por, tarjeta=t["id"], proyecto=p["id"])
    return f"Encargado a {d.nombre(ia)} ({len(cadena)} tarea{'s' if len(cadena) > 1 else ''}): está en encargos.md"


def _cola_path(ws):
    return os.path.join(ws, "encargos.md")


def _a_cola(ws, cid, texto):
    path = _cola_path(ws)
    s = open(path, encoding="utf-8").read() if os.path.isfile(path) else (
        "# Encargos a tu IA\n\nLo que encargas desde el panel. Dile a tu IA «haz los encargos» y los hará en orden.\n\n")
    if f"id:{cid} " in s:
        raise Error("Ya está encargada")
    s = s.rstrip("\n") + "\n" + f"- [ ] desde:{ahora()[:10]} | id:{cid} | tarea: {texto}" + "\n"
    with open(path + ".tmp", "w", encoding="utf-8") as fh:
        fh.write(s)
    os.replace(path + ".tmp", path)


def _horas(v):
    if v in (None, ""):
        return None
    try:
        v = float(str(v).replace(",", "."))
    except ValueError:
        raise Error("Horas: un número (1,5)") from None
    if not 0 <= v <= 500:
        raise Error("Horas fuera de rango")
    return round(v, 2)


def _comentar(t, texto, por, tipo=None):
    texto = _txt(texto, "comentario", 4000, True)
    t.setdefault("comentarios", []).append({"cuando": ahora(), "por": por, "texto": texto, **({"tipo": tipo} if tipo else {})})


def _hora_iso(v, campo):
    v = _txt(v, campo, 16, True)
    try:
        datetime.strptime(v, "%Y-%m-%dT%H:%M")
    except ValueError:
        raise Error(f"{campo}: AAAA-MM-DDTHH:MM") from None
    return v


def _tiempo(d, accion, x, por):
    _solo_personas(d, por, "El cronómetro es de las personas")

    def destino(e):
        if x.get("proyecto") is not None or x.get("tarjeta") is not None:
            tj = d.tarjeta(x["tarjeta"]) if x.get("tarjeta") else None
            e["tarjeta"] = tj["id"] if tj else None
            e["proyecto"] = tj["proyecto"] if tj else (d.proyecto(x["proyecto"])["id"] if x.get("proyecto") else None)
            e["titulo"] = tj["titulo"][:120] if tj else _txt(x.get("titulo"), "titulo", 200)
        if "nota" in x:
            e["nota"] = _txt(x.get("nota"), "nota", 300)
    if accion in ("tiempo_parar", "tiempo_empezar"):
        r = d.corriendo(por)
        parado = ""
        if r:
            r["fin"] = ahora()
            mins = _minutos(r)
            parado = f"Parado ({mins} min)"
            if mins < 1:
                d.tiempos.remove(r)
                parado = "Parado (menos de 1 min, no se guarda)"
        if accion == "tiempo_parar":
            if not r:
                raise Error("No hay ningún cronómetro en marcha")
            return parado
        e = {"id": d.nuevo_id("h"), "por": por, "inicio": ahora(), "fin": None, "proyecto": None, "tarjeta": None, "nota": None}
        destino(e)
        if not e["proyecto"]:
            raise Error("¿A qué proyecto o tarea va este tiempo?")
        d.tiempos.append(e)
        return (parado + " · " if parado else "") + "Cronómetro en marcha"
    if accion == "tiempo_nuevo":
        e = {"id": d.nuevo_id("h"), "por": x.get("quien") if x.get("quien") in d.humanos else por, "proyecto": None, "tarjeta": None, "nota": None}
        if x.get("minutos") not in (None, ""):
            try:
                mins = int(float(str(x["minutos"]).replace(",", ".")))
            except ValueError:
                raise Error("Minutos: un número") from None
            fecha = _fecha(x.get("fecha")) or ahora()[:10]
            ini = datetime.strptime(f"{fecha}T09:00", "%Y-%m-%dT%H:%M")
            e["inicio"], e["fin"] = ini.strftime("%Y-%m-%dT%H:%M"), (ini + timedelta(minutes=mins)).strftime("%Y-%m-%dT%H:%M")
        else:
            e["inicio"], e["fin"] = _hora_iso(x.get("inicio"), "inicio"), _hora_iso(x.get("fin"), "fin")
        destino(e)
        if not e["proyecto"]:
            raise Error("¿A qué proyecto o tarea va este tiempo?")
        if _minutos(e) <= 0:
            raise Error("El final tiene que ser después del inicio")
        e["manual"] = True
        d.tiempos.append(e)
        return f"Apuntados {_minutos(e)} min"
    e = next((y for y in d.tiempos if y["id"] == x.get("id")), None)
    if not e:
        raise Error("No existe esa entrada de tiempo")
    if accion == "tiempo_borrar":
        d.tiempos.remove(e)
        return "Tiempo borrado"
    c = x.get("campos") or {}
    if "inicio" in c:
        e["inicio"] = _hora_iso(c["inicio"], "inicio")
    if "fin" in c and e.get("fin"):
        e["fin"] = _hora_iso(c["fin"], "fin")
    x = {**c}
    destino(e)
    if e.get("fin") and _minutos(e) <= 0:
        raise Error("El final tiene que ser después del inicio")
    return "Tiempo guardado"


def _minutos(e):
    fin = datetime.strptime(e["fin"], "%Y-%m-%dT%H:%M") if e.get("fin") else datetime.now()
    return int((fin - datetime.strptime(e["inicio"], "%Y-%m-%dT%H:%M")).total_seconds() // 60)


def _ciclo(d, inicio):
    ids = {t["id"]: t for t in d.tarjetas}
    pila, vistos = list(ids[inicio].get("depende") or []), set()
    while pila:
        y = pila.pop()
        if y == inicio:
            return True
        if y in vistos or y not in ids:
            continue
        vistos.add(y)
        pila.extend(ids[y].get("depende") or [])
    return False
