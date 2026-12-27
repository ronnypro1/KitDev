# Firmas de versiones oficiales

[← Volver a seguridad](seguridad.md)

La clave independiente SSH Ed25519 de publicaciones autentica el **commit completo** de Git (incluidos los plugins internos, instaladores y código versionado). Los addons distribuidos por Telegram conservan su firma individual y su clave separada. Un hash por sí solo no autentica al autor.

## Verificación

- El nombre de la etiqueta anotada y firmada es `kitdev-release-<rama>-<SHA completo>`.
- La clave de confianza está fijada en el verificador y en los instaladores; no se descarga del candidato.
- La etiqueta firmada debe identificar la rama y el commit exactos. Se rechazan etiquetas ausentes, ligeras, alteradas, de otra rama o de otro firmante.
- Los instaladores verifican antes de materializar un clon nuevo, actualizar o cambiar a una rama. Se aplica el SHA verificado, por fast-forward si ya existe historial. Se preservan los datos locales; si hay archivos sin rastrear, guárdalos fuera del clon antes de actualizar.
- Se requiere Git con soporte de firmas SSH y OpenSSH (`ssh-keygen`). En Termux usa `pkg install openssh` y mantén los paquetes actualizados. En Linux instala el paquete OpenSSH cliente de tu distribución.
- Al instalar o actualizar, el usuario solo elige la acción. La firma se verifica automáticamente con la clave pública fijada; no se pide que confirme un SHA, firme, tenga la clave privada ni conozca su contraseña. La confirmación de cambios de rama es independiente (especialmente al entrar en `dev`).
- Al iniciar se verifica la etiqueta local sin conexión. Si falta (por ejemplo, tras actualizar con un instalador antiguo o clonar sin etiquetas), se intenta descargar únicamente la etiqueta exacta de la rama y el commit instalados desde `origin`, sin preguntas de firma y con tiempo de espera limitado. No se cambia el checkout ni se sustituye una etiqueta local inválida. Si no se puede obtener o verificar, el instalador bloquea el arranque y un arranque manual informa «Sin verificar».
- En Telegram solo se ofrece una actualización con firma válida; el propietario elige «Actualizar ahora» y se vuelve a verificar el commit exacto. No es una aprobación criptográfica del propietario de la instalación.

## Avisos de actualización en Telegram

El bot asistente consulta las versiones firmadas de la rama instalada cada 10–11 minutos aproximadamente. El aviso en el grupo de logs muestra un mensaje enriquecido con imagen Carbon, cita expandible, tabla compacta y botones nativos. La tabla indica autor, firma oficial, versión abreviada y rama. Los emojis personalizados dependen de los permisos que Telegram conceda al bot asistente; si se rechaza el formato, se reintenta sin emojis personalizados y, si es necesario, con una foto y teclado inline. Para consultar el estado del proceso en Linux utiliza `kitdev pm2 status`, incluso cuando PM2 no esté disponible directamente en tu PATH. El botón **Ver cambios** apunta al commit exacto en GitHub; mientras el repositorio sea privado necesitarás acceso de lectura para abrir ese enlace.

Pulsa **Actualizar ahora** únicamente si deseas instalar esa versión. El botón vuelve a comprobar la firma y el destino; durante la instalación se edita el mismo aviso. El mensaje de despliegue posterior al reinicio confirma la versión instalada y la verificación de addons. Si falla la instalación de dependencias, consulta las instrucciones del aviso antes de iniciar de nuevo.

## Publicar una versión (solo mantenedor)

Desde una copia de desarrollo **confiable**, después de revisar el código y probarlo, obtén el SHA actual de la rama a publicar:

```bash
git fetch origin dev main
git log -1 origin/dev
git rev-parse origin/dev
```

Firma ese SHA completo con la clave privada de publicaciones que conservas fuera del repositorio:

```bash
python tools/sign_release.py dev SHA_COMPLETO_REVISADO
```

Confirma el SHA y escribe la contraseña de la clave cuando se solicite. El programa verifica la firma con la clave pública oficial fijada y muestra el comando exacto `git push origin refs/tags/kitdev-release-dev-…`. Ejecuta **ese** comando después de verificarlo. Cambia `dev` por `main` para una versión estable. La herramienta no publica automáticamente; no sobrescribas tags existentes. Cada nuevo commit que se quiera instalar necesita su etiqueta, incluido el commit de merge final de main. No es necesario firmar cada commit intermedio. Prepara el commit estable en una rama de publicación, verifica y publica su etiqueta **antes de mover main** al commit exacto firmado; así el usuario no encuentra una punta estable sin firma. No hagas otro merge que genere un SHA diferente después de firmarlo.

Comprobación independiente desde una copia confiable del verificador:

```bash
python -m kitdev.core.release_signatures dev SHA_COMPLETO_REVISADO --fetch
```

El comando se limita a verificar; no cambia el checkout. Conserva una copia cifrada de la clave privada fuera de GitHub, Telegram y la carpeta del userbot. La clave pública y su huella sí se pueden difundir.

## PM2 en Linux

Cuando se usa el nuevo gestor PM2 del instalador, este copia el instalador desde el commit autenticado a una carpeta privada fuera del clon. PM2 inicia esa copia confiable; verifica la firma antes de ejecutar Python, también al reiniciar desde Telegram. Una firma rechazada o una instancia duplicada detiene la supervisión automática hasta que se resuelva el problema. Un PM2 antiguo iniciado directamente con Python no tiene esa barrera previa; migra según [Segundo plano](segundo-plano.md).

## Migración y límites

Un instalador anterior que no comprueba firmas no se vuelve seguro retroactivamente. La primera adquisición del instalador y su clave pública debe realizarse por un canal autenticado y revisado; no confíes en un verificador descargado del mismo candidato que necesitas autenticar. No uses `git pull` sin verificación para actualizar producción. Mientras una rama no tenga etiqueta válida para su punta actual, los instaladores nuevos bloquearán su instalación.

La firma autentica el árbol versionado de Git, no garantiza ausencia de vulnerabilidades en el código autorizado ni firma las dependencias de pip, datos locales o el sistema operativo. Un proceso ejecutado manualmente desde un checkout modificado puede eludir el instalador; la comprobación en el aviso de despliegue no es una barrera frente a un equipo comprometido. Docker, Windows y flujos manuales requieren una verificación previa confiable. La protección contra retroceso en actualizaciones es el fast-forward local; una instalación nueva no tiene historial local contra versiones antiguas. La rotación/revocación de clave y el bloqueo de dependencias son tareas separadas.

## GitHub Releases

Las versiones con nombre semántico (por ejemplo, `v0.1.0`) muestran las novedades en la sección Releases de GitHub. Son un catálogo de publicaciones: no cambian el protocolo de actualización de KitDev.

Publica una Release solo después de comprobar pruebas, confirmar que el commit estable es el esperado y verificar su etiqueta oficial `kitdev-release-main-<SHA completo>`. Desde una copia confiable, verifica con `python -m kitdev.core.release_signatures main SHA_COMPLETO_REVISADO --fetch`. Después crea una etiqueta semántica nueva para ese mismo SHA (sin forzar ni reemplazar una etiqueta existente):

```bash
git tag -a v0.1.0 SHA_COMPLETO_REVISADO -m "KitDev v0.1.0"
git push origin refs/tags/v0.1.0
```

En **Releases > Draft a new release**, selecciona la etiqueta existente, añade las novedades de [CHANGELOG.md](../CHANGELOG.md) y revisa antes de publicar. También se puede hacer con GitHub CLI usando `gh release create v0.1.0 --verify-tag --title "KitDev v0.1.0"` y las notas revisadas. No adjuntes archivos de sesión, datos, claves o una carpeta de trabajo. GitHub crea los archivos de código fuente desde el tag. La Release de un repositorio privado sigue siendo privada; no cambies la visibilidad antes de terminar la auditoría.
