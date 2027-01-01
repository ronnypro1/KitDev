#!/usr/bin/env bash
# install-linux.sh · Instalador guiado de KitDev para Linux
#
# Uso (un solo comando):
#   curl -fsSLo install-linux https://darkangelbots.dev/kitdev/install-linux.sh && bash install-linux
#
# Al terminar queda el comando corto «kitdev»: kitdev (menú) · kitdev start · kitdev bg · kitdev pm2 · kitdev stop · kitdev update · kitdev branch · kitdev help
#
# Variables opcionales (se pueden poner antes de `bash`):
#   KITDEV_DIR     carpeta de instalación          (por defecto ~/KitDev)
#   KITDEV_REPO    repositorio a clonar            (por defecto https://github.com/ronnypro1/KitDev.git)
#   KITDEV_BRANCH  rama a descargar                (por defecto main)
#   KITDEV_TOKEN   token de GitHub de solo lectura (solo si el repositorio es privado)
#   KITDEV_PLAIN   cualquier valor: sin colores ni animación
#   KITDEV_LANG    es, en o pt: idioma del instalador (si no, lo pregunta la primera vez y lo recuerda)
#   KITDEV_BIN     carpeta del comando corto       (por defecto ~/.local/bin)
#
# Solo para pruebas: KITDEV_OS (linux, termux, macos), KITDEV_PM (apt, dnf, pacman, zypper, none), KITDEV_NO_PATH_EDIT.

# The independent managed launcher receives a canonical installation path as an
# argument, not credentials or a mutable checkout script.
if [ "${1:-}" = pm2-run ]; then
  [ "$#" -eq 2 ] && [[ "$2" = /* ]] || exit 78
  export KITDEV_DIR="$2" KITDEV_PLAIN=1
  unset KITDEV_TOKEN
  umask 077
fi

REPO="${KITDEV_REPO:-https://github.com/ronnypro1/KitDev.git}"
BRANCH="${KITDEV_BRANCH:-main}"
DIR="${KITDEV_DIR:-$HOME/KitDev}"
TOKEN="${KITDEV_TOKEN:-}"
LOG="${TMPDIR:-/tmp}/kitdev-install.log"
if [ "${1:-}" = pm2-run ]; then
  LOG="$(dirname "$(readlink -f "$0")")/verification.log"
fi
ENV_FILE="$DIR/.env"
SESSION_TMP=""
BIN_DIR="${KITDEV_BIN:-$HOME/.local/bin}"
CONF_DIR="${XDG_CONFIG_HOME:-$HOME/.config}/kitdev"
PYBIN=""
PM=""
SUDO=""

# ---------- idioma: los textos viven en un catálogo clave|es|en|pt; {1}, {2}... son los valores que se insertan ----------

shopt -u patsub_replacement 2>/dev/null || true # que «&» en un valor no se interprete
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
subtitle|Instalador para Linux · Userbot de Telegram modular con Kurigram|Installer for Linux · Modular Telegram userbot built on Kurigram|Instalador para Linux · Userbot de Telegram modular com Kurigram
cancelled|Instalación cancelada.|Installation cancelled.|Instalação cancelada.
reopen|Puedes volver a abrir el menú con: kitdev   (o: bash {1})|You can reopen the menu with: kitdev   (or: bash {1})|Você pode reabrir o menu com: kitdev   (ou: bash {1})
no_keyboard|No puedo leer el teclado. Descarga el instalador y ejecútalo desde una terminal, sin canalizarlo a bash: bash install-linux|I can't read the keyboard. Download the installer and run it from a terminal, without piping it into bash: bash install-linux|Não consigo ler o teclado. Baixe o instalador e execute-o em um terminal, sem canalizá-lo para o bash: bash install-linux
hidden|(no se muestra)|(hidden)|(não é exibido)
yes_hint|[S/n]|[Y/n]|[S/n]
no_hint|[s/N]|[y/N]|[s/N]
answer_yn|Responde s o n|Answer y or n|Responda s ou n
choose|Elige una opción (1-{1})|Choose an option (1-{1})|Escolha uma opção (1-{1})
choose_plain|Elige una opción|Choose an option|Escolha uma opção
choose_warn|Escribe un número entre 1 y {1}|Type a number from 1 to {1}|Digite um número de 1 a {1}
main_warn|Escribe un número del 0 al 10|Type a number from 0 to 10|Digite um número de 0 a 10
log_full|Registro completo: {1}|Full log: {1}|Log completo: {1}
lang_title|Idioma / Language / Idioma|Idioma / Language / Idioma|Idioma / Language / Idioma
release_check|Verificando firma de versión: {1}|Verifying release signature: {1}|Verificando assinatura da versão: {1}
release_blocked|Versión no autorizada: falta una firma válida. No ejecutes código nuevo; verifica el tag oficial y el registro.|Unauthorized release: a valid signature is missing. Do not run new code; check the official tag and the log.|Versão não autorizada: falta assinatura válida. Não execute código novo; verifique a tag oficial e o log.
tok_none|No puedo descargar KitDev: el repositorio es privado (o ese nombre no existe).|I can't download KitDev: the repository is private (or that name doesn't exist).|Não consigo baixar o KitDev: o repositório é privado (ou esse nome não existe).
tok_need|  Necesitas un token de GitHub de solo lectura:|  You need a read-only GitHub token:|  Você precisa de um token do GitHub somente leitura:
tok_1|   1. Abre https://github.com/settings/personal-access-tokens/new|   1. Open https://github.com/settings/personal-access-tokens/new|   1. Abra https://github.com/settings/personal-access-tokens/new
tok_2|   2. En «Repository access» elige solo KitDev y en «Permissions → Contents» pon Read-only.|   2. Under «Repository access» choose only KitDev and under «Permissions → Contents» set Read-only.|   2. Em «Repository access» escolha só o KitDev e em «Permissions → Contents» marque Read-only.
tok_3|   3. Copia el token (empieza por github_pat_) y pégalo aquí. No se guarda en ningún archivo.|   3. Copy the token (it starts with github_pat_) and paste it here. It is not saved to any file.|   3. Copie o token (começa com github_pat_) e cole aqui. Ele não é salvo em nenhum arquivo.
tok_ask|Token de GitHub (Enter para cancelar)|GitHub token (Enter to cancel)|Token do GitHub (Enter para cancelar)
no_net|No hay conexión con GitHub. Revisa tu internet y vuelve a intentarlo.|Can't reach GitHub. Check your internet and try again.|Sem conexão com o GitHub. Confira sua internet e tente de novo.
no_access|No se pudo acceder al repositorio con ese token.|The repository couldn't be accessed with that token.|Não foi possível acessar o repositório com esse token.
tok_bad|GitHub no aceptó ese token (¿permiso de lectura de Contents? ¿es del repositorio KitDev?).|GitHub didn't accept that token (read access to Contents? is it for the KitDev repository?).|O GitHub não aceitou esse token (permissão de leitura em Contents? é do repositório KitDev?).
tok_missing|Sin token no se puede descargar KitDev.|KitDev can't be downloaded without a token.|Sem token não dá para baixar o KitDev.
not_installed|KitDev todavía no está instalado en {1}. Elige primero «Instalación completa».|KitDev isn't installed in {1} yet. Choose «Full installation» first.|O KitDev ainda não está instalado em {1}. Escolha primeiro «Instalação completa».
pk_update|Actualizando la lista de paquetes|Updating the package list|Atualizando a lista de pacotes
pk_update_w|No pude actualizar la lista de paquetes; sigo con lo que hay.|I couldn't update the package list; continuing with what is there.|Não consegui atualizar a lista de pacotes; sigo com o que há.
pk_core|Instalando Python, Git y lo necesario|Installing Python, Git and what is needed|Instalando Python, Git e o necessário
pk_opt|Instalando compilador, ffmpeg, tmux y nano (opcionales)|Installing compiler, ffmpeg, tmux and nano (optional)|Instalando compilador, ffmpeg, tmux e nano (opcionais)
pk_opt_w|Algún paquete opcional no está disponible. FFmpeg permite stickers de video; tmux y PM2 son alternativas para segundo plano.|An optional package is unavailable. FFmpeg enables video stickers; tmux and PM2 are alternatives for background execution.|Algum pacote opcional não está disponível. FFmpeg permite stickers de vídeo; tmux e PM2 são alternativas para segundo plano.
py_old|KitDev necesita Python 3.11 o superior (tienes {1}).|KitDev needs Python 3.11 or newer (you have {1}).|O KitDev precisa do Python 3.11 ou superior (você tem {1}).
cloning|Descargando KitDev (rama {1})|Downloading KitDev (branch {1})|Baixando o KitDev (ramo {1})
venv_has|El entorno virtual ya existe|The virtual environment already exists|O ambiente virtual já existe
venv_make|Creando el entorno virtual|Creating the virtual environment|Criando o ambiente virtual
deps_run|Instalando las dependencias de Python|Installing the Python dependencies|Instalando as dependências do Python
deps_retry|Falló la instalación completa. reintento sin aceleradores opcionales, conservando todas las dependencias obligatorias.|The full installation failed. retrying without optional speedups, keeping all required dependencies.|A instalação completa falhou. tento sem aceleradores opcionais, mantendo todas as dependências obrigatórias.
deps_min|Instalando lo mínimo|Installing the minimum|Instalando o mínimo
deps_pillow|Instalando Pillow (imágenes y stickers)|Installing Pillow (images and stickers)|Instalando o Pillow (imagens e stickers)
deps_pillow_w|Sin Pillow no funcionan algunas imágenes de KitDev.|Without Pillow some KitDev images don't work.|Sem o Pillow algumas imagens do KitDev não funcionam.
deps_tgc|Instalando tgcrypto (más velocidad)|Installing tgcrypto (more speed)|Instalando o tgcrypto (mais velocidade)
deps_tgc_i|  tgcrypto no se pudo instalar: KitDev funciona sin él (el aviso «TgCrypto is missing» es inofensivo).|  tgcrypto couldn't be installed: KitDev works without it (the «TgCrypto is missing» notice is harmless).|  O tgcrypto não pôde ser instalado: o KitDev funciona sem ele (o aviso «TgCrypto is missing» é inofensivo).
cred_title|Tus credenciales de Telegram|Your Telegram credentials|Suas credenciais do Telegram
cred_info|  Entra a https://my.telegram.org, inicia sesión, abre «API development tools» y copia el api_id y el api_hash.|  Go to https://my.telegram.org, sign in, open «API development tools» and copy the api_id and the api_hash.|  Acesse https://my.telegram.org, entre, abra «API development tools» e copie o api_id e o api_hash.
ask_api_id|API_ID (solo números)|API_ID (numbers only)|API_ID (só números)
err_api_id|El API_ID son solo dígitos.|The API_ID is digits only.|O API_ID são só dígitos.
secret_keep|(Enter para conservar el valor actual)|(Enter to keep the current value)|(Enter para manter o valor atual)
ask_api_hash|API_HASH (32 letras y números)|API_HASH (32 letters and numbers)|API_HASH (32 letras e números)
err_api_hash|El API_HASH tiene 32 caracteres hexadecimales (0-9, a-f).|The API_HASH has 32 hexadecimal characters (0-9, a-f).|O API_HASH tem 32 caracteres hexadecimais (0-9, a-f).
sess_saved|SESSION_STRING guardada en el .env|SESSION_STRING saved in the .env|SESSION_STRING salva no .env
sess_invalid|Esa sesión no parece válida (debe tener más de 200 caracteres, sin espacios ni comillas).|That session doesn't look valid (it must have more than 200 characters, with no spaces or quotes).|Essa sessão não parece válida (deve ter mais de 200 caracteres, sem espaços nem aspas).
sess_need_api|Primero necesito tu API_ID y tu API_HASH.|I need your API_ID and API_HASH first.|Primeiro preciso do seu API_ID e do seu API_HASH.
sess_info1|  Telegram te pedirá tu número (con el código del país, por ejemplo +593...), el código que te llega y, si lo tienes, tu contraseña de dos pasos.|  Telegram will ask for your number (with the country code, for example +593...), the code you receive and, if you have one, your two-step password.|  O Telegram vai pedir seu número (com o código do país, por exemplo +593...), o código que você recebe e, se tiver, sua senha de duas etapas.
sess_info2|  También te mandará la sesión a tus Mensajes guardados.|  It will also send the session to your Saved Messages.|  Ele também vai enviar a sessão para suas Mensagens salvas.
sess_fail|No se generó la sesión (¿número o código incorrecto?).|The session wasn't generated (wrong number or code?).|A sessão não foi gerada (número ou código incorreto?).
sess_paste|  Pega la SESSION_STRING completa (la que te mandó gen_session.py a tus Mensajes guardados).|  Paste the full SESSION_STRING (the one gen_session.py sent to your Saved Messages).|  Cole a SESSION_STRING completa (a que o gen_session.py enviou às suas Mensagens salvas).
sess_have|Ya hay una SESSION_STRING guardada en el .env|There is already a SESSION_STRING saved in the .env|Já existe uma SESSION_STRING salva no .env
sess_keep|Mantenerla y continuar (omitir)|Keep it and continue (skip)|Mantê-la e continuar (pular)
sess_new|Generar una nueva|Generate a new one|Gerar uma nova
sess_other|Pegar otra|Paste another one|Colar outra
sess_kept|Sesión conservada|Session kept|Sessão mantida
sess_title|SESSION_STRING: tu acceso a Telegram|SESSION_STRING: your access to Telegram|SESSION_STRING: seu acesso ao Telegram
sess_gen|Generarla ahora (recomendado)|Generate it now (recommended)|Gerá-la agora (recomendado)
sess_paste_opt|Ya tengo una: pegarla|I already have one: paste it|Já tenho uma: colá-la
sess_skip|Omitir (la pondré yo después en el .env)|Skip (I'll put it in the .env later)|Pular (vou colocá-la depois no .env)
sess_skip_w|Sin SESSION_STRING KitDev no arranca. Ponla después con la opción 3 del menú o en {1}.|KitDev won't start without a SESSION_STRING. Add it later with menu option 3 or in {1}.|Sem a SESSION_STRING o KitDev não inicia. Coloque-a depois com a opção 3 do menu ou em {1}.
retry|¿Intentarlo otra vez?|Try again?|Tentar de novo?
mig_ask|Encontré datos de SQLite en {1}/data. ¿Pasarlos a {2} ahora?|I found SQLite data in {1}/data. Move it to {2} now?|Encontrei dados do SQLite em {1}/data. Passá-los para {2} agora?
mig_fail|La migración no terminó. Puedes repetirla con: cd {1} && venv/bin/python -m kitdev.migrate|The migration didn't finish. You can repeat it with: cd {1} && venv/bin/python -m kitdev.migrate|A migração não terminou. Você pode repeti-la com: cd {1} && venv/bin/python -m kitdev.migrate
db_title|Base de datos|Database|Banco de dados
db_sqlite|SQLite (recomendada: no hay nada que configurar)|SQLite (recommended: nothing to configure)|SQLite (recomendado: nada para configurar)
db_mongo|MongoDB (Atlas o local, con una URI)|MongoDB (Atlas or local, with a URI)|MongoDB (Atlas ou local, com uma URI)
db_pg|PostgreSQL (Supabase, Neon o local, con una URI)|PostgreSQL (Supabase, Neon or local, with a URI)|PostgreSQL (Supabase, Neon ou local, com uma URI)
mongo_i1|  Pega la URI de MongoDB, por ejemplo: mongodb+srv://usuario:clave@cluster0.xxxxx.mongodb.net/kitdev|  Paste the MongoDB URI, for example: mongodb+srv://user:password@cluster0.xxxxx.mongodb.net/kitdev|  Cole a URI do MongoDB, por exemplo: mongodb+srv://usuario:senha@cluster0.xxxxx.mongodb.net/kitdev
mongo_i2|  Cómo conseguirla en Atlas (gratis): https://darkangelbots.dev/kitdev/docs/base-de-datos.html|  How to get it on Atlas (free): https://darkangelbots.dev/kitdev/docs/base-de-datos.html|  Como obtê-la no Atlas (grátis): https://darkangelbots.dev/kitdev/docs/base-de-datos.html
mongo_err|Debe empezar por mongodb:// o mongodb+srv://|It must start with mongodb:// or mongodb+srv://|Deve começar com mongodb:// ou mongodb+srv://
mongo_run|Instalando el cliente de MongoDB (pymongo)|Installing the MongoDB client (pymongo)|Instalando o cliente do MongoDB (pymongo)
mongo_w|No se instaló pymongo y sin él KitDev no arranca con MongoDB. Prueba: {1}/venv/bin/python -m pip install pymongo|pymongo wasn't installed and KitDev can't start with MongoDB without it. Try: {1}/venv/bin/python -m pip install pymongo|O pymongo não foi instalado e sem ele o KitDev não inicia com o MongoDB. Tente: {1}/venv/bin/python -m pip install pymongo
pg_i1|  Pega la URI de PostgreSQL, por ejemplo: postgresql://usuario:clave@host:5432/postgres|  Paste the PostgreSQL URI, for example: postgresql://user:password@host:5432/postgres|  Cole a URI do PostgreSQL, por exemplo: postgresql://usuario:senha@host:5432/postgres
pg_i2|  Si la clave tiene símbolos (@ / : # ?) escríbelos codificados (%40 %2F %3A %23 %3F).|  If the password has symbols (@ / : # ?) write them encoded (%40 %2F %3A %23 %3F).|  Se a senha tiver símbolos (@ / : # ?) escreva-os codificados (%40 %2F %3A %23 %3F).
pg_i3|  En Supabase: Connect → Direct Connection string → Session pooler → URI. Cambia [YOUR-DATABASE-PASSWORD] por tu clave, sin corchetes.|  On Supabase: Connect → Direct Connection string → Session pooler → URI. Replace [YOUR-DATABASE-PASSWORD] with your password, without the brackets.|  No Supabase: Connect → Direct Connection string → Session pooler → URI. Troque [YOUR-DATABASE-PASSWORD] pela sua senha, sem os colchetes.
pg_i4|  Cómo conseguirla en Supabase o Neon (gratis): https://darkangelbots.dev/kitdev/docs/base-de-datos.html|  How to get it on Supabase or Neon (free): https://darkangelbots.dev/kitdev/docs/base-de-datos.html|  Como obtê-la no Supabase ou no Neon (grátis): https://darkangelbots.dev/kitdev/docs/base-de-datos.html
pg_err|Debe empezar por postgresql:// o postgres://|It must start with postgresql:// or postgres://|Deve começar com postgresql:// ou postgres://
pg_run|Instalando el cliente de PostgreSQL (pg8000)|Installing the PostgreSQL client (pg8000)|Instalando o cliente do PostgreSQL (pg8000)
pg_w|No se instaló pg8000 y sin él KitDev no arranca con PostgreSQL. Prueba: {1}/venv/bin/python -m pip install pg8000|pg8000 wasn't installed and KitDev can't start with PostgreSQL without it. Try: {1}/venv/bin/python -m pip install pg8000|O pg8000 não foi instalado e sem ele o KitDev não inicia com o PostgreSQL. Tente: {1}/venv/bin/python -m pip install pg8000
db_back|Base de datos: SQLite (quité la URI de la base remota del .env)|Database: SQLite (I removed the remote database URI from the .env)|Banco de dados: SQLite (removi a URI do banco remoto do .env)
ask_prefix|Prefijo de tus comandos (máximo 3 caracteres)|Prefix for your commands (3 characters at most)|Prefixo dos seus comandos (no máximo 3 caracteres)
err_prefix|El prefijo no puede estar vacío, tener espacios ni pasar de 3 caracteres.|The prefix can't be empty, have spaces or be longer than 3 characters.|O prefixo não pode estar vazio, ter espaços nem passar de 3 caracteres.
addons_title|Addons oficiales del canal (se instalan y actualizan solos)|Official channel addons (installed and updated automatically)|Addons oficiais do canal (instalados e atualizados sozinhos)
addons_no|No, por ahora|Not for now|Não, por enquanto
addons_yes|Sí|Yes|Sim
bot_title|Bot asistente y grupo de logs|Assistant bot and logs group|Bot assistente e grupo de logs
bot_auto|Que KitDev los cree solo (recomendado)|Let KitDev create them (recommended)|Deixar o KitDev criá-los (recomendado)
bot_own|Usar un bot y un grupo que ya tengo|Use a bot and a group I already have|Usar um bot e um grupo que eu já tenho
ask_bot_token|BOT_TOKEN (de @BotFather)|BOT_TOKEN (from @BotFather)|BOT_TOKEN (do @BotFather)
err_bot_token|El token debe verse como 123456789:ABC... |The token must look like 123456789:ABC... |O token deve ser parecido com 123456789:ABC... 
ask_log_chat|LOG_CHAT_ID (el número del grupo, empieza por -100)|LOG_CHAT_ID (the group's number, starts with -100)|LOG_CHAT_ID (o número do grupo, começa com -100)
err_log_chat|Debe ser un número entero, por ejemplo -1001234567890.|It must be a whole number, for example -1001234567890.|Deve ser um número inteiro, por exemplo -1001234567890.
conf_saved|Configuración guardada en {1}|Configuration saved in {1}|Configuração salva em {1}
no_session|Falta la SESSION_STRING: genérala con la opción 2 del menú.|The SESSION_STRING is missing: generate it with menu option 2.|Falta a SESSION_STRING: gere-a com a opção 2 do menu.
fg_info|KitDev se ejecuta aquí. Para detenerlo pulsa Ctrl+C.|KitDev runs here. To stop it press Ctrl+C.|O KitDev roda aqui. Para pará-lo pressione Ctrl+C.
stopped|KitDev se detuvo.|KitDev stopped.|O KitDev parou.
no_tmux|Necesito tmux para dejarlo en segundo plano. Instálalo con: {1}|I need tmux to run it in the background. Install it with: {1}|Preciso do tmux para deixá-lo em segundo plano. Instale com: {1}
tmux_has|Ya hay una sesión «kitdev» en tmux. ¿Reiniciarla?|There is already a «kitdev» session in tmux. Restart it?|Já existe uma sessão «kitdev» no tmux. Reiniciá-la?
tmux_keep|Se queda como está. Para verla: tmux attach -t kitdev|It stays as it is. To see it: tmux attach -t kitdev|Fica como está. Para vê-la: tmux attach -t kitdev
tmux_end|KitDev se detuvo. Pulsa Enter para cerrar.|KitDev stopped. Press Enter to close.|O KitDev parou. Pressione Enter para fechar.
bg_ok|KitDev corre en segundo plano (tmux, sesión «kitdev»)|KitDev is running in the background (tmux, session «kitdev»)|O KitDev roda em segundo plano (tmux, sessão «kitdev»)
bg_i1|  Ver lo que pasa:        tmux attach -t kitdev   (para salir sin detenerlo: Ctrl+B y luego D)|  See what happens:      tmux attach -t kitdev   (to leave without stopping it: Ctrl+B then D)|  Ver o que acontece:    tmux attach -t kitdev   (para sair sem pará-lo: Ctrl+B e depois D)
bg_i2|  Detenerlo del todo:     tmux kill-session -t kitdev|  Stop it completely:    tmux kill-session -t kitdev|  Pará-lo por completo:  tmux kill-session -t kitdev
bg_view|¿Verlo ahora?|View it now?|Vê-lo agora?
upd_search|Buscando cambios|Looking for changes|Procurando mudanças
upd_conflict|Tienes cambios propios en archivos de KitDev que chocan con la actualización.|You have your own changes in KitDev files that conflict with the update.|Você tem mudanças próprias em arquivos do KitDev que entram em conflito com a atualização.
upd_stash|  Guárdalos o descártalos (cd {1} && git stash) y vuelve a intentarlo.|  Save or discard them (cd {1} && git stash) and try again.|  Guarde-as ou descarte-as (cd {1} && git stash) e tente de novo.
upd_latest|Ya tienes la última versión|You already have the latest version|Você já tem a última versão
upd_changes|Cambios:|Changes:|Mudanças:
upd_done|KitDev actualizado. Reinícialo para aplicar los cambios.|KitDev updated. Restart it to apply the changes.|KitDev atualizado. Reinicie-o para aplicar as mudanças.
nano_i|  En nano: Ctrl+O y Enter guardan, Ctrl+X sale.|  In nano: Ctrl+O and Enter save, Ctrl+X exits.|  No nano: Ctrl+O e Enter salvam, Ctrl+X sai.
nano_w|No tengo nano. Instálalo con: {1}|I don't have nano. Install it with: {1}|Não tenho o nano. Instale com: {1}
fin_title|¿Qué quieres hacer ahora?|What do you want to do now?|O que você quer fazer agora?
fin_start|Iniciar KitDev ahora|Start KitDev now|Iniciar o KitDev agora
fin_bg|Dejarlo en segundo plano (recomendado)|Leave it in the background (recommended)|Deixá-lo em segundo plano (recomendado)
fin_exit|Salir|Exit|Sair
ready|KitDev instalado · ya puedes iniciarlo|KitDev installed · you can start it now|KitDev instalado · você já pode iniciá-lo
step_n|Paso {1}/{2}|Step {1}/{2}|Passo {1}/{2}
s_check|Comprobando tu dispositivo|Checking your device|Verificando seu dispositivo
sys_ok|Sistema: {1}|System: {1}|Sistema: {1}
dir_info|  Carpeta de instalación: {1}|  Install folder: {1}|  Pasta de instalação: {1}
exists_title|Ya hay una instalación de KitDev en {1}|There is already a KitDev installation in {1}|Já existe uma instalação do KitDev em {1}
exists_keep|Continuar con lo que ya hay (omitir la descarga)|Continue with what is there (skip the download)|Continuar com o que já há (pular o download)
exists_upd|Actualizarla y continuar|Update it and continue|Atualizá-la e continuar
exists_cancel|Cancelar|Cancel|Cancelar
dir_busy|{1} existe y no está vacía, y no es una instalación de KitDev. No toco nada: elige otra carpeta con KITDEV_DIR=...|{1} exists, isn't empty and isn't a KitDev installation. I don't touch anything: pick another folder with KITDEV_DIR=...|{1} existe, não está vazia e não é uma instalação do KitDev. Não mexo em nada: escolha outra pasta com KITDEV_DIR=...
s_pk|Instalando los paquetes del sistema|Installing the system packages|Instalando os pacotes do sistema
pk_fail|No se pudieron instalar los paquetes. Detalle en {1}|The packages couldn't be installed. Details in {1}|Não foi possível instalar os pacotes. Detalhes em {1}
s_dl|Descargando KitDev|Downloading KitDev|Baixando o KitDev
dl_have|KitDev ya estaba descargado|KitDev was already downloaded|O KitDev já estava baixado
s_env|Preparando el entorno de Python|Preparing the Python environment|Preparando o ambiente do Python
s_deps|Instalando las dependencias de Python|Installing the Python dependencies|Instalando as dependências do Python
deps_fail|No se pudieron instalar las dependencias. Detalle en {1}|The dependencies couldn't be installed. Details in {1}|Não foi possível instalar as dependências. Detalhes em {1}
s_conf|Tu configuración|Your configuration|Sua configuração
s_done|Listo|Done|Pronto
files_in|  Archivos en: {1}|  Files in: {1}|  Arquivos em: {1}
back_menu|  Para volver a este menú: kitdev   (o: bash {1}/install-linux.sh)|  To come back to this menu: kitdev   (or: bash {1}/install-linux.sh)|  Para voltar a este menu: kitdev   (ou: bash {1}/install-linux.sh)
mm_title|Menú principal|Main menu|Menu principal
mm_1|Instalación completa (recomendada)|Full installation (recommended)|Instalação completa (recomendada)
mm_2|Generar la sesión (SESSION_STRING)|Generate the session (SESSION_STRING)|Gerar a sessão (SESSION_STRING)
mm_3|Configurar el .env (API, sesión, prefijo, addons)|Configure the .env (API, session, prefix, addons)|Configurar o .env (API, sessão, prefixo, addons)
mm_4|Actualizar KitDev|Update KitDev|Atualizar o KitDev
mm_5|Iniciar KitDev|Start KitDev|Iniciar o KitDev
mm_6|Ejecutar en segundo plano (tmux / PM2)|Run in the background (tmux / PM2)|Executar em segundo plano (tmux / PM2)
mm_7|Editar el .env a mano (nano)|Edit the .env by hand (nano)|Editar o .env à mão (nano)
mm_8|Instalar la API de citas local (addon quote)|Install the local quote API (quote addon)|Instalar a API de citações local (addon quote)
quote_missing|No encuentro install-quote-api.sh en tu KitDev. Actualiza KitDev (opción 4) y vuelve a intentarlo.|I can't find install-quote-api.sh in your KitDev. Update KitDev (option 4) and try again.|Não encontro o install-quote-api.sh no seu KitDev. Atualize o KitDev (opção 4) e tente de novo.
quote_done|API de citas local lista. Reinicia KitDev (opción 5 o 6) para que el addon quote la use.|Local quote API ready. Restart KitDev (option 5 or 6) so the quote addon uses it.|API de citações local pronta. Reinicie o KitDev (opção 5 ou 6) para o addon quote usá-la.
quote_fail|La instalación de la API de citas no terminó. KitDev sigue usando la API pública; puedes reintentar desde esta opción.|The quote API installation did not finish. KitDev keeps using the public API; you can retry from this option.|A instalação da API de citações não terminou. O KitDev continua usando a API pública; você pode tentar de novo por esta opção.
mm_10|Cambiar rama (main / dev)|Switch branch (main / dev)|Trocar ramo (main / dev)
branch_current|Rama actual: {1}|Current branch: {1}|Ramo atual: {1}
branch_title|Cambiar rama (actual: {1})|Switch branch (current: {1})|Trocar ramo (atual: {1})
branch_main|main — estable (producción)|main — stable (production)|main — estável (produção)
branch_dev|dev — desarrollo y pruebas|dev — development and testing|dev — desenvolvimento e testes
branch_cancel|Cancelar|Cancel|Cancelar
branch_invalid|La rama debe ser main o dev.|Branch must be main or dev.|O ramo deve ser main ou dev.
branch_already|Ya estás en {1}. Usa Actualizar KitDev para descargar cambios.|Already on {1}. Use Update KitDev to download changes.|Você já está em {1}. Use Atualizar KitDev para baixar mudanças.
branch_detached|Git está en HEAD separado. Selecciona una rama local antes de continuar.|Git has a detached HEAD. Select a local branch before continuing.|Git está com HEAD separado. Selecione um ramo local antes de continuar.
branch_running|Hay una sesión tmux kitdev. Entra con tmux attach -t kitdev, detén el userbot con Ctrl+C y cierra la sesión antes de cambiar de rama.|A kitdev tmux session exists. Attach with tmux attach -t kitdev, stop the userbot with Ctrl+C and close the session before switching.|Existe uma sessão tmux kitdev. Entre com tmux attach -t kitdev, pare o userbot com Ctrl+C e feche a sessão antes de trocar de ramo.
branch_dirty|Hay cambios locales o archivos no rastreados. Revísalos con git status; no se ha descartado nada.|There are local changes or untracked files. Review with git status; nothing was discarded.|Há mudanças locais ou arquivos não rastreados. Confira com git status; nada foi descartado.
branch_dev_warning|dev es experimental. Haz una copia de seguridad de tus datos antes de probarla.|dev is experimental. Back up your data before testing it.|dev é experimental. Faça backup dos dados antes de testar.
branch_confirm|¿Confirmas que KitDev está detenido y quieres cambiar de {1} a {2}?|Confirm KitDev is stopped and switch from {1} to {2}?|Confirma que o KitDev está parado e deseja trocar de {1} para {2}?
branch_fetch|Obteniendo rama {1}|Fetching branch {1}|Baixando ramo {1}
branch_protected|La rama contiene archivos versionados en .env, data o venv. Se canceló para proteger tus datos.|The branch tracks files in .env, data or venv. Canceled to protect your data.|O ramo versiona arquivos em .env, data ou venv. Cancelado para proteger seus dados.
branch_diverged|La rama local {1} contiene commits propios o divergentes. No se ha sobrescrito; revisa git log.|Local branch {1} contains unique or divergent commits. It was not overwritten; review git log.|O ramo local {1} contém commits próprios ou divergentes. Não foi sobrescrito; confira git log.
branch_switch|Cambiando a {1}|Switching to {1}|Trocando para {1}
branch_partial|Se cambió el checkout a {1}, pero no terminó la actualización. Revisa el error antes de iniciar KitDev.|Checkout switched to {1}, but the update did not finish. Review the error before starting KitDev.|O checkout foi trocado para {1}, mas a atualização não terminou. Confira o erro antes de iniciar o KitDev.
branch_deps_failed|El código está en {1}, pero faltan dependencias. Reintenta Actualizar KitDev antes de iniciarlo.|The code is on {1}, but dependencies are missing. Retry Update KitDev before starting.|O código está em {1}, mas faltam dependências. Tente Atualizar KitDev antes de iniciar.
branch_done|Rama {1} lista. Inicia KitDev para aplicar los cambios.|Branch {1} ready. Start KitDev to apply the changes.|Ramo {1} pronto. Inicie o KitDev para aplicar as mudanças.
data_mode|Configuración de datos y restauración|Data and restore setup|Configuração de dados e restauração
mm_0|Salir|Exit|Sair
bye|Hasta pronto.|See you soon.|Até logo.
not_linux|Este instalador es para Linux (también funciona en WSL).|This installer is for Linux (it also works on WSL).|Este instalador é para Linux (também funciona no WSL).
not_linux_i|  En macOS, Windows o con Docker sigue la guía: https://darkangelbots.dev/kitdev/docs/instalacion.html|  On macOS, Windows or with Docker follow the guide: https://darkangelbots.dev/kitdev/docs/instalacion.html|  No macOS, no Windows ou com Docker siga o guia: https://darkangelbots.dev/kitdev/docs/instalacion.html
is_termux|Estás en Termux (Android): para él hay otro instalador.|You are on Termux (Android): there is another installer for it.|Você está no Termux (Android): há outro instalador para ele.
is_termux_i|  wget -O install-termux https://darkangelbots.dev/kitdev/install-termux.sh && bash install-termux|  wget -O install-termux https://darkangelbots.dev/kitdev/install-termux.sh && bash install-termux|  wget -O install-termux https://darkangelbots.dev/kitdev/install-termux.sh && bash install-termux
pk_have|Ya tienes Python, Git y lo necesario|You already have Python, Git and what is needed|Você já tem Python, Git e o necessário
miss_list|Falta: {1}|Missing: {1}|Falta: {1}
sudo_ask|SUDO necesita autenticación. ¿Quieres introducir la contraseña de administrador?|SUDO needs authentication. Enter your administrator password?|SUDO precisa de autenticação. Deseja informar a senha de administrador?
sudo_passwordless|Permisos SUDO disponibles sin pedir contraseña.|SUDO permissions available without a password prompt.|Permissões SUDO disponíveis sem pedir senha.
sudo_fail|No tengo permisos de administrador (sudo).|I don't have administrator rights (sudo).|Não tenho permissões de administrador (sudo).
sudo_manual|Instala a mano lo que falta y vuelve a ejecutar el instalador:|Install what is missing by hand and run the installer again:|Instale à mão o que falta e execute o instalador de novo:
pm_unknown|No reconozco el gestor de paquetes de tu distribución. Instala a mano: Python 3.11 o superior (con venv), Git y, si quieres, tmux, nano y ffmpeg.|I don't recognize your distribution's package manager. Install by hand: Python 3.11 or newer (with venv), Git and, if you want, tmux, nano and ffmpeg.|Não reconheço o gerenciador de pacotes da sua distribuição. Instale à mão: Python 3.11 ou superior (com venv), Git e, se quiser, tmux, nano e ffmpeg.
py_old_i|  Instala una versión más nueva (por ejemplo con pyenv, o el repositorio deadsnakes en Ubuntu) y vuelve a ejecutar el instalador.|  Install a newer version (for example with pyenv, or the deadsnakes repository on Ubuntu) and run the installer again.|  Instale uma versão mais nova (por exemplo com o pyenv, ou o repositório deadsnakes no Ubuntu) e execute o instalador de novo.
pk_opt_ask|¿Instalar los paquetes opcionales que faltan: {1}?|Install the missing optional packages: {1}?|Instalar os pacotes opcionais que faltam: {1}?
venv_fail|No pude crear el entorno virtual. En Debian y Ubuntu instala el paquete python3-venv; en Fedora, python3; en Arch, python.|I couldn't create the virtual environment. On Debian and Ubuntu install the python3-venv package; on Fedora, python3; on Arch, python.|Não consegui criar o ambiente virtual. No Debian e no Ubuntu instale o pacote python3-venv; no Fedora, python3; no Arch, python.
launcher_ok|Comando corto creado: {1}|Short command created: {1}|Comando curto criado: {1}
launcher_fail|No pude crear el comando corto en {1}. Puedes usar: bash {2}/install-linux.sh|I couldn't create the short command in {1}. You can use: bash {2}/install-linux.sh|Não consegui criar o comando curto em {1}. Você pode usar: bash {2}/install-linux.sh
path_missing|{1} no está en tu PATH, así que «kitdev» todavía no se encuentra.|{1} isn't in your PATH, so «kitdev» can't be found yet.|{1} não está no seu PATH, então o «kitdev» ainda não é encontrado.
path_ask|¿Añadirlo a {1}?|Add it to {1}?|Adicioná-lo a {1}?
path_added|Añadido a {1}. Abre una terminal nueva o ejecuta: source {1}|Added to {1}. Open a new terminal or run: source {1}|Adicionado a {1}. Abra um terminal novo ou execute: source {1}
path_manual|Añade esta línea a tu shell para usar «kitdev»: {1}|Add this line to your shell to use «kitdev»: {1}|Adicione esta linha ao seu shell para usar o «kitdev»: {1}
short_hint|  Desde ahora escribe: kitdev (menú) · kitdev start · kitdev bg · kitdev pm2 · kitdev update · kitdev help|  From now on type: kitdev (menu) · kitdev start · kitdev bg · kitdev pm2 · kitdev update · kitdev help|  A partir de agora digite: kitdev (menu) · kitdev start · kitdev bg · kitdev pm2 · kitdev update · kitdev help
mm_9|Detener KitDev (segundo plano)|Stop KitDev (background)|Parar o KitDev (segundo plano)
stop_ok|KitDev detenido.|KitDev stopped.|KitDev parado.
stop_none|No hay ninguna sesión «kitdev» en segundo plano.|There is no «kitdev» session in the background.|Não há nenhuma sessão «kitdev» em segundo plano.
st_installed|Instalado en {1}|Installed in {1}|Instalado em {1}
st_running|En segundo plano: corriendo (tmux, sesión «kitdev»)|In the background: running (tmux, session «kitdev»)|Em segundo plano: rodando (tmux, sessão «kitdev»)
st_stopped|En segundo plano: detenido|In the background: stopped|Em segundo plano: parado
st_session_ok|SESSION_STRING: configurada|SESSION_STRING: set|SESSION_STRING: configurada
st_session_no|SESSION_STRING: falta (usa: kitdev session)|SESSION_STRING: missing (use: kitdev session)|SESSION_STRING: falta (use: kitdev session)
sub_unknown|No conozco el comando «{1}».|I don't know the command «{1}».|Não conheço o comando «{1}».
help_title|Uso: kitdev [comando]|Usage: kitdev [command]|Uso: kitdev [comando]
help_menu|  (sin comando)  abre el menú|  (no command)   opens the menu|  (sem comando)  abre o menu
help_install|  install        instalación completa|  install        full installation|  install        instalação completa
help_start|  start          inicia KitDev en esta terminal|  start          starts KitDev in this terminal|  start          inicia o KitDev neste terminal
help_bg|  bg             lo deja en segundo plano (tmux)|  bg             leaves it in the background (tmux)|  bg             deixa em segundo plano (tmux)
help_attach|  attach         ve lo que hace en segundo plano (salir: Ctrl+B y luego D)|  attach         shows what it does in the background (leave: Ctrl+B then D)|  attach         mostra o que faz em segundo plano (sair: Ctrl+B e depois D)
help_stop|  stop           lo detiene|  stop           stops it|  stop           para
help_status|  status         dice si está instalado y corriendo|  status         tells whether it is installed and running|  status         diz se está instalado e rodando
help_backup_key|  backup-key     configura la clave de copias|  backup-key     sets up the backup key|  backup-key     configura a chave de backup
help_backup_recover|  backup-recover recupera una copia SQLite con otra clave|  backup-recover recovers a SQLite backup with another key|  backup-recover recupera um backup SQLite com outra chave
help_backup_show|  backup-show-key muestra la clave en terminal privada|  backup-show-key displays the key in a private terminal|  backup-show-key mostra a chave no terminal privado
help_backup_mode|  backup-mode    elegir restauración o instalación nueva|  backup-mode    choose restore or fresh installation|  backup-mode    escolher restauração ou instalação nova
help_update|  update         actualiza KitDev|  update         updates KitDev|  update         atualiza o KitDev
help_branch|  branch [main/dev] cambia la rama|  branch [main/dev] switches branch|  branch [main/dev] troca o ramo
help_session|  session        genera la sesión (SESSION_STRING)|  session        generates the session (SESSION_STRING)|  session        gera a sessão (SESSION_STRING)
help_config|  config         configura el .env paso a paso|  config         configures the .env step by step|  config         configura o .env passo a passo
help_env|  env            edita el .env con nano|  env            edits the .env with nano|  env            edita o .env com o nano
help_quote|  quote          instala la API de citas local (addon quote)|  quote          installs the local quote API (quote addon)|  quote          instala a API de citações local (addon quote)
help_lang|  lang           cambia el idioma del instalador|  lang           changes the installer's language|  lang           muda o idioma do instalador
ffmpeg_broken|ffmpeg está instalado pero no funciona (KitDev usará el GIF de la consola y no podrá convertir videos). Suele arreglarse actualizando el sistema: {1}|ffmpeg is installed but doesn't work (KitDev will use the console GIF and can't convert videos). It is usually fixed by updating the system: {1}|O ffmpeg está instalado mas não funciona (o KitDev usará o GIF do console e não poderá converter vídeos). Costuma se resolver atualizando o sistema: {1}
ffmpeg_fix_generic|actualiza o reinstala ffmpeg|update or reinstall ffmpeg|atualize ou reinstale o ffmpeg
bg_title|Ejecución en segundo plano|Background execution|Execução em segundo plano
bg_tmux|tmux — terminal persistente|tmux — persistent terminal|tmux — terminal persistente
pm2_title|PM2 — supervisor para servidores|PM2 — server process supervisor|PM2 — supervisor para servidores
pm2_start_label|Iniciar KitDev con PM2|Start KitDev with PM2|Iniciar KitDev com PM2
pm2_restart_label|Reiniciar KitDev con PM2|Restart KitDev with PM2|Reiniciar KitDev com PM2
pm2_stop_label|Detener KitDev con PM2|Stop KitDev with PM2|Parar KitDev com PM2
pm2_status_label|Consultar estado de PM2|View PM2 status|Consultar estado do PM2
pm2_logs_label|Ver logs en tiempo real|View live logs|Ver logs em tempo real
pm2_startup_label|Configurar arranque automático|Configure startup on boot|Configurar início automático
pm2_missing|PM2 o Node.js no está disponible. Elige iniciar con PM2 para instalarlo de forma opcional.|PM2 or Node.js is unavailable. Choose Start with PM2 for optional installation.|PM2 ou Node.js indisponível. Escolha iniciar com PM2 para instalação opcional.
pm2_install_ask|¿Instalar Node.js si falta y PM2 para tu usuario? No se usa sudo para npm ni para ejecutar KitDev.|Install Node.js if needed and PM2 for your user? No sudo for npm or running KitDev.|Instalar Node.js se faltar e PM2 para seu usuário? Sem sudo para npm ou executar KitDev.
pm2_node_missing|Instala Node.js y npm con el gestor de tu sistema y vuelve a intentarlo.|Install Node.js and npm with your system package manager and try again.|Instale Node.js e npm com o gerenciador do sistema e tente novamente.
pm2_node_install|Instalando Node.js y npm|Installing Node.js and npm|Instalando Node.js e npm
pm2_installing|Instalando PM2 para tu usuario|Installing PM2 for your user|Instalando PM2 para seu usuário
pm2_foreign|Existe un proceso PM2 llamado kitdev que no pertenece a este lanzador. Revísalo con pm2 describe kitdev. Si es tu instalación anterior, detén y elimina solamente esa entrada antes de adoptarlo. No se modificó nada.|A PM2 process named kitdev does not belong to this launcher. Inspect it with pm2 describe kitdev. If it is your old installation, stop and delete only that entry before adopting it. Nothing was changed.|Existe um processo PM2 chamado kitdev que não pertence a este lançador. Confira com pm2 describe kitdev. Se for sua instalação anterior, pare e exclua somente essa entrada antes de adotá-lo. Nada foi alterado.
pm2_unknown|No se pudo comprobar el estado de PM2. Revisa pm2 status antes de continuar.|Could not check PM2 status. Inspect pm2 status before continuing.|Não foi possível consultar o PM2. Confira pm2 status antes de continuar.
pm2_running|KitDev está supervisado por PM2. Deténlo con kitdev pm2 stop antes de continuar.|KitDev is supervised by PM2. Stop it with kitdev pm2 stop before continuing.|KitDev está sob supervisão do PM2. Pare com kitdev pm2 stop antes de continuar.
pm2_already|KitDev ya tiene un proceso activo en PM2. Usa Reiniciar o Ver logs.|KitDev already has an active PM2 process. Use Restart or View logs.|KitDev já tem um processo ativo no PM2. Use Reiniciar ou Ver logs.
pm2_not_managed|No hay un proceso KitDev gestionado por este instalador en PM2.|There is no KitDev process managed by this installer in PM2.|Não há processo KitDev gerenciado por este instalador no PM2.
pm2_old_release|Esta versión firmada de KitDev no admite el lanzador de PM2. Actualiza primero.|This signed KitDev release does not support the PM2 launcher. Update first.|Esta versão assinada de KitDev não admite o lançador PM2. Atualize primeiro.
pm2_requested|PM2 aceptó la solicitud. Consulta los logs para confirmar el despliegue.|PM2 accepted the request. Check logs to confirm deployment.|O PM2 aceitou a solicitação. Consulte os logs para confirmar a implantação.
pm2_status_value|Estado PM2: {1}|PM2 status: {1}|Estado do PM2: {1}
pm2_logs_hint|Ctrl+C cierra los logs sin detener KitDev.|Ctrl+C closes logs without stopping KitDev.|Ctrl+C fecha os logs sem parar KitDev.
pm2_start_first|Inicia KitDev con PM2 antes de configurar el arranque automático.|Start KitDev with PM2 before configuring startup.|Inicie KitDev com PM2 antes de configurar o início automático.
pm2_save_confirm|¿Guardar la lista actual de TODOS los procesos de PM2 y configurar el inicio automático de tu usuario?|Save the current list of ALL PM2 processes and configure startup for your user?|Salvar a lista atual de TODOS os processos PM2 e configurar o início automático do usuário?
pm2_startup_hint|PM2 puede mostrar un comando específico con sudo. Revísalo y ejecútalo tú para habilitar el servicio de inicio.|PM2 may print a system-specific sudo command. Review and run it yourself to enable the startup service.|O PM2 pode mostrar um comando específico com sudo. Revise e execute você mesmo para ativar o serviço de início.
runtime_running|KitDev ya está activo en esta instalación. Detén la instancia antes de continuar.|KitDev is already active in this installation. Stop it before continuing.|KitDev já está ativo nesta instalação. Pare a instância antes de continuar.
runtime_unknown|No se pudo verificar si KitDev está detenido. Revisa los procesos antes de continuar.|Could not verify that KitDev is stopped. Inspect processes before continuing.|Não foi possível verificar se KitDev está parado. Confira os processos antes de continuar.
help_pm2|  pm2 [start/restart/stop/status/logs/startup] gestiona PM2|  pm2 [start/restart/stop/status/logs/startup] manages PM2|  pm2 [start/restart/stop/status/logs/startup] gerencia PM2
MSGS
}
load_messages

# m clave [valores...]: el texto en el idioma elegido (si falta, el de español)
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
int_exit() { trap 'cleanup; printf "\n%s%s%s %s\n" "$C_YELLOW" "$(m cancelled)" "$C_RESET" "$(m reopen "$0")"; exit 130' INT; }
int_stay() { trap ':' INT; }
int_exit

ok() {
  if [ "$ANIM" = 1 ]; then printf '\r%s✔%s %s\033[K\n' "$C_GREEN" "$C_RESET" "$1"; else printf '✔ %s\n' "$1"; fi
}
warn() { printf '%s⚠%s %s\n' "$C_YELLOW" "$C_RESET" "$1"; }
fail() { printf '%s✘%s %s\n' "$C_RED" "$C_RESET" "$1"; }
info() { printf '%s%s%s\n' "$C_DIM" "$1" "$C_RESET"; }

# Idioma: KITDEV_LANG=es|en|pt lo fija; si no, se pregunta y se propone el del teléfono
saved_lang() {
  [ -f "$CONF_DIR/lang" ] && tr -d '[:space:]' <"$CONF_DIR/lang"
  return 0
}

save_lang() {
  mkdir -p "$CONF_DIR" 2>/dev/null && printf '%s\n' "$L" >"$CONF_DIR/lang" 2>/dev/null
  return 0
}

system_lang() {
  local sys="${LC_ALL:-${LC_MESSAGES:-${LANG:-}}}"
  case "${sys%%[_.@-]*}" in
    en) echo en ;;
    pt) echo pt ;;
    *) echo es ;;
  esac
}

# Idioma sin preguntar: KITDEV_LANG, el que se eligió la vez anterior o el del sistema
quiet_language() {
  local saved
  case "${KITDEV_LANG:-}" in es | en | pt) L=$KITDEV_LANG; return ;; esac
  saved=$(saved_lang)
  case "$saved" in es | en | pt) L=$saved; return ;; esac
  L=$(system_lang)
}

# Pregunta el idioma (siempre) y lo recuerda para la próxima vez
ask_language() {
  local def=1 pick
  case "$(system_lang)" in en) def=2 ;; pt) def=3 ;; esac
  L=es
  printf '\n%s%s%s\n' "$C_BOLD" "$(m lang_title)" "$C_RESET"
  printf '  %s1)%s Español\n  %s2)%s English\n  %s3)%s Português\n' "$C_CYAN" "$C_RESET" "$C_CYAN" "$C_RESET" "$C_CYAN" "$C_RESET"
  while :; do
    printf '%s›%s 1-3 %s[%s]%s: ' "$C_CYAN" "$C_RESET" "$C_DIM" "$def" "$C_RESET"
    IFS= read -r pick || pick=$def
    pick=${pick:-$def}
    case "$pick" in
      1) L=es; save_lang; return ;;
      2) L=en; save_lang; return ;;
      3) L=pt; save_lang; return ;;
    esac
  done
}

# Solo pregunta si no hay idioma fijado (KITDEV_LANG) ni guardado
pick_language() {
  quiet_language
  case "${KITDEV_LANG:-}" in es | en | pt) return ;; esac
  case "$(saved_lang)" in es | en | pt) return ;; esac
  ask_language
}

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
  printf '%s%s%s\n\n' "$C_DIM" "$(m subtitle)" "$C_RESET"
}

# Cabecera de cada paso con una barra como la del arranque de KitDev: [████░░░░] 42% Paso 3/7 · Texto
step() {
  local n=$1 total=$2 text=$3 filled bar i
  filled=$((BAR_WIDTH * n / total))
  bar=""
  for ((i = 0; i < BAR_WIDTH; i++)); do
    if [ "$i" -lt "$filled" ]; then bar+="█"; else bar+="░"; fi
  done
  printf '\n%s[%s]%s %3d%% %s%s%s · %s\n' "$C_CYAN" "$bar" "$C_RESET" "$((100 * n / total))" "$C_BOLD" "$(m step_n "$n" "$total")" "$C_RESET" "$text"
}

# Ejecuta un comando con un spinner; el detalle se guarda en $LOG y, si falla, se muestran las últimas líneas.
run() {
  local msg=$1 start=$SECONDS pid rc i=0 cols short_msg
  shift
  printf '\n$ %s\n' "$*" >>"$LOG"
  "$@" >>"$LOG" 2>&1 &
  pid=$!
  if [ "$ANIM" = 1 ]; then
    cursor_hide
    cols=$(tput cols 2>/dev/null || printf '80')
    [[ "$cols" =~ ^[0-9]+$ ]] || cols=80
    [ "$cols" -ge 20 ] || cols=20
    short_msg="${msg:0:$((cols - 16))}"
    while kill -0 "$pid" 2>/dev/null; do
      printf '\r%s%s%s %s… %ss\033[K' "$C_CYAN" "${SPIN[i % 10]}" "$C_RESET" "$short_msg" "$((SECONDS - start))"
      i=$((i + 1))
      # Package upgrades can temporarily replace sleep. Wait without animation.
      sleep 0.1 2>/dev/null || break
    done
  fi
  wait "$pid"
  rc=$?
  cursor_show
  [ "$ANIM" = 1 ] && printf '\r\033[K'
  if [ "$rc" -eq 0 ]; then
    ok "$msg ($((SECONDS - start)) s)"
  else
    [ "$ANIM" = 1 ] && printf '\r\033[K'
    fail "$msg"
    printf '%s' "$C_DIM"
    tail -n 12 "$LOG" | sed 's/^/    /'
    printf '%s    %s%s\n' "$C_RESET" "$(m log_full "$LOG")" ""
  fi
  return "$rc"
}

# ---------- entrada: preguntas, menús y validaciones ----------

die_eof() {
  echo
  fail "$(m no_keyboard)"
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
  printf '%s›%s %s %s%s%s: ' "$C_CYAN" "$C_RESET" "$1" "$C_DIM" "$(m hidden)" "$C_RESET"
  IFS= read -rs REPLY || die_eof
  echo
}

# confirm "Pregunta" s|n  →  0 si dice sí
confirm() {
  local def="${2:-s}" hint
  hint=$(m yes_hint)
  [ "$def" = n ] && hint=$(m no_hint)
  while :; do
    ask "$1 $hint" ""
    case "${REPLY:-$def}" in
      s | S | si | Si | SI | sí | sim | Sim | SIM | y | Y | yes | Yes | YES) return 0 ;;
      n | N | no | No | NO | nao | Nao | NAO | não | Não) return 1 ;;
    esac
    warn "$(m answer_yn)"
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
    ask "$(m choose "$n")" ""
    case "$REPLY" in
      '' | *[!0-9]*) ;;
      *) if [ "$REPLY" -ge 1 ] && [ "$REPLY" -le "$n" ]; then CHOICE=$REPLY; return; fi ;;
    esac
    warn "$(m choose_warn "$n")"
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
    if [ -n "$secret" ]; then
      [ -n "$def" ] && prompt="$1 $(m secret_keep)"
      ask_secret "$prompt"
      REPLY="${REPLY:-$def}"
    else
      ask "$prompt" "$def"
    fi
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
env_set() (
  umask 077
  local key=$1 val=$2 pat tmp
  [ ! -L "$ENV_FILE" ] || return 1
  if [ ! -f "$ENV_FILE" ]; then
    if [ -f "$DIR/.env.example" ]; then cp "$DIR/.env.example" "$ENV_FILE"; else : >"$ENV_FILE"; fi
  fi
  chmod 600 "$ENV_FILE" || return 1
  tmp=$(mktemp "$ENV_FILE.XXXXXXXX") || return 1
  trap 'rm -f -- "$tmp"' EXIT
  if grep -qE "^$key=" "$ENV_FILE"; then pat="^$key="; else pat="^# ?$key="; fi
  K="$key" V="$val" P="$pat" awk '
    BEGIN { k = ENVIRON["K"]; v = ENVIRON["V"]; p = ENVIRON["P"]; done = 0 }
    !done && $0 ~ p { print k "=" v; done = 1; next }
    { print }
    END { if (!done) print k "=" v }
  ' "$ENV_FILE" >"$tmp" && mv -- "$tmp" "$ENV_FILE" || return 1
  chmod 600 "$ENV_FILE"
)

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
  warn "$(m tok_none)"
  info "$(m tok_need)"
  info "$(m tok_1)"
  info "$(m tok_2)"
  info "$(m tok_3)"
  ask_secret "$(m tok_ask)"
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
      fail "$(m no_net)"
      return 1
    fi
    tries=$((tries + 1))
    if [ "$tries" -gt 3 ]; then
      fail "$(m no_access)"
      return 1
    fi
    [ -n "$TOKEN" ] && warn "$(m tok_bad)"
    ask_token || { fail "$(m tok_missing)"; return 1; }
  done
}


# ---------- versiones oficiales firmadas ----------
# Embedded from the trusted installer, not read from the incoming Git checkout.
release_verify_local() (
  local python_bin header
  python_bin=$(command -v python3 || command -v python) || return 1
  # Reuse an already provided read-only token only inside this subprocess.
  # Never request credentials just to check an installed release.
  if [ "${3:-}" = --recover-missing ] && [ -n "$TOKEN" ]; then
    header="Authorization: Basic $(printf 'x-access-token:%s' "$TOKEN" | base64 | tr -d '\n')"
    export GIT_CONFIG_COUNT=1 GIT_CONFIG_KEY_0=http.extraHeader GIT_CONFIG_VALUE_0="$header"
  fi
  "$python_bin" -I - "$@" --repo "$DIR" <<'KITDEV_RELEASE_PY'
# BEGIN EMBEDDED RELEASE VERIFIER
"""Verify exact KitDev releases using maintainer-owned SSH Ed25519 signed Git tags.

This module must be executed from an already trusted installation. It never trusts
a key, helper or tag message obtained from the candidate checkout.
"""
from __future__ import annotations

import argparse
import base64
import os
from pathlib import Path
import re
import subprocess
import tempfile

# Separate trust root from the official addon signing key.
RELEASE_PUBLIC_KEY = "ssh-ed25519 AAAAC3NzaC1lZDI1NTE5AAAAICvUaOq8aFmqqTe0PUir/52+3+30mgRkJWZfkLFrmk6S"
BRANCHES = frozenset(("main", "dev"))
SHA_PATTERN = re.compile(r"[0-9a-f]{40}")
TAG_PREFIX = "kitdev-release"
RECOVERY_TIMEOUT = 12  # A missing local tag must not stall deployment indefinitely.


class ReleaseError(ValueError):
    pass


def tag_name(branch: str, commit: str) -> str:
    if branch not in BRANCHES or not SHA_PATTERN.fullmatch(commit):
        raise ReleaseError("Unsupported release branch or invalid commit ID")
    return f"{TAG_PREFIX}-{branch}-{commit}"


def git_environment(*, fetch: bool = False) -> dict:
    env = dict(os.environ, GIT_TERMINAL_PROMPT="0", LC_ALL="C")
    env.setdefault("GIT_SSH_COMMAND", "ssh -o BatchMode=yes")
    token = env.pop("KITDEV_GIT_TOKEN", "").strip()
    if token and fetch:
        # Only the official GitHub HTTPS URL gets the explicitly configured
        # read-only token. Never put it in argv, the remote URL or git config.
        scope = "http.https://github.com/ronnypro1/KitDev.git."
        header = "Authorization: Basic " + base64.b64encode(
            f"x-access-token:{token}".encode()
        ).decode("ascii")
        i = int(env.get("GIT_CONFIG_COUNT", "0"))
        for key, value in ((scope + "extraHeader", ""), (scope + "extraHeader", header),
                           (scope + "followRedirects", "false")):
            env[f"GIT_CONFIG_KEY_{i}"] = key
            env[f"GIT_CONFIG_VALUE_{i}"] = value
            i += 1
        env["GIT_CONFIG_COUNT"] = str(i)
    return env


def git(repo: Path, *args: str, timeout: int = 30) -> str:
    env = git_environment(fetch=bool(args and args[0] == "fetch"))
    try:
        result = subprocess.run(
            ["git", "--no-replace-objects", "-C", str(repo), *args],
            env=env, capture_output=True, encoding="utf-8", errors="replace", timeout=timeout, check=False,
        )
    except (OSError, subprocess.TimeoutExpired) as exc:
        raise ReleaseError("Git unavailable or timed out") from exc
    if result.returncode:
        # Git transport errors can contain credentials. Never forward raw stderr to Telegram.
        raise ReleaseError(f"Git {args[0]} failed ({result.returncode})")
    return result.stdout.strip()


def verify_release(
    repo: Path, branch: str, commit: str, *, fetch: bool = False, recover_missing: bool = False,
) -> str:
    """Authenticate the exact release with the pinned key; never replace an invalid local tag.

    Recovery is only for a missing local ref (e.g. a legacy installer or a no-tags clone).
    It fetches the exact tag, not a branch, with a short noninteractive timeout.
    """
    name = tag_name(branch, commit)
    if not re.fullmatch(r"ssh-ed25519 [A-Za-z0-9+/]+={0,2}", RELEASE_PUBLIC_KEY):
        raise ReleaseError("Release signing public key is not configured")
    ref = f"refs/tags/{name}"
    if fetch:
        git(repo, "fetch", "--no-tags", "origin", f"{ref}:{ref}", timeout=120)
    elif recover_missing:
        local_refs = git(repo, "for-each-ref", "--format=%(refname)", ref).splitlines()
        if ref not in local_refs:
            # No force refspec: a conflicting local tag is never silently replaced.
            git(repo, "fetch", "--no-tags", "origin", f"{ref}:{ref}", timeout=RECOVERY_TIMEOUT)
    oid = git(repo, "rev-parse", "--verify", ref)
    if not SHA_PATTERN.fullmatch(oid) or git(repo, "cat-file", "-t", oid) != "tag":
        raise ReleaseError("Release requires an annotated signed tag")
    # The signed tag's internal name is bound to the reviewed branch and commit.
    # Checking the ref/peeled commit alone would permit relabeling a dev tag as main.
    header = git(repo, "cat-file", "-p", oid).splitlines()[:3]
    if header != [f"object {commit}", "type commit", f"tag {name}"]:
        raise ReleaseError("Signed tag does not identify the exact branch and commit")
    if git(repo, "cat-file", "-t", commit) != "commit":
        raise ReleaseError("Release target is not a commit")
    with tempfile.TemporaryDirectory(prefix="kitdev-release-") as d:
        allowed = Path(d) / "allowed_signers"
        allowed.write_text(f"kitdev-release namespaces=\"git\" {RELEASE_PUBLIC_KEY}\n", encoding="ascii")
        try:
            git(repo, "-c", "gpg.format=ssh", "-c", "gpg.ssh.program=ssh-keygen",
                "-c", f"gpg.ssh.allowedSignersFile={allowed}",
                "-c", "gpg.minTrustLevel=fully", "verify-tag", oid)
        except ReleaseError as exc:
            raise ReleaseError("Release signature is invalid or signer is not trusted") from exc
    return name


def check_clean(repo: Path, commit: str) -> None:
    """Reject tracked modifications and versioned private/runtime paths before updating."""
    if git(repo, "status", "--porcelain", "--untracked-files=normal"):
        raise ReleaseError("Local changes or untracked files; preserve them before updating")
    for revision in ("HEAD", commit):
        if git(repo, "ls-tree", "-r", "--name-only", revision, "--", ".env", "data", "venv"):
            raise ReleaseError("A release tracks protected local data")


def main() -> None:
    parser = argparse.ArgumentParser(description="Verify a signed KitDev Git release")
    parser.add_argument("branch", choices=sorted(BRANCHES))
    parser.add_argument("commit")
    modes = parser.add_mutually_exclusive_group()
    modes.add_argument("--fetch", action="store_true")
    modes.add_argument("--recover-missing", action="store_true",
                       help="Fetch the exact tag only if it is absent locally (no prompts)")
    parser.add_argument("--repo", type=Path, default=Path.cwd())
    args = parser.parse_args()
    try:
        print("Verified:", verify_release(args.repo, args.branch, args.commit, fetch=args.fetch,
                                          recover_missing=args.recover_missing))
    except ReleaseError as exc:
        parser.exit(1, f"Blocked: {exc}\n")


if __name__ == "__main__":
    main()
# END EMBEDDED RELEASE VERIFIER
KITDEV_RELEASE_PY
)

# Fetch an exact tag without auto-following unrelated tags. Verification uses the pinned key.
release_fetch_verify() {
  local branch="$1" sha="$2" tag
  case "$branch" in main|dev) ;; *) return 1 ;; esac
  [[ "$sha" =~ ^[0-9a-f]{40}$ ]] || return 1
  tag="refs/tags/kitdev-release-$branch-$sha"
  git_auth --no-replace-objects -C "$DIR" fetch --no-tags origin "$tag:$tag" || return 1
  release_verify_local "$branch" "$sha"
}

release_fetch_branch() {
  local branch="$1" ref="refs/remotes/origin/$1"
  case "$branch" in main|dev) ;; *) return 1 ;; esac
  if ! run "$(m branch_fetch "$branch")" git_auth --no-replace-objects -C "$DIR" fetch --no-tags origin "refs/heads/$branch:$ref"; then
    [ -z "$TOKEN" ] && ensure_repo_access || return 1
    run "$(m branch_fetch "$branch")" git_auth --no-replace-objects -C "$DIR" fetch --no-tags origin "refs/heads/$branch:$ref" || return 1
  fi
}

release_protect_paths() {
  local tracked
  tracked=$(git --no-replace-objects -C "$DIR" ls-tree -r --name-only "$1" -- .env data venv) || return 1
  [ -z "$tracked" ] || { warn "$(m branch_protected)"; return 1; }
}

release_clean() {
  local dirty
  dirty=$(git --no-replace-objects -C "$DIR" status --porcelain --untracked-files=normal) || return 1
  [ -z "$dirty" ] || { warn "$(m branch_dirty)"; return 1; }
  release_protect_paths HEAD
}

release_current() {
  local branch sha
  branch=$(current_branch)
  sha=$(git --no-replace-objects -C "$DIR" rev-parse --verify HEAD) || return 1
  release_clean || return 1
  # Use the local signed tag offline; recover only the exact tag if it is missing.
  run "$(m release_check "$sha")" release_verify_local "$branch" "$sha" --recover-missing ||
    { fail "$(m release_blocked)"; return 1; }
}

# ---------- comprobaciones ----------

is_termux() {
  [ -n "${TERMUX_VERSION:-}" ] || [[ "${PREFIX:-}" == *com.termux* ]] || [ -d /data/data/com.termux/files ]
}

host_os() {
  case "${KITDEV_OS:-}" in linux | termux | macos) echo "$KITDEV_OS"; return ;; esac
  if is_termux; then
    echo termux
  elif [ "$(uname -s 2>/dev/null)" = Linux ]; then
    echo linux
  else
    echo other
  fi
}

check_host() {
  case "$(host_os)" in
    linux) return 0 ;;
    termux) fail "$(m is_termux)"; info "$(m is_termux_i)" ;;
    *) fail "$(m not_linux)"; info "$(m not_linux_i)" ;;
  esac
  return 1
}

distro_name() {
  local name=""
  if [ -r /etc/os-release ]; then
    name=$(. /etc/os-release 2>/dev/null; printf '%s' "${PRETTY_NAME:-${NAME:-}}")
  fi
  printf '%s' "${name:-Linux}"
}

installed() {
  [ -d "$DIR/.git" ] && [ -x "$DIR/venv/bin/python" ]
}

need_installed() {
  installed && return 0
  warn "$(m not_installed "$DIR")"
  return 1
}

# Instala la API de citas local (LyoSU/quote-api) con el instalador que viene en KitDev; en Linux crea un servicio de systemd.
install_quote_api() {
  local script="$DIR/install-quote-api.sh"
  if [ ! -f "$script" ]; then
    warn "$(m quote_missing)"
    return 1
  fi
  if KITDEV_LANG="$L" KITDEV_DIR="$DIR" bash "$script"; then
    ok "$(m quote_done)"
  else
    fail "$(m quote_fail)"
    return 1
  fi
}

# ---------- pasos de la instalación ----------

# ---- gestor de paquetes: apt (Debian, Ubuntu, Mint...), dnf (Fedora, RHEL...), pacman (Arch...) y zypper (openSUSE) ----

detect_pm() {
  case "${KITDEV_PM:-}" in
    apt | dnf | pacman | zypper) PM=$KITDEV_PM; return ;;
    none) PM=""; return ;;
  esac
  PM=""
  if command -v apt-get >/dev/null 2>&1; then
    PM=apt
  elif command -v dnf >/dev/null 2>&1; then
    PM=dnf
  elif command -v pacman >/dev/null 2>&1; then
    PM=pacman
  elif command -v zypper >/dev/null 2>&1; then
    PM=zypper
  fi
}

# pm_pkgs core|opt: los paquetes de cada grupo según el gestor (core: imprescindibles; opt: recomendados)
pm_pkgs() {
  case "$PM:$1" in
    apt:core) echo "python3 python3-venv git openssh-client" ;;
    apt:opt) echo "build-essential ffmpeg tmux nano" ;;
    dnf:core) echo "python3 git openssh-clients" ;;
    dnf:opt) echo "gcc gcc-c++ make ffmpeg-free tmux nano" ;;
    pacman:core) echo "python git openssh" ;;
    pacman:opt) echo "base-devel ffmpeg tmux nano" ;;
    zypper:core) echo "python3 git openssh" ;;
    zypper:opt) echo "gcc make ffmpeg tmux nano" ;;
  esac
}

# pm_line paquetes...: el comando completo, tal cual lo escribiría una persona
pm_line() {
  local pre=""
  [ "$(id -u)" -ne 0 ] && pre="sudo "
  case "$PM" in
    apt) printf '%sapt-get install -y %s' "$pre" "$*" ;;
    dnf) printf '%sdnf install -y %s' "$pre" "$*" ;;
    pacman) printf '%spacman -S --needed --noconfirm %s' "$pre" "$*" ;;
    zypper) printf '%szypper install -y %s' "$pre" "$*" ;;
  esac
}

pm_install() {
  case "$PM" in
    apt) $SUDO env DEBIAN_FRONTEND=noninteractive apt-get install -y "$@" ;;
    dnf) $SUDO dnf install -y "$@" ;;
    pacman) $SUDO pacman -S --needed --noconfirm "$@" ;;
    zypper) $SUDO zypper --non-interactive install "$@" ;;
    *) return 1 ;;
  esac
}

# Si falla el conjunto, prueba de uno en uno (un paquete que no existe en tu distribución no debe frenar a los demás)
pm_install_best_effort() {
  local p rc=0
  pm_install "$@" && return 0
  for p in "$@"; do pm_install "$p" || rc=1; done
  return $rc
}

pm_refresh() {
  case "$PM" in
    apt) $SUDO apt-get update ;;
    zypper) $SUDO zypper --non-interactive refresh ;;
    *) return 0 ;;
  esac
}

# Root or a noninteractive sudo authorization first. sudo -v can require
# a password even when sudo allows an individual command without one.
require_admin() {
  if [ "$(id -u)" -eq 0 ]; then
    SUDO=""
    return 0
  fi
  SUDO=""
  if command -v sudo >/dev/null 2>&1; then
    if sudo -n true >/dev/null 2>&1; then
      SUDO="sudo -n"
      [ -n "${ADMIN_OK:-}" ] || info "$(m sudo_passwordless)"
      ADMIN_OK=1
      return 0
    fi
    # On interactive desktops, keep the option to authenticate explicitly.
    # Never request a password silently or in an unattended SSH session.
    if [ -t 0 ] && confirm "$(m sudo_ask)" n && sudo -v; then
      SUDO="sudo -n"
      ADMIN_OK=1
      return 0
    fi
  fi
  warn "$(m sudo_fail)"
  return 1
}

# Query package databases without elevated privileges. On an unknown or
# unavailable database, report missing so the package manager can resolve it.
pm_has_package() {
  case "$PM" in
    apt) [ "$(dpkg-query -W -f='${Status}' "$1" 2>/dev/null)" = "install ok installed" ] ;;
    dnf | zypper) rpm -q -- "$1" >/dev/null 2>&1 ;;
    pacman) pacman -Q -- "$1" >/dev/null 2>&1 ;;
    *) return 1 ;;
  esac
}

pm_missing_packages() {
  local p
  for p in "$@"; do
    if ! pm_has_package "$p"; then printf '%s\n' "$p"; fi
  done
}

# Only request optional packages corresponding to tools actually missing.
pm_optional_packages() {
  local tool
  for tool in "$@"; do
    case "$tool" in
      compilador)
        case "$PM" in
          apt) printf '%s\n' build-essential ;;
          dnf) printf '%s\n' gcc gcc-c++ make ;;
          pacman) printf '%s\n' base-devel ;;
          zypper) printf '%s\n' gcc make ;;
        esac ;;
      ffmpeg) if [ "$PM" = dnf ]; then printf '%s\n' ffmpeg-free; else printf '%s\n' ffmpeg; fi ;;
      tmux | nano) printf '%s\n' "$tool" ;;
    esac
  done
}

# Python 3.11 o superior: el más nuevo que haya
find_python() {
  local c
  PYBIN=""
  for c in python3.14 python3.13 python3.12 python3.11 python3 python; do
    if command -v "$c" >/dev/null 2>&1 && "$c" -c 'import sys; sys.exit(sys.version_info < (3, 11))' 2>/dev/null; then
      PYBIN=$(command -v "$c")
      return 0
    fi
  done
  return 1
}

# venv y ensurepip: en Debian y Ubuntu vienen en un paquete aparte (python3-venv)
has_venv() {
  [ -n "$PYBIN" ] && "$PYBIN" -c 'import venv, ensurepip' 2>/dev/null
}

# join_list a b c → «a, b, c»
join_list() {
  local out="" x
  for x in "$@"; do out+="${out:+, }$x"; done
  printf '%s' "$out"
}

# Cómo arreglar un ffmpeg que está instalado pero no arranca (suele ser una actualización a medias de las librerías)
ffmpeg_fix_hint() {
  local pre=""
  [ "$(id -u)" -ne 0 ] && pre="sudo "
  case "$PM" in
    pacman) printf '%spacman -Syu' "$pre" ;;
    apt) printf '%sapt-get update && %sapt-get install --reinstall ffmpeg' "$pre" "$pre" ;;
    dnf) printf '%sdnf upgrade --refresh' "$pre" ;;
    zypper) printf '%szypper refresh && %szypper update' "$pre" "$pre" ;;
    *) m ffmpeg_fix_generic ;;
  esac
}

install_packages() {
  local missing=() opt=() pkgs=()
  detect_pm
  find_python || true
  [ -n "$PYBIN" ] || missing+=(python3)
  if [ -n "$PYBIN" ] && ! has_venv; then missing+=(python3-venv); fi
  command -v git >/dev/null 2>&1 || missing+=(git)
  command -v ssh-keygen >/dev/null 2>&1 || missing+=(ssh-keygen)
  if [ "${#missing[@]}" -gt 0 ]; then
    warn "$(m miss_list "$(join_list "${missing[@]}")")"
    if [ -z "$PM" ]; then
      fail "$(m pm_unknown)"
      return 1
    fi
    read -ra pkgs <<<"$(pm_pkgs core)"
    mapfile -t pkgs < <(pm_missing_packages "${pkgs[@]}")
    if [ "${#pkgs[@]}" -eq 0 ]; then
      # The package database says everything is installed, but a required
      # executable or venv is unavailable. Do not keep reinstalling blindly.
      fail "$(m pk_fail "$LOG")"
      return 1
    fi
    if ! require_admin; then
      info "$(m sudo_manual)"
      info "  $(pm_line "${pkgs[@]}")"
      return 1
    fi
    run "$(m pk_update)" pm_refresh || warn "$(m pk_update_w)"
    run "$(m pk_core)" pm_install "${pkgs[@]}" || return 1
  else
    ok "$(m pk_have)"
  fi
  if ! find_python; then
    fail "$(m py_old "$(python3 -V 2>&1 || echo '?')")"
    info "$(m py_old_i)"
    return 1
  fi
  if ! has_venv; then
    fail "$(m venv_fail)"
    return 1
  fi
  if ! command -v git >/dev/null 2>&1 || ! command -v ssh-keygen >/dev/null 2>&1; then
    fail "$(m pk_fail "$LOG")"
    return 1
  fi
  if command -v ffmpeg >/dev/null 2>&1 && ! ffmpeg -version >/dev/null 2>&1; then
    warn "$(m ffmpeg_broken "$(ffmpeg_fix_hint)")"
  fi
  command -v tmux >/dev/null 2>&1 || opt+=(tmux)
  command -v nano >/dev/null 2>&1 || opt+=(nano)
  command -v ffmpeg >/dev/null 2>&1 || opt+=(ffmpeg)
  if { ! command -v gcc >/dev/null 2>&1 && ! command -v cc >/dev/null 2>&1; } || ! command -v make >/dev/null 2>&1; then opt+=(compilador); fi
  if [ "${#opt[@]}" -gt 0 ]; then
    if [ -z "$PM" ]; then
      warn "$(m pk_opt_w)"
    else
      mapfile -t pkgs < <(pm_optional_packages "${opt[@]}")
      mapfile -t pkgs < <(pm_missing_packages "${pkgs[@]}")
      if [ "${#pkgs[@]}" -eq 0 ]; then
        warn "$(m pk_opt_w)"
      elif confirm "$(m pk_opt_ask "$(join_list "${pkgs[@]}")")" s; then
        if require_admin; then
          run "$(m pk_opt)" pm_install_best_effort "${pkgs[@]}" || warn "$(m pk_opt_w)"
        else
          warn "$(m pk_opt_w)"
          info "  $(pm_line "${pkgs[@]}")"
        fi
      fi
    fi
  fi
  return 0
}

clone_repo() {
  local sha
  case "$BRANCH" in main|dev) ;; *) warn "$(m branch_invalid)"; return 1 ;; esac
  ensure_repo_access || return 1
  # No candidate files are checked out until the exact commit has been authenticated.
  run "$(m cloning "$BRANCH")" git_auth --no-replace-objects clone --no-checkout --no-tags --branch "$BRANCH" "$REPO" "$DIR" || return 1
  sha=$(git --no-replace-objects -C "$DIR" rev-parse --verify HEAD) || return 1
  if ! run "$(m release_check "$sha")" release_fetch_verify "$BRANCH" "$sha"; then
    fail "$(m release_blocked)"
    return 1
  fi
  release_protect_paths "$sha" || return 1
  # Fresh no-checkout clone only: populate the verified commit without discarding user files.
  run "$(m cloning "$BRANCH")" git --no-replace-objects -c core.hooksPath=/dev/null -C "$DIR" checkout --no-overwrite-ignore "$BRANCH" || return 1
  release_current
}

make_venv() {
  if [ -x "$DIR/venv/bin/python" ]; then
    if ! "$DIR/venv/bin/python" -c 'import sys; sys.exit(sys.version_info < (3, 11))'; then
      fail "$(m py_old "$("$DIR/venv/bin/python" -V 2>&1)")"
      return 1
    fi
    ok "$(m venv_has)"
    return 0
  fi
  [ -n "$PYBIN" ] || find_python || { fail "$(m py_old "$(python3 -V 2>&1 || echo '?')")"; return 1; }
  run "$(m venv_make)" "$PYBIN" -m venv "$DIR/venv" || { fail "$(m venv_fail)"; return 1; }
}

install_python_deps() {
  local py="$DIR/venv/bin/python" required
  if [ -f "$DIR/tools/install_dependencies.py" ]; then
    run "$(m deps_run)" "$py" "$DIR/tools/install_dependencies.py" || return 1
    return 0
  fi
  if run "$(m deps_run)" "$py" -m pip install -r "$DIR/requirements.txt"; then
    return 0
  fi
  warn "$(m deps_retry)"
  required=$(mktemp "${TMPDIR:-/tmp}/kitdev-required-XXXXXX") || return 1
  # Remove only optional speedups; keep every required dependency/version constraint.
  if ! sed -E 's/^([Kk]urigram)\[fast\]/\1/; /^[[:space:]]*(tgcrypto|uvloop)([[:space:]<>=!~;#\[]|$)/Id' "$DIR/requirements.txt" >"$required"; then
    rm -f -- "$required"
    return 1
  fi
  if ! run "$(m deps_min)" "$py" -m pip install -r "$required"; then
    rm -f -- "$required"
    return 1
  fi
  rm -f -- "$required"
  return 0
}

# ---------- configuración: credenciales, sesión y .env ----------

configure_credentials() {
  local cur
  echo
  printf '%s%s%s\n' "$C_BOLD" "$(m cred_title)" "$C_RESET"
  info "$(m cred_info)"
  cur=$(env_get API_ID)
  ask_valid "$(m ask_api_id)" valid_api_id "$(m err_api_id)" "$cur"
  env_set API_ID "$REPLY"
  cur=$(env_get API_HASH)
  ask_valid "$(m ask_api_hash)" valid_api_hash "$(m err_api_hash)" "$cur" secret
  env_set API_HASH "$REPLY"
}

save_session() {
  if valid_session "$1"; then
    env_set SESSION_STRING "$1"
    ok "$(m sess_saved)"
    return 0
  fi
  fail "$(m sess_invalid)"
  return 1
}

generate_session() {
  release_current || return 1
  local api_id api_hash session
  api_id=$(env_get API_ID)
  api_hash=$(env_get API_HASH)
  if ! valid_api_id "$api_id" || ! valid_api_hash "$api_hash"; then
    warn "$(m sess_need_api)"
    configure_credentials
    api_id=$(env_get API_ID)
    api_hash=$(env_get API_HASH)
  fi
  SESSION_TMP=$(mktemp "${TMPDIR:-/tmp}/kitdev-session.XXXXXX")
  echo
  info "$(m sess_info1)"
  info "$(m sess_info2)"
  int_stay
  (cd "$DIR" && API_ID="$api_id" API_HASH="$api_hash" KITDEV_LANG="$L" KITDEV_SESSION_FILE="$SESSION_TMP" "$DIR/venv/bin/python" gen_session.py)
  int_exit
  session=$(tr -d '[:space:]' <"$SESSION_TMP" 2>/dev/null)
  rm -f "$SESSION_TMP"
  SESSION_TMP=""
  if [ -z "$session" ]; then
    fail "$(m sess_fail)"
    return 1
  fi
  save_session "$session"
}

paste_session() {
  info "$(m sess_paste)"
  ask_secret "SESSION_STRING"
  save_session "$(printf '%s' "$REPLY" | tr -d '[:space:]`')"
}

session_step() {
  local cur
  cur=$(env_get SESSION_STRING)
  while :; do
    if valid_session "$cur"; then
      menu "$(m sess_have)" \
        "$(m sess_keep)" "$(m sess_new)" "$(m sess_other)"
      case $CHOICE in
        1) ok "$(m sess_kept)"; return 0 ;;
        2) generate_session && return 0 ;;
        3) paste_session && return 0 ;;
      esac
    else
      menu "$(m sess_title)" \
        "$(m sess_gen)" "$(m sess_paste_opt)" "$(m sess_skip)"
      case $CHOICE in
        1) generate_session && return 0 ;;
        2) paste_session && return 0 ;;
        3) warn "$(m sess_skip_w "$ENV_FILE")"; return 0 ;;
      esac
    fi
    confirm "$(m retry)" s || return 0
  done
}

# Pasar los datos de SQLite a la base remota recién elegida (si hay datos)
offer_migration() {
  local label=$1
  if [ -f "$DIR/data/kitdev.sqlite3" ] || [ -f "$DIR/data/state.json" ]; then
    if confirm "$(m mig_ask "$DIR" "$label")" s; then
      (cd "$DIR" && "$DIR/venv/bin/python" -m kitdev.migrate) \
        || warn "$(m mig_fail "$DIR")"
    fi
  fi
}

# Base de datos: SQLite (por defecto, sin configurar nada), MongoDB o PostgreSQL con una URI
configure_database() {
  local current
  current=$(env_get DATABASE_URL)
  menu "$(m db_title)" "$(m db_sqlite)" "$(m db_mongo)" \
    "$(m db_pg)"
  if [ "$CHOICE" = 2 ]; then
    info "$(m mongo_i1)"
    info "$(m mongo_i2)"
    ask_valid "DATABASE_URL" valid_mongo_url "$(m mongo_err)" "" secret
    env_set DATABASE_URL "$REPLY"
    if [ -f "$DIR/tools/install_dependencies.py" ]; then
      install_python_deps || return 1
    else
      run "$(m mongo_run)" "$DIR/venv/bin/python" -m pip install pymongo \
      || warn "$(m mongo_w "$DIR")"
    fi
    offer_migration MongoDB
  elif [ "$CHOICE" = 3 ]; then
    info "$(m pg_i1)"
    info "$(m pg_i2)"
    info "$(m pg_i3)"
    info "$(m pg_i4)"
    ask_valid "DATABASE_URL" valid_postgres_url "$(m pg_err)" "" secret
    env_set DATABASE_URL "$REPLY"
    if [ -f "$DIR/tools/install_dependencies.py" ]; then
      install_python_deps || return 1
    else
      run "$(m pg_run)" "$DIR/venv/bin/python" -m pip install pg8000 \
      || warn "$(m pg_w "$DIR")"
    fi
    offer_migration PostgreSQL
  elif [ -n "$current" ]; then
    env_set DATABASE_URL ""
    ok "$(m db_back)"
  fi
}

configure_backup_key() {
  guard_stopped || return 1
  release_current || return 1
  (cd "$DIR" && KITDEV_LANG="$L" "$DIR/venv/bin/python" -m kitdev.core.backup_crypto "$@")
}

configure_extras() {
  local cur
  echo
  cur=$(env_get PREFIX)
  ask_valid "$(m ask_prefix)" valid_prefix "$(m err_prefix)" "${cur:-.}"
  env_set PREFIX "$REPLY"
  menu "$(m addons_title)" "$(m addons_no)" "$(m addons_yes)"
  if [ "$CHOICE" = 2 ]; then env_set ADDONS true; else env_set ADDONS false; fi
  menu "$(m bot_title)" \
    "$(m bot_auto)" "$(m bot_own)"
  if [ "$CHOICE" = 2 ]; then
    ask_valid "$(m ask_bot_token)" valid_token "$(m err_bot_token)" "" secret
    env_set BOT_TOKEN "$REPLY"
    ask_valid "$(m ask_log_chat)" valid_chat "$(m err_log_chat)" ""
    env_set LOG_CHAT_ID "$REPLY"
  fi
  configure_database
  configure_backup_key --install-mode || return 1
  ok "$(m conf_saved "$ENV_FILE")"
}

configure_all() {
  guard_stopped || return 1
  configure_credentials || return 1
  session_step || return 1
  configure_extras
}

# ---------- supervision PM2 (Linux only) ----------
# Keep the PM2 executable, config and independent trust launcher outside the checkout.
pm2_paths() {
  local key
  PM2_ROOT=$(cd "$DIR" && pwd -P) || return 1
  key=$(printf '%s' "$PM2_ROOT" | sha256sum) || return 1
  PM2_DIR=$(readlink -m "$CONF_DIR/pm2/${key%% *}") || return 1
  case "$PM2_DIR/" in "$PM2_ROOT/"*) return 1 ;; esac
  PM2_LAUNCHER="$PM2_DIR/launch.sh"
  PM2_CONFIG="$PM2_DIR/ecosystem.json"
}

pm2_find() {
  PM2_BIN=$(command -v pm2 2>/dev/null) ||
    PM2_BIN="$CONF_DIR/pm2-tools/node_modules/.bin/pm2"
  [ -x "$PM2_BIN" ] && command -v node >/dev/null 2>&1
}

# PM2 persists app environments. Do not hand it Telegram sessions, PATs, or other
# credentials exported in the interactive shell; KitDev reads its private .env.
pm2_call() {
  env -i HOME="$HOME" PATH="$PATH" USER="$(id -un)" LOGNAME="$(id -un)" \
    LANG="${LANG:-C.UTF-8}" TERM="${TERM:-dumb}" SHELL="${SHELL:-/bin/bash}" \
    XDG_CONFIG_HOME="${XDG_CONFIG_HOME:-$HOME/.config}" PM2_HOME="${PM2_HOME:-$HOME/.pm2}" \
    "$PM2_BIN" "$@"
}

pm2_install_optional() {
  pm2_find && return 0
  [ -t 0 ] || { warn "$(m pm2_missing)"; return 1; }
  confirm "$(m pm2_install_ask)" n || return 1
  if ! command -v node >/dev/null 2>&1 || ! command -v npm >/dev/null 2>&1; then
    detect_pm
    [ -n "$PM" ] || { warn "$(m pm2_node_missing)"; return 1; }
    local node_pkgs=()
    mapfile -t node_pkgs < <(pm_missing_packages nodejs npm)
    [ "${#node_pkgs[@]}" -gt 0 ] || { warn "$(m pm2_node_missing)"; return 1; }
    require_admin || { info "  $(pm_line "${node_pkgs[@]}")"; return 1; }
    run "$(m pk_update)" pm_refresh || warn "$(m pk_update_w)"
    run "$(m pm2_node_install)" pm_install "${node_pkgs[@]}" || return 1
  fi
  # User-local install, never run npm or PM2 as sudo. Only if the user chose PM2.
  mkdir -p "$CONF_DIR/pm2-tools" || return 1
  run "$(m pm2_installing)" env -i HOME="$HOME" PATH="$PATH" USER="$(id -un)" \
    LANG="${LANG:-C.UTF-8}" npm install --prefix "$CONF_DIR/pm2-tools" --no-audit --no-fund pm2@6 || return 1
  pm2_find || { warn "$(m pm2_missing)"; return 1; }
}

# Inspect only the single process named kitdev; never emit the PM2 JSON (it may
# contain credentials from unrelated applications). Do not start a daemon merely
# to check status when the PM2 socket does not exist.
pm2_state() (
  set -o pipefail
  pm2_find || { printf 'unavailable\n'; return 0; }
  pm2_paths || { printf 'unknown\n'; return 0; }
  if [ ! -S "${PM2_HOME:-$HOME/.pm2}/rpc.sock" ]; then
    # A stale PID file is not evidence of a safely stopped supervisor.
    if [ -e "${PM2_HOME:-$HOME/.pm2}/pm2.pid" ]; then
      printf 'unknown\n'
    else
      printf 'absent\n'
    fi
    return 0
  fi
  local python_bin
  python_bin=$(command -v python3 || command -v python) || { printf 'unknown\n'; return 0; }
  local state
  state=$(pm2_call jlist 2>/dev/null | "$python_bin" -I -c '
import json, os, sys
root, launcher = sys.argv[1:]
items = json.load(sys.stdin)
if not isinstance(items, list):
    raise ValueError("Invalid PM2 response")
matches = [x for x in items if x.get("name") == "kitdev"]
if not matches:
    print("absent")
elif len(matches) != 1:
    print("foreign")
else:
    item = matches[0]
    env = item.get("pm2_env", {})
    # A known process requires both the verified launcher path and our checkout.
    if (env.get("pm_exec_path") != launcher or os.path.realpath(env.get("pm_cwd", "")) != root
            or env.get("args") != ["pm2-run", root]
            or not isinstance(item.get("pm_id"), int) or item["pm_id"] < 0):
        print("foreign-inactive" if env.get("status") in ("stopped", "errored") else "foreign")
    else:
        status = env.get("status", "")
        if status in ("stopped", "errored"):
            kind = "inactive"
        else:
            kind = "active"
        print(f"{kind}:{item['"'"'pm_id'"'"']}:{status}" if status in ("stopped", "errored", "online", "launching", "stopping", "waiting restart") else "unknown")
' "$PM2_ROOT" "$PM2_LAUNCHER" 2>/dev/null) || state=unknown
  printf '%s\n' "${state:-unknown}"
)

# Returns: 0 running, 1 not running, 2 unable to check safely. Check both the
# new advisory lock and a legacy direct python -m kitdev process in this checkout.
runtime_running() {
  local python_bin
  [ -d "$DIR/.git" ] || return 1
  python_bin=$(command -v python3 || command -v python) || return 2
  "$python_bin" -I - "$DIR" <<'KITDEV_RUNTIME_PROBE'
import errno, fcntl, os, pathlib, stat, sys
root = os.path.realpath(sys.argv[1])
lock = pathlib.Path(root) / ".kitdev-runtime.lock"
try:
    fd = os.open(lock, os.O_RDWR | os.O_NOFOLLOW)
except FileNotFoundError:
    fd = None
except OSError:
    sys.exit(2)
if fd is not None:
    try:
        if not stat.S_ISREG(os.fstat(fd).st_mode):
            sys.exit(2)
        fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except OSError as exc:
        sys.exit(0 if exc.errno in (errno.EACCES, errno.EAGAIN) else 2)
    finally:
        os.close(fd)
try:
    entries = list(pathlib.Path("/proc").iterdir())
except OSError:
    sys.exit(2)
for proc in entries:
    if not proc.name.isdigit():
        continue
    try:
        if proc.stat().st_uid != os.getuid() or os.path.realpath(proc / "cwd") != root:
            continue
        args = (proc / "cmdline").read_bytes().split(b"\0")
        if any(a == b"-m" and b == b"kitdev" for a, b in zip(args, args[1:])):
            sys.exit(0)
    except OSError:
        continue
sys.exit(1)
KITDEV_RUNTIME_PROBE
}

guard_runtime_stopped() {
  runtime_running
  case $? in
    1) return 0 ;;
    0) warn "$(m runtime_running)"; return 1 ;;
    *) warn "$(m runtime_unknown)"; return 1 ;;
  esac
}

guard_stopped() {
  local state
  guard_runtime_stopped || return 1
  if command -v tmux >/dev/null 2>&1 && tmux has-session -t '=kitdev' 2>/dev/null; then
    warn "$(m branch_running)"
    return 1
  fi
  state=$(pm2_state) || state=unknown
  case "$state" in
    active:*) warn "$(m pm2_running)"; return 1 ;;
    foreign) warn "$(m pm2_foreign)"; return 1 ;;
    unknown) warn "$(m pm2_unknown)"; return 1 ;;
  esac
}

# Called only AFTER the current committed tree passed the user's trusted verifier.
# Extract the live signed script by SHA (not a potentially edited working file).
pm2_prepare() (
  umask 077
  pm2_paths || return 1
  local sha branch tmp python_bin bash_bin
  branch=$(current_branch)
  sha=$(git --no-replace-objects -C "$DIR" rev-parse --verify HEAD) || return 1
  release_clean || return 1
  run "$(m release_check "$sha")" release_verify_local "$branch" "$sha" --recover-missing || return 1
  release_clean || return 1
  [ "$(current_branch)" = "$branch" ] && [ "$(git --no-replace-objects -C "$DIR" rev-parse HEAD)" = "$sha" ] || return 1
  mkdir -p "$PM2_DIR" || return 1
  chmod 700 "$PM2_DIR" || return 1
  tmp=$(mktemp "$PM2_DIR/launch.XXXXXXXX") || return 1
  trap 'rm -f "$tmp"' EXIT
  git --no-replace-objects -C "$DIR" show "$sha:install-linux.sh" > "$tmp" || return 1
  # A pre-PM2 signed version cannot be used as the worker launcher.
  grep -q '^pm2_run_worker() {' "$tmp" || { warn "$(m pm2_old_release)"; return 1; }
  chmod 700 "$tmp" && mv -f "$tmp" "$PM2_LAUNCHER" || return 1
  python_bin=$(command -v python3 || command -v python) || return 1
  bash_bin=$(command -v bash) || return 1
  "$python_bin" -I - "$PM2_CONFIG" "$PM2_LAUNCHER" "$PM2_ROOT" "$bash_bin" <<'KITDEV_PM2_CONFIG'
import json, os, pathlib, sys, tempfile
path, launcher, root, bash = sys.argv[1:]
config = {"apps": [{
    "name": "kitdev",
    "script": launcher,
    "args": ["pm2-run", root],
    "cwd": root,
    "interpreter": bash,
    "exec_mode": "fork",
    "instances": 1,
    "watch": False,
    "autorestart": True,
    "stop_exit_codes": [75, 78],
    "restart_delay": 5000,
    "min_uptime": 30000,
    "max_restarts": 5,
    "kill_timeout": 30000,
    "env": {"NO_COLOR": "1", "PYTHONUNBUFFERED": "1", "KITDEV_PLAIN": "1"},
}]}
fd, tmp = tempfile.mkstemp(dir=str(pathlib.Path(path).parent), prefix=".ecosystem-")
try:
    with os.fdopen(fd, "w", encoding="utf-8") as f:
        json.dump(config, f, indent=2)
    os.replace(tmp, path)
finally:
    if os.path.exists(tmp):
        os.unlink(tmp)
KITDEV_PM2_CONFIG
)

# Permanent preflight error codes are excluded from PM2 autorestart. exec makes
# PM2 supervise Python itself, including its signals and exit code.
pm2_run_worker() {
  need_installed || return 78
  release_current || return 78
  valid_session "$(env_get SESSION_STRING)" || { warn "$(m no_session)"; return 78; }
  guard_runtime_stopped || return 75
  export KITDEV_PM2_LAUNCHER="$(readlink -f "${BASH_SOURCE[0]}")"
  export KITDEV_PLAIN=1 NO_COLOR=1 PYTHONUNBUFFERED=1
  unset KITDEV_TOKEN TOKEN
  cd "$DIR" || return 78
  exec "$DIR/venv/bin/python" -m kitdev
}

pm2_start() {
  need_installed || return 1
  local state id
  state=$(pm2_state) || state=unknown
  case "$state" in
    active:*) info "$(m pm2_already)"; return 0 ;;
    foreign|foreign-inactive) warn "$(m pm2_foreign)"; return 1 ;;
    unknown) warn "$(m pm2_unknown)"; return 1 ;;
  esac
  guard_stopped || return 1
  release_current || return 1
  valid_session "$(env_get SESSION_STRING)" || { warn "$(m no_session)"; return 1; }
  pm2_install_optional || return 1
  pm2_paths && pm2_prepare || return 1
  # Recheck after an optional installation in case another supervisor started.
  state=$(pm2_state) || state=unknown
  case "$state" in
    absent) pm2_call start "$PM2_CONFIG" --only kitdev || return 1 ;;
    inactive:*) id=${state#*:}; id=${id%%:*}; pm2_call restart "$id" || return 1 ;;
    active:*) info "$(m pm2_already)"; return 0 ;;
    foreign|foreign-inactive) warn "$(m pm2_foreign)"; return 1 ;;
    *) warn "$(m pm2_unknown)"; return 1 ;;
  esac
  info "$(m pm2_requested)"
}

pm2_managed_id() {
  local state
  state=$(pm2_state) || state=unknown
  case "$state" in
    active:*|inactive:*) PM2_ID=${state#*:}; PM2_ID=${PM2_ID%%:*}; pm2_find ;;
    foreign|foreign-inactive) warn "$(m pm2_foreign)"; return 1 ;;
    unknown) warn "$(m pm2_unknown)"; return 1 ;;
    *) warn "$(m pm2_not_managed)"; return 1 ;;
  esac
}

pm2_restart() {
  need_installed || return 1
  pm2_managed_id || return 1
  # Do not restart if preflight fails; the existing running app is untouched.
  release_current || return 1
  valid_session "$(env_get SESSION_STRING)" || { warn "$(m no_session)"; return 1; }
  pm2_prepare || return 1
  pm2_managed_id || return 1
  pm2_call restart "$PM2_ID" || return 1
  info "$(m pm2_requested)"
}

pm2_stop() {
  pm2_managed_id || return 1
  pm2_call stop "$PM2_ID" || return 1
  ok "$(m stop_ok)"
}

pm2_status() {
  local state
  state=$(pm2_state) || state=unknown
  case "$state" in
    active:*|inactive:*) info "$(m pm2_status_value "${state##*:}")" ;;
    foreign|foreign-inactive) warn "$(m pm2_foreign)" ;;
    unknown) warn "$(m pm2_unknown)" ;;
    unavailable) info "$(m pm2_missing)" ;;
    *) info "$(m pm2_not_managed)" ;;
  esac
}

pm2_logs() {
  pm2_managed_id || return 1
  info "$(m pm2_logs_hint)"
  int_stay
  pm2_call logs "$PM2_ID" --lines 50
  local rc=$?
  int_exit
  return "$rc"
}

pm2_startup() {
  pm2_managed_id || return 1
  case "$(pm2_state)" in active:*) ;; *) warn "$(m pm2_start_first)"; return 1 ;; esac
  [ -t 0 ] || return 1
  confirm "$(m pm2_save_confirm)" n || return 1
  pm2_call save || return 1
  info "$(m pm2_startup_hint)"
  # PM2 will print the system-specific privileged command. Never execute it for
  # the user, never run PM2 itself as sudo, and never touch other services.
  pm2_call startup
}

pm2_menu() {
  menu "$(m pm2_title)" "$(m pm2_start_label)" "$(m pm2_restart_label)" \
    "$(m pm2_stop_label)" "$(m pm2_status_label)" "$(m pm2_logs_label)" \
    "$(m pm2_startup_label)" "$(m branch_cancel)"
  case $CHOICE in
    1) pm2_start ;; 2) pm2_restart ;; 3) pm2_stop ;;
    4) pm2_status ;; 5) pm2_logs ;; 6) pm2_startup ;;
  esac
}

background_menu() {
  menu "$(m bg_title)" "$(m bg_tmux)" "$(m pm2_title)" "$(m branch_cancel)"
  case $CHOICE in
    1) start_background ;;
    2) pm2_menu ;;
  esac
}

stop_menu() {
  menu "$(m mm_9)" "$(m bg_tmux)" "$(m pm2_stop_label)" "$(m branch_cancel)"
  case $CHOICE in
    1) stop_background ;;
    2) pm2_stop ;;
  esac
}

pm2_command() {
  case "${1:-menu}" in
    start) pm2_start ;; restart) pm2_restart ;; stop) pm2_stop ;;
    status) pm2_status ;; logs) pm2_logs ;; startup) pm2_startup ;;
    menu) pm2_menu ;; *) warn "$(m sub_unknown "$1")"; return 1 ;;
  esac
}


# ---------- arrancar y actualizar ----------

start_foreground() {
  need_installed || return 1
  guard_stopped || return 1
  release_current || return 1
  local session
  session=$(env_get SESSION_STRING)
  valid_session "$session" || { warn "$(m no_session)"; return 1; }
  echo
  info "$(m fg_info)"
  int_stay
  (cd "$DIR" && "$DIR/venv/bin/python" -m kitdev)
  int_exit
  echo
  info "$(m stopped)"
}

tmux_hint() {
  local line
  line=$(detect_pm; pm_line tmux)
  printf '%s' "${line:-tmux}"
}

start_background() {
  need_installed || return 1
  guard_stopped || return 1
  release_current || return 1
  local session cmd
  session=$(env_get SESSION_STRING)
  valid_session "$session" || { warn "$(m no_session)"; return 1; }
  if ! command -v tmux >/dev/null 2>&1; then
    warn "$(m no_tmux "$(tmux_hint)")"
    return 1
  fi
  printf -v cmd 'cd %q && %q -m kitdev; echo; echo %q; read -r _' "$DIR" "$DIR/venv/bin/python" "$(m tmux_end)"
  tmux new-session -d -s kitdev "$cmd" || return 1
  ok "$(m bg_ok)"
  info "$(m bg_i1)"
  info "$(m bg_i2)"
  if confirm "$(m bg_view)" n; then attach_background; fi
}

attach_background() {
  if ! command -v tmux >/dev/null 2>&1; then
    warn "$(m no_tmux "$(tmux_hint)")"
    return 1
  fi
  if ! tmux has-session -t kitdev 2>/dev/null; then
    info "$(m st_stopped)"
    return 1
  fi
  if [ -n "${TMUX:-}" ]; then tmux switch-client -t kitdev; else tmux attach -t kitdev; fi
}

stop_background() {
  if command -v tmux >/dev/null 2>&1 && tmux has-session -t kitdev 2>/dev/null; then
    tmux kill-session -t kitdev
    ok "$(m stop_ok)"
  else
    info "$(m stop_none)"
  fi
}

shell_rc() {
  case "${SHELL##*/}" in
    zsh) echo "$HOME/.zshrc" ;;
    bash) echo "$HOME/.bashrc" ;;
    *) echo "$HOME/.profile" ;;
  esac
}

# Añade la carpeta del comando corto al PATH (con permiso) si todavía no está
offer_path() {
  local rc dir line
  rc=$(shell_rc)
  dir=$BIN_DIR
  case "$dir" in "$HOME"/*) dir="\$HOME${dir#"$HOME"}" ;; esac
  line="export PATH=\"$dir:\$PATH\""
  warn "$(m path_missing "$BIN_DIR")"
  if [ -z "${KITDEV_NO_PATH_EDIT:-}" ] && confirm "$(m path_ask "$rc")" s; then
    grep -qsF "$line" "$rc" || printf '\n# KitDev\n%s\n' "$line" >>"$rc"
    ok "$(m path_added "$rc")"
  else
    info "$(m path_manual "$line")"
  fi
}

# El comando corto «kitdev»: un archivo en ~/.local/bin que abre este instalador (menú y subcomandos)
install_launcher() {
  local target="$BIN_DIR/kitdev" me
  me=$(readlink -f "$0" 2>/dev/null || echo "$0")
  if [ -f "$me" ]; then
    mkdir -p "$CONF_DIR" 2>/dev/null && [ "$me" != "$CONF_DIR/install-linux.sh" ] && cp "$me" "$CONF_DIR/install-linux.sh" 2>/dev/null
  fi
  if ! mkdir -p "$BIN_DIR" 2>/dev/null; then
    warn "$(m launcher_fail "$BIN_DIR" "$DIR")"
    return 1
  fi
  {
    printf '#!/usr/bin/env bash\n'
    printf '# kitdev: comando corto de KitDev. Lo crea install-linux.sh y se actualiza con KitDev.\n'
    printf 'export KITDEV_DIR=%q\n' "$DIR"
    printf 'for f in "$KITDEV_DIR/install-linux.sh" %q; do\n' "$CONF_DIR/install-linux.sh"
    printf '  [ -f "$f" ] && exec bash "$f" "$@"\n'
    printf 'done\n'
    printf 'echo "kitdev: no encuentro install-linux.sh" >&2\n'
    printf 'exit 1\n'
  } >"$target" 2>/dev/null && chmod 755 "$target" 2>/dev/null || {
    warn "$(m launcher_fail "$BIN_DIR" "$DIR")"
    return 1
  }
  ok "$(m launcher_ok "$target")"
  case ":$PATH:" in
    *":$BIN_DIR:"*) ;;
    *) offer_path ;;
  esac
  info "$(m short_hint)"
}

status_cmd() {
  if installed; then
    ok "$(m st_installed "$DIR")"
    info "  $(git -C "$DIR" log -1 --format='%h · %cs' 2>/dev/null)"
    info "$(m branch_current "$(current_branch)")"
  else
    warn "$(m not_installed "$DIR")"
    return 1
  fi
  if valid_session "$(env_get SESSION_STRING)"; then ok "$(m st_session_ok)"; else warn "$(m st_session_no)"; fi
  if command -v tmux >/dev/null 2>&1 && tmux has-session -t kitdev 2>/dev/null; then
    ok "$(m st_running)"
  else
    info "$(m st_stopped)"
  fi
  pm2_status
}

# Read only the minimum Python version from the already authenticated Git object.
# Legacy releases have no marker. Never replace or delete an existing venv here.
require_target_python() {
  local target=$1 minimum py="$DIR/venv/bin/python"
  if ! minimum=$(git --no-replace-objects -C "$DIR" show "$target:PYTHON_MIN_VERSION" 2>/dev/null); then
    return 0
  fi
  if ! [[ "$minimum" =~ ^3\.[0-9]+$ ]] || ! "$py" -c 'import sys; sys.exit(sys.version_info[:2] < tuple(map(int, sys.argv[1].split("."))))' "$minimum"; then
    warn "$(m py_old "$("$py" -V 2>&1)")"
    return 1
  fi
}

update_kitdev() {
  need_installed || return 1
  guard_stopped || return 1
  local old new branch
  branch=$(current_branch)
  case "$branch" in main|dev) ;; *) warn "$(m branch_invalid)"; return 1 ;; esac
  release_clean || return 1
  old=$(git --no-replace-objects -C "$DIR" rev-parse --verify HEAD) || return 1
  release_fetch_branch "$branch" || return 1
  new=$(git --no-replace-objects -C "$DIR" rev-parse --verify "refs/remotes/origin/$branch") || return 1
  if ! run "$(m release_check "$new")" release_fetch_verify "$branch" "$new"; then
    fail "$(m release_blocked)"
    return 1
  fi
  release_protect_paths "$new" || return 1
  require_target_python "$new" || return 1
  if ! git --no-replace-objects -C "$DIR" merge-base --is-ancestor "$old" "$new"; then
    warn "$(m upd_conflict)"
    return 1
  fi
  if [ "$old" = "$new" ]; then
    ok "$(m upd_latest)"
    install_python_deps || { fail "$(m deps_fail "$LOG")"; return 1; }
    return 0
  fi
  printf '%s%s%s\n' "$C_BOLD" "$(m upd_changes)" "$C_RESET"
  git --no-replace-objects -C "$DIR" log --oneline "$old..$new" | head -n 15 | sed 's/^/  /'
  # The user already selected Update; the maintainer signature authorizes this exact SHA.
  release_clean || return 1
  [ "$(current_branch)" = "$branch" ] && [ "$(git --no-replace-objects -C "$DIR" rev-parse HEAD)" = "$old" ] || return 1
  # Apply the authenticated SHA, not a second pull of a mutable remote branch.
  run "$(m upd_search)" git --no-replace-objects -c core.hooksPath=/dev/null -C "$DIR" merge --ff-only --no-overwrite-ignore "$new" || return 1
  [ "$(git --no-replace-objects -C "$DIR" rev-parse HEAD)" = "$new" ] || return 1
  install_python_deps || { fail "$(m deps_fail "$LOG")"; return 1; }
  ok "$(m upd_done)"
}

# ---------- ramas (sin descartar cambios ni tocar los datos locales) ----------

current_branch() {
  git -C "$DIR" symbolic-ref --quiet --short HEAD 2>/dev/null || printf '—'
}

# Comprueba el repositorio antes de modificar el checkout. No se detienen sesiones a la fuerza.
switch_branch() {
  need_installed || return 1
  local target="${1:-}" current remote_ref fetch_specs dirty protected signed_sha
  case "$target" in main | dev) ;; *) warn "$(m branch_invalid)"; return 1 ;; esac
  current=$(current_branch)
  if [ "$current" = "$target" ]; then
    info "$(m branch_already "$target")"
    return 0
  fi
  if [ "$current" = "—" ]; then
    warn "$(m branch_detached)"
    return 1
  fi
  guard_stopped || return 1
  dirty=$(git -C "$DIR" status --porcelain --untracked-files=normal) || return 1
  if [ -n "$dirty" ]; then
    warn "$(m branch_dirty)"
    return 1
  fi
  [ "$target" = dev ] && warn "$(m branch_dev_warning)"
  confirm "$(m branch_confirm "$current" "$target")" n || return 0

  remote_ref="refs/remotes/origin/$target"
  release_fetch_branch "$target" || return 1
  signed_sha=$(git --no-replace-objects -C "$DIR" rev-parse --verify "$remote_ref") || return 1
  if ! run "$(m release_check "$signed_sha")" release_fetch_verify "$target" "$signed_sha"; then
    fail "$(m release_blocked)"
    return 1
  fi
  require_target_python "$signed_sha" || return 1
  # No permitir que la rama entrante tenga archivos versionados sobre datos/configuración.
  protected=$(git -C "$DIR" ls-tree -r --name-only HEAD -- .env data venv &&
              git -C "$DIR" ls-tree -r --name-only "$signed_sha" -- .env data venv) || return 1
  if [ -n "$protected" ]; then
    warn "$(m branch_protected)"
    return 1
  fi
  if git -C "$DIR" show-ref --verify --quiet "refs/heads/$target"; then
    protected=$(git -C "$DIR" ls-tree -r --name-only "refs/heads/$target" -- .env data venv) || return 1
    if [ -n "$protected" ]; then
      warn "$(m branch_protected)"
      return 1
    fi
    if ! git -C "$DIR" merge-base --is-ancestor "refs/heads/$target" "$signed_sha"; then
      warn "$(m branch_diverged "$target")"
      return 1
    fi
  fi
  # A clone may track only its original branch. Teach subsequent pulls about the selected one.
  fetch_specs=$(git -C "$DIR" config --get-all remote.origin.fetch || true)
  if ! printf '%s\n' "$fetch_specs" | grep -Fxq '+refs/heads/*:refs/remotes/origin/*' &&
     ! printf '%s\n' "$fetch_specs" | grep -Fxq 'refs/heads/*:refs/remotes/origin/*' &&
     ! printf '%s\n' "$fetch_specs" | grep -Fxq "+refs/heads/$target:$remote_ref" &&
     ! printf '%s\n' "$fetch_specs" | grep -Fxq "refs/heads/$target:$remote_ref"; then
    git -C "$DIR" remote set-branches --add origin "$target" || return 1
  fi
  if git -C "$DIR" show-ref --verify --quiet "refs/heads/$target"; then
    run "$(m branch_switch "$target")" git --no-replace-objects -c core.hooksPath=/dev/null -C "$DIR" switch --no-overwrite-ignore "$target" || return 1
    if ! run "$(m branch_fetch "$target")" git --no-replace-objects -c core.hooksPath=/dev/null -C "$DIR" merge --ff-only --no-overwrite-ignore "$signed_sha"; then
      warn "$(m branch_partial "$target")"
      return 1
    fi
    git -C "$DIR" branch --set-upstream-to="origin/$target" "$target" >>"$LOG" 2>&1 || { warn "$(m branch_partial "$target")"; return 1; }
  else
    run "$(m branch_switch "$target")" git --no-replace-objects -c core.hooksPath=/dev/null -C "$DIR" switch --no-overwrite-ignore -c "$target" "$signed_sha" || return 1
    git -C "$DIR" branch --set-upstream-to="origin/$target" "$target" >>"$LOG" 2>&1 || return 1
  fi
  BRANCH="$target"
  [ "$(git --no-replace-objects -C "$DIR" rev-parse HEAD)" = "$signed_sha" ] || return 1
  if ! install_python_deps; then
    warn "$(m branch_deps_failed "$target")"
    return 1
  fi
  ok "$(m branch_done "$target")"
}

branch_menu() {
  need_installed || return 1
  if [ -n "${1:-}" ]; then
    switch_branch "$1"
    return $?
  fi
  menu "$(m branch_title "$(current_branch)")" "$(m branch_main)" "$(m branch_dev)" "$(m branch_cancel)"
  case $CHOICE in
    1) switch_branch main ;;
    2) switch_branch dev ;;
    *) return 0 ;;
  esac
}

edit_env() {
  need_installed || return 1
  [ -f "$ENV_FILE" ] || { cp "$DIR/.env.example" "$ENV_FILE"; chmod 600 "$ENV_FILE"; }
  if command -v nano >/dev/null 2>&1; then
    info "$(m nano_i)"
    nano "$ENV_FILE"
  else
    warn "$(m nano_w "$(detect_pm; pm_line nano)")"
  fi
}

finish_menu() {
  menu "$(m fin_title)" "$(m fin_start)" "$(m fin_bg)" "$(m fin_exit)"
  case $CHOICE in
    1) start_foreground ;;
    2) background_menu ;;
  esac
}

# ---------- instalación completa ----------

ready_pulse() {
  local text shade
  text=$(m ready)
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

  step 1 $total "$(m s_check)"
  ok "$(m sys_ok "$(distro_name), $(uname -m)")"
  info "$(m dir_info "$DIR")"
  if [ -d "$DIR/.git" ]; then
    menu "$(m exists_title "$DIR")" \
      "$(m exists_keep)" "$(m exists_upd)" "$(m exists_cancel)"
    case $CHOICE in
      3) return 0 ;;
      2) UPDATE_FIRST=1 ;;
    esac
  elif [ -e "$DIR" ] && [ -n "$(ls -A "$DIR" 2>/dev/null)" ]; then
    fail "$(m dir_busy "$DIR")"
    return 1
  fi

  step 2 $total "$(m s_pk)"
  install_packages || { fail "$(m pk_fail "$LOG")"; return 1; }

  step 3 $total "$(m s_dl)"
  if [ -d "$DIR/.git" ]; then
    ok "$(m dl_have)"
    if [ "${UPDATE_FIRST:-}" = 1 ]; then update_kitdev || return 1; fi
    release_current || return 1
  else
    clone_repo || return 1
  fi

  step 4 $total "$(m s_env)"
  make_venv || return 1

  step 5 $total "$(m s_deps)"
  install_python_deps || { fail "$(m deps_fail "$LOG")"; return 1; }

  step 6 $total "$(m s_conf)"
  configure_all || return 1

  step 7 $total "$(m s_done)"
  install_launcher
  echo
  ready_pulse
  info "$(m files_in "$DIR")"
  info "$(m back_menu "$DIR")"
  finish_menu
}

# ---------- menú principal ----------

main_menu() {
  local choice
  while :; do
    printf '\n%s%s%s\n' "$C_BOLD" "$(m mm_title)" "$C_RESET"
    if [ -d "$DIR/.git" ]; then info "$(m branch_current "$(current_branch)")"; fi
    printf '  %s1)%s %s\n' "$C_CYAN" "$C_RESET" "$(m mm_1)"
    printf '  %s2)%s %s\n' "$C_CYAN" "$C_RESET" "$(m mm_2)"
    printf '  %s3)%s %s\n' "$C_CYAN" "$C_RESET" "$(m mm_3)"
    printf '  %s4)%s %s\n' "$C_CYAN" "$C_RESET" "$(m mm_4)"
    printf '  %s5)%s %s\n' "$C_CYAN" "$C_RESET" "$(m mm_5)"
    printf '  %s6)%s %s\n' "$C_CYAN" "$C_RESET" "$(m mm_6)"
    printf '  %s7)%s %s\n' "$C_CYAN" "$C_RESET" "$(m mm_7)"
    printf '  %s8)%s %s\n' "$C_CYAN" "$C_RESET" "$(m mm_8)"
    printf '  %s9)%s %s\n' "$C_CYAN" "$C_RESET" "$(m mm_9)"
    printf '  %s10)%s %s\n' "$C_CYAN" "$C_RESET" "$(m mm_10)"
    printf '  %s11)%s %s\n' "$C_CYAN" "$C_RESET" "$(m data_mode)"
    printf '  %s0)%s %s\n' "$C_CYAN" "$C_RESET" "$(m mm_0)"
    ask "$(m choose_plain)" ""
    choice=$REPLY
    case $choice in
      1) full_install ;;
      2) need_installed && generate_session ;;
      3) need_installed && configure_all ;;
      4) update_kitdev ;;
      5) start_foreground ;;
      6) background_menu ;;
      7) edit_env ;;
      8) need_installed && install_quote_api ;;
      9) stop_menu ;;
      10) branch_menu ;;
      11) need_installed && configure_backup_key --mode ;;
      0) echo; info "$(m bye)"; return 0 ;;
      *) warn "$(m main_warn)" ;;
    esac
  done
}

# ---------- arranque ----------

usage() {
  local k
  printf '%s\n' "$(m help_title)"
  for k in menu install start bg pm2 attach stop status update branch session config env quote backup_key backup_mode backup_recover backup_show lang; do
    printf '%s\n' "$(m "help_$k")"
  done
}

# Sin terminal interactiva (por ejemplo «curl ... | bash») no se puede preguntar nada
need_terminal() {
  if [ ! -t 0 ] && [ ! -f "$0" ]; then
    fail "$(m no_keyboard)"
    exit 1
  fi
}

: >"$LOG" 2>/dev/null || LOG="/tmp/kitdev-install.log"
cmd="${1:-menu}"
case "$cmd" in
  -h | --help | help)
    quiet_language
    usage
    exit 0
    ;;
  menu)
    need_terminal
    pick_language
    banner
    check_host || exit 1
    main_menu
    ;;
  install | start | bg | pm2 | pm2-run | attach | logs | stop | status | update | branch | session | config | env | quote | backup-key | backup-mode | backup-recover | backup-show-key)
    quiet_language
    check_host || exit 1
    case "$cmd" in
      install) need_terminal; full_install ;;
      start) start_foreground ;;
      bg) start_background ;;
      pm2) pm2_command "${2:-menu}" ;;
      pm2-run) pm2_run_worker ;;
      attach | logs) attach_background ;;
      stop) stop_background ;;
      status) status_cmd ;;
      update) update_kitdev ;;
      branch) need_terminal; branch_menu "${2:-}" ;;
      session) need_installed && generate_session ;;
      config) need_installed && configure_all ;;
      backup-key) need_installed && configure_backup_key ;;
      backup-mode) need_installed && configure_backup_key --mode ;;
  backup-recover) need_installed && configure_backup_key --recover "${2:-}" ;;
  backup-show-key) need_installed && configure_backup_key --show-key ;;
      env) edit_env ;;
      quote) need_installed && install_quote_api ;;
    esac
    ;;
  lang)
    quiet_language
    ask_language
    ;;
  *)
    quiet_language
    warn "$(m sub_unknown "$cmd")"
    usage
    exit 2
    ;;
esac


