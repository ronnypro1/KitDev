# Contribuir a KitDev / Contributing to KitDev

Gracias por ayudar. KitDev acepta propuestas de mejoras, correcciones, documentación y plugins, pero el repositorio oficial y sus publicaciones firmadas permanecen bajo el control de su mantenedor.

## Flujo de contribución

- `main`: versión estable. No es el destino de PR externos.
- `dev`: base para las contribuciones y pruebas. El mantenedor decide qué cambios integra.
- Usuarios externos: trabajan en un **fork propio**; los colaboradores autorizados pueden crear ramas temporales en el repositorio oficial. Ambos presentan PR a `dev`, sin empujar cambios directamente a las ramas oficiales.
- El mantenedor revisa los cambios y las pruebas y autoriza las publicaciones oficiales con una firma Ed25519 independiente. No se necesita acceso a esa clave para contribuir. No se pide firmar una release oficial. El mantenedor prepara, prueba y firma el SHA exacto antes de avanzar las ramas publicables según [Firmas de versiones](docs/firmas-versiones.md); no se modifica un tag ya publicado.

### Preparar una copia de desarrollo

Crea un fork desde GitHub, incluyendo la rama `dev`, y clónalo (reemplaza `TU_USUARIO` por tu usuario):

```bash
git clone https://github.com/TU_USUARIO/KitDev.git
cd KitDev
git remote add upstream https://github.com/ronnypro1/KitDev.git
git fetch upstream dev
git switch -c feature/mi-cambio upstream/dev
```

`origin` debe identificar **tu fork**; `upstream` es el repositorio oficial. Confirma con `git remote -v`. Trabaja en un entorno aislado, sin la sesión ni los datos de tu cuenta habitual. El código de un fork no es una release firmada; no uses el instalador oficial para saltarte su verificación ni cambies las claves fijadas.

### Pruebas y convenciones

Con Python 3.11+ y un entorno virtual de desarrollo, tras revisar el código y las dependencias de tu copia:

```bash
python -m venv venv
source venv/bin/activate
python tools/install_dependencies.py
python -m pip check
python -m unittest discover -s tests -v
```

En Windows activa el entorno con `venv\Scripts\activate`. Para probar bases remotas aisladas consulta [Pruebas de base de datos](docs/database-tests.md). No uses servicios o credenciales reales en pruebas públicas.

- Conserva el comentario inicial con la ruta del archivo (primera línea de archivos nuevos de código que admitan comentarios).
- Aplica el estilo existente; añade pruebas para cambios funcionales, conserva compatibilidad y traducciones español/inglés.
- No incluyas archivos `.env`, sesiones, tokens, claves privadas, bases de datos, backups, registros sensibles ni capturas con identificadores reales.
- No debilites firmas, validaciones, permisos, auditoría o restricciones de dependencias para hacer pasar los tests.
- Para añadir un plugin, revisa [Plugins y estructura](docs/plugins.md). Para una extensión independiente, considera un [addon](docs/addons.md) en tu propio proyecto.

### Enviar una propuesta

```bash
git status --short
git add RUTA_DEL_ARCHIVO
git diff --cached
git commit -m "feat: describe el cambio"
git push -u origin feature/mi-cambio
```

Abre un PR desde esa rama de **tu fork** hacia `ronnypro1/KitDev:dev`. Describe la motivación, pruebas, riesgos, cambios de documentación y limita el alcance. Se revisan los checks de pruebas, dependencias y secretos. Un PR abierto o aprobado no garantiza su integración ni es una firma oficial. No se fusionan automáticamente las contribuciones.

## Licencia, conducta y seguridad

Al enviar una contribución, confirma que tienes derecho a hacerlo bajo la [licencia AGPL-3.0](LICENSE) del proyecto y conserva los avisos pertinentes. No presentes forks o addons independientes como versiones oficiales. Respeta el [código de conducta](CODE_OF_CONDUCT.md). Reporta vulnerabilidades en privado, tal como indica [SECURITY.md](SECURITY.md), y evita detalles sensibles en PR e issues públicos.

## English summary

Use your own fork, create a feature branch from upstream `dev`, review and test your changes in an isolated environment, and open a PR targeting `ronnypro1/KitDev:dev`. Never push directly to official branches. Only the maintainer authorizes official signed releases. Do not submit credentials, live sessions, private logs or personal data. Contributions must be compatible with the project license; see the links above for security, conduct and testing.
