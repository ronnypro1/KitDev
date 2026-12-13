#!/usr/bin/env bash
# install-quote-api.sh · Instala en tu equipo la API de citas (LyoSU/quote-api) para el addon quote de KitDev
#
# Uso (un solo comando, en Linux o en Termux):
#   wget -O install-quote-api https://darkangelbots.dev/kitdev/install-quote-api.sh && bash install-quote-api
#
# Con esto el addon quote deja de depender de la API pública: la tuya corre en tu máquina y se arranca sola.
# Volver a ejecutarlo actualiza quote-api y la reinicia.
#
# Variables opcionales (se pueden poner antes de `bash`):
#   QUOTE_DIR        carpeta de quote-api              (por defecto ~/quote-api)
#   QUOTE_PORT       puerto de la API                  (por defecto 3000)
#   QUOTE_BOT_TOKEN  token de un bot, para emojis premium en las citas (si no, se reutiliza el de KitDev)
#   QUOTE_REPO       repositorio a clonar              (por defecto https://github.com/LyoSU/quote-api.git)
#   QUOTE_NO_SERVICE cualquier valor: no crea servicio ni sesión de tmux (la arrancas tú)
#   KITDEV_DIR       carpeta de KitDev, para enlazarla (por defecto ~/KitDev)
#   KITDEV_LANG      es, en o pt: idioma del instalador (si no, lo pregunta; propone el del sistema)
#   KITDEV_PLAIN     cualquier valor: sin colores ni animación
#
# Solo para pruebas: QUOTE_OS (termux, debian, linux, other), QUOTE_SYSTEMD (0 o 1), QUOTE_UNIT_DIR, QUOTE_WAIT.

QUOTE_DIR="${QUOTE_DIR:-$HOME/quote-api}"
QUOTE_PORT="${QUOTE_PORT:-3000}"
QUOTE_REPO="${QUOTE_REPO:-https://github.com/LyoSU/quote-api.git}"
KITDEV_DIR="${KITDEV_DIR:-$HOME/KitDev}"
LOG="${TMPDIR:-/tmp}/kitdev-quote-api-install.log"
UNIT_DIR="${QUOTE_UNIT_DIR:-/etc/systemd/system}"
NODE_MIN=22

# ---------- idioma: catálogo clave|es|en|pt; {1}, {2}... son los valores que se insertan ----------

shopt -u patsub_replacement 2>/dev/null || true
declare -A MSG
L="${KITDEV_LANG:-es}"

load_messages() {
  local key es en pt
  while IFS='|' read -r key es en pt; do
    [ -n "$key" ] || continue
    MSG["es.$key"]=$es
    MSG["en.$key"]=$en
    MSG["pt.$key"]=$pt
  done <<'MSGS'
title|API de citas local para KitDev (addon quote)|Local quote API for KitDev (quote addon)|API de citações local para o KitDev (addon quote)
lang_title|Idioma / Language / Idioma|Idioma / Language / Idioma|Idioma / Language / Idioma
step_n|Paso {1}/{2}|Step {1}/{2}|Passo {1}/{2}
log_full|Registro completo: {1}|Full log: {1}|Log completo: {1}
no_keyboard|No puedo leer el teclado. Ejecuta el instalador desde una terminal.|I can't read the keyboard. Run the installer from a terminal.|Não consigo ler o teclado. Execute o instalador em um terminal.
os_bad|Este instalador funciona en Linux y en Termux (no en macOS ni en Windows).|This installer works on Linux and Termux (not on macOS or Windows).|Este instalador funciona no Linux e no Termux (não no macOS nem no Windows).
port_bad|El puerto «{1}» no es válido (usa un número de 1 a 65535).|The port «{1}» is not valid (use a number from 1 to 65535).|A porta «{1}» não é válida (use um número de 1 a 65535).
s_check|Revisando el sistema|Checking the system|Verificando o sistema
s_deps|Instalando lo necesario (Node.js y librerías de imagen)|Installing what is needed (Node.js and image libraries)|Instalando o necessário (Node.js e bibliotecas de imagem)
s_repo|Descargando quote-api|Downloading quote-api|Baixando o quote-api
s_npm|Instalando las dependencias de quote-api|Installing quote-api's dependencies|Instalando as dependências do quote-api
s_conf|Configurando|Configuring|Configurando
s_start|Arrancando la API|Starting the API|Iniciando a API
sys_ok|Sistema: {1}|System: {1}|Sistema: {1}
dir_info|Carpeta de la API: {1} · puerto {2}|API folder: {1} · port {2}|Pasta da API: {1} · porta {2}
no_sudo|Hacen falta permisos de administrador para instalar paquetes y el servicio. Ejecuta como root o instala sudo.|Administrator rights are needed to install packages and the service. Run as root or install sudo.|São necessárias permissões de administrador para instalar pacotes e o serviço. Execute como root ou instale o sudo.
pk_update|Actualizando la lista de paquetes|Updating the package list|Atualizando a lista de pacotes
pk_update_w|No pude actualizar la lista de paquetes; sigo con lo que hay.|I couldn't update the package list; continuing with what is there.|Não consegui atualizar a lista de pacotes; sigo com o que há.
pk_install|Instalando git, el compilador y las librerías de imagen (cairo, pango, jpeg, giflib)|Installing git, the compiler and the image libraries (cairo, pango, jpeg, giflib)|Instalando git, o compilador e as bibliotecas de imagem (cairo, pango, jpeg, giflib)
pk_fail|No pude instalar los paquetes necesarios.|I couldn't install the required packages.|Não consegui instalar os pacotes necessários.
linux_other|No reconozco el gestor de paquetes de esta distribución: instala a mano Node 22 o más, git y las librerías de canvas (cairo, pango, jpeg, giflib, librsvg). Sigo si ya están.|I don't recognize this distribution's package manager: install Node 22 or newer, git and canvas' libraries (cairo, pango, jpeg, giflib, librsvg) by hand. I'll continue if they are already there.|Não reconheço o gerenciador de pacotes desta distribuição: instale à mão o Node 22 ou superior, o git e as bibliotecas do canvas (cairo, pango, jpeg, giflib, librsvg). Continuo se já estiverem.
node_have|Node {1} ya está instalado|Node {1} is already installed|O Node {1} já está instalado
node_get|Instalando Node.js 22 (NodeSource)|Installing Node.js 22 (NodeSource)|Instalando o Node.js 22 (NodeSource)
node_old|Hace falta Node.js {1} o más y tienes {2}.|Node.js {1} or newer is needed and you have {2}.|É preciso o Node.js {1} ou superior e você tem {2}.
node_missing|No encuentro Node.js.|I can't find Node.js.|Não encontro o Node.js.
need_cmd|Falta el comando {1}.|The command {1} is missing.|Falta o comando {1}.
gyp_fix|Ajuste de node-gyp para Android|node-gyp tweak for Android|Ajuste do node-gyp para Android
repo_clone|Descargando quote-api|Downloading quote-api|Baixando o quote-api
repo_pull|Actualizando quote-api|Updating quote-api|Atualizando o quote-api
repo_busy|La carpeta {1} existe y no es de quote-api. Elige otra con QUOTE_DIR.|The folder {1} exists and is not quote-api. Choose another with QUOTE_DIR.|A pasta {1} existe e não é do quote-api. Escolha outra com QUOTE_DIR.
npm_run|Instalando las dependencias (puede tardar varios minutos)|Installing the dependencies (this may take several minutes)|Instalando as dependências (pode levar vários minutos)
npm_fail|No pude instalar las dependencias de quote-api. KitDev sigue usando la API pública mientras tanto.|I couldn't install quote-api's dependencies. KitDev keeps using the public API meanwhile.|Não consegui instalar as dependências do quote-api. O KitDev continua usando a API pública enquanto isso.
npm_fail_termux|En Termux compilar canvas y sharp no siempre funciona; el registro dice por qué.|On Termux building canvas and sharp doesn't always work; the log says why.|No Termux compilar o canvas e o sharp nem sempre funciona; o log diz o motivo.
env_write|Escribiendo la configuración en {1}|Writing the configuration to {1}|Gravando a configuração em {1}
tok_given|BOT_TOKEN recibido (para emojis premium en las citas).|BOT_TOKEN received (for premium emoji in quotes).|BOT_TOKEN recebido (para emojis premium nas citações).
tok_kitdev|Uso el BOT_TOKEN de tu KitDev (solo para emojis premium en las citas).|Using the BOT_TOKEN from your KitDev (only for premium emoji in quotes).|Uso o BOT_TOKEN do seu KitDev (só para emojis premium nas citações).
tok_none|Sin BOT_TOKEN: las citas normales funcionan; los emojis premium no.|Without a BOT_TOKEN: normal quotes work; premium emoji don't.|Sem BOT_TOKEN: as citações normais funcionam; os emojis premium não.
svc_unit|Creando el servicio quote-api (systemd)|Creating the quote-api service (systemd)|Criando o serviço quote-api (systemd)
svc_start|Arrancando el servicio|Starting the service|Iniciando o serviço
svc_fail|No pude crear o arrancar el servicio.|I couldn't create or start the service.|Não consegui criar ou iniciar o serviço.
svc_tmux|Arrancando quote-api en segundo plano (tmux)|Starting quote-api in the background (tmux)|Iniciando o quote-api em segundo plano (tmux)
svc_nohup|Arrancando quote-api en segundo plano|Starting quote-api in the background|Iniciando o quote-api em segundo plano
svc_manual|No creo servicio ni sesión: arráncala tú con: bash {1}|I don't create a service or session: start it yourself with: bash {1}|Não crio serviço nem sessão: inicie você com: bash {1}
health_ok|La API responde en {1}|The API responds at {1}|A API responde em {1}
health_fail|La API no respondió en {1}. Registro de la instalación: tail -n 40 {2}|The API did not respond at {1}. Installation log: tail -n 40 {2}|A API não respondeu em {1}. Log da instalação: tail -n 40 {2}
api_out|Última salida de la API:|Last output of the API:|Última saída da API:
native_fail|No se pudo cargar el módulo nativo «{1}»: no se compiló o no existe para este sistema.|The native module «{1}» could not be loaded: it was not built or does not exist for this system.|Não foi possível carregar o módulo nativo «{1}»: não foi compilado ou não existe para este sistema.
canvas3_node|Node {1} es demasiado nuevo para canvas 2 (NAN): instalo canvas 3 (N-API).|Node {1} is too new for canvas 2 (NAN): installing canvas 3 (N-API).|O Node {1} é novo demais para o canvas 2 (NAN): instalo o canvas 3 (N-API).
canvas3_try|canvas 2 no cargó con Node {1}: pruebo con canvas 3 (N-API).|canvas 2 did not load on Node {1}: trying canvas 3 (N-API).|O canvas 2 não carregou no Node {1}: tento o canvas 3 (N-API).
lts_hint|Si sigue fallando, prueba una versión LTS de Node (en Termux: pkg install nodejs-lts) y vuelve a ejecutar.|If it keeps failing, try an LTS version of Node (on Termux: pkg install nodejs-lts) and run it again.|Se continuar falhando, tente uma versão LTS do Node (no Termux: pkg install nodejs-lts) e execute de novo.
render_ok|La API dibuja citas correctamente.|The API draws quotes correctly.|A API desenha citações corretamente.
render_fail|La API responde pero no pudo dibujar una cita: {1}|The API responds but could not draw a quote: {1}|A API responde, mas não conseguiu desenhar uma citação: {1}
sharp_wasm|sharp no tiene binario para este sistema: pruebo su versión WebAssembly (más lenta, pero sirve).|sharp has no binary for this system: trying its WebAssembly build (slower, but it works).|O sharp não tem binário para este sistema: tento a versão WebAssembly (mais lenta, mas funciona).
sharp_wasm_run|Instalando sharp para WebAssembly|Installing sharp for WebAssembly|Instalando o sharp para WebAssembly
sharp_build|La versión WebAssembly no sirvió: pruebo a compilar sharp con tu libvips.|The WebAssembly build did not work: trying to compile sharp with your libvips.|A versão WebAssembly não serviu: tento compilar o sharp com o seu libvips.
sharp_build_run|Compilando sharp (puede tardar varios minutos)|Compiling sharp (this may take several minutes)|Compilando o sharp (pode levar vários minutos)
sharp_ok|sharp ya carga.|sharp now loads.|O sharp já carrega.
native_ok|Módulos nativos listos (canvas y sharp)|Native modules ready (canvas and sharp)|Módulos nativos prontos (canvas e sharp)
scripts_allow|npm 12 bloquea los scripts de instalación: permito los de canvas y sharp para que se compilen|npm 12 blocks install scripts: allowing canvas' and sharp's so they get built|O npm 12 bloqueia os scripts de instalação: permito os do canvas e do sharp para que sejam compilados
link_ok|Enlazada con KitDev: QUOTE_API en {1}|Linked to KitDev: QUOTE_API in {1}|Vinculada ao KitDev: QUOTE_API em {1}
link_none|No encuentro el .env de KitDev ({1}). Para usarla pon QUOTE_API={2} en él, o escribe .setdb QuoteApi {2}|I can't find KitDev's .env ({1}). To use it, set QUOTE_API={2} in it, or type .setdb QuoteApi {2}|Não encontro o .env do KitDev ({1}). Para usá-la, ponha QUOTE_API={2} nele ou digite .setdb QuoteApi {2}
done|Listo: tu API de citas local funciona.|Done: your local quote API is working.|Pronto: sua API de citações local está funcionando.
done_use|KitDev la usa al reiniciarse (.restart). Comprueba con .q api|KitDev uses it after restarting (.restart). Check with .q api|O KitDev a usa ao reiniciar (.restart). Confira com .q api
done_systemd|Estado: sudo systemctl status quote-api · Registro: journalctl -u quote-api -f|Status: sudo systemctl status quote-api · Log: journalctl -u quote-api -f|Estado: sudo systemctl status quote-api · Log: journalctl -u quote-api -f
done_tmux|Ver su consola: tmux attach -t quote-api · Reiniciarla: bash {1}|See its console: tmux attach -t quote-api · Restart it: bash {1}|Ver o console: tmux attach -t quote-api · Reiniciar: bash {1}
done_fallback|Si algún día se cae, el addon usa la API pública mientras tanto.|If it ever goes down, the addon uses the public API meanwhile.|Se um dia cair, o addon usa a API pública enquanto isso.
done_firewall|La API no tiene contraseña: no abras el puerto {1} a internet (firewall).|The API has no password: do not open port {1} to the internet (firewall).|A API não tem senha: não abra a porta {1} para a internet (firewall).
MSGS
}
load_messages

m() {
  local key=$1 out i=1 a
  shift
  out=${MSG["$L.$key"]:-${MSG["es.$key"]}}
  for a in "$@"; do
    out=${out//\{$i\}/$a}
    i=$((i + 1))
  done
  printf '%s' "$out"
}

# ---------- aspecto ----------

SPIN=(⠋ ⠙ ⠹ ⠸ ⠼ ⠴ ⠦ ⠧ ⠇ ⠏)
BAR_WIDTH=24
if [ -t 1 ] && [ -z "${NO_COLOR:-}" ] && [ -z "${KITDEV_PLAIN:-}" ]; then
  ANIM=1
  C_RESET=$'\033[0m' C_BOLD=$'\033[1m' C_DIM=$'\033[2m'
  C_CYAN=$'\033[38;5;39m' C_GREEN=$'\033[38;5;46m' C_RED=$'\033[38;5;196m' C_YELLOW=$'\033[38;5;220m'
else
  ANIM=0
  C_RESET="" C_BOLD="" C_DIM="" C_CYAN="" C_GREEN="" C_RED="" C_YELLOW=""
fi

ok() { printf '%s✔%s %s\n' "$C_GREEN" "$C_RESET" "$1"; }
warn() { printf '%s⚠%s %s\n' "$C_YELLOW" "$C_RESET" "$1"; }
fail() { printf '%s✘%s %s\n' "$C_RED" "$C_RESET" "$1"; }
info() { printf '%s%s%s\n' "$C_DIM" "$1" "$C_RESET"; }

step() {
  local n=$1 total=$2 text=$3 filled bar i
  filled=$((BAR_WIDTH * n / total))
  bar=""
  for ((i = 0; i < BAR_WIDTH; i++)); do
    if [ "$i" -lt "$filled" ]; then bar+="█"; else bar+="░"; fi
  done
  printf '\n%s[%s]%s %3d%% %s%s%s · %s\n' "$C_CYAN" "$bar" "$C_RESET" "$((100 * n / total))" "$C_BOLD" "$(m step_n "$n" "$total")" "$C_RESET" "$text"
}

# Ejecuta un comando con spinner; el detalle va a $LOG y, si falla, se muestran las últimas líneas.
run() {
  local msg=$1 start=$SECONDS pid rc i=0
  shift
  printf '\n$ %s\n' "$*" >>"$LOG"
  "$@" >>"$LOG" 2>&1 &
  pid=$!
  if [ "$ANIM" = 1 ]; then
    printf '\033[?25l'
    while kill -0 "$pid" 2>/dev/null; do
      printf '\r%s%s%s %s… %ss\033[K' "$C_CYAN" "${SPIN[i % 10]}" "$C_RESET" "$msg" "$((SECONDS - start))"
      i=$((i + 1))
      sleep 0.1
    done
  fi
  wait "$pid"
  rc=$?
  [ "$ANIM" = 1 ] && printf '\033[?25h'
  if [ "$rc" -eq 0 ]; then
    ok "$msg ($((SECONDS - start)) s)"
  else
    [ "$ANIM" = 1 ] && printf '\r\033[K'
    fail "$msg"
    printf '%s' "$C_DIM"
    tail -n 12 "$LOG" | sed 's/^/    /'
    printf '%s    %s\n' "$C_RESET" "$(m log_full "$LOG")"
  fi
  return "$rc"
}

pick_language() {
  case "${KITDEV_LANG:-}" in es | en | pt) L=$KITDEV_LANG; return ;; esac
  local sys="${LC_ALL:-${LC_MESSAGES:-${LANG:-}}}" def=1 pick
  case "${sys%%[_.@-]*}" in en) def=2 ;; pt) def=3 ;; esac
  L=es
  case $def in 2) L=en ;; 3) L=pt ;; esac
  [ -t 0 ] || return 0 # sin teclado (por ejemplo desde otro instalador): se usa el idioma del sistema
  printf '\n%s%s%s\n' "$C_BOLD" "$(m lang_title)" "$C_RESET"
  printf '  %s1)%s Español\n  %s2)%s English\n  %s3)%s Português\n' "$C_CYAN" "$C_RESET" "$C_CYAN" "$C_RESET" "$C_CYAN" "$C_RESET"
  while :; do
    printf '%s›%s 1-3 %s[%s]%s: ' "$C_CYAN" "$C_RESET" "$C_DIM" "$def" "$C_RESET"
    IFS= read -r pick || { printf '\n'; fail "$(m no_keyboard)"; exit 1; }
    pick=${pick:-$def}
    case "$pick" in
      1) L=es; return ;;
      2) L=en; return ;;
      3) L=pt; return ;;
    esac
  done
}

# ---------- utilidades ----------

# env_set ARCHIVO CLAVE valor: cambia la línea (o la añade). El valor viaja por el entorno de awk para que \ o & no se interpreten.
env_set() {
  local file=$1 key=$2 val=$3 tmp
  tmp="$file.tmp"
  [ -f "$file" ] || : >"$file"
  K="$key" V="$val" awk '
    BEGIN { k = ENVIRON["K"]; v = ENVIRON["V"]; done = 0 }
    !done && index($0, k "=") == 1 { print k "=" v; done = 1; next }
    { print }
    END { if (!done) print k "=" v }
  ' "$file" >"$tmp" && mv "$tmp" "$file"
  chmod 600 "$file"
}

env_get() {
  [ -f "$1" ] || return 0
  grep -E "^$2=" "$1" | head -n 1 | cut -d= -f2-
}

detect_os() {
  if [ -n "${QUOTE_OS:-}" ]; then OS=$QUOTE_OS; return; fi
  if [ -n "${TERMUX_VERSION:-}" ] || [[ "${PREFIX:-}" == *com.termux* ]] || [ -d /data/data/com.termux/files ]; then
    OS=termux
  elif [ "$(uname -s)" != Linux ]; then
    OS=other
  elif command -v apt-get >/dev/null 2>&1; then
    OS=debian
  else
    OS=linux
  fi
}

node_major() {
  command -v node >/dev/null 2>&1 || { echo 0; return; }
  node -v 2>/dev/null | sed -E 's/^v([0-9]+).*/\1/' | grep -E '^[0-9]+$' || echo 0
}

has_systemd() {
  [ -n "${QUOTE_SYSTEMD:-}" ] && { [ "$QUOTE_SYSTEMD" = 1 ]; return; }
  [ -d /run/systemd/system ] && command -v systemctl >/dev/null 2>&1
}

API_URL="http://127.0.0.1:$QUOTE_PORT/generate"

# ---------- pasos ----------

setup_sudo() {
  SUDO=""
  [ "$(id -u)" = 0 ] && return 0
  if command -v sudo >/dev/null 2>&1; then SUDO=sudo; return 0; fi
  fail "$(m no_sudo)"
  return 1
}

install_node_debian() {
  local setup
  setup=$(mktemp) || return 1
  if ! curl -fsSL https://deb.nodesource.com/setup_22.x -o "$setup"; then rm -f "$setup"; return 1; fi
  if [ -n "$SUDO" ]; then $SUDO -E bash "$setup"; else bash "$setup"; fi
  local rc=$?
  rm -f "$setup"
  [ "$rc" -eq 0 ] || return 1
  $SUDO apt-get install -y nodejs
}

install_deps() {
  export DEBIAN_FRONTEND=noninteractive
  case $OS in
    termux)
      run "$(m pk_update)" pkg update -y || warn "$(m pk_update_w)"
      run "$(m pk_install)" pkg install -y x11-repo || return 1
      run "$(m pk_install)" pkg install -y nodejs git curl tmux build-essential python pkg-config \
        libpixman libcairo pango libjpeg-turbo giflib xorgproto libvips || { fail "$(m pk_fail)"; return 1; }
      mkdir -p "$HOME/.gyp"
      if [ ! -f "$HOME/.gyp/include.gypi" ]; then
        printf "{'variables':{'android_ndk_path':''}}\n" >"$HOME/.gyp/include.gypi"
      fi
      ok "$(m gyp_fix)"
      ;;
    debian)
      setup_sudo || return 1
      run "$(m pk_update)" $SUDO apt-get update || warn "$(m pk_update_w)"
      run "$(m pk_install)" $SUDO apt-get install -y build-essential libcairo2-dev libpango1.0-dev libjpeg-dev \
        libgif-dev librsvg2-dev git curl ca-certificates python3 pkg-config || { fail "$(m pk_fail)"; return 1; }
      if [ "$(node_major)" -ge "$NODE_MIN" ]; then
        ok "$(m node_have "$(node -v)")"
      else
        run "$(m node_get)" install_node_debian || return 1
      fi
      ;;
    linux)
      warn "$(m linux_other)"
      ;;
  esac
  local c
  for c in git npm curl; do
    command -v "$c" >/dev/null 2>&1 || { fail "$(m need_cmd "$c")"; return 1; }
  done
  if ! command -v node >/dev/null 2>&1; then fail "$(m node_missing)"; return 1; fi
  if [ "$(node_major)" -lt "$NODE_MIN" ]; then
    fail "$(m node_old "$NODE_MIN" "$(node -v)")"
    return 1
  fi
  ok "$(m node_have "$(node -v)")"
}

get_repo() {
  if [ -d "$QUOTE_DIR/.git" ]; then
    local f
    for f in package.json package-lock.json; do # el instalador los modifica (allowScripts): se restauran para que el pull no choque
      git -C "$QUOTE_DIR" checkout -- "$f" 2>/dev/null || true
    done
    run "$(m repo_pull)" git -C "$QUOTE_DIR" pull --ff-only
  elif [ -e "$QUOTE_DIR" ] && [ -n "$(ls -A "$QUOTE_DIR" 2>/dev/null)" ]; then
    fail "$(m repo_busy "$QUOTE_DIR")"
    return 1
  else
    run "$(m repo_clone)" git clone --depth 1 "$QUOTE_REPO" "$QUOTE_DIR"
  fi
}

npm_install() {
  (
    cd "$QUOTE_DIR" || exit 1
    if [ "$OS" = termux ]; then
      export GYP_DEFINES="android_ndk_path=''"
      export PKG_CONFIG_PATH="${PREFIX:-/data/data/com.termux/files/usr}/lib/pkgconfig"
      export npm_config_build_from_source=true
    fi
    # npm 12 no ejecuta los scripts de instalación de las dependencias si no se aprueban; en versiones anteriores
    # el campo allowScripts simplemente se ignora. canvas se compila ahí; sharp, si no hay binario para el sistema.
    npm pkg set allowScripts.canvas=true allowScripts.sharp=true --json || true
    # shellcheck disable=SC2086
    npm install --omit=dev $CANVAS_SPEC
  )
}

node_loads() {
  (cd "$QUOTE_DIR" && node -e "require('$1')") >>"$LOG" 2>&1
}

# Que canvas y sharp carguen de verdad: sin ellos la API arranca y se cae, y npm igual dice «ok».
# sharp no tiene binario para todos los sistemas (Android/Termux, por ejemplo). Primero su versión WebAssembly (rápida de
# instalar) y, si no sirve, compilarlo contra el libvips del sistema (que el instalador ya dejó puesto).
sharp_wasm() {
  (
    cd "$QUOTE_DIR" || exit 1
    npm install --omit=dev --no-save sharp @img/sharp-wasm32 || npm install --omit=dev --no-save --force sharp @img/sharp-wasm32
  )
}

sharp_build() {
  (
    cd "$QUOTE_DIR" || exit 1
    if [ "$OS" = termux ]; then
      export GYP_DEFINES="android_ndk_path=''"
      export PKG_CONFIG_PATH="${PREFIX:-/data/data/com.termux/files/usr}/lib/pkgconfig"
    fi
    export SHARP_FORCE_GLOBAL_LIBVIPS=1
    npm install --omit=dev --no-save node-addon-api node-gyp && npm explore sharp -- npm run build
  )
}

fix_sharp() {
  node_loads sharp && return 0
  info "$(m sharp_wasm)"
  if run "$(m sharp_wasm_run)" sharp_wasm && node_loads sharp; then
    ok "$(m sharp_ok)"
    return 0
  fi
  info "$(m sharp_build)"
  if run "$(m sharp_build_run)" sharp_build && node_loads sharp; then
    ok "$(m sharp_ok)"
    return 0
  fi
  return 1
}

check_native() {
  local mod bad=0
  for mod in canvas sharp; do
    if ! (cd "$QUOTE_DIR" && node -e "require('$mod')") >>"$LOG" 2>&1; then
      fail "$(m native_fail "$mod")"
      bad=1
    fi
  done
  [ "$bad" -eq 0 ] && ok "$(m native_ok)"
  return "$bad"
}

# Las últimas líneas de lo que escribe la API, según cómo se arrancó, para ver por qué no responde.
show_api_output() {
  local out=""
  case ${MODE:-} in
    systemd) out=$(journalctl -u quote-api -n 15 --no-pager 2>/dev/null) ;;
    tmux) out=$(tmux capture-pane -p -t quote-api 2>/dev/null | grep -v '^$' | tail -n 15) ;;
    nohup) out=$(tail -n 15 "$QUOTE_DIR/quote-api.log" 2>/dev/null) ;;
  esac
  [ -n "$out" ] || return 0
  info "$(m api_out)"
  printf '%s\n' "$out" | sed 's/^/    /'
  printf '%s\n' "$out" >>"$LOG"
}

configure() {
  local file="$QUOTE_DIR/.env" tok="" from=""
  info "$(m env_write "$file")"
  env_set "$file" PORT "$QUOTE_PORT"
  if [ -n "${QUOTE_BOT_TOKEN:-}" ]; then
    tok=$QUOTE_BOT_TOKEN from=given
  else
    tok=$(env_get "$file" BOT_TOKEN)
    if [ -n "$tok" ]; then
      from=keep
    else
      tok=$(env_get "$KITDEV_DIR/.env" BOT_TOKEN)
      [ -n "$tok" ] && from=kitdev
    fi
  fi
  case $from in
    given) ok "$(m tok_given)" ;;
    kitdev) ok "$(m tok_kitdev)" ;;
    keep) ;;
    *) info "$(m tok_none)" ;;
  esac
  [ -n "$tok" ] && env_set "$file" BOT_TOKEN "$tok"
  if [ -f "$KITDEV_DIR/.env" ]; then
    env_set "$KITDEV_DIR/.env" QUOTE_API "$API_URL"
    ok "$(m link_ok "$KITDEV_DIR/.env")"
  else
    info "$(m link_none "$KITDEV_DIR/.env" "$API_URL")"
  fi
}

write_start_script() {
  START="$QUOTE_DIR/start-quote-api.sh"
  printf '#!/usr/bin/env bash\ncd %q || exit 1\nexport PORT=%q\nexec node index.js\n' "$QUOTE_DIR" "$QUOTE_PORT" >"$START"
  chmod 755 "$START"
}

install_service() {
  local unit="$UNIT_DIR/quote-api.service" node_bin user
  node_bin=$(command -v node)
  user=$(id -un)
  setup_sudo || return 1
  $SUDO mkdir -p "$UNIT_DIR" || return 1
  printf '[Unit]\nDescription=quote-api (API de citas para KitDev)\nAfter=network.target\n\n[Service]\nType=simple\nUser=%s\nWorkingDirectory=%s\nEnvironment=PORT=%s\nEnvironment=NODE_ENV=production\nExecStart=%s index.js\nRestart=always\nRestartSec=3\n\n[Install]\nWantedBy=multi-user.target\n' \
    "$user" "$QUOTE_DIR" "$QUOTE_PORT" "$node_bin" | $SUDO tee "$unit" >/dev/null || return 1
  $SUDO systemctl daemon-reload || return 1
  $SUDO systemctl enable quote-api || return 1
  $SUDO systemctl restart quote-api
}

start_api() {
  write_start_script
  if [ -n "${QUOTE_NO_SERVICE:-}" ]; then
    info "$(m svc_manual "$START")"
    return 2
  fi
  if [ "$OS" != termux ] && has_systemd; then
    info "$(m svc_unit)"
    run "$(m svc_start)" install_service || { fail "$(m svc_fail)"; return 1; }
    MODE=systemd
    return 0
  fi
  if command -v termux-wake-lock >/dev/null 2>&1; then termux-wake-lock; fi
  if command -v tmux >/dev/null 2>&1; then
    tmux kill-session -t quote-api 2>/dev/null
    run "$(m svc_tmux)" tmux new-session -d -s quote-api "bash '$START'; echo; echo 'quote-api stopped'; read -r _" || return 1
    MODE=tmux
  else
    run "$(m svc_nohup)" bash -c "nohup bash '$START' >>'$QUOTE_DIR/quote-api.log' 2>&1 &" || return 1
    MODE=nohup
  fi
}

# Pide a la API dibujar una cita de verdad: que responda no basta si no puede dibujar (módulo nativo, fuentes…).
render_test() {
  local body out
  body='{"type":"quote","format":"webp","backgroundColor":"#1b1429","width":256,"height":384,"scale":1,"messages":[{"chatId":1,"avatar":false,"text":"ok","entities":[],"replyMessage":{},"from":{"id":1,"name":"KitDev","first_name":"KitDev","last_name":null,"username":null,"language_code":"en","title":"KitDev","type":"private"}}]}'
  out=$(curl -s -m 60 -X POST -H 'Content-Type: application/json' -d "$body" "$API_URL" 2>/dev/null)
  if printf '%s' "$out" | grep -Eq '"ok" *: *true'; then return 0; fi
  RENDER_OUT=$(printf '%s' "$out" | head -c 160)
  return 1
}

wait_api() {
  local i code tries="${QUOTE_WAIT:-40}"
  for ((i = 0; i < tries; i++)); do
    code=$(curl -s -o /dev/null -w '%{http_code}' -m 3 -X POST -H 'Content-Type: application/json' \
      -d '{"messages":[]}' "$API_URL" 2>/dev/null)
    case "$code" in 000 | '') ;; *) return 0 ;; esac
    sleep 1
  done
  return 1
}

main() {
  local total=6 rc
  : >"$LOG" 2>/dev/null || LOG="/tmp/kitdev-quote-api-install.log"
  printf '\n%s%s%s\n' "$C_BOLD" "$(m title)" "$C_RESET"

  step 1 $total "$(m s_check)"
  detect_os
  if [ "$OS" = other ]; then fail "$(m os_bad)"; return 1; fi
  if ! [[ "$QUOTE_PORT" =~ ^[0-9]+$ ]] || [ "$QUOTE_PORT" -lt 1 ] || [ "$QUOTE_PORT" -gt 65535 ]; then
    fail "$(m port_bad "$QUOTE_PORT")"
    return 1
  fi
  ok "$(m sys_ok "$(uname -m), $OS")"
  info "$(m dir_info "$QUOTE_DIR" "$QUOTE_PORT")"

  step 2 $total "$(m s_deps)"
  install_deps || return 1

  step 3 $total "$(m s_repo)"
  get_repo || return 1

  step 4 $total "$(m s_npm)"
  info "$(m scripts_allow)"
  CANVAS_SPEC="" # canvas 2 usa NAN y no compila con los V8 recientes; canvas 3 usa N-API y sirve para cualquier Node
  if [ "$(node_major)" -ge 24 ]; then
    CANVAS_SPEC="canvas@^3"
    info "$(m canvas3_node "$(node -v)")"
  fi
  if ! run "$(m npm_run)" npm_install; then
    fail "$(m npm_fail)"
    [ "$OS" = termux ] && info "$(m npm_fail_termux)"
    return 1
  fi
  if [ -z "$CANVAS_SPEC" ] && ! node_loads canvas; then
    CANVAS_SPEC="canvas@^3"
    info "$(m canvas3_try "$(node -v)")"
    run "$(m npm_run)" npm_install || true
  fi
  fix_sharp
  if ! check_native; then
    fail "$(m npm_fail)"
    info "$(m lts_hint)"
    [ "$OS" = termux ] && info "$(m npm_fail_termux)"
    return 1
  fi

  step 5 $total "$(m s_conf)"
  configure

  step 6 $total "$(m s_start)"
  start_api
  rc=$?
  [ "$rc" = 1 ] && return 1
  if [ "$rc" = 0 ]; then
    if wait_api; then
      ok "$(m health_ok "$API_URL")"
      if render_test; then
        ok "$(m render_ok)"
      else
        fail "$(m render_fail "${RENDER_OUT:-?}")"
        show_api_output
        return 1
      fi
    else
      fail "$(m health_fail "${QUOTE_WAIT:-40} s" "$LOG")"
      show_api_output
      return 1
    fi
  fi
  echo
  ok "$(m done)"
  info "$(m done_use)"
  case ${MODE:-} in
    systemd) info "$(m done_systemd)" ;;
    tmux) info "$(m done_tmux "$START")" ;;
  esac
  info "$(m done_fallback)"
  info "$(m done_firewall "$QUOTE_PORT")"
}

case "${1:-}" in
  -h | --help)
    sed -n '2,22p' "$0" | sed 's/^# \{0,1\}//'
    exit 0
    ;;
esac

pick_language
main
exit $?
