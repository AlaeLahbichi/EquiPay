"""Configuration lue depuis backend/.env."""

import os
from pathlib import Path

from dotenv import load_dotenv

load_dotenv(Path(__file__).resolve().parents[1] / ".env")

SUPABASE_URL = os.environ["SUPABASE_URL"]
SUPABASE_PUBLISHABLE_KEY = os.environ["SUPABASE_PUBLISHABLE_KEY"]
SUPABASE_JWKS_URL = os.environ["SUPABASE_JWKS_URL"]

# Serveur MLflow : utilisé seulement pour journaliser les essais d'organisation du trajet
MLFLOW_TRACKING_URI = os.environ.get("MLFLOW_TRACKING_URI", "http://127.0.0.1:5000")

# Assistant : fichiers dans model/equipay-assistant/ (construits par ml/scripts/, sans MLflow)
#   mlx_model/  modèle de langue affiné (MLX 4 bits)   kb/  base de connaissances du RAG
#   retriever/  embeddings affinés                     router/  classifieur hors sujet / support / sujet
ASSISTANT_DIR = os.environ.get("ASSISTANT_DIR", str(Path(__file__).resolve().parents[2] / "model" / "equipay-assistant"))
ASSISTANT_MODEL_DIR = os.environ.get("ASSISTANT_MODEL_DIR", str(Path(ASSISTANT_DIR) / "mlx_model"))
ASSISTANT_MODEL_VERSION = os.environ.get("ASSISTANT_MODEL_VERSION", "equipay-assistant v20 (RAG)")
ASSISTANT_MAX_TOKENS = int(os.environ.get("ASSISTANT_MAX_TOKENS", "200"))
# Temps d'attente maximal dans la file avant de répondre « assistant occupé » (secondes)
ASSISTANT_QUEUE_TIMEOUT = float(os.environ.get("ASSISTANT_QUEUE_TIMEOUT", "30"))
SUPPORT_CONTACT = os.environ.get("SUPPORT_CONTACT", "support@equipay.app")
# Avis 👍 / 👎 sur les réponses (aussi enregistrés dans Supabase pour un utilisateur connecté)
FEEDBACK_LOG = os.environ.get("FEEDBACK_LOG", str(Path(__file__).resolve().parents[1] / "logs" / "chat_feedback.jsonl"))

# Déclenchement interne de KB-Flow depuis n8n. Laisser vide désactive les routes internes.
KB_FLOW_API_KEY = os.environ.get("KB_FLOW_API_KEY", "")
KB_FLOW_N8N_WEBHOOK_URL = os.environ.get("KB_FLOW_N8N_WEBHOOK_URL", "")

# Scanner de reçus : modèle v2 fusionné, enregistré dans model/equipay-receipt-scanner/model
RECEIPT_MODEL_DIR = os.environ.get(
    "RECEIPT_MODEL_DIR", str(Path(__file__).resolve().parents[2] / "model" / "equipay-receipt-scanner" / "model")
)
RECEIPT_MODEL_VERSION = os.environ.get("RECEIPT_MODEL_VERSION", "equipay-receipt v2")
# Moteur du scanner : « mlx » (modèle quantifié, moins de mémoire) ou « torch » (bf16, la référence gardée en stock).
# Si le modèle MLX ne se charge pas, le scanner revient sur PyTorch.
RECEIPT_ENGINE = os.environ.get("RECEIPT_ENGINE", "mlx")
RECEIPT_MLX_MODEL_DIR = os.environ.get(
    "RECEIPT_MLX_MODEL_DIR",
    str(Path(__file__).resolve().parents[2] / "model" / "equipay-receipt-scanner" / "mlx_model_4bit"),
)

# Décrire la dépense : modèle equipay-describe converti en MLX 4 bits, dans model/equipay-describe/mlx_model
DESCRIBE_MODEL_DIR = os.environ.get(
    "DESCRIBE_MODEL_DIR", str(Path(__file__).resolve().parents[2] / "model" / "equipay-describe" / "mlx_model")
)
DESCRIBE_MODEL_VERSION = os.environ.get("DESCRIBE_MODEL_VERSION", "equipay-describe v1")

# Organisation du trajet : temps de trajet OSRM (gratuit) et texte par Qwen3-4B (MLX 4 bits, cache Hugging Face)
OSRM_URL = os.environ.get("OSRM_URL", "https://routing.openstreetmap.de")
TRIP_MODEL = os.environ.get("TRIP_MODEL", "mlx-community/Qwen3-4B-Instruct-2507-4bit")
TRIP_EXPERIMENT = os.environ.get("TRIP_EXPERIMENT", "Equipay-trips")
