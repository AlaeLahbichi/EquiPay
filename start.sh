#!/bin/bash
# Lance toute la plateforme EquiPay en local :
#   MLflow (:5000) → API + modèles (:8000) → n8n KB-Flow (:5678, + tunnel ngrok pour Telegram)
#   → runner GitHub (si installé) → app sur le téléphone branché en USB (Android ou iPhone),
#     reconstruite et réinstallée seulement si le code a changé depuis la dernière installation.
#
#   ./start.sh            tout : serveurs + n8n + app sur le téléphone
#   ./start.sh serveurs   serveurs + n8n, sans toucher au téléphone
#   ./start.sh app        met à jour (si besoin) et ouvre l'app sur le téléphone
#   ./start.sh kbflow     déclenche tout de suite le flux KB-Flow (l'API et n8n doivent tourner)
#   --force               (avec app ou sans argument) réinstalle l'app même si elle est à jour
cd "$(dirname "$0")"
ROOT=$PWD
IPHONE=00008130-000A61880CE2001C
IOS_APP=com.emsi.mobileApp
ANDROID_APP=com.emsi.mobile_app
RUNNER_DIR="$HOME/actions-runner"
STAMPS=mobile/build/.equipay_install   # empreinte du code installé, par téléphone
export PATH="$HOME/Library/Android/sdk/platform-tools:$PATH"
mkdir -p backend/logs ml/logs

FORCE=0; MODE=""
for a in "$@"; do
  if [ "$a" = "--force" ]; then FORCE=1; else MODE=$a; fi
done

ok()   { echo "✓ $*"; }
info() { echo "→ $*"; }
fail() { echo "✗ $*"; exit 1; }

ecoute() { lsof -nP -iTCP:"$1" -sTCP:LISTEN >/dev/null 2>&1; }

attendre() {  # attendre <port> <nom> <secondes> <log>
  for _ in $(seq 1 "$3"); do
    ecoute "$1" && { ok "$2 prêt (port $1)"; return 0; }
    sleep 1
  done
  fail "$2 ne démarre pas, voir $4"
}

docker_pret() {
  docker info >/dev/null 2>&1 && return 0
  info "Démarrage de Docker Desktop…"
  open -a Docker
  for _ in $(seq 1 90); do docker info >/dev/null 2>&1 && return 0; sleep 2; done
  fail "Docker ne répond pas"
}

# Un autre projet (conteneur Docker) occupe le port : proposer de l'arrêter.
liberer() {  # liberer <port> <nom>
  ecoute "$1" || return 0
  local ctn
  ctn=$(docker ps --filter "publish=$1" --format '{{.Names}}' 2>/dev/null | head -1)
  [ -z "$ctn" ] && return 0   # pas un conteneur : c'est notre propre service
  echo "⚠ Le port $1 ($2) est pris par le conteneur « $ctn » d'un autre projet."
  read -r -p "  L'arrêter pour lancer EquiPay ? [o/N] " rep
  [[ "$rep" =~ ^[oOyY]$ ]] || fail "port $1 occupé, EquiPay ne peut pas démarrer"
  docker stop "$ctn" >/dev/null && ok "$ctn arrêté (docker start $ctn pour le relancer)"
  sleep 1
}

lancer_mlflow() {
  liberer 5000 MLflow
  if ecoute 5000; then ok "MLflow déjà lancé"; return; fi
  nohup ml/mlflow_server.sh >ml/logs/mlflow.log 2>&1 &
  attendre 5000 MLflow 120 ml/logs/mlflow.log
}

lancer_api() {
  liberer 8000 API
  if ecoute 8000; then ok "API déjà lancée"; return; fi
  info "Chargement de l'API et des modèles (chatbot, scanner, description)…"
  nohup backend/run.sh >backend/logs/api.log 2>&1 &
  attendre 8000 API 300 backend/logs/api.log
  curl -s --max-time 10 http://127.0.0.1:8000/health | python3 -c '
import json, sys
h = json.load(sys.stdin)
for k in ("assistant", "receipts", "describe"):
    m = h.get(k, {})
    print(("  ✓ " if m.get("ready") else "  ✗ ") + k + " " + str(m.get("version") or m.get("error") or ""))
' 2>/dev/null || echo "  (état des modèles : http://127.0.0.1:8000/health)"
}

# n8n a besoin d'une adresse HTTPS publique pour recevoir les clics Telegram :
# si automation/n8n/.env n'en donne pas, on ouvre un tunnel ngrok vers :5678.
url_publique() {
  local url
  url=$(grep -E '^N8N_WEBHOOK_URL=' automation/n8n/.env | cut -d= -f2-)
  if [[ "$url" == https://* ]]; then echo "$url"; return; fi
  command -v ngrok >/dev/null || return 0
  if ! curl -s --max-time 2 http://127.0.0.1:4040/api/tunnels >/dev/null; then
    nohup ngrok http 5678 --log stdout >backend/logs/ngrok.log 2>&1 &
    sleep 3
  fi
  curl -s --max-time 5 http://127.0.0.1:4040/api/tunnels | python3 -c '
import json, sys
t = [x["public_url"] for x in json.load(sys.stdin).get("tunnels", []) if x["public_url"].startswith("https")]
print(t[0] + "/" if t else "")' 2>/dev/null
}

lancer_n8n() {
  docker_pret
  local url
  url=$(url_publique)
  cd automation/n8n || fail "dossier automation/n8n introuvable"
  if [ -n "$url" ]; then export N8N_WEBHOOK_URL="$url"; fi
  docker compose up -d >/dev/null 2>&1 || fail "n8n ne démarre pas (cd automation/n8n && docker compose logs)"
  cd "$ROOT"
  attendre 5678 n8n 60 "cd automation/n8n && docker compose logs"
  if [ -n "$url" ]; then ok "Webhooks Telegram via $url"
  else echo "  ⚠ pas d'URL HTTPS : les boutons Telegram ne fonctionneront pas (ngrok absent)"; fi
}

lancer_kbflow() {
  local cle
  cle=$(grep -E '^KB_FLOW_API_KEY=' backend/.env | cut -d= -f2-)
  [ -n "$cle" ] || fail "KB_FLOW_API_KEY manquant dans backend/.env"
  { ecoute 8000 && ecoute 5678; } || fail "lance d'abord ./start.sh serveurs"
  info "Déclenchement de KB-Flow…"
  curl -s --max-time 30 -X POST -H "X-KB-Flow-Key: $cle" http://127.0.0.1:8000/internal/kb-flow/run
  echo
}

# Empreinte de tout ce qui change l'app installée : code Dart, assets, dépendances,
# projets Android/iOS et configuration (env). Les fichiers régénérés par Flutter sont ignorés.
empreinte() {  # empreinte <fichier env>
  (
    cd mobile || exit 1
    find lib assets android ios pubspec.yaml pubspec.lock \
      \( -name build -o -name .gradle -o -name .kotlin -o -name .cxx -o -name Pods -o -name .symlinks \
         -o -name ephemeral -o -name xcuserdata -o -name .DS_Store -o -name Generated.xcconfig \
         -o -name flutter_export_environment.sh -o -name local.properties \) -prune -o -type f -print 2>/dev/null \
      | LC_ALL=C sort | tr '\n' '\0' | xargs -0 shasum
    shasum "$ROOT/$1" | cut -d' ' -f1
  ) | shasum | cut -c1-40
}

# a_jour <tel> <empreinte> <installée ? 0|1> : vrai si l'app installée correspond au code actuel
a_jour() {
  [ "$FORCE" = 1 ] && return 1
  [ "$3" = 1 ] || return 1
  [ "$(cat "$STAMPS/$1" 2>/dev/null)" = "$2" ]
}
noter() { mkdir -p "$STAMPS"; echo "$2" > "$STAMPS/$1"; }

# Android branché en USB : APK reconstruit et réinstallé seulement si le code a changé.
installer_android() {
  local serie=$1 ip env_tmp fp installee=0 apk=mobile/build/app/outputs/flutter-apk/app-release.apk
  ip=$(ipconfig getifaddr en0 || ipconfig getifaddr en1)
  env_tmp="mobile/build/.equipay_env_android.json"
  mkdir -p mobile/build
  # Android résout mal les noms .local : l'app appelle l'API par l'IP du Mac (même Wi-Fi)
  python3 - "$ip" "$env_tmp" <<'PY'
import json, sys
ip, out = sys.argv[1], sys.argv[2]
env = json.load(open("mobile/env.json"))
if ip:
    env["API_URL"] = f"http://{ip}:8000"
json.dump(env, open(out, "w"), sort_keys=True)
PY
  fp=$(empreinte "$env_tmp")
  [ -n "$(adb -s "$serie" shell pm path "$ANDROID_APP" 2>/dev/null)" ] && installee=1
  if a_jour "android-$serie" "$fp" "$installee"; then
    ok "App Android déjà à jour, pas de réinstallation"
  else
    info "Code modifié (ou app absente) : construction de l'APK (API : http://${ip:-Alaes-MacBook-Pro.local}:8000)…"
    (cd mobile && flutter build apk --release --dart-define-from-file="$ROOT/$env_tmp") || fail "échec de la construction de l'APK"
    adb -s "$serie" shell am force-stop "$ANDROID_APP" >/dev/null 2>&1
    info "Installation sur le téléphone ${serie}…"
    adb -s "$serie" install -r "$apk" || fail "installation refusée (débogage USB autorisé sur le téléphone ?)"
    noter "android-$serie" "$fp"
    ok "Nouvelle version installée sur Android"
  fi
  rm -f "$env_tmp"
  adb -s "$serie" shell monkey -p "$ANDROID_APP" -c android.intent.category.LAUNCHER 1 >/dev/null 2>&1
  ok "EquiPay ouverte sur le téléphone"
}

# iPhone branché : build release + installation seulement si le code a changé.
installer_iphone() {
  local fp installee=0
  fp=$(empreinte mobile/env.json)
  xcrun devicectl device info apps --device "$IPHONE" 2>/dev/null | grep -q "$IOS_APP" && installee=1
  if a_jour "ios-$IPHONE" "$fp" "$installee"; then
    ok "App iPhone déjà à jour, pas de réinstallation"
  else
    info "Code modifié (ou app absente) : construction de l'app iOS…"
    (cd mobile && flutter build ios --release --dart-define-from-file=env.json) || fail "échec de la construction iOS"
    info "Installation sur l'iPhone…"
    xcrun devicectl device install app --device "$IPHONE" mobile/build/ios/iphoneos/Runner.app >/dev/null \
      || fail "installation refusée (iPhone déverrouillé et en confiance ?)"
    noter "ios-$IPHONE" "$fp"
    ok "Nouvelle version installée sur l'iPhone"
  fi
  xcrun devicectl device process launch --device "$IPHONE" "$IOS_APP" >/dev/null 2>&1 \
    && ok "EquiPay ouverte sur l'iPhone" || echo "  (ouvre EquiPay à la main : iPhone verrouillé ?)"
}

installer_telephone() {
  local serie=""
  command -v adb >/dev/null && serie=$(adb devices | awk 'NR>1 && $2=="device" {print $1; exit}')
  if [ -n "$serie" ]; then installer_android "$serie"; return; fi
  if command -v adb >/dev/null && adb devices | awk 'NR>1' | grep -q unauthorized; then
    fail "téléphone Android détecté mais non autorisé : accepte le débogage USB sur l'écran"
  fi
  if xcrun devicectl list devices 2>/dev/null | grep "$IPHONE" | grep -qv unavailable; then
    installer_iphone; return
  fi
  echo "⚠ Aucun téléphone branché (Android : débogage USB activé ; iPhone : déverrouillé et en confiance)."
  echo "  Les serveurs tournent ; relance ./start.sh app une fois le téléphone branché."
}

# Runner GitHub (évaluation et déploiement KB-Flow), s'il est installé dans ~/actions-runner
lancer_runner() {
  [ -x "$RUNNER_DIR/run.sh" ] || { echo "· runner GitHub non installé (évaluation/déploiement KB-Flow inactifs)"; return; }
  if pgrep -f "Runner.Listener" >/dev/null; then ok "runner GitHub déjà lancé"; return; fi
  (cd "$RUNNER_DIR" && nohup ./run.sh >"$ROOT/backend/logs/runner.log" 2>&1 &)
  sleep 3
  pgrep -f "Runner.Listener" >/dev/null && ok "runner GitHub lancé" || echo "  ⚠ runner GitHub : voir backend/logs/runner.log"
}

case "$MODE" in
  app)    installer_telephone; exit 0 ;;
  kbflow) lancer_kbflow; exit 0 ;;
esac

lancer_mlflow
lancer_api
lancer_n8n
lancer_runner
echo
echo "  MLflow : http://127.0.0.1:5000"
echo "  API    : http://$(ipconfig getifaddr en0 || echo Alaes-MacBook-Pro.local):8000/docs"
echo "  n8n    : http://localhost:5678   (KB-Flow : chaque lundi 00:00, ou ./start.sh kbflow)"
echo "  Arrêt  : ./stop.sh"
echo
[ "$MODE" = "serveurs" ] && exit 0
installer_telephone
