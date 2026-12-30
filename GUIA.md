# Guía paso a paso del Cuartel General

Todo lo que necesitas para tenerlo funcionando, aunque nunca hayas abierto una terminal. Está abierta: guárdala o compártela con quien quieras.

## Antes de empezar

- **Un ordenador** con Windows 10 u 11, Mac o Linux. El móvil viene después.

- **Diez minutos** para instalarlo y otros diez para que tu IA te lo deje montado.

- **Una IA de las que usan la terminal**, si quieres que trabaje dentro: Claude Code (con Claude Pro o Max), Codex (con ChatGPT Plus) o Gemini CLI. Si no tienes ninguna, el panel funciona igual a mano y puedes añadirla cuando quieras.

**Mini glosario.** *Terminal:* la ventana negra donde se escriben órdenes; solo vas a copiar y pegar. *Agente de IA:* una IA que, además de hablar, puede hacer cosas en tu ordenador (con tu permiso). *Claude Code y Codex:* los agentes de Claude y de ChatGPT.

## Instalar en Windows

1. Pulsa la tecla Windows, escribe **PowerShell** y ábrelo.

2. Copia esta línea, pégala (clic derecho) y pulsa Enter. Instala `uv`, el instalador de programas de Python:

   ```
   powershell -ExecutionPolicy ByPass -c "irm https://astral.sh/uv/install.ps1 | iex"
   ```

3. **Cierra PowerShell y vuelve a abrirlo** (para que encuentre lo que acabas de instalar).

4. Instala el Cuartel General:

   ```
   uv tool install git+https://github.com/CarlosAlvarezBaena/cuartel-general
   ```

   Si te dice que no encuentra `git`, instálalo con `winget install Git.Git`, cierra PowerShell, ábrelo y repite este paso.

5. Crea tu carpeta y tu Cuartel. Te preguntará el nombre de tu negocio, quiénes lo vais a usar y cómo quieres llamar a tu IA:

   ```
   mkdir mi-cuartel
   cd mi-cuartel
   cuartel init
   ```

6. Ábrelo:

   ```
   cuartel servir
   ```

   Se abre solo en tu navegador. Mientras esa ventana esté abierta, el Cuartel está encendido. Para cerrarlo, Ctrl + C.

## Instalar en Mac

1. Pulsa Cmd + Espacio, escribe **Terminal** y ábrela.

2. Pega esta línea y pulsa Enter:

   ```
   curl -LsSf https://astral.sh/uv/install.sh | sh
   ```

3. Cierra la Terminal y vuelve a abrirla.

4. Instala el Cuartel General:

   ```
   uv tool install git+https://github.com/CarlosAlvarezBaena/cuartel-general
   ```

5. Crea tu carpeta y tu Cuartel:

   ```
   mkdir mi-cuartel
   cd mi-cuartel
   cuartel init
   ```

6. Ábrelo:

   ```
   cuartel servir
   ```

**La próxima vez** solo tienes que abrir la terminal y escribir `cd mi-cuartel` y `cuartel servir`.

## Que tu IA te lo deje montado

1. Abre tu IA **en la carpeta mi-cuartel**. Con Claude Code: abre la terminal, `cd mi-cuartel` y `claude`. Con Codex: `cd mi-cuartel` y `codex`.

   Si Claude te pregunta si confías en esta carpeta, dile que sí: así podrá apuntar tareas sin pedirte permiso cada vez.

2. Escríbele:

   ```
   Lee AGENTS.md y hazme la entrevista de bienvenida
   ```

3. Te hará unas preguntas de una en una: qué vendes y a qué precio, qué clientes tienes, qué proyectos propios llevas, qué cosas de casa quieres tener a mano y cómo te organizas hoy. Si usas Asana, te ofrecerá traerlo.

4. Al acabar, borra el ejemplo y te deja tus proyectos y tus primeras tareas como **propuestas**. Las apruebas o las descartas en el panel.

**Frases que funcionan:**

"¿Qué tengo hoy?" · "Apúntame que tengo que llamar a la gestoría el jueves" · "Haz los encargos" · "Prepárame el informe de este mes de [cliente]" · "Crea el proyecto de [cliente] con la plantilla de Web nueva, empezando el lunes"

## Tu primera semana

- **Cada mañana**, abre "Mi semana" (o pregúntale a tu IA "¿qué tengo hoy?").

- **Aprueba o descarta** las propuestas de tu IA. Si una no te convence, "Pedir cambios".

- **Usa el cronómetro** en todo, aunque sea una semana. Te vas a sorprender.

- **Encárgale algo** a tu IA desde una tarea (botón 🌙 Encargar) y, al final del día, dile "haz los encargos".

- **Apaga lo que no uses** en "Ajustes": si no quieres cronómetro, fuera.

## En el móvil

El Cuartel solo escucha en tu ordenador, para que nadie de fuera pueda entrar. Para usarlo desde el móvil sin abrirlo a internet:

1. Instala **Tailscale** (gratis) en el ordenador y en el móvil, con la misma cuenta.

2. En el ordenador, abre el Cuartel así:

   ```
   cuartel servir --tailscale
   ```

   Te dirá la dirección (empieza por http://100.…). Ábrela en el móvil.

3. **Como app:** en el iPhone, "Compartir → Añadir a pantalla de inicio". En Android, hace falta activar HTTPS en Tailscale (en su consola, "HTTPS Certificates") y lanzar `tailscale serve --bg --https=443 http://127.0.0.1:8771`; luego, en Chrome, "Instalar aplicación".

El ordenador tiene que estar encendido. Si quieres el Cuartel 24 horas (y que tu IA haga encargos de noche), lo ideal es un miniPC o un servidor pequeño.

## Si algo falla

### "cuartel" no se reconoce como un comando

Cierra la terminal y vuelve a abrirla. Si sigue, prueba con `uvx --from git+https://github.com/CarlosAlvarezBaena/cuartel-general cuartel servir`.

### "Aquí no hay ningún Cuartel General"

Estás en otra carpeta. Escribe `cd mi-cuartel` y vuelve a probar.

### El navegador dice que no puede conectar

La ventana de la terminal donde lanzaste `cuartel servir` tiene que seguir abierta. Si la cerraste, vuelve a lanzarlo.

### Windows pregunta por el cortafuegos

Con `cuartel servir` normal no debería: solo escucha en tu propio ordenador. Si lo pregunta con `--tailscale`, permite el acceso en redes privadas.

### He borrado algo sin querer

Botón "↶ Deshacer", arriba. Y en `privado/copias/` tienes una copia de cada día de los últimos 30.

¿Otra cosa? Escríbeme a [hola@carlosalvarez.es](mailto:hola@carlosalvarez.es?subject=Duda%20con%20el%20Cuartel%20General) y me lo cuentas.

## ¿Te lo instalo yo?

Si prefieres que te lo deje montado (instalación, tus proyectos, tus servicios y precios, importar tu Asana y una sesión para enseñarte a usarlo): **75 € + IVA la hora** o **300 € + IVA el bono de 5 horas**. [Escríbeme](mailto:hola@carlosalvarez.es?subject=Instalar%20el%20Cuartel%20General) y lo vemos.
