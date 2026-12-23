"""Datos de ejemplo («Estudio Demo») para trastear el primer día. Todo lo de ejemplo lleva "demo": true y se borra
con `cuartel borrar-demo` (o lo borra tu IA en la entrevista de bienvenida). Nombres y empresas inventados."""

from datetime import date, timedelta

from .datos import ahora

SERVICIOS = [
    # (id, área, nombre, precio, tipo, desde, etiqueta, plantilla)
    ("web-corporativa", "Webs", "Web corporativa", 1200, "único", True, "Proyecto web", "pl-web-nueva"),
    ("tienda-online", "Webs", "Tienda online", 1900, "único", True, "Proyecto web", "pl-web-nueva"),
    ("mantenimiento", "Mantenimiento", "Mantenimiento web mensual", 60, "mes", False, "Mantenimiento", "pl-mantenimiento"),
    ("hosting", "Mantenimiento", "Hosting y dominio", 120, "año", False, "Hosting y dominio", None),
    ("hora", "Horas", "Hora de trabajo o consultoría", 50, "hora", False, "Trabajos puntuales", None),
    ("bono", "Horas", "Bono de 5 horas", 225, "pack", False, "Trabajos puntuales", None),
    ("seo", "Marketing", "SEO mensual", 250, "mes", False, None, None),
]

PLANTILLAS = [
    {"id": "pl-web-nueva", "nombre": "Web nueva", "etiqueta": "Proyecto web", "tareas": [
        {"t": "Reunión de arranque", "dia": 0, "horas": 1, "sub": ["Preparar preguntas", "Crear carpeta del cliente"]},
        {"t": "Recopilar textos, fotos y accesos", "dia": 3, "horas": 1, "sub": []},
        {"t": "Diseño de la portada", "dia": 10, "horas": 6, "sub": []},
        {"t": "Aprobación del diseño", "dia": 14, "hito": True, "sub": []},
        {"t": "Maquetar el resto de páginas", "dia": 24, "horas": 12, "sub": []},
        {"t": "Textos legales, SEO básico y analítica", "dia": 27, "horas": 2, "sub": []},
        {"t": "Lanzamiento", "dia": 30, "hito": True, "sub": ["Copia de seguridad", "Revisar en el móvil", "Avisar al cliente"]},
        {"t": "Formación al cliente", "dia": 33, "horas": 1, "sub": []},
        {"t": "Pedir reseña", "dia": 40, "sub": []},
    ]},
    {"id": "pl-mantenimiento", "nombre": "Mantenimiento mensual", "etiqueta": "Mantenimiento", "tareas": [
        {"t": "Actualizar plugins y comprobar la web", "dia": 0, "horas": 1, "sub": []},
        {"t": "Copia de seguridad del mes", "dia": 0, "sub": []},
        {"t": "Informe del mes al cliente", "dia": 2, "horas": 0.5, "sub": []},
    ]},
]


def cargar(d):
    """Mete el Estudio Demo en `d` (no guarda). Fechas alrededor de hoy para que Mi semana tenga vida."""
    hoy = date.today()
    f = lambda n: (hoy + timedelta(days=n)).isoformat()  # noqa: E731
    personas = list(d.humanos)
    yo = personas[0]
    otra = personas[1] if len(personas) > 1 else yo
    ia = d.ia
    for s in SERVICIOS:
        if not any(x["id"] == s[0] for x in d.servicios):
            d.servicios.append({"id": s[0], "area": s[1], "nombre": s[2], "precio": s[3], "tipo": s[4], "desde": s[5], "etiqueta": s[6],
                                "plantilla": s[7], "nota": None, "fuente": "ejemplo", "demo": True})
    for pl in PLANTILLAS:
        if not any(x["id"] == pl["id"] for x in d.plantillas):
            d.plantillas.append({**pl, "origen": "ejemplo", "creada": ahora(), "por": yo, "demo": True})
    g = d.config["grupos"]
    clientes, propios = g[0], g[1] if len(g) > 1 else g[0]
    casa = next((x for x in g if "casa" in x.lower()), g[-1])
    proyectos = [
        ("panaderia-la-espiga", "Panadería La Espiga (ejemplo)", clientes, "cliente", ["Proyecto web"], "Web corporativa", True),
        ("clinica-sonrisas", "Clínica Sonrisas (ejemplo)", clientes, "cliente", ["Mantenimiento", "Hosting y dominio"], "Mantenimiento web · Hosting", False),
        ("ferreteria-ruiz", "Ferretería Ruiz (ejemplo)", clientes, "cliente", ["Trabajos puntuales"], "Bono de horas", False),
        ("mi-marca", "Mi web y mi marca (ejemplo)", propios, "propio", [], "", True),
        ("administracion", "Administración (ejemplo)", propios, "propio", [], "", False),
        ("casa", "Casa y familia (ejemplo)", casa, "propio", [], "", False),
    ]
    for i, (pid, nombre, grupo, tipo, etq, serv, fav) in enumerate(proyectos):
        if any(p["id"] == pid for p in d.proyectos):
            continue
        d.proyectos.append({"id": pid, "nombre": nombre, "tipo": tipo, "grupo": grupo, "servicios": serv, "etiquetas": etq,
                            "asana": [], "asana_hist": [], "nota": None, "favorito": fav, "orden": i, "creado": ahora(), "por": yo, "demo": True})
    d.proyectos[[p["id"] for p in d.proyectos].index("clinica-sonrisas")].update(
        {"renovacion": f(20), "semaforo": {"color": "verde", "nota": "Contentos con el mantenimiento", "cuando": f(-3), "por": yo}})
    d.proyectos[[p["id"] for p in d.proyectos].index("ferreteria-ruiz")].update(
        {"cobro": "Factura de noviembre sin pagar", "semaforo": {"color": "amarillo", "nota": "Tarda en contestar", "cuando": f(-2), "por": otra}})

    def t(pid, titulo, estado, fecha=None, quien=None, **extra):
        x = {"id": d.nuevo_id("c"), "proyecto": pid, "titulo": titulo, "estado": estado, "quien": quien, "fecha": fecha, "notas": None,
             "sub": [], "origen": "ejemplo", "creada": ahora(), "por": yo, "demo": True}
        x.update(extra)
        d.tarjetas.append(x)
        return x

    a = t("panaderia-la-espiga", "Reunión de arranque", "hecha", f(-12), yo, hecha_el=f(-12), hito=None)
    b = t("panaderia-la-espiga", "Recopilar textos, fotos y accesos", "esperando", f(-6), otra,
          espera={"de": "cliente", "motivo": "Faltan las fotos del obrador", "desde": f(-4)}, depende=[a["id"]])
    c = t("panaderia-la-espiga", "Diseño de la portada", "en_curso", f(2), otra, horas_est=6, depende=[a["id"]])
    t("panaderia-la-espiga", "Aprobación del diseño", "pendiente", f(5), yo, hito=True, depende=[c["id"]])
    t("panaderia-la-espiga", "Maquetar el resto de páginas", "pendiente", f(15), otra, horas_est=12, depende=[c["id"], b["id"]])
    t("panaderia-la-espiga", "Proponer textos de la página «Quiénes somos» a partir de la entrevista", "revision", f(-1), ia,
      comentarios=[{"cuando": ahora(), "por": ia, "tipo": "resumen", "texto": "He escrito tres versiones (corta, media y larga) a partir de las notas de la reunión. Están en la descripción de la tarea."}],
      notas="Versión corta: «Pan de masa madre desde 1987, hecho cada mañana en el barrio.» · Versión media: «Desde 1987 amasamos cada mañana en el barrio. Masa madre, harina buena y tiempo: no conocemos otra receta.» · Versión larga: «En 1987 encendimos el horno por primera vez y no lo hemos apagado. Seguimos en la misma calle, con la misma masa madre y con vecinos que venían de pequeños y ahora traen a sus hijos. Hacemos pan despacio, como se ha hecho siempre.»")
    t("panaderia-la-espiga", "Añadir un mapa con la tienda en la página de contacto", "propuesta", None, ia)
    t("clinica-sonrisas", "Actualizar plugins y comprobar la web", "pendiente", f(1), yo, repetir="mes", horas_est=1)
    t("clinica-sonrisas", "Informe del mes al cliente", "pendiente", f(3), ia, repetir="mes")
    t("clinica-sonrisas", "Renovar el dominio", "pendiente", f(20), yo, hito=True)
    p = t("ferreteria-ruiz", "Cambiar los horarios de Navidad en la web", "hecha", f(-3), otra, hecha_el=f(-3))
    t("ferreteria-ruiz", "Revisar por qué no llegan los correos del formulario", "pendiente", f(-1), yo, horas_est=1,
      comentarios=[{"cuando": ahora(), "por": otra, "texto": "Lo comentó Pedro por teléfono el lunes."}])
    t("ferreteria-ruiz", "Ofrecerles el bono de 5 horas", "propuesta", None, ia,
      notas="Llevan 4 horas sueltas este trimestre: con el bono les sale más barato.")
    t("mi-marca", "Escribir el post de la semana", "pendiente", f(4), yo, repetir="semana")
    t("mi-marca", "Preparar el guion del vídeo de enero", "pendiente", f(9), yo, pregunta=None)
    q = t("mi-marca", "Resumir las 3 mejores ideas del cuaderno de este mes", "en_curso", f(0), ia)
    q["pregunta"] = "¿Las quieres pensando en LinkedIn o en el blog?"
    q["comentarios"] = [{"cuando": ahora(), "por": ia, "tipo": "pregunta", "texto": q["pregunta"]}]
    t("administracion", "Presentar el IVA del trimestre", "pendiente", f(12), yo, hito=True, repetir="trimestre")
    t("administracion", "Pasar las facturas de gastos al gestor", "pendiente", f(6), otra, repetir="mes")
    t("casa", "Pasar la ITV del coche", "pendiente", f(8), yo)
    t("casa", "Renovar el seguro de casa", "pendiente", f(25), otra, hito=True)
    t("casa", "Comprar el regalo de cumpleaños de la abuela", "pendiente", f(2), yo)
    # algo de tiempo contado
    for dd, mins, pid, quien, tid in ((-3, 90, "panaderia-la-espiga", otra, c["id"]), (-2, 45, "ferreteria-ruiz", otra, p["id"]),
                                      (-1, 120, "panaderia-la-espiga", otra, c["id"]), (-1, 30, "clinica-sonrisas", yo, None)):
        ini = f"{f(dd)}T10:00"
        fin_h = 10 + mins // 60
        d.tiempos.append({"id": d.nuevo_id("h"), "por": quien, "inicio": ini, "fin": f"{f(dd)}T{fin_h:02d}:{mins % 60:02d}",
                          "proyecto": pid, "tarjeta": tid, "nota": None, "manual": True, "demo": True})
    d.anotar("Datos de ejemplo cargados (Estudio Demo). Bórralos con «cuartel borrar-demo» cuando quieras.", yo)


def borrar(d):
    antes = len(d.proyectos), len(d.tarjetas)
    d.proyectos = [p for p in d.proyectos if not p.get("demo")]
    ids = {p["id"] for p in d.proyectos}
    d.tarjetas = [t for t in d.tarjetas if not t.get("demo") and t["proyecto"] in ids]
    d.tiempos = [e for e in d.tiempos if not e.get("demo")]
    d.plantillas = [p for p in d.plantillas if not p.get("demo")]
    d.servicios = [s for s in d.servicios if not s.get("demo")]
    return antes[0] - len(d.proyectos), antes[1] - len(d.tarjetas)
