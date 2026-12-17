# Mantenerlo corriendo en segundo plano

[← Volver al README](../README.md) · [Todas las guías](README.md)

Si cierras la terminal o se corta la conexión SSH, el userbot se detiene. Para que siga vivo, ejecútalo dentro de **screen**, **tmux** o **pm2**. Elige solo una opción.

Entra siempre a la carpeta del proyecto y activa el entorno virtual antes de arrancar (paso 4 de la [instalación](instalacion.md)). Con pm2, el logo se muestra sin animación para no ensuciar los logs.

## Opción A: screen

```bash
sudo apt install -y screen        # Arch: sudo pacman -S screen
screen -S kitdev
source venv/bin/activate
python3 -m kitdev
```

| Acción | Comando |
| --- | --- |
| Salir sin detenerlo | `Ctrl+A` y luego `D` |
| Volver a la sesión | `screen -r kitdev` |
| Ver las sesiones | `screen -ls` |
| Cerrar la sesión | `screen -X -S kitdev quit` |

## Opción B: tmux

```bash
sudo apt install -y tmux          # Arch: sudo pacman -S tmux
tmux new -s kitdev
source venv/bin/activate
python3 -m kitdev
```

| Acción | Comando |
| --- | --- |
| Salir sin detenerlo | `Ctrl+B` y luego `D` |
| Volver a la sesión | `tmux attach -t kitdev` |
| Ver las sesiones | `tmux ls` |
| Cerrar la sesión | `tmux kill-session -t kitdev` |

Si instalaste KitDev con el [instalador de Linux](instalacion.md#linux-instalador-automático), `kitdev bg`, `kitdev attach` y `kitdev stop` usan esta misma sesión (`kitdev`) por ti. Recuerda que `tmux` no sobrevive a un reinicio del servidor: para eso, usa la opción C (pm2).

## Opción C: pm2

pm2 necesita Node.js. Instálalo junto con pm2:

```bash
sudo apt install -y nodejs npm    # Arch: sudo pacman -S nodejs npm
sudo npm install -g pm2
```

Desde la carpeta del proyecto, arranca KitDev usando el Python del entorno virtual:

```bash
pm2 start "venv/bin/python -m kitdev" --name kitdev
```

(En Windows el Python del entorno está en `venv\Scripts\python.exe`.)

| Acción | Comando |
| --- | --- |
| Ver los logs | `pm2 logs kitdev` |
| Ver el estado | `pm2 status` |
| Reiniciar | `pm2 restart kitdev` |
| Detener | `pm2 stop kitdev` |
| Eliminar | `pm2 delete kitdev` |

Para que arranque solo al encender el servidor:

```bash
pm2 save
pm2 startup
```

`pm2 startup` imprime un comando; cópialo, pégalo y ejecútalo.

---

[← Instalación](instalacion.md) · [← Volver al README](../README.md) · [Todas las guías](README.md)
