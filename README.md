# Cuartel General

**Tu panel de proyectos y clientes, en tu ordenador, que mantiene al día la IA que tú elijas.**

Gratis y abierto (licencia MIT). Sin cuentas, sin cuotas y sin nube obligatoria. Tus datos viven en un fichero de tu
ordenador que puedes abrir, copiar y llevarte. Si mañana cambias de IA, o si mañana desaparezco yo, tu Cuartel sigue
funcionando igual.

> Lo hice para Nazaret y para mí, después de siete años con Asana. Lo que fallaba no era Asana: hacía falta alguien que lo tuviera al día.
> Lo cuento en [carlosalvarez.es/cuartel-general](https://carlosalvarez.es/cuartel-general).

**[Guía paso a paso](GUIA.md)** (también si nunca has abierto una terminal) · **[Tres ejemplos](EJEMPLOS.md)** · [Novedades](CHANGELOG.md)

![Mi semana: lo de todos tus proyectos, de un vistazo](docs/img/mi-semana.webp)

*Todas las capturas son del «Estudio Demo» de ejemplo que trae el programa.*

## Qué hace

- **Mi semana:** lo vencido, lo de las próximas dos semanas, lo que tienes que revisar y lo que te propone tu IA, de todos tus proyectos a la vez.
- **Proyectos agrupados** (clientes, propios, casa y familia…), con favoritos, colores y etiquetas.
- **Cada proyecto** en tablero (con arrastrar y soltar, también en el móvil), lista, calendario, tiempo, dependencias, datos e historial.
- **Tu IA trabaja dentro, con reglas claras:** lo que crea entra como *propuesta* y tú decides; lo que termina queda *en revisión*
  con un resumen; si le falta algo, te *pregunta*. Le puedes encargar tareas desde el panel (también en cadena).
- **Cronómetro** por persona y horas estimadas frente a reales, por tarea, proyecto y cliente. Carga de trabajo por día.
- **Plantillas** con fechas relativas e hitos (el día 0 es cuando empieza el proyecto). Cualquier proyecto se guarda como plantilla.
- **Cartera de clientes** con semáforo, próximo hito, renovaciones, cobros pendientes y horas del mes.
- **Catálogo de servicios y precios.** Cuando un cliente acepta, se crea su proyecto con las tareas de cada servicio.
- **Informe para el cliente** (lo terminado, en marcha, lo que necesitas de él y los próximos pasos), listo para guardar en PDF.
- **Tareas que se repiten** (semana, mes, trimestre, año), comentarios, avisos, deshacer y buscador.
- **Importador de Asana:** lo activo entra como propuestas y lo viejo, al archivo, buscable y rescatable.
- **App en el móvil y el ordenador** (se instala desde el navegador).
- **Cada persona enciende o apaga** las funciones que no usa, para que el panel quede limpio.
- **Copia de seguridad diaria** automática (las 30 últimas).

## Qué NO hace (para que no haya sorpresas)

- No es una web con cuenta y cuota. Se instala, y la primera vez hay que abrir la terminal (son tres líneas para copiar y pegar).
- Está pensado para negocios de 1 a 5 personas de confianza: no hay permisos por usuario.
- No sincroniza con Asana en directo: lo importa una vez y ya.
- No factura ni envía correos solo. Tu IA puede dejarte borradores; los mandas tú.

## Instalación

Necesitas un ordenador con Windows, Mac o Linux. La IA es opcional: el panel funciona igual a mano.

**1. Instala `uv`** (el instalador de programas de Python; si ya tienes Python 3.9 o superior, salta al paso 2 y usa `pip`):

```bash
# Mac y Linux
curl -LsSf https://astral.sh/uv/install.sh | sh
# Windows (PowerShell)
powershell -ExecutionPolicy ByPass -c "irm https://astral.sh/uv/install.ps1 | iex"
```

**2. Instala el Cuartel General:**

```bash
uv tool install git+https://github.com/CarlosAlvarezBaena/cuartel-general
# o, con pip:  pip install git+https://github.com/CarlosAlvarezBaena/cuartel-general
```

Si te dice que no encuentra `git`: en Windows, `winget install Git.Git`; después cierra la terminal, ábrela y repite este paso.

**3. Crea tu Cuartel y ábrelo:**

```bash
mkdir mi-cuartel
cd mi-cuartel
cuartel init      # te pregunta el nombre de tu negocio, quiénes sois y cómo se llama tu IA
cuartel servir    # se abre en tu navegador: http://localhost:8771
```

Empieza con un «Estudio Demo» de ejemplo para que trastees. Lo quitas con `cuartel borrar-demo`.

## Con tu IA

Abre tu IA de programación en la carpeta de tu Cuartel (Claude Code, Codex de ChatGPT, Gemini CLI, Cursor…) y dile:

> Lee AGENTS.md y hazme la entrevista de bienvenida.

En unos 10 minutos te pregunta qué vendes, qué clientes tienes y cómo trabajas, borra el ejemplo y te deja tus
proyectos y tus primeras tareas como propuestas para que las apruebes. A partir de ahí:

- «¿Qué tengo hoy?»
- «Apúntame que tengo que llamar a la gestoría el jueves.»
- «Haz los encargos» (lo que le hayas encargado desde el panel).

`AGENTS.md` es el estándar que leen casi todas las IA de programación, y para Claude Code se instala también una skill.
La IA usa las mismas órdenes que puedes usar tú (`cuartel estado`, `cuartel semana`, `cuartel nueva`…; lista completa con `cuartel --help`).

## En el móvil

El Cuartel escucha solo en tu ordenador. Para abrirlo desde el móvil sin exponerlo a internet, usa
[Tailscale](https://tailscale.com) (gratis para uso personal):

```bash
cuartel servir --tailscale
```

Y para instalarlo como app (icono y pantalla completa), activa HTTPS en Tailscale y usa
`tailscale serve --bg --https=443 http://127.0.0.1:8771`. En el iPhone basta con «Compartir → Añadir a pantalla de inicio».
Está explicado en la [guía](GUIA.md#en-el-móvil).

## Tus datos

Todo está en la carpeta que creaste con `cuartel init`:

| Fichero | Qué es |
|---|---|
| `cuartel.json` | Proyectos, tareas, plantillas, tiempos, servicios y configuración. Texto legible. |
| `encargos.md` | Lo que le encargas a tu IA desde el panel. |
| `privado/copias/` | Una copia de seguridad al día (las 30 últimas). |
| `privado/` | Historial importado, deshacer e informes. |
| `AGENTS.md`, `CLAUDE.md` | Las instrucciones para tu IA. Puedes cambiarlas. |

El panel no envía nada a ningún sitio, ni usa cookies ni analítica. Si usas una IA, lo que le pases lo lee esa IA.
Pero los ficheros son tuyos: si mañana te cambias a otra, abre el cuaderno y sigue.

## ¿Te lo instalo yo?

Si prefieres que te lo deje montado (instalación, tus proyectos, tus servicios y precios, importar tu Asana y una sesión
para enseñarte a usarlo), lo hago por horas: [carlosalvarez.es/cuartel-general](https://carlosalvarez.es/cuartel-general).

## Lo que viene

- Conexión por MCP y «modo conversación» para usarlo desde cualquier chat de IA, sin terminal.
- Instalador de doble clic para Windows y Mac.
- Guía para tenerlo encendido 24 horas en un miniPC o un servidor propio.
- Importar desde Trello, CSV y Toggl.

## Créditos

- La forma de trabajar con la IA (propuestas, revisión, preguntas, dependencias y encargos en cadena) viene de
  [Kanvas](https://github.com/XMihura/Kanvas), de XMihura (MIT).
- La letra de los títulos es [Patrick Hand](https://fonts.google.com/specimen/Patrick+Hand), de Patrick Wagesreiter (licencia OFL).
- Nació dentro de mi asistente, montado sobre [Claudia OS](https://github.com/sergi-rz/claudia-os) de Sergi Ruiz (MIT).

## Licencia

MIT. Úsalo, cámbialo y compártelo. Ver [LICENSE](LICENSE).
