"""Informe para el cliente: una página con lo terminado, lo que está en marcha, lo que necesitamos de él y los próximos pasos.

Solo tareas del panel, sin notas ni comentarios internos. Se guarda en privado/informes/ y se abre desde el panel;
para mandarlo en PDF, «Imprimir → Guardar como PDF» en el navegador. Nada se envía solo.
"""

import os
from datetime import datetime

from .datos import ahora, slug


def _e(s):
    return str(s or "").replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


def informe(d, p, desde, hasta, horas, por):
    ts = [t for t in d.tarjetas if t["proyecto"] == p["id"] and t["estado"] != "descartada"]
    hechas = [t for t in ts if t["estado"] == "hecha" and desde <= (t.get("hecha_el") or "") <= hasta]
    curso = [t for t in ts if t["estado"] in ("en_curso", "revision")]
    espera = [t for t in ts if t["estado"] == "esperando" and (t.get("espera") or {}).get("de") == "cliente"]
    prox = sorted([t for t in ts if t["estado"] == "pendiente"], key=lambda t: t.get("fecha") or "9999")[:8]
    hitos = [t for t in ts if t.get("hito") and t["estado"] != "hecha"]
    mins = sum(int((datetime.strptime(e["fin"], "%Y-%m-%dT%H:%M") - datetime.strptime(e["inicio"], "%Y-%m-%dT%H:%M")).total_seconds() // 60)
               for e in d.tiempos if e["proyecto"] == p["id"] and e.get("fin") and desde <= e["inicio"][:10] <= hasta)

    def f(s):
        return f"{int(s[8:10])}/{int(s[5:7])}/{s[:4]}"

    def lista(xs, extra=lambda t: ""):
        if not xs:
            return "<p class='v'>Nada en este apartado.</p>"
        return "<ul>" + "".join(f"<li>{_e(t['titulo'])}{extra(t)}</li>" for t in xs) + "</ul>"

    con_fecha = lambda t: f" <span class='v'>({f(t['fecha'])})</span>" if t.get("fecha") else ""  # noqa: E731
    horas_txt = f'<span class="k"><b>{mins / 60:.1f} h</b> dedicadas</span>'.replace(".", ",", 1) if horas and mins else ""
    html = f"""<!doctype html><html lang="es"><head><meta charset="utf-8"><title>{_e(p['nombre'])} · Estado del proyecto</title>
<meta name="viewport" content="width=device-width, initial-scale=1">
<style>body{{font:15px/1.5 -apple-system,'Segoe UI',Helvetica,Arial,sans-serif;color:#1d1d1b;background:#fff;max-width:720px;margin:32px auto;padding:0 24px}}
h1{{font-size:24px;margin:0}} .sub{{color:#6b6b66;margin:4px 0 24px}} h2{{font-size:16px;margin:26px 0 6px;color:#1f3a5f}}
ul{{margin:0;padding-left:20px}} li{{margin:3px 0}} .v{{color:#8a8a85}} .pie{{margin-top:36px;color:#8a8a85;font-size:12.5px;border-top:1px solid #e1e0d9;padding-top:10px}}
.k{{display:inline-block;background:#f0efec;border-radius:6px;padding:8px 14px;margin:0 8px 8px 0}}
button{{font:inherit;padding:6px 14px;border-radius:6px;border:1px solid #ccc;background:#fafafa;cursor:pointer}}
@media print{{button{{display:none}}}}</style></head><body>
<p><button onclick="print()">Guardar como PDF</button></p>
<h1>{_e(p['nombre'])}</h1><div class="sub">Estado del proyecto · del {f(desde)} al {f(hasta)}</div>
<div><span class="k"><b>{len(hechas)}</b> tareas terminadas</span><span class="k"><b>{len(curso)}</b> en marcha</span>{horas_txt}</div>
<h2>Lo que hemos terminado</h2>{lista(hechas, lambda t: f" <span class='v'>({f(t['hecha_el'])})</span>" if t.get('hecha_el') else '')}
<h2>En marcha</h2>{lista(curso)}
{('<h2>Lo que necesitamos de vosotros</h2>' + lista(espera, lambda t: (' · ' + _e(t['espera']['motivo'])) if t['espera'].get('motivo') else '')) if espera else ''}
<h2>Próximos pasos</h2>{lista(prox, con_fecha)}
{('<h2>Hitos</h2>' + lista(hitos, con_fecha)) if hitos else ''}
<div class="pie">{_e(d.config.get('negocio'))}</div></body></html>"""
    carpeta = os.path.join(d.ws, "privado", "informes")
    os.makedirs(carpeta, exist_ok=True)
    base = f"{slug(p['nombre'])}_{hasta}"
    with open(os.path.join(carpeta, base + ".html"), "w", encoding="utf-8") as fh:
        fh.write(html)
    return {"html": base + ".html", "pdf": None, "desde": desde, "hasta": hasta, "cuando": ahora(), "por": por, "hechas": len(hechas)}
