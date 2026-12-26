# Firmas de versiones oficiales

[← Volver a seguridad](seguridad.md)

La clave independiente SSH Ed25519 de publicaciones autentica el **commit completo** de Git (incluidos los plugins internos, instaladores y código versionado). Los addons distribuidos por Telegram conservan su firma individual y su clave separada. Un hash por sí solo no autentica al autor.

## Verificación

- El nombre de la etiqueta anotada y firmada es `kitdev-release-<rama>-<SHA completo>`.
- La clave de confianza está fijada en el verificador y en los instaladores; no se descarga del candidato.
- La etiqueta firmada debe identificar la rama y el commit exactos. Se rechazan etiquetas ausentes, ligeras, alteradas, de otra rama o de otro firmante.
- Los instaladores verifican antes de materializar un clon nuevo, actualizar o cambiar a una rama. Se aplica el SHA verificado, por fast-forward si ya existe historial. Se preservan los datos locales; si hay archivos sin rastrear, guárdalos fuera del clon antes de actualizar.
- Se requiere Git con soporte de firmas SSH y OpenSSH (`ssh-keygen`). En Termux usa `pkg install openssh` y mantén los paquetes actualizados. En Linux instala el paquete OpenSSH cliente de tu distribución.
- Al iniciar mediante el instalador se vuelve a verificar la versión local sin conexión. El despliegue informa del resultado; el botón de Telegram solo aparece para versiones válidas y el propietario debe aprobar el commit exacto.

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

Confirma el SHA y escribe la contraseña de la clave cuando se solicite. El programa verifica la firma con la clave pública oficial fijada y muestra el comando exacto `git push origin refs/tags/kitdev-release-dev-…`. Ejecuta **ese** comando después de verificarlo. Cambia `dev` por `main` para una versión estable. La herramienta no publica automáticamente; no sobrescribas tags existentes. Cada nuevo commit que se quiera instalar necesita su etiqueta, incluido el commit de merge final de main. No es necesario firmar cada commit intermedio.

Comprobación independiente desde una copia confiable del verificador:

```bash
python -m kitdev.core.release_signatures dev SHA_COMPLETO_REVISADO --fetch
```

El comando se limita a verificar; no cambia el checkout. Conserva una copia cifrada de la clave privada fuera de GitHub, Telegram y la carpeta del userbot. La clave pública y su huella sí se pueden difundir.

## Migración y límites

Un instalador anterior que no comprueba firmas no se vuelve seguro retroactivamente. La primera adquisición del instalador y su clave pública debe realizarse por un canal autenticado y revisado; no confíes en un verificador descargado del mismo candidato que necesitas autenticar. No uses `git pull` sin verificación para actualizar producción. Mientras una rama no tenga etiqueta válida para su punta actual, los instaladores nuevos bloquearán su instalación.

La firma autentica el árbol versionado de Git, no garantiza ausencia de vulnerabilidades en el código autorizado ni firma las dependencias de pip, datos locales o el sistema operativo. Un proceso ejecutado manualmente desde un checkout modificado puede eludir el instalador; la comprobación en el aviso de despliegue no es una barrera frente a un equipo comprometido. Docker, Windows y flujos manuales requieren una verificación previa confiable. La protección contra retroceso en actualizaciones es el fast-forward local; una instalación nueva no tiene historial local contra versiones antiguas. La rotación/revocación de clave y el bloqueo de dependencias son tareas separadas.
