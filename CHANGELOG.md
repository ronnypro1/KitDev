# Changelog

## Sin publicar — Documentación y contribuciones

- Se aclaran las ramas oficiales, el flujo de contribuciones mediante forks y PR a `dev`, y las diferencias entre plugins y addons independientes.
- Se incorporan guías de colaboración, código de conducta, propietarios de código y plantillas de issues y PR.
- Se refuerzan las instrucciones de instalación y verificación desde una raíz de confianza. No se cambia la licencia ni se reemplazan etiquetas existentes.

## v0.1.1 — Seguridad y mantenimiento

### Seguridad y privacidad

- Escaneo automatizado de secretos en el historial Git alcanzable y los archivos versionados mediante Gitleaks, con imagen fijada por digest y reglas específicas para credenciales de Telegram.
- Exclusiones reforzadas de sesiones, configuraciones privadas y datos locales en Git y Docker.
- Retirada de capturas de instalación antiguas de los archivos actuales y sustitución por ejemplos de documentación sin datos de cuentas. El historial y las firmas anteriores se conservan.
- Guías de seguridad y pruebas de regresión de la fase 4 actualizadas.

### Dependencias y compatibilidad

- Kurigram 2.2.28, con dependencias fijadas por hashes.
- GitHub Actions actualizado a Checkout 7.0.1 y Setup Python 7.1.0, fijados a commits.
- Pruebas automatizadas en Python 3.11, 3.12 y 3.14; instalación y arranque de la fase 4 probados en Termux ARM64 con Python 3.14.11 y SQLite 3.55.0.
- Verificación de firma Ed25519 de la versión y de los cuatro addons oficiales; comprobación del asistente, menús, tablas y Quote API local sin respaldo público.

### Publicación

- La etiqueta semántica `v0.1.1` no sustituye las etiquetas firmadas de cada rama y commit.
- Se conserva `v0.1.0` sin cambios. La publicación de una Release privada no cambia la visibilidad del repositorio.
- El escaneo de secretos y las pruebas reducen riesgos, pero no sustituyen las actualizaciones continuas ni las recomendaciones de [seguridad](docs/seguridad.md).

## v0.1.0 — Primera versión estable

Preparada para la primera publicación oficial en GitHub Releases, tras las pruebas y la firma del mantenedor.

### Interfaz

- Menús del asistente con predominio de verde; azul para navegación y consultas, rojo para acciones delicadas y la selección de idioma/zona.
- Baneos globales en tablas enriquecidas nativas, compactas y con bordes. Usuario, ID, fecha y motivo; paginación con `.gbans [página]` y alternativa clásica si Telegram no admite la tabla.

### Instalación y seguridad

- Instalaciones y actualizaciones autenticadas mediante etiquetas Git SSH Ed25519 por rama y commit.
- Dependencias fijadas y verificación de hashes; Python 3.11 o superior.
- Copias de seguridad cifradas y recuperación protegida, con controles de acceso reforzados.
- Addons oficiales autenticados mediante firmas Ed25519 independientes.
- Instaladores de Linux y Termux; soporte de segundo plano con PM2 o tmux.
- Quote API local con revisión fijada y auditoría npm. No expongas su puerto a Internet ni reutilices el token del asistente.

### Notas

- Los instaladores verifican las etiquetas oficiales específicas por rama; la etiqueta semántica `v0.1.0` de GitHub Releases no sustituye esa firma.
- La auditoría del historial Git y la preparación para hacer público el repositorio siguen pendientes. No se debe cambiar la visibilidad por publicar una Release privada.
