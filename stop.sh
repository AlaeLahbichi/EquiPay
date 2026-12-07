#!/bin/bash
# Arrête tout EquiPay : API (:8000), MLflow (:5000), n8n (:5678), tunnel ngrok et flutter run.
# Ne touche pas aux conteneurs des autres projets qui utiliseraient les mêmes ports.
cd "$(dirname "$0")"
pkill -f "uvicorn app.main:app" 2>/dev/null && echo "✓ API arrêtée" || echo "· API déjà arrêtée"
pkill -f "mlflow server" 2>/dev/null && echo "✓ MLflow arrêté" || echo "· MLflow déjà arrêté"
if docker info >/dev/null 2>&1; then
  (cd automation/n8n && docker compose stop >/dev/null 2>&1) && echo "✓ n8n arrêté"
fi
pkill -f "ngrok http 5678" 2>/dev/null && echo "✓ tunnel ngrok fermé"
pkill -f "flutter_tools.snapshot run" 2>/dev/null && echo "✓ flutter run arrêté"
exit 0
