# Mantenerlo corriendo en segundo plano

[← Volver al README](../README.md) · [Todas las guías](README.md)

Para que KitDev siga funcionando al cerrar SSH, elige **tmux**, **screen** o **PM2**. No ejecutes dos instancias de la misma instalación. En Linux con un clon de Git existe un bloqueo de instancia para proteger la sesión y los datos.

| Método | Cerrar SSH | Reiniciar después de una caída | Arranque con el servidor |
| --- | --- | --- | --- |
| tmux / screen | Sigue activo | Manual | Manual |
| PM2 (Linux) | Sigue activo | Automático según su política | Configurable |

## Opción A: screen

Para un arranque manual desde un clon previamente verificado, usa un verificador confiable y no ejecutes código sin autenticar.

```bash
sudo apt install -y screen        # Arch: sudo pacman -S screen
screen -S kitdev
cd ~/KitDev
bash install-linux.sh start
```

| Acción | Comando |
| --- | --- |
| Salir sin detenerlo | `Ctrl+A` y luego `D` |
| Volver a la sesión | `screen -r kitdev` |
| Ver las sesiones | `screen -ls` |
| Cerrar la sesión | `screen -X -S kitdev quit` |

## Opción B: tmux

En Linux, el menú 6 — **Ejecutar en segundo plano** ofrece tmux y PM2. En Termux, conserva tmux: `kitdev bg`, `kitdev stop`, `kitdev restart`, `kitdev status` y `kitdev logs` (Ctrl+B, D para desconectar). `kitdev start` es en primer plano. Para actualizar en segundo plano: detener, actualizar y volver a iniciar con `kitdev bg` solo si la actualización tuvo éxito. Si tienes un instalador oficial confiable en tu instalación Linux:

```bash
cd ~/KitDev
bash install-linux.sh bg
```

| Acción | Comando |
| --- | --- |
| Ver la sesión | `kitdev attach` o `tmux attach -t kitdev` |
| Salir sin detenerlo | `Ctrl+B` y luego `D` |
| Detenerlo | `kitdev stop` |
| Estado | `kitdev status` |

## Opción C: PM2 (recomendada para VPS Linux)

En el menú 6, elige **PM2** y selecciona **Iniciar KitDev con PM2**. También puedes usar los comandos directos, incluso si instalaste KitDev paso a paso:

```bash
cd ~/KitDev
bash install-linux.sh pm2 start
```

Si tienes Node.js y PM2, se reutilizan. Solo si eliges este método y confirmas, el instalador ofrece instalar Node.js/npm cuando falten y PM2 en una carpeta de tu usuario; no ejecuta PM2 con sudo. Si ya tienes PM2 global, se conserva.

| Acción | Comando |
| --- | --- |
| Iniciar | `kitdev pm2 start` |
| Reiniciar | `kitdev pm2 restart` |
| Detener | `kitdev pm2 stop` |
| Estado | `kitdev pm2 status` |
| Ver logs | `kitdev pm2 logs` |
| Inicio con el servidor | `kitdev pm2 startup` |

Si no tienes el comando corto `kitdev`, sustituye `kitdev` por `bash install-linux.sh` desde la carpeta de instalación.

PM2 usa un lanzador verificado guardado fuera del clon, comprueba la firma oficial antes de cada arranque y ejecuta el Python del entorno virtual directamente. El reinicio desde Telegram también vuelve al lanzador. La configuración deja desactivado el modo watch, limita los reinicios rápidos y no reintenta si la firma es inválida o si hay otra instancia. No se guarda una sesión de Telegram ni un token de GitHub en la configuración de PM2.

### Si ya tienes KitDev en PM2

El instalador nunca adopta, detiene ni borra un proceso PM2 ajeno. Si creaste antes una entrada `kitdev` con el comando tradicional, revisa el proceso con `pm2 describe kitdev`. Verifica que sea tu instalación, detén cualquier instancia manual y, solo si es esa entrada anterior, usa:

```bash
pm2 stop kitdev
pm2 delete kitdev
cd ~/KitDev
bash install-linux.sh pm2 start
```

Eliminar la entrada PM2 no elimina los archivos de KitDev. No uses `pm2 delete all`. Si la entrada pertenece a otro proyecto, no la elimines.

### Actualizar y configurar el inicio automático

Si actualizas desde la terminal, detén primero el supervisor y usa el instalador confiable para verificar la versión **antes** de aplicar el código:

```bash
cd ~/KitDev
bash install-linux.sh pm2 stop
bash install-linux.sh update
bash install-linux.sh pm2 start
```

No uses `git pull` directo. Si la actualización falla, revisa el error antes de iniciar.

Selecciona **Configurar arranque automático** o ejecuta `kitdev pm2 startup`. PM2 guarda la lista actual de **todos** sus procesos (no solo KitDev) después de pedirte confirmación. Si muestra un comando con sudo específico del sistema, revísalo y ejecútalo tú; el instalador no lo ejecuta automáticamente.

Consulta los logs para comprobar que el despliegue terminó. PM2 supervisa el proceso, pero no garantiza que Telegram, la red o el servidor estén disponibles siempre.

---

[← Instalación](instalacion.md) · [← Volver al README](../README.md)
