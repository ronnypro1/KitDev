# Seguridad

[← Volver al README](../README.md) · [Todas las guías](README.md)

KitDev controla tu cuenta de Telegram, así que protégelo como protegerías tu contraseña. Esta guía reúne lo que conviene cuidar y cómo avisar si encuentras un fallo.


## Lo más importante

1. **La `SESSION_STRING` es tu cuenta.** Quien la tenga entra a tu cuenta sin código de verificación. No la compartas, no la subas a GitHub, no la pegues en capturas, mensajes ni logs.
2. **Protege el `.env` y la carpeta `data/`.** El `.env` ya está en el `.gitignore`; comprueba que siga así y que solo tu usuario pueda leerlo (mira el bloque de abajo). La carpeta `data/` y los backups contienen datos de terceros: mira [Privacidad y datos](privacidad.md).
3. **Activa la verificación en dos pasos** de Telegram. No invalida una sesión ya robada, pero evita que te quiten la cuenta por otras vías.
4. **Si se filtra la sesión:** en Telegram, *Ajustes → Privacidad y seguridad → Dispositivos*, cierra la sesión de KitDev y genera una nueva (mira [Generar tu sesión](instalacion.md#6-generar-tu-sesión-session_string)).
5. **Si se filtra el token del asistente:** pide uno nuevo en @BotFather con `/revoke` y actualiza el `BOT_TOKEN`.
6. **Da [sudo y fullsudo](sudo.md) con cuidado.** Un `fullsudo` tiene privilegios amplios; solo concédelo a quien te merezca tanta confianza como tú mismo. La instalación manual de addons requiere autorización del propietario y el botón de actualización también es exclusivo del propietario.
7. **El [modo dev](modo-dev.md)** está apagado por defecto. Si lo activas, usa una clave larga y única.
8. **Mantén privado el grupo de logs.** Ahí llegan errores, avisos de sanciones, copias automáticas y, si los activas, los reenvíos de privados y menciones.

```bash
chmod 600 .env
git check-ignore -v .env   # debe indicar que .env está ignorado
```

## Plugins y addons: código que corre en tu equipo

Un plugin o un addon se ejecuta con acceso a tu cuenta y a tu equipo, igual que el resto de KitDev.

- Los addons oficiales requieren una firma Ed25519 válida de la clave pública fijada en KitDev, que autentica el nombre, la versión y el SHA-256. Se verifican al arrancar y al sincronizar; no se admiten firmas inválidas ni versiones anteriores o reutilizadas con otro contenido (mientras se conserve el historial de versiones).
- La **revisión estática** detecta patrones peligrosos. Los canales oficiales y externos bloquean los avisos altos; los medios se registran. La instalación manual con `.install` requiere confirmación explícita del propietario, vinculada al archivo exacto y válida cinco minutos, incluso sin avisos.
- La revisión es una ayuda, **no una garantía**: el código ofuscado puede esquivarla. Lee el código antes de instalarlo.
- Instala solo desde fuentes que conozcas. Cambiar `ADDONS_CHANNEL` no cambia la clave de confianza oficial. Si autorizas un canal externo con `.addons channel`, el código se ejecuta con los permisos de tu cuenta; su hash no autentica al autor y activar auto permite futuras actualizaciones.
- Protege la cuenta que administra el canal oficial con verificación en dos pasos y la clave privada de firma con cifrado, una contraseña única y una copia de seguridad fuera del repositorio. Nunca compartas la clave privada.

## Tu servidor

- Entra por SSH con llave, mantén el sistema actualizado y abre solo los puertos necesarios.
- En un servidor compartido, ejecuta KitDev con un usuario sin privilegios, nunca como administrador. La imagen de [Docker](docker.md) ya corre con un usuario sin privilegios.
- En [Heroku](heroku.md), pega la sesión solo en las variables de tu app, nunca en un archivo del repositorio.
- Con una base remota ([MongoDB o PostgreSQL](base-de-datos.md)): contraseña fuerte, un rol limitado a la base de KitDev, TLS con verificación del certificado y nombre (`sslmode=verify-full` en PostgreSQL), y restringe las IP permitidas cuando el proveedor lo permita (en Atlas, la lista de IP).
- Mantén KitDev al día con el instalador verificado o con el botón de [actualizaciones](actualizaciones.md); no omitas la comprobación de firma con `git pull` directo.
- [Firmas de versiones](firmas-versiones.md): el commit de una publicación oficial se autentica mediante una clave Ed25519 independiente de los addons. Las dependencias y la confianza inicial del instalador requieren medidas adicionales.

## Uso responsable

Telegram puede limitar o banear una cuenta que haga spam o abuse de la API. Usa tu propio `API_ID` y `API_HASH`, respeta los términos de Telegram y mira el [aviso legal](../README.md#aviso-legal).

## Cómo avisar de una vulnerabilidad

Si encuentras un fallo de seguridad en KitDev:

- **No abras un issue público** con datos sensibles ni con una sesión real.
- Escribe a [contacto@darkangelbots.dev](mailto:contacto@darkangelbots.dev) o a [@darkangeldev](https://t.me/darkangeldev) con una descripción, los pasos para reproducirlo y la versión que usas.
- Si el repositorio lo tiene activado, también puedes usar el aviso privado de GitHub (*Security → Report a vulnerability*).

---

[← Volver al README](../README.md) · [Todas las guías](README.md)

## Permisos delegados y secretos

Los permisos SUDO se comprueban también al confirmar acciones. El propietario conserva el control exclusivo de credenciales, copias, restauración, modo dev, migración, instalación de addons y ajustes de privacidad. El asistente separa los pasos pendientes por usuario. Los logs y reportes ocultan tokens, sesiones, claves configuradas y URI de base de datos. La carpeta de datos y los archivos SQLite, WAL, SHM y estado tienen permisos restrictivos. El modo básico limita la captura de contactos; los errores de los controladores no publican los datos de las filas. Los archivos de estado se escriben de forma atómica con permisos privados; las migraciones conservan el archivo .env con permisos 0600 en sistemas POSIX.

## Dependencias y cadena de suministro

KitDev utiliza Python 3.11+ (preferiblemente 3.12) y fija sus 17 distribuciones
de ejecución, directas y transitivas, con SHA-256 de los artefactos publicados
en PyPI en `requirements.txt`. El instalador `python tools/install_dependencies.py`
verifica los hashes y ejecuta `pip check`. Si no se pueden compilar las
aceleraciones opcionales, omite únicamente TgCrypto y uvloop, sin cambiar las
versiones ni los hashes de las dependencias obligatorias. Docker usa el mismo
instalador. No instales dependencias críticas sin sus restricciones.

En Termux, si el módulo cryptography procede del intérprete base de su
repositorio de paquetes autenticado y supera la prueba funcional, puede
utilizarse cryptography >= 51.0.1 (y sus dependencias CFFI del sistema)
en vez de compilar una distribución PyPI. Es una excepción explícita a la
reproducibilidad por hashes PyPI; los hashes del gestor de paquetes y sus
actualizaciones de seguridad siguen siendo responsabilidad de Termux.
Los builds desde sdist también dependen del entorno de compilación de la
plataforma; no se garantiza reproducibilidad bit a bit.

GitHub Actions ejecuta `pip-audit` semanalmente y en cada cambio de rama,
con herramientas de auditoría fijadas en `requirements-audit.txt`. Las
actualizaciones de Dependabot se dirigen a dev y deben revisarse y probarse
antes de firmar un lanzamiento. No se fusionan automáticamente.

**Excepción documentada, revisión 2026-12-27:** [CVE-2026-137940 /
GHSA-rr9w-vmjp-9cg9](https://github.com/advisories/GHSA-rr9w-vmjp-9cg9)
afecta operaciones de división/módulo de Pillow ImageMath. A esta fecha
Pillow 13.0.0 es la última versión estable y no hay parche publicado.
El código incluido en KitDev no usa ImageMath y la entrada de stickers
se limita a formatos PNG, JPEG, WEBP y GIF; no admite TIFF o FlashPix.
El control de CI exceptúa exclusivamente ese identificador conocido;
cualquier otro aviso nuevo sigue siendo un fallo. Los addons externos
pueden tener otros usos y no están cubiertos por esa mitigación. Revisa
y retira la excepción al publicar una versión corregida.

Para revisar todos los avisos, incluida la excepción:
```sh
python3.12 -m venv /tmp/kitdev-audit
/tmp/kitdev-audit/bin/python -m pip install --require-hashes -r requirements-audit.txt
/tmp/kitdev-audit/bin/python -m pip_audit --require-hashes --disable-pip -r requirements.txt
```

Una firma de KitDev no certifica los paquetes externos. El instalador de
citas fija el SHA oficial de quote-api y comprueba npm audit antes de ejecutar dependencias; el análisis inicial del lock de esa revisión detectó cuatro avisos (uno alto). Se intenta reparar el lock sin scripts y se impide continuar ante avisos altos/críticos o si no se puede consultar npm. La prueba de resolución con canvas 3.2.5 eliminó los avisos de severidad alta/crítica; quedó un aviso bajo de Koa. No se ha ejecutado todavía una instalación de quote-api en Android real. El lock generado puede variar según plataforma y fecha; FFmpeg y los paquetes del sistema requieren su propia revisión.

## Auditoría de publicación y detección de secretos

El workflow **Secret scan** comprueba el historial Git disponible y el contenido del checkout con Gitleaks, incluyendo reglas para las sesiones y hashes de API de Telegram. Usa la imagen oficial fijada por digest, sin permisos de escritura al repositorio ni acceso de red durante el análisis. Los hallazgos se redactan y no se publican informes como artefactos. No desactives la detección ni hagas excepciones amplias: revisa cada falso positivo de forma específica.

Antes de abrir el repositorio:

- Revisa todas las ramas, etiquetas, referencias de PR, historial, releases, logs de CI disponibles, archivos binarios y metadatos. Un borrado en la punta de una rama no borra el historial.
- Usa exclusivamente capturas con identificadores ficticios o eliminados. Revisa también las copias de documentación alojadas fuera de este repositorio.
- Si aparece un secreto real, revócalo o rótalo primero. Luego decide con el mantenedor cómo limpiar el historial y referencias afectadas sin invalidar inadvertidamente las firmas oficiales.
- Exige los checks de pruebas y secretos en `main` y `dev` cuando GitHub permita protegerlas, impide el borrado y los force pushes, y habilita los informes privados de vulnerabilidades cuando estén disponibles.
- Conserva la visibilidad privada hasta la aprobación explícita del mantenedor. Firma cada nuevo commit de publicación según [Firmas de versiones oficiales](firmas-versiones.md).

Un resultado sin hallazgos no certifica que no existan secretos; el escáner no interpreta capturas ni valida credenciales contra servicios externos.
