# Changelog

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
