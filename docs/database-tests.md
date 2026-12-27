# Pruebas automáticas de KitDev

El workflow **Database tests** se ejecuta al abrir/actualizar un PR hacia
`dev` o `main`, en pushes a esas ramas y manualmente desde **Actions**.
Comprueba Python 3.10 y 3.12. Cada job tiene un runner independiente.

- Pruebas unitarias y SQLite real en un directorio temporal.
- MongoDB 7.0 y PostgreSQL 16 reales en contenedores separados, escuchando
  únicamente en loopback con puertos dinámicos.
- CRUD, campos proyectados, paginación, incrementos concurrentes,
  claves autoincrementales, caducidad de PM Permit e índices.
- Copias cifradas y restauración; ajustes sensibles excluidos.
- Recuperación de conexión: fallo de socket inyectado en MongoDB y
  terminación de sesión en PostgreSQL.

Cada prueba remota crea una base con prefijo `kitdev_ci_` y UUID y la
elimina al terminar. Los contenedores y sus volúmenes también se destruyen.
Solo se usan credenciales de prueba predefinidas y una clave de backup
aleatoria; no se utiliza `DATABASE_URL`, sesión de Telegram ni secretos
de producción.

## Verificación antes de publicar

Antes de integrar o firmar una actualización para `main`, comprueba que
ambos jobs de **Database tests** terminaron con éxito para el commit
revisado. Si el plan y los permisos del repositorio permiten protección
de ramas, configura ambos checks como obligatorios en `main`. Sin esa
protección, la revisión es manual y el workflow por sí solo no bloquea
una fusión.

## Pruebas locales sin servicios remotos

```sh
python -m pip install -r requirements.txt
python -m unittest discover -s tests -v
```

Las pruebas remotas se omiten por defecto. Su ejecución requiere
`KITDEV_RUN_REMOTE_INTEGRATION=1`, los puertos
`KITDEV_TEST_MONGO_PORT` y `KITDEV_TEST_PG_PORT` y contenedores
desechables configurados como en el workflow. Nunca actives esta opción
contra un servidor de producción: MongoDB requiere un comando de prueba
y PostgreSQL utiliza una sesión de administración para crear bases
y terminar únicamente la conexión de prueba.
