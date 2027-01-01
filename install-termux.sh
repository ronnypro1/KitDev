#!/usr/bin/env bash
# KITDEV_TERMUX_CLI_V1
# install-termux.sh · Instalador guiado de KitDev para Termux (Android)
#
# Uso (un solo comando):
#   wget -O install-termux https://darkangelbots.dev/kitdev/install-termux.sh && bash install-termux
#
# Comando corto: kitdev [install|start|bg|stop|restart|status|logs|update|branch|backup-key|help]
# Instalación existente: bash ~/KitDev/install-termux.sh launcher
#
# Variables opcionales (se pueden poner antes de `bash`):
#   KITDEV_DIR     carpeta de instalación          (por defecto ~/KitDev)
#   KITDEV_REPO    repositorio a clonar            (por defecto https://github.com/ronnypro1/KitDev.git)
#   KITDEV_BRANCH  rama a descargar                (por defecto main)
#   KITDEV_TOKEN   token de GitHub de solo lectura (solo si el repositorio es privado)
#   KITDEV_PLAIN   cualquier valor: sin colores ni animación
#   KITDEV_LANG    es, en o pt: idioma del instalador (si no, lo pregunta; propone el del teléfono)
#   KITDEV_ANY_OS  cualquier valor: no exige Termux (solo para pruebas)

REPO="${KITDEV_REPO:-https://github.com/ronnypro1/KitDev.git}"
BRANCH="${KITDEV_BRANCH:-main}"
DIR="${KITDEV_DIR:-$HOME/KitDev}"
TOKEN="${KITDEV_TOKEN:-}"
LOG="${TMPDIR:-/tmp}/kitdev-install.log"
ENV_FILE="$DIR/.env"
SESSION_TMP=""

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
subtitle|Instalador para Termux · Userbot de Telegram modular con Kurigram|Installer for Termux · Modular Telegram userbot built on Kurigram|Instalador para Termux · Userbot de Telegram modular com Kurigram
cancelled|Instalación cancelada.|Installation cancelled.|Instalação cancelada.
reopen|Puedes volver a abrir el menú con: kitdev (o bash {1})|You can reopen the menu with: kitdev (or bash {1})|Você pode reabrir o menu com: kitdev (ou bash {1})
no_keyboard|No puedo leer el teclado. Ejecuta el instalador desde la terminal de Termux: bash install-termux|I can't read the keyboard. Run the installer from the Termux terminal: bash install-termux|Não consigo ler o teclado. Execute o instalador no terminal do Termux: bash install-termux
hidden|(no se muestra)|(hidden)|(não é exibido)
yes_hint|[S/n]|[Y/n]|[S/n]
no_hint|[s/N]|[y/N]|[s/N]
answer_yn|Responde s o n|Answer y or n|Responda s ou n
choose|Elige una opción (1-{1})|Choose an option (1-{1})|Escolha uma opção (1-{1})
choose_plain|Elige una opción|Choose an option|Escolha uma opção
choose_warn|Escribe un número entre 1 y {1}|Type a number from 1 to {1}|Digite um número de 1 a {1}
main_warn|Escribe un número del 0 al 9|Type a number from 0 to 9|Digite um número de 0 a 9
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
pk_update_w|No pude actualizar la lista (si falla la instalación, prueba con termux-change-repo).|I couldn't update the list (if the installation fails, try termux-change-repo).|Não consegui atualizar a lista (se a instalação falhar, tente termux-change-repo).
pk_upgrade|Actualizando los paquetes instalados (puede tardar unos minutos)|Upgrading installed packages (this may take a few minutes)|Atualizando os pacotes instalados (pode levar alguns minutos)
pk_upgrade_w|No pude actualizar los paquetes instalados; sigo con lo que hay.|I couldn't upgrade the installed packages; continuing with what is there.|Não consegui atualizar os pacotes instalados; sigo com o que há.
pk_core|Instalando Python, Git y el compilador|Installing Python, Git and the compiler|Instalando Python, Git e o compilador
pk_opt|Instalando ffmpeg, tmux y nano (opcionales)|Installing ffmpeg, tmux and nano (optional)|Instalando ffmpeg, tmux e nano (opcionais)
pk_opt_w|Alguno de los paquetes opcionales no se instaló: sin ffmpeg no hay stickers de video, y sin tmux no se puede dejar en segundo plano.|Some optional package wasn't installed: without ffmpeg there are no video stickers, and without tmux it can't run in the background.|Algum pacote opcional não foi instalado: sem o ffmpeg não há stickers de vídeo e sem o tmux não dá para deixar em segundo plano.
py_old|KitDev necesita Python 3.11 o superior (tienes {1}).|KitDev needs Python 3.11 or newer (you have {1}).|O KitDev precisa do Python 3.11 ou superior (você tem {1}).
cloning|Descargando KitDev (rama {1})|Downloading KitDev (branch {1})|Baixando o KitDev (ramo {1})
venv_has|El entorno virtual ya existe|The virtual environment already exists|O ambiente virtual já existe
venv_make|Creando el entorno virtual|Creating the virtual environment|Criando o ambiente virtual
deps_run|Instalando las dependencias de Python|Installing the Python dependencies|Instalando as dependências do Python
deps_retry|Falló la instalación completa. reintento sin aceleradores opcionales, conservando todas las dependencias obligatorias.|The full installation failed. retrying without optional speedups, keeping all required dependencies.|A instalação completa falhou. tento sem aceleradores opcionais, mantendo todas as dependências obrigatórias.
deps_min|Instalando lo mínimo|Installing the minimum|Instalando o mínimo
crypto_pkg|Instalando cryptography nativo de Termux|Installing native Termux cryptography|Instalando cryptography nativo do Termux
crypto_upgrade_info|Para instalar o reparar cryptography, Termux requiere actualizar todos sus paquetes juntos. Esto puede tardar y consumir datos.|To install or repair cryptography, Termux requires upgrading all its packages together. This can take time and use data.|Para instalar ou reparar cryptography, o Termux precisa atualizar todos os pacotes juntos. Isso pode demorar e consumir dados.
crypto_upgrade_ask|¿Actualizar los paquetes de Termux ahora?|Upgrade Termux packages now?|Atualizar os pacotes do Termux agora?
crypto_upgrade_skip|Actualiza Termux manualmente con pkg upgrade y vuelve a Actualizar KitDev.|Upgrade Termux manually with pkg upgrade and retry Update KitDev.|Atualize o Termux manualmente com pkg upgrade e tente Atualizar KitDev novamente.
crypto_venv|Habilitando los paquetes nativos de Termux en el entorno de KitDev|Enabling native Termux packages in the KitDev environment|Ativando os pacotes nativos do Termux no ambiente do KitDev
crypto_ok|Verificación Ed25519 disponible|Ed25519 verification available|Verificação Ed25519 disponível
crypto_fail|No funciona cryptography >= 44 con Ed25519. Revisa el log, actualiza los paquetes de Termux y vuelve a Actualizar KitDev. No inicies el userbot todavía.|cryptography >= 44 with Ed25519 is unavailable. Check the log, update Termux packages and retry Update KitDev. Do not start the userbot yet.|cryptography >= 44 com Ed25519 indisponível. Consulte o log, atualize os pacotes do Termux e tente Atualizar KitDev novamente. Não inicie o userbot ainda.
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
fg_info|KitDev se ejecuta aquí. Para detenerlo pulsa Ctrl+C (en Termux, la tecla CTRL del teclado extra y la C).|KitDev runs here. To stop it press Ctrl+C (in Termux, the CTRL key of the extra keyboard and C).|O KitDev roda aqui. Para pará-lo pressione Ctrl+C (no Termux, a tecla CTRL do teclado extra e o C).
stopped|KitDev se detuvo.|KitDev stopped.|O KitDev parou.
no_tmux|Necesito tmux para dejarlo en segundo plano. Instálalo con: pkg install tmux|I need tmux to run it in the background. Install it with: pkg install tmux|Preciso do tmux para deixá-lo em segundo plano. Instale com: pkg install tmux
wakelock|termux-wake-lock activado (Android no apagará Termux al bloquear la pantalla)|termux-wake-lock enabled (Android won't kill Termux when the screen locks)|termux-wake-lock ativado (o Android não vai encerrar o Termux ao bloquear a tela)
tmux_has|Ya hay una sesión «kitdev» en tmux. ¿Reiniciarla?|There is already a «kitdev» session in tmux. Restart it?|Já existe uma sessão «kitdev» no tmux. Reiniciá-la?
tmux_keep|Se queda como está. Para verla: tmux attach -t kitdev|It stays as it is. To see it: tmux attach -t kitdev|Fica como está. Para vê-la: tmux attach -t kitdev
tmux_end|KitDev se detuvo. Pulsa Enter para cerrar.|KitDev stopped. Press Enter to close.|O KitDev parou. Pressione Enter para fechar.
bg_ok|KitDev corre en segundo plano (tmux, sesión «kitdev»)|KitDev is running in the background (tmux, session «kitdev»)|O KitDev roda em segundo plano (tmux, sessão «kitdev»)
bg_i1|  Ver lo que pasa:        tmux attach -t kitdev   (para salir sin detenerlo: Ctrl+B y luego D)|  See what happens:      tmux attach -t kitdev   (to leave without stopping it: Ctrl+B then D)|  Ver o que acontece:    tmux attach -t kitdev   (para sair sem pará-lo: Ctrl+B e depois D)
bg_i2|  Detenerlo del todo:     tmux kill-session -t kitdev|  Stop it completely:    tmux kill-session -t kitdev|  Pará-lo por completo:  tmux kill-session -t kitdev
bg_i3|  Desactiva la optimización de batería de Termux en los ajustes de Android.|  Turn off battery optimization for Termux in Android's settings.|  Desative a otimização de bateria do Termux nos ajustes do Android.
bg_view|¿Verlo ahora?|View it now?|Vê-lo agora?
upd_search|Buscando cambios|Looking for changes|Procurando mudanças
upd_conflict|Tienes cambios propios en archivos de KitDev que chocan con la actualización.|You have your own changes in KitDev files that conflict with the update.|Você tem mudanças próprias em arquivos do KitDev que entram em conflito com a atualização.
upd_stash|  Guárdalos o descártalos (cd {1} && git stash) y vuelve a intentarlo.|  Save or discard them (cd {1} && git stash) and try again.|  Guarde-as ou descarte-as (cd {1} && git stash) e tente de novo.
upd_latest|Ya tienes la última versión|You already have the latest version|Você já tem a última versão
upd_changes|Cambios:|Changes:|Mudanças:
upd_done|KitDev actualizado. Reinícialo para aplicar los cambios.|KitDev updated. Restart it to apply the changes.|KitDev atualizado. Reinicie-o para aplicar as mudanças.
nano_i|  En nano: Ctrl+O y Enter guardan, Ctrl+X sale.|  In nano: Ctrl+O and Enter save, Ctrl+X exits.|  No nano: Ctrl+O e Enter salvam, Ctrl+X sai.
nano_w|No tengo nano. Instálalo con: pkg install nano|I don't have nano. Install it with: pkg install nano|Não tenho o nano. Instale com: pkg install nano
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
s_pk|Instalando los paquetes de Termux|Installing the Termux packages|Instalando os pacotes do Termux
pk_fail|No se pudieron instalar los paquetes. Detalle en {1}|The packages couldn't be installed. Details in {1}|Não foi possível instalar os pacotes. Detalhes em {1}
s_dl|Descargando KitDev|Downloading KitDev|Baixando o KitDev
dl_have|KitDev ya estaba descargado|KitDev was already downloaded|O KitDev já estava baixado
s_env|Preparando el entorno de Python|Preparing the Python environment|Preparando o ambiente do Python
s_deps|Instalando las dependencias de Python|Installing the Python dependencies|Instalando as dependências do Python
deps_fail|No se pudieron instalar las dependencias. Detalle en {1}|The dependencies couldn't be installed. Details in {1}|Não foi possível instalar as dependências. Detalhes em {1}
s_conf|Tu configuración|Your configuration|Sua configuração
s_done|Listo|Done|Pronto
files_in|  Archivos en: {1}|  Files in: {1}|  Arquivos em: {1}
back_menu|  Para volver: kitdev (o bash {1}/install-termux.sh)|  To return: kitdev (or bash {1}/install-termux.sh)|  Para voltar: kitdev (ou bash {1}/install-termux.sh)
mm_title|Menú principal|Main menu|Menu principal
mm_1|Instalación completa (recomendada)|Full installation (recommended)|Instalação completa (recomendada)
mm_2|Generar la sesión (SESSION_STRING)|Generate the session (SESSION_STRING)|Gerar a sessão (SESSION_STRING)
mm_3|Configurar el .env (API, sesión, prefijo, addons)|Configure the .env (API, session, prefix, addons)|Configurar o .env (API, sessão, prefixo, addons)
mm_4|Actualizar KitDev|Update KitDev|Atualizar o KitDev
mm_5|Iniciar KitDev|Start KitDev|Iniciar o KitDev
mm_6|Dejarlo en segundo plano (tmux)|Leave it in the background (tmux)|Deixá-lo em segundo plano (tmux)
mm_7|Editar el .env a mano (nano)|Edit the .env by hand (nano)|Editar o .env à mão (nano)
mm_8|Instalar la API de citas local (addon quote)|Install the local quote API (quote addon)|Instalar a API de citações local (addon quote)
quote_missing|No encuentro install-quote-api.sh en tu KitDev. Actualiza KitDev (opción 4) y vuelve a intentarlo.|I can't find install-quote-api.sh in your KitDev. Update KitDev (option 4) and try again.|Não encontro o install-quote-api.sh no seu KitDev. Atualize o KitDev (opção 4) e tente de novo.
quote_done|API de citas local lista. Reinicia KitDev (opción 5 o 6) para que el addon quote la use.|Local quote API ready. Restart KitDev (option 5 or 6) so the quote addon uses it.|API de citações local pronta. Reinicie o KitDev (opção 5 ou 6) para o addon quote usá-la.
quote_fail|La instalación de la API de citas no terminó. KitDev sigue usando la API pública; puedes reintentar desde esta opción.|The quote API installation did not finish. KitDev keeps using the public API; you can retry from this option.|A instalação da API de citações não terminou. O KitDev continua usando a API pública; você pode tentar de novo por esta opção.
cli_launcher_ok|Comando corto instalado: {1}|Short command installed: {1}|Comando curto instalado: {1}
cli_launcher_fail|No se pudo instalar el comando corto. Conserva el instalador anterior.|Could not install the short command. Keep the previous installer.|Não foi possível instalar o comando curto. Mantenha o instalador anterior.
cli_launcher_foreign|Ya existe un comando kitdev ajeno a esta instalación; no se sobrescribió.|A kitdev command belonging to another installation already exists; not overwritten.|Já existe um comando kitdev de outra instalação; não foi substituído.
cli_launcher_old|La versión firmada instalada todavía no incluye este comando.|The installed signed version does not include this command yet.|A versão assinada instalada ainda não inclui este comando.
cli_stopped|KitDev detenido.|KitDev stopped.|KitDev parado.
cli_no_session|No hay una sesión tmux de KitDev.|There is no KitDev tmux session.|Não há uma sessão tmux do KitDev.
cli_foreign_session|La sesión tmux kitdev no pertenece a esta carpeta o tiene varios paneles; no se modificó.|The kitdev tmux session does not belong to this folder or has multiple panes; nothing changed.|A sessão tmux kitdev não pertence a esta pasta ou tem vários painéis; nada foi alterado.
cli_guard|Detén KitDev antes de continuar (kitdev stop o Ctrl+C si está en primer plano).|Stop KitDev before continuing (kitdev stop or Ctrl+C in foreground).|Pare o KitDev antes de continuar (kitdev stop ou Ctrl+C em primeiro plano).
cli_lock_busy|Hay un proceso activo o no se pudo comprobar el bloqueo local. No se modificó nada.|A process is active or its local lock could not be checked. Nothing changed.|Há um processo ativo ou não foi possível verificar o bloqueio local. Nada foi alterado.
cli_stop_wait|KitDev no se detuvo todavía. Revisa kitdev logs; no se forzó el cierre.|KitDev has not stopped yet. Check kitdev logs; no forced shutdown.|KitDev ainda não parou. Verifique kitdev logs; não houve encerramento forçado.
cli_running|Sesión tmux de KitDev activa.|KitDev tmux session active.|Sessão tmux do KitDev ativa.
cli_launch_fail|No se pudo iniciar la sesión tmux; revisa el error.|Could not start the tmux session; inspect the error.|Não foi possível iniciar a sessão tmux; verifique o erro.
cli_status_off|Estado: detenido (sin sesión ni bloqueo activo).|Status: stopped (no session or active lock).|Estado: parado (sem sessão ou bloqueio ativo).
cli_help|Uso: kitdev [comando]|Usage: kitdev [command]|Uso: kitdev [comando]
cli_unknown|Comando desconocido: {1}|Unknown command: {1}|Comando desconhecido: {1}
cli_menu_run|Detener o reiniciar KitDev|Stop or restart KitDev|Parar ou reiniciar KitDev
cli_menu_state|Consultar estado o abrir logs|View status or open logs|Ver estado ou abrir logs
cli_menu_launcher|Instalar comando corto kitdev|Install kitdev short command|Instalar comando curto kitdev
cli_help_menu|  menu / install       menú / instalación guiada|  menu / install       menu / guided installation|  menu / install       menu / instalação guiada
cli_help_start|  start / bg           primer plano / segundo plano (tmux)|  start / bg           foreground / background (tmux)|  start / bg           primeiro plano / segundo plano (tmux)
cli_help_run|  stop / restart       detener / reiniciar tmux|  stop / restart       stop / restart tmux|  stop / restart       parar / reiniciar tmux
cli_help_state|  status / logs        estado / ver sesión (Ctrl+B, D para salir)|  status / logs        status / view session (Ctrl+B, D to detach)|  status / logs        estado / ver sessão (Ctrl+B, D para sair)
cli_help_update|  update / branch      actualizar / cambiar main-dev|  update / branch      update / switch main-dev|  update / branch      atualizar / mudar main-dev
cli_help_config|  session / config / env / quote / backup-key / backup-mode|  session / config / env / quote / backup-key / backup-mode|  session / config / env / quote / backup-key / backup-mode
cli_help_recovery|  backup-recover / backup-show-key (recuperación SQLite / clave privada)|  backup-recover / backup-show-key (SQLite recovery / private key)|  backup-recover / backup-show-key (recuperação SQLite / chave privada)
cli_help_launcher|  launcher / help      instalar comando corto / ayuda|  launcher / help      install short command / help|  launcher / help      instalar comando curto / ajuda
mm_9|Cambiar rama (main / dev)|Switch branch (main / dev)|Trocar ramo (main / dev)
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
not_termux|Este instalador es para Termux (Android).|This installer is for Termux (Android).|Este instalador é para o Termux (Android).
not_termux_i|  En Linux, Windows o con Docker sigue la guía: https://darkangelbots.dev/kitdev/docs/instalacion.html|  On Linux, Windows or with Docker follow the guide: https://darkangelbots.dev/kitdev/docs/instalacion.html|  No Linux, no Windows ou com Docker siga o guia: https://darkangelbots.dev/kitdev/docs/instalacion.html
no_wget|No encuentro wget ni curl; si algo falla al descargar, instala uno con: pkg install wget|I can't find wget or curl; if downloading fails, install one with: pkg install wget|Não encontro wget nem curl; se algo falhar ao baixar, instale um com: pkg install wget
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
pick_language() {
  case "${KITDEV_LANG:-}" in es | en | pt) L=$KITDEV_LANG; return ;; esac
  local sys="${LC_ALL:-${LC_MESSAGES:-${LANG:-}}}" def=1 pick
  case "${sys%%[_.@-]*}" in en) def=2 ;; pt) def=3 ;; esac
  L=es
  printf '\n%s%s%s\n' "$C_BOLD" "$(m lang_title)" "$C_RESET"
  printf '  %s1)%s Español\n  %s2)%s English\n  %s3)%s Português\n' "$C_CYAN" "$C_RESET" "$C_CYAN" "$C_RESET" "$C_CYAN" "$C_RESET"
  while :; do
    printf '%s›%s 1-3 %s[%s]%s: ' "$C_CYAN" "$C_RESET" "$C_DIM" "$def" "$C_RESET"
    IFS= read -r pick || pick=$def
    pick=${pick:-$def}
    case "$pick" in
      1) L=es; return ;;
      2) L=en; return ;;
      3) L=pt; return ;;
    esac
  done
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

installed() {
  [ -d "$DIR/.git" ] && [ -x "$DIR/venv/bin/python" ]
}

need_installed() {
  installed && return 0
  warn "$(m not_installed "$DIR")"
  return 1
}

# Instala la API de citas local (LyoSU/quote-api) con el instalador que viene en KitDev; es el mismo que se usa en Linux.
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

# Termux is rolling release; installing new native packages onto stale
# libraries can make binaries fail to load. Never proceed after a partial upgrade.
TERMUX_PACKAGES_UPGRADED=0
upgrade_termux_packages() {
  export DEBIAN_FRONTEND=noninteractive
  run "$(m pk_update)" pkg update -y || return 1
  run "$(m pk_upgrade)" pkg upgrade -y -o Dpkg::Options::=--force-confold || return 1
  TERMUX_PACKAGES_UPGRADED=1
}

install_packages() {
  upgrade_termux_packages || return 1
  run "$(m pk_core)" pkg install -y python git clang make openssh || return 1
  run "$(m pk_opt)" pkg install -y ffmpeg tmux nano libjpeg-turbo \
    || warn "$(m pk_opt_w)"
  if ! python -c 'import sys; sys.exit(sys.version_info < (3, 11))' 2>/dev/null; then
    fail "$(m py_old "$(python -V 2>&1)")"
    return 1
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
  run "$(m venv_make)" python -m venv "$DIR/venv"
}

# PyPI may attempt to compile Rust dependencies on Android. Prefer the
# official Termux package, exposing it to the venv without deleting the venv.
crypto_required() {
  grep -qiE '^[[:space:]]*cryptography([[:space:]<>=!~;#\[]|$)' "$DIR/requirements.txt"
}

crypto_ready() {
  "$1" -I -c '
import sys
from cryptography import __version__
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
minimum = (51, 0, 1) if __import__("os").path.isfile(sys.argv[1]) else (44, 0, 0)
if tuple(map(int, __version__.split(".")[:3])) < minimum:
    sys.exit("cryptography version below required security floor")
key = Ed25519PrivateKey.generate()
message = b"kitdev-check"
key.public_key().verify(key.sign(message), message)
' "$DIR/tools/install_dependencies.py" >>"$LOG" 2>&1
}

ensure_termux_crypto() {
  crypto_required || return 0
  local py="$DIR/venv/bin/python" system_py="${PREFIX:-/data/data/com.termux/files/usr}/bin/python"
  if crypto_ready "$py"; then
    ok "$(m crypto_ok)"
    return 0
  fi
  if ! crypto_ready "$system_py"; then
    if [ "$TERMUX_PACKAGES_UPGRADED" != 1 ]; then
      warn "$(m crypto_upgrade_info)"
      if ! confirm "$(m crypto_upgrade_ask)" n; then
        warn "$(m crypto_upgrade_skip)"
        return 1
      fi
      if ! upgrade_termux_packages; then
        fail "$(m crypto_fail)"
        return 1
      fi
    fi
    # A full upgrade may already have repaired an installed package.
    if ! crypto_ready "$system_py"; then
      if ! run "$(m crypto_pkg)" pkg install -y python-cryptography; then
        fail "$(m crypto_fail)"
        return 1
      fi
    fi
  fi
  if ! crypto_ready "$system_py"; then
    fail "$(m crypto_fail)"
    return 1
  fi
  # venv without --clear preserves existing dependencies and local data.
  if ! run "$(m crypto_venv)" "$system_py" -m venv --system-site-packages "$DIR/venv" ||
     ! crypto_ready "$py"; then
    fail "$(m crypto_fail)"
    return 1
  fi
  ok "$(m crypto_ok)"
}

check_crypto_before_start() {
  if crypto_required && ! crypto_ready "$DIR/venv/bin/python"; then
    fail "$(m crypto_fail)"
    return 1
  fi
  return 0
}

install_python_deps() {
  local py="$DIR/venv/bin/python" required
  ensure_termux_crypto || return 1
  if [ -f "$DIR/tools/install_dependencies.py" ]; then
    run "$(m deps_run)" "$py" "$DIR/tools/install_dependencies.py" --termux || return 1
    check_crypto_before_start
    return $?
  fi
  if run "$(m deps_run)" "$py" -m pip install -r "$DIR/requirements.txt"; then
    check_crypto_before_start
    return $?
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
  check_crypto_before_start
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

# ---------- arrancar y actualizar ----------

start_foreground() {
  need_installed || return 1
  guard_stopped || return 1
  release_current || return 1
  check_crypto_before_start || return 1
  local session
  session=$(env_get SESSION_STRING)
  valid_session "$session" || { warn "$(m no_session)"; return 1; }
  echo
  info "$(m fg_info)"
  int_stay
  local rc=0
  (cd "$DIR" && "$DIR/venv/bin/python" -m kitdev) || rc=$?
  int_exit
  echo
  info "$(m stopped)"
  return "$rc"
}

# Match the exact session and installation. Never attach to or kill a foreign session.
tmux_exists() {
  command -v tmux >/dev/null 2>&1 && tmux has-session -t '=kitdev' 2>/dev/null
}

tmux_owned() {
  local root record path session pane
  TMUX_OWNED_SESSION= TMUX_OWNED_PANE=
  root=$(cd "$DIR" && pwd -P) || return 1
  # Session selectors (e.g. =kitdev) are not pane selectors.
  # Resolve stable tmux object IDs from the exact named session and verify
  # that it consists of one pane belonging to this installation.
  record=$(tmux list-panes -s -t '=kitdev' -F $'#{session_id}\t#{pane_id}\t#{pane_current_path}' 2>/dev/null) ||
    { warn "$(m cli_foreign_session)"; return 1; }
  [[ "$record" != *$'\n'* ]] || { warn "$(m cli_foreign_session)"; return 1; }
  IFS=$'\t' read -r session pane path <<<"$record"
  if [[ ! "$session" =~ ^\$[0-9]+$ || ! "$pane" =~ ^%[0-9]+$ || "$path" != "$root" ]]; then
    warn "$(m cli_foreign_session)"
    return 1
  fi
  TMUX_OWNED_SESSION=$session
  TMUX_OWNED_PANE=$pane
}

# Probe the existing kernel lock without removing or replacing its inode.
runtime_idle() {
  local py
  py=$(command -v python3 || command -v python) || return 1
  "$py" -I - "$DIR/.kitdev-runtime.lock" <<'KITDEV_LOCK_PY'
import fcntl, os, stat, sys
try:
    fd = os.open(sys.argv[1], os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
except FileNotFoundError:
    sys.exit(0)
except OSError:
    sys.exit(1)
try:
    if not stat.S_ISREG(os.fstat(fd).st_mode):
        sys.exit(1)
    fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
except OSError:
    sys.exit(1)
finally:
    os.close(fd)
KITDEV_LOCK_PY
}

guard_stopped() {
  if tmux_exists; then warn "$(m cli_guard)"; return 1; fi
  runtime_idle || { warn "$(m cli_lock_busy)"; return 1; }
}

start_background() {
  need_installed || return 1
  if tmux_exists; then
    tmux_owned || return 1
    info "$(m cli_running)"
    return 0
  fi
  guard_stopped || return 1
  release_current || return 1
  check_crypto_before_start || return 1
  local session root
  session=$(env_get SESSION_STRING)
  valid_session "$session" || { warn "$(m no_session)"; return 1; }
  if ! command -v tmux >/dev/null 2>&1; then
    warn "$(m no_tmux)"
    return 1
  fi
  if command -v termux-wake-lock >/dev/null 2>&1; then
    termux-wake-lock && ok "$(m wakelock)"
  fi
  root=$(cd "$DIR" && pwd -P) || return 1
  # Multiple command arguments run directly, without interpolating paths into a shell.
  tmux new-session -d -s kitdev -c "$root" "$root/venv/bin/python" -m kitdev ||
    { warn "$(m cli_launch_fail)"; return 1; }
  # tmux may return before the new pane has published its working directory.
  # Do not report a successful launch until the normal ownership check passes.
  # This is a bounded, read-only wait; never attach to or kill an unverified pane.
  local attempt
  for ((attempt=0; attempt<20; attempt++)); do
    if tmux_owned >/dev/null 2>&1; then break; fi
    sleep 0.1
  done
  if ((attempt == 20)); then
    warn "$(m cli_launch_fail)"
    return 1
  fi
  ok "$(m bg_ok)"
  info "$(m bg_i1)"
  info "$(m bg_i3)"
  if [ "${1:-}" != direct ] && confirm "$(m bg_view)" n; then attach_background; fi
  return 0
}

attach_background() {
  tmux_exists || { info "$(m cli_no_session)"; return 1; }
  tmux_owned || return 1
  tmux attach -t "$TMUX_OWNED_SESSION"
}

stop_background() {
  need_installed || return 1
  if ! tmux_exists; then
    runtime_idle || { warn "$(m cli_lock_busy)"; return 1; }
    info "$(m cli_no_session)"
    return 0
  fi
  tmux_owned || return 1
  local owned_session="$TMUX_OWNED_SESSION" owned_pane="$TMUX_OWNED_PANE" i
  # Signal the validated pane ID, not a session name. Older menus can
  # leave a shell behind; remove that same session only once the lock is idle.
  if ! tmux send-keys -t "$owned_pane" C-c; then
    if ! tmux has-session -t "$owned_session" 2>/dev/null && runtime_idle; then
      ok "$(m cli_stopped)"
      return 0
    fi
    return 1
  fi
  for ((i=0; i<20; i++)); do
    if runtime_idle; then
      if tmux has-session -t "$owned_session" 2>/dev/null; then
        if ! tmux_owned; then
          # A direct-exec pane can disappear immediately after releasing the lock.
          if ! tmux has-session -t "$owned_session" 2>/dev/null; then
            ok "$(m cli_stopped)"
            return 0
          fi
          return 1
        fi
        if [ "$TMUX_OWNED_SESSION" != "$owned_session" ] || [ "$TMUX_OWNED_PANE" != "$owned_pane" ]; then
          warn "$(m cli_foreign_session)"
          return 1
        fi
        if ! tmux kill-session -t "$owned_session"; then
          tmux has-session -t "$owned_session" 2>/dev/null && return 1
        fi
      fi
      ok "$(m cli_stopped)"
      return 0
    fi
    sleep 0.5
  done
  warn "$(m cli_stop_wait)"
  return 1
}

restart_background() {
  need_installed || return 1
  release_current || return 1
  check_crypto_before_start || return 1
  valid_session "$(env_get SESSION_STRING)" || { warn "$(m no_session)"; return 1; }
  stop_background && start_background direct
}

status_cmd() {
  need_installed || return 1
  info "$(m branch_current "$(current_branch)")"
  info "$(git -C "$DIR" log -1 --format='%h · %cs' 2>/dev/null)"
  if tmux_exists; then
    tmux_owned || return 1
    ok "$(m cli_running)"
    return 0
  fi
  runtime_idle || { warn "$(m cli_lock_busy)"; return 1; }
  info "$(m cli_status_off)"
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
    refresh_launcher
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
  refresh_launcher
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
  if tmux_exists; then warn "$(m branch_running)"; return 1; fi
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
  refresh_launcher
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
    warn "$(m nano_w)"
  fi
}

finish_menu() {
  menu "$(m fin_title)" "$(m fin_start)" "$(m fin_bg)" "$(m fin_exit)"
  case $CHOICE in
    1) start_foreground ;;
    2) start_background ;;
  esac
}

# The short command is the verified installer itself, outside the checkout.
# Never dispatch to an unverified mutable file or overwrite a foreign command.
install_launcher() (
  need_installed || return 1
  local root prefix bin target me sha marker tmp source
  sha=$(git --no-replace-objects -C "$DIR" rev-parse --verify HEAD) || return 1
  release_current || return 1
  [ "$(git --no-replace-objects -C "$DIR" rev-parse --verify HEAD)" = "$sha" ] || return 1
  root=$(cd "$DIR" && pwd -P) || return 1
  prefix=${PREFIX:-/data/data/com.termux/files/usr}
  bin="$prefix/bin"
  target="$bin/kitdev"
  me=$(command -v bash) || return 1
  [[ "$me" = /* && "$me" != *[[:space:]]* && -d "$bin" ]] || { warn "$(m cli_launcher_fail)"; return 1; }
  # A custom installation is bound permanently to this launcher.
  printf -v marker '# KITDEV_TERMUX_ROOT=%q' "$root"
  if [ -e "$target" ] || [ -L "$target" ]; then
    if [ -L "$target" ] || [ ! -f "$target" ] ||
       ! grep -Fxq "$marker" "$target" ||
       ! grep -Fxq '# KITDEV_TERMUX_MANAGED_V1' "$target"; then
      warn "$(m cli_launcher_foreign)"
      return 1
    fi
  fi
  source=$(git --no-replace-objects -C "$DIR" show "$sha:install-termux.sh") ||
    { warn "$(m cli_launcher_old)"; return 1; }
  grep -Fxq '# KITDEV_TERMUX_CLI_V1' <<<"$source" || { warn "$(m cli_launcher_old)"; return 1; }
  umask 077
  tmp=$(mktemp "$bin/.kitdev-launcher.XXXXXX") || return 1
  trap 'rm -f -- "$tmp"' EXIT
  {
    printf '#!%s\n# KITDEV_TERMUX_MANAGED_V1\n%s\n' "$me" "$marker"
    printf 'export KITDEV_DIR=%q\n' "$root"
    printf '%s\n' "$source"
  } >"$tmp" && bash -n "$tmp" && chmod 700 "$tmp" && mv -f -- "$tmp" "$target" ||
    { warn "$(m cli_launcher_fail)"; return 1; }
  ok "$(m cli_launcher_ok "$target")"
)

refresh_launcher() {
  # Switching back to a pre-CLI signed release retains the last trusted launcher.
  if git --no-replace-objects -C "$DIR" show HEAD:install-termux.sh 2>/dev/null |
     grep -Fxq '# KITDEV_TERMUX_CLI_V1'; then
    install_launcher || warn "$(m cli_launcher_fail)"
  fi
  return 0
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
  ok "$(m sys_ok "$(uname -m)${TERMUX_VERSION:+, Termux $TERMUX_VERSION}")"
  info "$(m dir_info "$DIR")"
  if [ -d "$DIR/.git" ]; then
    guard_stopped || return 1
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
  refresh_launcher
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
    printf '  %s10)%s %s\n' "$C_CYAN" "$C_RESET" "$(m cli_menu_run)"
    printf '  %s11)%s %s\n' "$C_CYAN" "$C_RESET" "$(m cli_menu_state)"
    printf '  %s12)%s %s\n' "$C_CYAN" "$C_RESET" "$(m cli_menu_launcher)"
    printf '  %s13)%s %s\n' "$C_CYAN" "$C_RESET" "$(m data_mode)"
    printf '  %s0)%s %s\n' "$C_CYAN" "$C_RESET" "$(m mm_0)"
    ask "$(m choose_plain)" ""
    choice=$REPLY
    case $choice in
      1) full_install ;;
      2) need_installed && generate_session ;;
      3) need_installed && configure_all ;;
      4) update_kitdev ;;
      5) start_foreground ;;
      6) start_background ;;
      7) edit_env ;;
      8) need_installed && install_quote_api ;;
      9) branch_menu ;;
      10) menu "$(m cli_menu_run)" "stop" "restart"; case "$CHOICE" in 1) stop_background ;; 2) restart_background ;; esac ;;
      11) menu "$(m cli_menu_state)" "status" "logs"; case "$CHOICE" in 1) status_cmd ;; 2) attach_background ;; esac ;;
      12) install_launcher ;;
      13) need_installed && configure_backup_key --mode ;;
      0) echo; info "$(m bye)"; return 0 ;;
      *) warn "$(m main_warn)" ;;
    esac
  done
}

# ---------- arranque ----------

usage() {
  local k
  for k in cli_help cli_help_menu cli_help_start cli_help_run cli_help_state cli_help_update cli_help_config cli_help_recovery cli_help_launcher; do
    printf '%s\n' "$(m "$k")"
  done
}

quiet_language() {
  case "${KITDEV_LANG:-${LC_ALL:-${LC_MESSAGES:-${LANG:-es}}}}" in
    en*) L=en ;; pt*) L=pt ;; *) L=es ;;
  esac
}

cmd="${1:-menu}"
case "$cmd" in -h|--help|help) quiet_language; usage; exit 0 ;; esac
: >"$LOG" 2>/dev/null || LOG="${TMPDIR:-/tmp}/kitdev-install.log"
quiet_language
if ! is_termux && [ -z "${KITDEV_ANY_OS:-}" ]; then
  fail "$(m not_termux)"
  info "$(m not_termux_i)"
  exit 1
fi
case "$cmd" in
  menu)
    if [ ! -t 0 ]; then fail "$(m no_keyboard)"; exit 1; fi
    pick_language; banner; main_menu ;;
  install) full_install ;;
  launcher) install_launcher ;;
  start) start_foreground ;;
  bg) start_background direct ;;
  stop) stop_background ;;
  restart) restart_background ;;
  status) status_cmd ;;
  logs|attach) attach_background ;;
  update) update_kitdev ;;
  branch) branch_menu "${2:-}" ;;
  session) need_installed && generate_session ;;
  config) need_installed && configure_all ;;
  backup-key) need_installed && configure_backup_key ;;
  backup-mode) need_installed && configure_backup_key --mode ;;
  backup-recover) need_installed && configure_backup_key --recover "${2:-}" ;;
  backup-show-key) need_installed && configure_backup_key --show-key ;;
  env) edit_env ;;
  quote) need_installed && install_quote_api ;;
  *) warn "$(m cli_unknown "$cmd")"; usage; exit 2 ;;
esac

