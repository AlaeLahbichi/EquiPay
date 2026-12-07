# KB-Flow : automatisation n8n

KB-Flow transforme les avis 👎 en propositions de connaissances EquiPay. Le workflow est visible dans n8n, et chaque proposition passe par une validation humaine avant d'ouvrir une pull request.

## Cycle complet

1. **Collecter** : n8n lit les avis 👎 `pending` ou `deferred` dans Supabase.
2. **Filtrer** : l'API réutilise le routeur du chatbot pour écarter les questions `off_topic`. Une question EquiPay qui ne correspond pas à un sujet connu reste candidate.
3. **Regrouper** : le backend regroupe les questions similaires. Les groupes de moins de trois avis sont reportés à la semaine suivante.
4. **Rédiger** : le modèle propose un sujet à partir de passages de la base. Les sorties invalides sont signalées pour revue. Rien n'est publié automatiquement.
5. **Valider** : n8n envoie la proposition sur Telegram avec **Valider**, **Modifier** et **Rejeter**. Le bouton Modifier permet de répondre au message avec une réponse corrigée.
6. **Créer une pull request** : la réponse validée est écrite dans un fichier YAML dédié à ce lot, puis une pull request est ouverte dans GitHub.
7. **Évaluer** : l'action GitHub `KB-Flow candidate evaluation` reconstruit un index temporaire et compare le score au score de référence v20. La pull request doit réussir cette vérification avant fusion.
8. **Déployer après fusion** : l'action `KB-Flow deploy approved knowledge base` reconstruit l'index actif sur le Mac runner, le remplace de façon transactionnelle puis demande à l'API de recharger son index sans redémarrer le modèle.

Les demandes hors sujet sont écartées. Les questions rares sont conservées. Une demande de fonction inexistante reste une candidate à examiner ; elle ne devient pas une affirmation inventée.

## Installer n8n localement

```sh
cd automation/n8n
cp .env.example .env
```

Remplace `N8N_ENCRYPTION_KEY` dans `.env` par une longue valeur aléatoire, puis lance :

```sh
docker compose up -d
```

Ouvre `http://localhost:5678`, crée le compte propriétaire n8n, puis importe les deux JSON de ce dossier. Le port local est lié à `127.0.0.1`.

Pour que Telegram puisse livrer les clics et réponses au trigger n8n, l'instance doit aussi être accessible à Telegram via une URL HTTPS publique. Renseigne cette URL dans `N8N_WEBHOOK_URL` et configure un reverse proxy/TLS ou utilise une instance hébergée. En local, le déclenchement depuis le backend fonctionne avec `http://localhost:5678/webhook/kb-flow-weekly`, mais les callbacks Telegram ne fonctionneront pas sans adresse publique HTTPS.

## Configuration n8n

Crée ces credentials sous les noms utilisés par les workflows :

| Nom | Type | Configuration |
|---|---|---|
| `EquiPay KB-Flow API` | Header Auth | `X-KB-Flow-Key: <même clé que KB_FLOW_API_KEY>` |
| `EquiPay KB-Flow Trigger` | Header Auth | `X-KB-Flow-Trigger: <même clé>` |
| `EquiPay Supabase Admin` | Header Auth | `apikey: <SUPABASE_SECRET_KEY>` (clé `sb_secret_…` : pas de `Authorization: Bearer`, elle n'est pas un JWT) |
| `EquiPay GitHub` | Header Auth | `Authorization: Bearer <GitHub token>` |
| `EquiPay KB-Flow Telegram` | Telegram API | Token du bot BotFather |

Remplace dans les workflows :

- `<PROJET>` par le sous-domaine de ton projet Supabase ;
- `<OWNER>` et `<REPO>` par le propriétaire et le dépôt GitHub ;
- `<TELEGRAM_CHAT_ID>` par le chat privé où recevoir les brouillons ;
- `<TELEGRAM_ADMIN_USER_ID>` par ton identifiant Telegram numérique.

Le nœud Telegram Trigger filtre sur cet identifiant pour que seul le responsable puisse valider ou rejeter les propositions. Utilise un token GitHub ayant accès en écriture aux contenus et pull requests du dépôt. La clé Supabase secrète reste uniquement dans la credential n8n, jamais dans le mobile.

Dans `backend/.env`, configure :

```dotenv
KB_FLOW_API_KEY=<valeur longue et aléatoire>
KB_FLOW_N8N_WEBHOOK_URL=http://localhost:5678/webhook/kb-flow-weekly
```

L'API écoute sur le Mac hôte ; le conteneur n8n la joint à `http://host.docker.internal:8000`. Si l'API tourne ailleurs, adapte l'URL du nœud `Filtrer, regrouper et rédiger`.

## Configurer l'évaluation et le déploiement GitHub

Enregistre un runner GitHub **self-hosted macOS** nommé ou étiqueté `equipay-ml` (l'étiquette doit correspondre exactement à `equipay-ml` dans les workflows). Il doit avoir accès aux poids du modèle et au backend EquiPay en fonctionnement.

Configure ces variables de dépôt GitHub :

| Variable | Valeur |
|---|---|
| `KB_FLOW_PYTHON` | Chemin absolu vers Python avec les dépendances ML du projet |
| `EQUIPAY_MODEL_DIR` | Chemin absolu vers le modèle MLX actif, par exemple `.../model/equipay-assistant/mlx_model` |
| `EQUIPAY_RETRIEVER_DIR` | Chemin absolu vers `model/equipay-assistant/retriever` |
| `EQUIPAY_ROUTER_DIR` | Chemin absolu vers `model/equipay-assistant/router` |
| `EQUIPAY_ACTIVE_ASSISTANT_DIR` | Chemin absolu vers `model/equipay-assistant` servi par l'API |
| `KB_FLOW_BACKEND_URL` | URL du backend depuis le runner, souvent `http://127.0.0.1:8000` |

Ajoute le secret GitHub `KB_FLOW_API_KEY` avec la même valeur que dans `backend/.env`.

Dans la protection de la branche `main`, rends obligatoire le contrôle **KB-Flow candidate evaluation / evaluate**. Il s'exécute sur le code de confiance de `main` et ne copie que les fichiers YAML générés depuis la branche candidate. Une fusion réussie déclenche ensuite le déploiement de l'index sur le Mac runner et le rechargement de l'API.

## Routes internes du backend

- `POST /internal/kb-flow/prepare` : classe, regroupe et rédige les propositions d'un lot.
- `POST /internal/kb-flow/classify` : classe une seule question.
- `POST /internal/kb-flow/group` : regroupe une liste de questions.
- `POST /internal/kb-flow/draft` : génère un brouillon pour un groupe.
- `POST /internal/kb-flow/run` : démarre le workflow hebdomadaire à la demande.
- `POST /internal/kb-flow/reload` : recharge l'index actif après déploiement.

Toutes ces routes exigent `X-KB-Flow-Key`; elles répondent 401 si la clé n'est pas configurée ou incorrecte.

## États de traitement

Les avis sont suivis dans `chat_feedback.kb_flow_status`; chaque proposition est conservée dans `kb_flow_batches`. Ces tables n'ont pas de politique RLS pour les utilisateurs de l'app : seul n8n avec la clé de service Supabase peut lire et modifier ces données.

Les valeurs principales sont `pending`, `deferred`, `out_of_scope`, `candidate`, `needs_review`, `approved`, `rejected`, `pr_open` et `integrated`. Les votes anonymes ne sont actuellement pas écrits dans `chat_feedback` : la table impose un utilisateur connecté.

Le workflow ajoute des sujets à la base RAG et reconstruit son index. Il n'entraîne pas automatiquement les poids du modèle Qwen : le réentraînement LoRA mensuel évoqué dans le rapport reste un chantier distinct, car il nécessite plusieurs heures de calcul et une étape séparée d'évaluation/promotion du modèle.
