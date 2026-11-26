#!/usr/bin/env bash
# install-termux.sh · Instalador guiado de KitDev para Termux (Android)
#
# Uso (un solo comando):
#   wget -O install-termux https://darkangelbots.dev/kitdev/install-termux.sh && bash install-termux
#
# Variables opcionales (se pueden poner antes de `bash`):
#   KITDEV_DIR     carpeta de instalación          (por defecto ~/KitDev)
#   KITDEV_REPO    repositorio a clonar            (por defecto https://github.com/ronnypro1/KitDev.git)
#   KITDEV_BRANCH  rama a descargar                (por defecto main)
#   KITDEV_TOKEN   token de GitHub de solo lectura (solo si el repositorio es privado)
#   KITDEV_PLAIN   cualquier valor: sin colores ni animación
#   KITDEV_ANY_OS  cualquier valor: no exige Termux (solo para pruebas)

REPO="${KITDEV_REPO:-https://github.com/ronnypro1/KitDev.git}"
BRANCH="${KITDEV_BRANCH:-main}"
DIR="${KITDEV_DIR:-$HOME/KitDev}"
TOKEN="${KITDEV_TOKEN:-}"
LOG="${TMPDIR:-/tmp}/kitdev-install.log"
ENV_FILE="$DIR/.env"
SESSION_TMP=""

# ---------- aspecto: colores, banner y animación (los mismos de la consola de KitDev) ----------

ART=(
  "██╗  ██╗██╗████████╗██████╗ ███████╗██╗   ██╗"
  "██║ ██╔╝██║╚══██╔══╝██╔══██╗██╔════╝██║   ██║"
  "█████╔╝ ██║   ██║   ██║  ██║█████╗  ██║   ██║"
  "██╔═██╗ ██║   ██║   ██║  ██║██╔══╝  ╚██╗ ██╔╝"
  "██║  ██╗██║   ██║   ██████╔╝███████╗ ╚████╔╝ "
  "╚═╝  ╚═╝╚═╝   ╚═╝   ╚═════╝ ╚══════╝  ╚═══╝  "
)
COLORS=(51 45 39 33 27 21)
SPIN=(⠋ ⠙ ⠹ ⠸ ⠼ ⠴ ⠦ ⠧ ⠇ ⠏)
PULSE=(22 28 34 40 46 40 34 28 34 40 46)
BAR_WIDTH=24

if [ -t 1 ] && [ -z "${NO_COLOR:-}" ] && [ -z "${KITDEV_PLAIN:-}" ]; then
  ANIM=1
  C_RESET=$'\033[0m' C_BOLD=$'\033[1m' C_DIM=$'\033[2m'
  C_CYAN=$'\033[38;5;39m' C_GREEN=$'\033[38;5;46m' C_RED=$'\033[38;5;196m' C_YELLOW=$'\033[38;5;220m'
else
  ANIM=0
  C_RESET="" C_BOLD="" C_DIM="" C_CYAN="" C_GREEN="" C_RED="" C_YELLOW=""
fi

cursor_hide() { [ "$ANIM" = 1 ] && printf '\033[?25l'; return 0; }
cursor_show() { [ "$ANIM" = 1 ] && printf '\033[?25h'; return 0; }

cleanup() {
  cursor_show
  [ -n "$SESSION_TMP" ] && rm -f "$SESSION_TMP"
}
trap cleanup EXIT

# Ctrl+C en el instalador lo cierra; mientras corre algo interactivo (KitDev, la sesión) solo lo detiene a ello y se vuelve al menú.
int_exit() { trap 'cleanup; printf "\n%sInstalación cancelada.%s Puedes volver a abrir el menú con: bash %s\n" "$C_YELLOW" "$C_RESET" "$0"; exit 130' INT; }
int_stay() { trap ':' INT; }
int_exit

ok() {
  if [ "$ANIM" = 1 ]; then printf '\r%s✔%s %s\033[K\n' "$C_GREEN" "$C_RESET" "$1"; else printf '✔ %s\n' "$1"; fi
}
warn() { printf '%s⚠%s %s\n' "$C_YELLOW" "$C_RESET" "$1"; }
fail() { printf '%s✘%s %s\n' "$C_RED" "$C_RESET" "$1"; }
info() { printf '%s%s%s\n' "$C_DIM" "$1" "$C_RESET"; }

banner() {
  echo
  local i=0 line
  for line in "${ART[@]}"; do
    if [ "$ANIM" = 1 ]; then
      printf '\033[38;5;%sm%s%s\n' "${COLORS[$i]}" "$line" "$C_RESET"
      sleep 0.07
    else
      printf '%s\n' "$line"
    fi
    i=$((i + 1))
  done
  printf '%sInstalador para Termux · Userbot de Telegram modular con Kurigram%s\n\n' "$C_DIM" "$C_RESET"
}

# Cabecera de cada paso con una barra como la del arranque de KitDev: [████░░░░] 42% Paso 3/7 · Texto
step() {
  local n=$1 total=$2 text=$3 filled bar i
  filled=$((BAR_WIDTH * n / total))
  bar=""
  for ((i = 0; i < BAR_WIDTH; i++)); do
    if [ "$i" -lt "$filled" ]; then bar+="█"; else bar+="░"; fi
  done
  printf '\n%s[%s]%s %3d%% %sPaso %d/%d%s · %s\n' "$C_CYAN" "$bar" "$C_RESET" "$((100 * n / total))" "$C_BOLD" "$n" "$total" "$C_RESET" "$text"
}

# Ejecuta un comando con un spinner; el detalle se guarda en $LOG y, si falla, se muestran las últimas líneas.
run() {
  local msg=$1 start=$SECONDS pid rc i=0
  shift
  printf '\n$ %s\n' "$*" >>"$LOG"
  "$@" >>"$LOG" 2>&1 &
  pid=$!
  if [ "$ANIM" = 1 ]; then
    cursor_hide
    while kill -0 "$pid" 2>/dev/null; do
      printf '\r%s%s%s %s… %ss\033[K' "$C_CYAN" "${SPIN[i % 10]}" "$C_RESET" "$msg" "$((SECONDS - start))"
      i=$((i + 1))
      sleep 0.1
    done
  fi
  wait "$pid"
  rc=$?
  cursor_show
  if [ "$rc" -eq 0 ]; then
    ok "$msg ($((SECONDS - start)) s)"
  else
    [ "$ANIM" = 1 ] && printf '\r\033[K'
    fail "$msg"
    printf '%s' "$C_DIM"
    tail -n 12 "$LOG" | sed 's/^/    /'
    printf '%s    Registro completo: %s%s\n' "$C_RESET" "$LOG" ""
  fi
  return "$rc"
}

# ---------- entrada: preguntas, menús y validaciones ----------

die_eof() {
  echo
  fail "No puedo leer el teclado. Ejecuta el instalador desde la terminal de Termux: bash install-termux"
  exit 1
}

# ask "Texto" "valor por defecto"  →  $REPLY
ask() {
  local def="${2:-}"
  if [ -n "$def" ]; then
    printf '%s›%s %s %s[%s]%s: ' "$C_CYAN" "$C_RESET" "$1" "$C_DIM" "$def" "$C_RESET"
  else
    printf '%s›%s %s: ' "$C_CYAN" "$C_RESET" "$1"
  fi
  IFS= read -r REPLY || die_eof
  REPLY="${REPLY:-$def}"
}

# ask_secret "Texto"  →  $REPLY  (no se ve lo que escribes)
ask_secret() {
  printf '%s›%s %s %s(no se muestra)%s: ' "$C_CYAN" "$C_RESET" "$1" "$C_DIM" "$C_RESET"
  IFS= read -rs REPLY || die_eof
  echo
}

# confirm "Pregunta" s|n  →  0 si dice sí
confirm() {
  local def="${2:-s}" hint="[S/n]"
  [ "$def" = n ] && hint="[s/N]"
  while :; do
    ask "$1 $hint" ""
    case "${REPLY:-$def}" in
      s | S | si | Si | SI | sí | y | Y) return 0 ;;
      n | N | no | No | NO) return 1 ;;
    esac
    warn "Responde s o n"
  done
}

# menu "Título" opción1 opción2 ...  →  $CHOICE (número elegido)
menu() {
  local title=$1 n i=1 o
  shift
  n=$#
  printf '\n%s%s%s\n' "$C_BOLD" "$title" "$C_RESET"
  for o in "$@"; do
    printf '  %s%d)%s %s\n' "$C_CYAN" "$i" "$C_RESET" "$o"
    i=$((i + 1))
  done
  while :; do
    ask "Elige una opción (1-$n)" ""
    case "$REPLY" in
      '' | *[!0-9]*) ;;
      *) if [ "$REPLY" -ge 1 ] && [ "$REPLY" -le "$n" ]; then CHOICE=$REPLY; return; fi ;;
    esac
    warn "Escribe un número entre 1 y $n"
  done
}

valid_api_id() { [[ "$1" =~ ^[0-9]+$ ]]; }
valid_api_hash() { [[ "$1" =~ ^[0-9a-fA-F]{32}$ ]]; }
valid_session() { [[ "$1" =~ ^[A-Za-z0-9_-]+=*$ ]] && [ "${#1}" -ge 200 ]; }
valid_token() { [[ "$1" =~ ^[0-9]{6,}:[A-Za-z0-9_-]{30,}$ ]]; }
valid_chat() { [[ "$1" =~ ^-?[0-9]+$ ]]; }
valid_mongo_url() { [[ "$1" =~ ^mongodb(\+srv)?://[^[:space:]]+$ ]]; }
valid_postgres_url() { [[ "$1" =~ ^postgres(ql)?://[^[:space:]]+$ ]]; }
valid_prefix() { [ -n "$1" ] && [ "${#1}" -le 3 ] && [[ ! "$1" =~ [[:space:]] ]]; }

# ask_valid "Texto" función_de_validación "mensaje de error" [defecto] [secreto]  →  $REPLY
ask_valid() {
  local prompt=$1 check=$2 msg=$3 def="${4:-}" secret="${5:-}"
  while :; do
    if [ -n "$secret" ]; then ask_secret "$prompt"; else ask "$prompt" "$def"; fi
    if "$check" "$REPLY"; then return; fi
    warn "$msg"
  done
}

# ---------- el archivo .env ----------

env_get() {
  [ -f "$ENV_FILE" ] || return 0
  grep -E "^$1=" "$ENV_FILE" | head -n 1 | cut -d= -f2-
}

# env_set CLAVE valor: cambia la línea (o descomenta la de la plantilla, o la añade). El valor se pasa por el
# entorno de awk para que caracteres como \ o & no se interpreten.
env_set() {
  local key=$1 val=$2 pat tmp="$ENV_FILE.tmp"
  if [ ! -f "$ENV_FILE" ]; then
    if [ -f "$DIR/.env.example" ]; then cp "$DIR/.env.example" "$ENV_FILE"; else : >"$ENV_FILE"; fi
  fi
  if grep -qE "^$key=" "$ENV_FILE"; then pat="^$key="; else pat="^# ?$key="; fi
  K="$key" V="$val" P="$pat" awk '
    BEGIN { k = ENVIRON["K"]; v = ENVIRON["V"]; p = ENVIRON["P"]; done = 0 }
    !done && $0 ~ p { print k "=" v; done = 1; next }
    { print }
    END { if (!done) print k "=" v }
  ' "$ENV_FILE" >"$tmp" && mv "$tmp" "$ENV_FILE"
  chmod 600 "$ENV_FILE"
}

# ---------- GitHub (el repositorio es privado por ahora: se usa un token de solo lectura) ----------

# git_auth ...: git con el token en el entorno del proceso. No queda escrito en .git/config ni en ningún archivo.
git_auth() {
  if [ -n "$TOKEN" ]; then
    local header
    header="Authorization: Basic $(printf 'x-access-token:%s' "$TOKEN" | base64 | tr -d '\n')"
    GIT_TERMINAL_PROMPT=0 GIT_CONFIG_COUNT=1 GIT_CONFIG_KEY_0=http.extraHeader GIT_CONFIG_VALUE_0="$header" git "$@"
  else
    GIT_TERMINAL_PROMPT=0 git "$@"
  fi
}

ask_token() {
  echo
  warn "No puedo descargar KitDev: el repositorio es privado (o ese nombre no existe)."
  info "  Necesitas un token de GitHub de solo lectura:"
  info "   1. Abre https://github.com/settings/personal-access-tokens/new"
  info "   2. En «Repository access» elige solo KitDev y en «Permissions → Contents» pon Read-only."
  info "   3. Copia el token (empieza por github_pat_) y pégalo aquí. No se guarda en ningún archivo."
  ask_secret "Token de GitHub (Enter para cancelar)"
  TOKEN="$REPLY"
  [ -n "$TOKEN" ]
}

# Comprueba que el repositorio se puede leer; si no, pide el token (hasta 3 intentos).
ensure_repo_access() {
  local tries=0 out
  while :; do
    out=$(git_auth ls-remote --exit-code "$REPO" HEAD 2>&1) && return 0
    echo "$out" >>"$LOG"
    if echo "$out" | grep -qiE "could not resolve|unable to access.*(resolve|connect|timed out)|network is unreachable"; then
      fail "No hay conexión con GitHub. Revisa tu internet y vuelve a intentarlo."
      return 1
    fi
    tries=$((tries + 1))
    if [ "$tries" -gt 3 ]; then
      fail "No se pudo acceder al repositorio con ese token."
      return 1
    fi
    [ -n "$TOKEN" ] && warn "GitHub no aceptó ese token (¿permiso de lectura de Contents? ¿es del repositorio KitDev?)."
    ask_token || { fail "Sin token no se puede descargar KitDev."; return 1; }
  done
}

# ---------- comprobaciones ----------

is_termux() {
  [ -n "${TERMUX_VERSION:-}" ] || [[ "${PREFIX:-}" == *com.termux* ]] || [ -d /data/data/com.termux/files ]
}

installed() {
  [ -d "$DIR/.git" ] && [ -x "$DIR/venv/bin/python" ]
}

need_installed() {
  installed && return 0
  warn "KitDev todavía no está instalado en $DIR. Elige primero «Instalación completa»."
  return 1
}

# ---------- pasos de la instalación ----------

install_packages() {
  export DEBIAN_FRONTEND=noninteractive
  run "Actualizando la lista de paquetes" pkg update -y || warn "No pude actualizar la lista (si falla la instalación, prueba con termux-change-repo)."
  run "Actualizando los paquetes instalados (puede tardar unos minutos)" pkg upgrade -y -o Dpkg::Options::=--force-confold \
    || warn "No pude actualizar los paquetes instalados; sigo con lo que hay."
  run "Instalando Python, Git y el compilador" pkg install -y python git clang make || return 1
  run "Instalando ffmpeg, tmux y nano (opcionales)" pkg install -y ffmpeg tmux nano libjpeg-turbo \
    || warn "Alguno de los paquetes opcionales no se instaló: sin ffmpeg no hay stickers de video, y sin tmux no se puede dejar en segundo plano."
  if ! python -c 'import sys; sys.exit(sys.version_info < (3, 10))' 2>/dev/null; then
    fail "KitDev necesita Python 3.10 o superior (tienes $(python -V 2>&1))."
    return 1
  fi
  return 0
}

clone_repo() {
  ensure_repo_access || return 1
  run "Descargando KitDev (rama $BRANCH)" git_auth clone --branch "$BRANCH" "$REPO" "$DIR" || return 1
}

make_venv() {
  if [ -x "$DIR/venv/bin/python" ]; then
    ok "El entorno virtual ya existe"
    return 0
  fi
  run "Creando el entorno virtual" python -m venv "$DIR/venv"
}

install_python_deps() {
  local py="$DIR/venv/bin/python" kuri
  if run "Instalando las dependencias de Python" "$py" -m pip install -r "$DIR/requirements.txt"; then
    return 0
  fi
  warn "Falló la instalación completa. tgcrypto y uvloop son opcionales: pruebo con lo mínimo."
  kuri=$(grep -iE '^kurigram' "$DIR/requirements.txt" | head -n 1 | sed 's/\[[^]]*\]//')
  run "Instalando lo mínimo" "$py" -m pip install "${kuri:-kurigram}" python-dotenv tzdata || return 1
  run "Instalando Pillow (imágenes y stickers)" "$py" -m pip install Pillow || warn "Sin Pillow no funcionan algunas imágenes de KitDev."
  run "Instalando tgcrypto (más velocidad)" "$py" -m pip install tgcrypto \
    || info "  tgcrypto no se pudo instalar: KitDev funciona sin él (el aviso «TgCrypto is missing» es inofensivo)."
  return 0
}

# ---------- configuración: credenciales, sesión y .env ----------

configure_credentials() {
  local cur
  echo
  printf '%sTus credenciales de Telegram%s\n' "$C_BOLD" "$C_RESET"
  info "  Entra a https://my.telegram.org, inicia sesión, abre «API development tools» y copia el api_id y el api_hash."
  cur=$(env_get API_ID)
  ask_valid "API_ID (solo números)" valid_api_id "El API_ID son solo dígitos." "$cur"
  env_set API_ID "$REPLY"
  cur=$(env_get API_HASH)
  ask_valid "API_HASH (32 letras y números)" valid_api_hash "El API_HASH tiene 32 caracteres hexadecimales (0-9, a-f)." "$cur"
  env_set API_HASH "$REPLY"
}

save_session() {
  if valid_session "$1"; then
    env_set SESSION_STRING "$1"
    ok "SESSION_STRING guardada en el .env"
    return 0
  fi
  fail "Esa sesión no parece válida (debe tener más de 200 caracteres, sin espacios ni comillas)."
  return 1
}

generate_session() {
  local api_id api_hash session
  api_id=$(env_get API_ID)
  api_hash=$(env_get API_HASH)
  if ! valid_api_id "$api_id" || ! valid_api_hash "$api_hash"; then
    warn "Primero necesito tu API_ID y tu API_HASH."
    configure_credentials
    api_id=$(env_get API_ID)
    api_hash=$(env_get API_HASH)
  fi
  SESSION_TMP=$(mktemp "${TMPDIR:-/tmp}/kitdev-session.XXXXXX")
  echo
  info "  Telegram te pedirá tu número (con el código del país, por ejemplo +593...), el código que te llega y, si lo tienes, tu contraseña de dos pasos."
  info "  También te mandará la sesión a tus Mensajes guardados."
  int_stay
  (cd "$DIR" && API_ID="$api_id" API_HASH="$api_hash" KITDEV_SESSION_FILE="$SESSION_TMP" "$DIR/venv/bin/python" gen_session.py)
  int_exit
  session=$(tr -d '[:space:]' <"$SESSION_TMP" 2>/dev/null)
  rm -f "$SESSION_TMP"
  SESSION_TMP=""
  if [ -z "$session" ]; then
    fail "No se generó la sesión (¿número o código incorrecto?)."
    return 1
  fi
  save_session "$session"
}

paste_session() {
  info "  Pega la SESSION_STRING completa (la que te mandó gen_session.py a tus Mensajes guardados)."
  ask_secret "SESSION_STRING"
  save_session "$(printf '%s' "$REPLY" | tr -d '[:space:]`')"
}

session_step() {
  local cur
  cur=$(env_get SESSION_STRING)
  while :; do
    if valid_session "$cur"; then
      menu "Ya hay una SESSION_STRING guardada en el .env" \
        "Mantenerla y continuar (omitir)" "Generar una nueva" "Pegar otra"
      case $CHOICE in
        1) ok "Sesión conservada"; return 0 ;;
        2) generate_session && return 0 ;;
        3) paste_session && return 0 ;;
      esac
    else
      menu "SESSION_STRING: tu acceso a Telegram" \
        "Generarla ahora (recomendado)" "Ya tengo una: pegarla" "Omitir (la pondré yo después en el .env)"
      case $CHOICE in
        1) generate_session && return 0 ;;
        2) paste_session && return 0 ;;
        3) warn "Sin SESSION_STRING KitDev no arranca. Ponla después con la opción 3 del menú o en $ENV_FILE."; return 0 ;;
      esac
    fi
    confirm "¿Intentarlo otra vez?" s || return 0
  done
}

# Pasar los datos de SQLite a la base remota recién elegida (si hay datos)
offer_migration() {
  local label=$1
  if [ -f "$DIR/data/kitdev.sqlite3" ] || [ -f "$DIR/data/state.json" ]; then
    if confirm "Encontré datos de SQLite en $DIR/data. ¿Pasarlos a $label ahora?" s; then
      (cd "$DIR" && "$DIR/venv/bin/python" -m kitdev.migrate) \
        || warn "La migración no terminó. Puedes repetirla con: cd $DIR && venv/bin/python -m kitdev.migrate"
    fi
  fi
}

# Base de datos: SQLite (por defecto, sin configurar nada), MongoDB o PostgreSQL con una URI
configure_database() {
  local current
  current=$(env_get DATABASE_URL)
  menu "Base de datos" "SQLite (recomendada: no hay nada que configurar)" "MongoDB (Atlas o local, con una URI)" \
    "PostgreSQL (Supabase, Neon o local, con una URI)"
  if [ "$CHOICE" = 2 ]; then
    info "  Pega la URI de MongoDB, por ejemplo: mongodb+srv://usuario:clave@cluster0.xxxxx.mongodb.net/kitdev"
    info "  Cómo conseguirla en Atlas (gratis): https://darkangelbots.dev/kitdev/docs/base-de-datos.html"
    ask_valid "DATABASE_URL" valid_mongo_url "Debe empezar por mongodb:// o mongodb+srv://" "" secret
    env_set DATABASE_URL "$REPLY"
    run "Instalando el cliente de MongoDB (pymongo)" "$DIR/venv/bin/python" -m pip install pymongo \
      || warn "No se instaló pymongo y sin él KitDev no arranca con MongoDB. Prueba: $DIR/venv/bin/python -m pip install pymongo"
    offer_migration MongoDB
  elif [ "$CHOICE" = 3 ]; then
    info "  Pega la URI de PostgreSQL, por ejemplo: postgresql://usuario:clave@host:5432/postgres"
    info "  Si la clave tiene símbolos (@ / : # ?) escríbelos codificados (%40 %2F %3A %23 %3F)."
    info "  En Supabase: Connect → Direct Connection string → Session pooler → URI. Cambia [YOUR-DATABASE-PASSWORD] por tu clave, sin corchetes."
    info "  Cómo conseguirla en Supabase o Neon (gratis): https://darkangelbots.dev/kitdev/docs/base-de-datos.html"
    ask_valid "DATABASE_URL" valid_postgres_url "Debe empezar por postgresql:// o postgres://" "" secret
    env_set DATABASE_URL "$REPLY"
    run "Instalando el cliente de PostgreSQL (pg8000)" "$DIR/venv/bin/python" -m pip install pg8000 \
      || warn "No se instaló pg8000 y sin él KitDev no arranca con PostgreSQL. Prueba: $DIR/venv/bin/python -m pip install pg8000"
    offer_migration PostgreSQL
  elif [ -n "$current" ]; then
    env_set DATABASE_URL ""
    ok "Base de datos: SQLite (quité la URI de la base remota del .env)"
  fi
}

configure_extras() {
  local cur
  echo
  cur=$(env_get PREFIX)
  ask_valid "Prefijo de tus comandos (máximo 3 caracteres)" valid_prefix "El prefijo no puede estar vacío, tener espacios ni pasar de 3 caracteres." "${cur:-.}"
  env_set PREFIX "$REPLY"
  menu "Addons oficiales del canal (se instalan y actualizan solos)" "No, por ahora" "Sí"
  if [ "$CHOICE" = 2 ]; then env_set ADDONS true; else env_set ADDONS false; fi
  menu "Bot asistente y grupo de logs" \
    "Que KitDev los cree solo (recomendado)" "Usar un bot y un grupo que ya tengo"
  if [ "$CHOICE" = 2 ]; then
    ask_valid "BOT_TOKEN (de @BotFather)" valid_token "El token debe verse como 123456789:ABC... " "" secret
    env_set BOT_TOKEN "$REPLY"
    ask_valid "LOG_CHAT_ID (el número del grupo, empieza por -100)" valid_chat "Debe ser un número entero, por ejemplo -1001234567890." ""
    env_set LOG_CHAT_ID "$REPLY"
  fi
  configure_database
  ok "Configuración guardada en $ENV_FILE"
}

configure_all() {
  configure_credentials
  session_step
  configure_extras
}

# ---------- arrancar y actualizar ----------

start_foreground() {
  need_installed || return 1
  local session
  session=$(env_get SESSION_STRING)
  valid_session "$session" || { warn "Falta la SESSION_STRING: genérala con la opción 2 del menú."; return 1; }
  echo
  info "KitDev se ejecuta aquí. Para detenerlo pulsa Ctrl+C (en Termux, la tecla CTRL del teclado extra y la C)."
  int_stay
  (cd "$DIR" && "$DIR/venv/bin/python" -m kitdev)
  int_exit
  echo
  info "KitDev se detuvo."
}

start_background() {
  need_installed || return 1
  local session
  session=$(env_get SESSION_STRING)
  valid_session "$session" || { warn "Falta la SESSION_STRING: genérala con la opción 2 del menú."; return 1; }
  if ! command -v tmux >/dev/null 2>&1; then
    warn "Necesito tmux para dejarlo en segundo plano. Instálalo con: pkg install tmux"
    return 1
  fi
  if command -v termux-wake-lock >/dev/null 2>&1; then
    termux-wake-lock && ok "termux-wake-lock activado (Android no apagará Termux al bloquear la pantalla)"
  fi
  if tmux has-session -t kitdev 2>/dev/null; then
    if confirm "Ya hay una sesión «kitdev» en tmux. ¿Reiniciarla?" n; then
      tmux kill-session -t kitdev
    else
      info "Se queda como está. Para verla: tmux attach -t kitdev"
      return 0
    fi
  fi
  tmux new-session -d -s kitdev "cd '$DIR' && '$DIR/venv/bin/python' -m kitdev; echo; echo 'KitDev se detuvo. Pulsa Enter para cerrar.'; read -r _"
  ok "KitDev corre en segundo plano (tmux, sesión «kitdev»)"
  info "  Ver lo que pasa:        tmux attach -t kitdev   (para salir sin detenerlo: Ctrl+B y luego D)"
  info "  Detenerlo del todo:     tmux kill-session -t kitdev"
  info "  Desactiva la optimización de batería de Termux en los ajustes de Android."
  if confirm "¿Verlo ahora?" n; then tmux attach -t kitdev; fi
}

update_kitdev() {
  need_installed || return 1
  local old new
  old=$(git -C "$DIR" rev-parse HEAD)
  if ! run "Buscando cambios" git_auth -C "$DIR" pull --ff-only; then
    if tail -n 20 "$LOG" | grep -qiE "overwritten|fast-forward|local changes|diverg"; then
      warn "Tienes cambios propios en archivos de KitDev que chocan con la actualización."
      info "  Guárdalos o descártalos (cd $DIR && git stash) y vuelve a intentarlo."
      return 1
    fi
    if [ -z "$TOKEN" ] && ensure_repo_access; then
      run "Buscando cambios" git_auth -C "$DIR" pull --ff-only || return 1
    else
      return 1
    fi
  fi
  new=$(git -C "$DIR" rev-parse HEAD)
  if [ "$old" = "$new" ]; then
    ok "Ya tienes la última versión"
    return 0
  fi
  printf '%sCambios:%s\n' "$C_BOLD" "$C_RESET"
  git -C "$DIR" log --oneline "$old..$new" | head -n 15 | sed 's/^/  /'
  install_python_deps
  ok "KitDev actualizado. Reinícialo para aplicar los cambios."
}

edit_env() {
  need_installed || return 1
  [ -f "$ENV_FILE" ] || { cp "$DIR/.env.example" "$ENV_FILE"; chmod 600 "$ENV_FILE"; }
  if command -v nano >/dev/null 2>&1; then
    info "  En nano: Ctrl+O y Enter guardan, Ctrl+X sale."
    nano "$ENV_FILE"
  else
    warn "No tengo nano. Instálalo con: pkg install nano"
  fi
}

finish_menu() {
  menu "¿Qué quieres hacer ahora?" "Iniciar KitDev ahora" "Dejarlo en segundo plano (recomendado)" "Salir"
  case $CHOICE in
    1) start_foreground ;;
    2) start_background ;;
  esac
}

# ---------- instalación completa ----------

ready_pulse() {
  local text="KitDev instalado · ya puedes iniciarlo" shade
  if [ "$ANIM" != 1 ]; then
    printf '● %s\n' "$text"
    return
  fi
  cursor_hide
  for shade in "${PULSE[@]}"; do
    printf '\r\033[38;5;%sm●%s %s\033[K' "$shade" "$C_RESET" "$text"
    sleep 0.09
  done
  echo
  cursor_show
}

full_install() {
  local total=7
  : >"$LOG"

  step 1 $total "Comprobando tu dispositivo"
  ok "Sistema: $(uname -m)${TERMUX_VERSION:+, Termux $TERMUX_VERSION}"
  info "  Carpeta de instalación: $DIR"
  if [ -d "$DIR/.git" ]; then
    menu "Ya hay una instalación de KitDev en $DIR" \
      "Continuar con lo que ya hay (omitir la descarga)" "Actualizarla y continuar" "Cancelar"
    case $CHOICE in
      3) return 0 ;;
      2) UPDATE_FIRST=1 ;;
    esac
  elif [ -e "$DIR" ] && [ -n "$(ls -A "$DIR" 2>/dev/null)" ]; then
    fail "$DIR existe y no está vacía, y no es una instalación de KitDev. No toco nada: elige otra carpeta con KITDEV_DIR=..."
    return 1
  fi

  step 2 $total "Instalando los paquetes de Termux"
  install_packages || { fail "No se pudieron instalar los paquetes. Detalle en $LOG"; return 1; }

  step 3 $total "Descargando KitDev"
  if [ -d "$DIR/.git" ]; then
    ok "KitDev ya estaba descargado"
    [ "${UPDATE_FIRST:-}" = 1 ] && update_kitdev
  else
    clone_repo || return 1
  fi

  step 4 $total "Preparando el entorno de Python"
  make_venv || return 1

  step 5 $total "Instalando las dependencias de Python"
  install_python_deps || { fail "No se pudieron instalar las dependencias. Detalle en $LOG"; return 1; }

  step 6 $total "Tu configuración"
  configure_all

  step 7 $total "Listo"
  echo
  ready_pulse
  info "  Archivos en: $DIR"
  info "  Para volver a este menú: bash $DIR/install-termux.sh"
  finish_menu
}

# ---------- menú principal ----------

main_menu() {
  local choice
  while :; do
    printf '\n%sMenú principal%s\n' "$C_BOLD" "$C_RESET"
    printf '  %s1)%s Instalación completa (recomendada)\n' "$C_CYAN" "$C_RESET"
    printf '  %s2)%s Generar la sesión (SESSION_STRING)\n' "$C_CYAN" "$C_RESET"
    printf '  %s3)%s Configurar el .env (API, sesión, prefijo, addons)\n' "$C_CYAN" "$C_RESET"
    printf '  %s4)%s Actualizar KitDev\n' "$C_CYAN" "$C_RESET"
    printf '  %s5)%s Iniciar KitDev\n' "$C_CYAN" "$C_RESET"
    printf '  %s6)%s Dejarlo en segundo plano (tmux)\n' "$C_CYAN" "$C_RESET"
    printf '  %s7)%s Editar el .env a mano (nano)\n' "$C_CYAN" "$C_RESET"
    printf '  %s0)%s Salir\n' "$C_CYAN" "$C_RESET"
    ask "Elige una opción" ""
    choice=$REPLY
    case $choice in
      1) full_install ;;
      2) need_installed && generate_session ;;
      3) need_installed && configure_all ;;
      4) update_kitdev ;;
      5) start_foreground ;;
      6) start_background ;;
      7) edit_env ;;
      0) echo; info "Hasta pronto."; return 0 ;;
      *) warn "Escribe un número del 0 al 7" ;;
    esac
  done
}

# ---------- arranque ----------

case "${1:-}" in
  -h | --help)
    sed -n '2,16p' "$0" | sed 's/^# \{0,1\}//'
    exit 0
    ;;
esac

: >"$LOG" 2>/dev/null || LOG="/tmp/kitdev-install.log"
banner
if ! is_termux && [ -z "${KITDEV_ANY_OS:-}" ]; then
  fail "Este instalador es para Termux (Android)."
  info "  En Linux, Windows o con Docker sigue la guía: https://darkangelbots.dev/kitdev/docs/instalacion.html"
  exit 1
fi
if ! command -v wget >/dev/null 2>&1 && ! command -v curl >/dev/null 2>&1; then
  warn "No encuentro wget ni curl; si algo falla al descargar, instala uno con: pkg install wget"
fi
main_menu
