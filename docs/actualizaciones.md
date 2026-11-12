# Mensaje de despliegue y actualizaciones

[← Volver al README](../README.md) · [Todas las guías](README.md)

Cuando KitDev termina de arrancar y la consola muestra **KitDev activo**, el bot asistente envía al grupo de logs **un GIF de la consola** (el logo, las versiones y los plugins cargados) con este texto debajo:

> 🚀 **¡KitDev se ha desplegado!**
>
> 👤 **User:** tu nombre
> 🤖 **Asistente:** @tu_bot
> 💬 **Soporte:** @kitDev_userbot

En el GIF solo se mueve la barra de progreso: se llena y, ya llena, le pasa un destello de luz una y otra vez. Lo demás queda quieto. El GIF dura unos 15 segundos y se repite desde el principio, así que cada vuelta la barra vuelve a llenarse. Pesa unos 300 KB y se dibuja con Pillow, sin programas extra.

Todo va en un solo mensaje, y si hay actualizaciones, el botón queda debajo. El soporte es el canal oficial del userbot, el mismo que firma el pie de cada ayuda. Si el asistente no está disponible, el mensaje se envía con tu cuenta, sin la línea del asistente y sin botones. Si Telegram rechaza el GIF, o no se puede dibujar, se envía la misma imagen sin movimiento; y si tampoco, solo el texto.

## Botón «Actualización disponible»

Al arrancar, KitDev ejecuta `git fetch` para ver si el repositorio tiene commits nuevos. Si los hay, el mensaje lleva debajo el botón **Actualización disponible**. Si no hay cambios, no sale ningún botón.

1. Toca el botón: el asistente envía una **imagen estilo Carbon** con los commits nuevos (hash, mensaje, autor y hace cuánto) y el botón **Actualizar ahora**.
2. Toca **Actualizar ahora**: se ejecuta `git pull --ff-only` y el userbot se **reinicia por completo**. Al volver a arrancar, envía de nuevo el mensaje de despliegue.

Solo tú puedes usar los botones. La imagen muestra hasta 12 commits; si hay más, lo resume en una línea.

## Cuándo no aparece el botón

No se muestra nada, sin errores, en estos casos:

- El repositorio es **privado** (o no hay credenciales): KitDev nunca pide usuario ni contraseña, simplemente no puede consultar. Cuando el repositorio sea público aparecerá solo.
- No hay conexión, o la carpeta no es un clon de git, o estás en un HEAD suelto.
- Ya tienes la última versión.

La rama que se consulta es la **rama de seguimiento** de la que tienes activa (`origin/dev` si estás en `dev`). Si no tiene rama de seguimiento, usa `origin/<tu rama>`.

## Al actualizar

- **`requirements.txt` cambió:** antes de reiniciar se ejecuta `pip install -r requirements.txt` con el mismo Python del userbot. Si falla, el código ya está actualizado pero **no se reinicia**, y se muestra el error.
- **Historial reescrito:** si tu copia tiene commits propios y el remoto cambió su historial (por ejemplo un `commit --amend` con force push), `git pull --ff-only` no puede avanzar. KitDev te lo avisa y **no toca nada**; en ese caso actualiza a mano, por ejemplo con `git reset --hard origin/<rama>` (esto descarta los commits locales).
- **Cambios locales** en archivos que el remoto también modifica hacen fallar el pull; se muestra el motivo.
- `data/` y `.env` no se tocan: están fuera de Git.

---

[← Volver al README](../README.md) · [Todas las guías](README.md)
