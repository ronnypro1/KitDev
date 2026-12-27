# Inicio rápido

[← Volver al README](../README.md) · [Todas las guías](README.md)

Para tener KitDev funcionando en **3 pasos**. Necesitas unos 15 minutos. Si algo no sale, cada paso enlaza con el detalle en la [instalación](instalacion.md).

## Paso 1: Prepara lo necesario

**Python 3.11 o superior y Git.** Comprueba que los tienes:

```bash
python3 --version
git --version
```

**Tu `API_ID` y `API_HASH`.** Entra a [my.telegram.org](https://my.telegram.org), inicia sesión con tu número, abre **API development tools**, crea una aplicación (el nombre es libre) y copia el `api_id` y el `api_hash`.

> [!NOTE]
> ¿Usas **Linux**? Hay un [instalador de un solo comando](instalacion.md#linux-instalador-automático) que hace los pasos 1 y 2 por ti. ¿Usas **Android**? En Termux hay un [instalador automático](instalacion.md#instalador-automático-recomendado) que hace los pasos 1 y 2 por ti. ¿Prefieres un contenedor o un servicio? Mira [Docker](docker.md) o [Heroku](heroku.md).

## Paso 2: Instala KitDev y genera tu sesión

```bash
git clone https://github.com/ronnypro1/KitDev.git
cd KitDev
python3 -m venv venv
source venv/bin/activate
python tools/install_dependencies.py
python3 gen_session.py
```

`gen_session.py` te pide tu `API_ID`, tu `API_HASH`, tu número con código de país, el código que Telegram te envía y, si la tienes, tu contraseña de verificación en dos pasos. Al terminar, la sesión llega a tus **Mensajes guardados**, en un mensaje que dice `KitDev SESSION_STRING`. Cópiala sin los acentos graves.

Después crea el archivo de configuración y rellénalo:

```bash
cp .env.example .env
nano .env
```

```
API_ID=123456
API_HASH=tu_api_hash
SESSION_STRING=la_cadena_completa
```

> [!CAUTION]
> La `SESSION_STRING` da acceso total a tu cuenta: no la compartas ni la subas a GitHub. Mira [Seguridad](seguridad.md).

En Windows usa `python` en lugar de `python3` y activa el entorno con `venv\Scripts\Activate.ps1`. Los detalles de cada sistema están en la [instalación](instalacion.md).

## Paso 3: Arráncalo y pruébalo

```bash
python3 -m kitdev
```

En la **primera ejecución** KitDev prepara todo solo: crea tu [bot asistente](asistente.md) con BotFather y un supergrupo privado llamado **KitDev Logs**. Cuando la consola muestra «KitDev activo», el bot envía ahí el mensaje «¡KitDev se ha desplegado!».

<p align="center">
  <img src="../assets/inicio-despliegue.webp" alt="Mensaje «¡KitDev se ha desplegado!» del bot asistente, con la animación de la consola" width="460" height="468">
  <br><sub>El mensaje de despliegue, con la animación de la consola.</sub>
</p>

Ahora pruébalo en cualquier chat:

- Escribe `.alive` para ver el estado, el tiempo encendido y las versiones.
- Escribe `.help` para abrir el menú de ayuda, con botones.
- Abre el chat de tu bot asistente y pulsa **Iniciar**: el menú `/start` es donde cambias tus ajustes.

<p align="center">
  <img src="../assets/inicio-alive.webp" alt="Respuesta de .alive: tiempo encendido y versiones de Python, Kurigram y la base de datos" width="420" height="164">
  <br><sub>La respuesta de <code>.alive</code>.</sub>
</p>

<p align="center">
  <img src="../assets/inicio-help.webp" alt="Menú .help del asistente con las cifras de plugins, addons y comandos, y los botones Plugins, Addons, Ajustes y Cerrar" width="380" height="547">
  <br><sub>El menú <code>.help</code>, con botones.</sub>
</p>

<p align="center">
  <img src="../assets/inicio-start.webp" alt="Menú /start del bot asistente con los botones Idioma, Ajustes, Stats, Broadcast, Zona horaria y Cambiar foto del bot" width="460" height="251">
  <br><sub>El menú <code>/start</code> de tu bot asistente.</sub>
</p>

Para detenerlo usa `Ctrl+C`. Si cierras la terminal, KitDev se detiene: para dejarlo siempre encendido mira [Segundo plano](segundo-plano.md).

## Y ahora, ¿qué?

- Mira todos los [comandos](../README.md#comandos) y escribe `.help` para verlos en Telegram.
- Guarda tus datos en [MongoDB o PostgreSQL](base-de-datos.md) si no quieres SQLite.
- Instala [addons](addons.md) o [crea tus plugins](plugins.md).
- Lee [Privacidad y datos](privacidad.md) y [Seguridad](seguridad.md) antes de dárselo a más gente.
- Resuelve dudas en las [preguntas frecuentes](faq.md).

## ¿Sigues con dudas?

- Prueba el buscador de la web (`Ctrl + K`) y la guía de [Solución de problemas](solucion-de-problemas.md).
- Abre un [issue en GitHub](https://github.com/ronnypro1/KitDev/issues) con tu sistema, tu versión de Python y el error. **No incluyas tu sesión ni tu `.env`**.
- Sigue las novedades en el canal oficial: [@kitDev_userbot](https://t.me/kitDev_userbot).

No se ofrece soporte personal (mira el [aviso legal](../README.md#aviso-legal)): la vía es un issue.

---

[← Volver al README](../README.md) · [Todas las guías](README.md)
