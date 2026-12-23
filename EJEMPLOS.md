# Tres ejemplos

Salen del «Estudio Demo», el negocio inventado que trae el programa. Puedes repetirlos en cuanto lo instales: no rompes nada real.

En cada uno está **lo que le dices a tu IA**, con tus palabras, y lo que ella hace por debajo. Todo se puede hacer también a mano en el panel.

## 1. Una web parada porque faltan las fotos

La panadería no ha mandado las fotos del obrador. La tarea está en «Stand-by», con el motivo y desde qué día esperas, y lo que depende de ella sale bloqueado.

> «¿Qué tengo parado y por culpa de quién?»

```bash
cuartel semana
cuartel ver c0002
```

Si quieres escribir al cliente, tu IA te deja el correo en borrador. Lo envías tú.

![Tablero de un proyecto](docs/img/tablero.webp)

## 2. Unos textos que escribe tu IA

Le encargas los textos de «Quiénes somos». Escribe tres versiones y deja la tarea **en revisión**, con un resumen. Tú pulsas «Dar por hecha» o «Pedir cambios». Hasta entonces, no está terminada: la IA no puede cerrarla sola.

> «Propón los textos de la página de contacto de la panadería.»

```bash
cuartel nueva panaderia-la-espiga "Textos de la página de contacto"
```

Entra como **propuesta**. Cuando la apruebes y la termine:

```bash
cuartel terminar ID -m "Dos versiones, en la descripción"
```

![Una tarea en revisión](docs/img/revision-ia.webp)

## 3. Una factura sin pagar y un dominio que caduca

En la cartera ves a cada cliente en una línea: la factura que no ha pagado la ferretería, el dominio de la clínica que se renueva pronto y las horas que llevas este mes con cada uno.

> «¿A qué cliente tengo que hacerle caso hoy, y por qué?»

![Cartera de clientes](docs/img/cartera.webp)

## Y para lo de casa

> «Apúntame que hay que pasar la ITV antes de fin de mes.»

Sale en «Mi semana», junto a lo del trabajo.
