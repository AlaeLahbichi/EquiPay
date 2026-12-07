# EquiPay — base de connaissances de l'assistant (v3, novembre 2026)

Référence des faits utilisés pour écrire le jeu de données `data/source/` et découpée en passages
pour le RAG (`ml/scripts/build_kb.py`). Elle décrit l'application telle qu'elle existe
(version 1.0.0), vérifiée dans le code de l'app (`mobile/lib`) et les migrations Supabase.

EquiPay est une application mobile (iPhone et Android) pour gérer et partager les dépenses
d'un groupe : voyage, sortie, dépenses du quotidien ou crédit. Elle calcule qui doit combien
à qui, aide à organiser les voyages et à gérer son budget personnel. Créée par Alae Lahbichi
dans le cadre d'un projet à l'EMSI (école d'ingénieurs au Maroc).

## Navigation (barre du bas)
- **EquiPay** : accueil, tes activités en cours (logo, nom), compteur « N/limite en cours ».
  Bouton rond orange « + » : « Créer une activité » ou « Rejoindre une activité ».
  « Sélectionner » : choisir plusieurs activités pour les archiver, supprimer ou quitter.
  Déconnecté : « Connecte-toi pour commencer ».
- **Demandes** : demandes pour rejoindre des activités, « Reçues » (Accepter / Refuser) et
  « Envoyées » (En attente / Acceptée / Refusée / Annulée, bouton Annuler). Compteur rouge.
- **Budget** : budget personnel (remplace l'ancien onglet Free Card).
- **Profil** : compte, Mon offre, Activités archivées, Préférences, Extra, bulle « Support ».

## Compte et démarrage
- Connexion : « Continuer avec Google » ou « Continuer avec un email » (Connexion /
  Inscription). Inscription : prénom, nom, email, mot de passe (6 caractères minimum). Un lien
  de confirmation est envoyé par mail (« Vérifie ta boîte mail ») ; sans confirmation :
  « Confirme d'abord ton email ». Pas de connexion Apple.
- Questions de bienvenue (moins d'une minute) : nom, pseudo (@pseudo, 3 à 30 caractères :
  minuscules, chiffres, « _ », unique), devise et pays (devise proposée par défaut à la création
  d'une activité), usages (voyages, sorties, colocation, couple, prêts, événements), comment tu
  as connu EquiPay. Puis choix de l'offre.
- Profil : photo (galerie ou appareil photo, silhouette grise par défaut), « Modifier mes
  informations » (nom, pseudo, email à confirmer), « Se déconnecter », « Supprimer mon compte »
  (supprime le profil, les activités créées pour tous et les dépenses, irréversible).
- Préférences : Langue (français, anglais, allemand, espagnol, arabe de droite à gauche), Mode
  sombre (suit le téléphone par défaut), Notifications.
- Pas de « mot de passe oublié » ni de changement de mot de passe dans l'app → support.

## Offres (prix en dirhams, sans engagement)
- Gratuit (0 DH) : 3 activités en cours, 5 scans de tickets, 10 dépenses en une phrase,
  2 trajets organisés par mois ; pas de graphiques ni d'Insights ; historique du budget 3 mois.
- Plus (19 DH/mois) : 10 activités en cours, 30 scans, 60 phrases, 10 trajets ; graphiques,
  Insights, budgets par catégorie, objectifs d'épargne, historique complet.
- Pro (39 DH/mois) : activités illimitées, 100 scans, 200 phrases, 40 trajets.
- Premium (69 DH/mois) : tout illimité.
- Annuel = 10 mois (2 mois offerts). Profil > Mon offre : changer, voir « Ta consommation »,
  « Résilier l'abonnement » (retour au Gratuit, données conservées). Mode démonstration :
  aucun paiement demandé pour l'instant (App Store / Google Play à la publication).
- Activités en cours = activités créées et non archivées. Quotas IA remis à zéro chaque mois.
- L'assistant d'aide est illimité dans toutes les offres, même sans compte.

## Activités
- Types : Voyage, Sortie, Quotidien, Crédit (choisi à la création, non modifiable).
- Création : nom, devise (12 : EUR, MAD, USD, GBP, CHF, CAD, TRY, AED, SAR, TND, DZD, JPY),
  type, logo optionnel. Devise verrouillée dès qu'il y a des dépenses.
- Détail : total des dépenses, Programme (Voyage et Sortie), dépenses, membres (payé, solde,
  tri Par défaut / A → Z / Solde ↑ / Solde ↓), photos. Menu ⋮ : Modifier, Résumé, Graphique des
  dépenses, Insights, Archiver / Désarchiver, Quitter l'activité ou Supprimer.
- Photos de l'activité : tous les participants, spectateurs compris, ajoutent (plusieurs depuis
  la galerie) et suppriment les photos (voyage, devis, souvenirs).
- Archiver : pour soi seulement (les autres la voient toujours), rangée dans Profil >
  Activités archivées, ne compte plus dans les activités en cours ; Désarchiver pour la remettre.
- Quitter : impossible si on a des dépenses dedans (archiver plutôt) ; le créateur ne quitte pas.
- Supprimer : créateur seulement, pour tous les participants, avec dépenses et photos,
  irréversible.
- Pas dans l'app : description ou dates de l'activité, recherche d'activités, régénérer le
  code, invitation par email ou par pseudo → support.

## Rôles
- Owner (créateur) : code, demandes, rôles, retrait, titre / photo / devise, appliquer le
  programme proposé par l'IA, supprimer l'activité. Rôle unique, non transférable.
- Membre : voit tout, ajoute des dépenses, modifie / supprime les siennes, ajoute au programme,
  vote, photos.
- Spectateur : lecture seule pour les dépenses et le programme (ni payeur ni participant, ne
  vote pas), peut partager des photos. Retrait impossible si le membre a des dépenses : le
  passer en spectateur.

## Rejoindre
- « + » → « Rejoindre une activité » → code de 8 caractères (ex. FN3V-HM7S ; tiret
  facultatif ; pas de 0, O, 1, I, L) → « Envoyer la demande ». Le créateur accepte dans
  Demandes ou depuis la notification ; on rejoint comme membre.

## Dépenses
- « Ajouter une dépense » : Saisie manuelle, Scanner un reçu (IA), Décrire la dépense (IA).
- Champs : nom, montant (> 0, 2 décimales), devise, taux de change automatique du jour (saisie
  à la main possible), date (aujourd'hui par défaut), payeur, participants avec Parts égales ou
  pourcentages (total 100 %), « Plus de détails » : description, pays, ville. 1 photo du reçu
  maximum, ajoutée par le créateur de la dépense.
- Détail : montant et conversion, date, payé par, ajouté par, répartition, photo.
- Seul le créateur modifie ou supprime sa dépense ; les soldes sont recalculés ; définitif.
- Hors ligne : la dépense est gardée sur le téléphone (« En attente d'envoi ») et envoyée au
  retour du réseau ; la photo s'ajoute ensuite.

## Fonctions d'IA
- Scanner un reçu : photo ou galerie ; repère total, date, enseigne, articles ; champs « Lu sur
  le ticket » ou « à compléter » ; « Saisir à la main avec cette photo » si la lecture échoue.
  Modèle Qwen3-VL.
- Décrire la dépense : une phrase (« Resto avec Sara, j'ai payé 60 € hier, 60/40 ») ; une
  seule dépense par phrase ; par défaut : aujourd'hui, toi comme payeur, tout le monde à parts
  égales, devise de l'activité ; montants par personne convertis en pourcentages. Modèle
  Qwen3-4B.
- Connexion requise et quotas mensuels selon l'offre.

## Programme du voyage (activités Voyage et Sortie)
- Éléments : nom, lieu, adresse (placés sur la carte via OpenStreetMap), jour et heure.
- Vues : Liste (par date / les plus votées), Calendrier, Carte (filtre par jour).
- Votes Pour / Contre. Ajout et vote : owner et membres. Modifier / supprimer / cocher :
  l'auteur de l'élément ou le créateur. Spectateurs : lecture.
- « Organiser le trajet » : à pied, à vélo ou en voiture, visites par jour, consigne ; l'IA
  propose l'ordre qui fait perdre le moins de temps, jour par jour, en gardant les heures
  fixées ; temps gagné, « Le mot de l'IA » ; éléments avec plus de contre que de pour mis de
  côté. Temps OSRM, sinon à vol d'oiseau. « Appliquer ce programme » : créateur seulement.
  « Ouvrir l'itinéraire dans Plans ». Quota mensuel selon l'offre.

## Soldes, Résumé et statistiques
- Solde = payé − part. Vert + : on te doit ; rouge − : tu dois ; 0 : équilibre.
- Résumé : total, situation de chacun, remboursements à faire avec le moins de virements ;
  « Copier le résumé » pour l'envoyer. Pas de paiement dans l'app.
- Graphique des dépenses (payé et part de chacun) et Insights (moyennes, jour le plus
  dépensier, ta situation, plus grosse dépense, plus gros payeur, devises, par mois, par jour
  de la semaine) : à partir de l'offre Plus.

## Budget personnel (onglet Budget)
- Privé, jamais partagé. Création : salaire net mensuel + jour de paie → « Créer mon budget ».
- « Charges et revenus » : charges fixes et revenus qui reviennent chaque mois (interrupteur
  « Active »). « Marquer payé » / « Marquer reçu ». Reste à vivre (et par jour).
- « Ajouter » : nouvelle dépense ou nouveau revenu, catégorie, libellé facultatif.
- Catégories : Logement, Courses, Transport, Factures, Abonnements, Santé, Restaurants,
  Loisirs, Shopping, Éducation, Famille, Épargne, Autre ; revenus : Salaire, Prime, Freelance,
  Loyer perçu, Aides, Autre revenu.
- Plus : budget maximum par catégorie (alerte à 80 % et au dépassement), objectifs
  d'épargne. Gratuit : historique de 3 mois.
- Rappels : 2 jours avant chaque charge, jour de paie (réglages du budget, « Rappels »).

## Notifications
- Demandes (reçues, acceptées, refusées ; accepter ou refuser depuis la notification),
  nouvelles dépenses dans tes activités, rappels du budget. Android : vérification en
  arrière-plan environ toutes les 15 minutes. Autoriser dans les réglages du téléphone.

## Fiabilité et sécurité
- Hors ligne : bandeau « Hors ligne · tes dernières données restent consultables », dépenses
  possibles ; « Connexion rétablie » au retour ; « Réessayer » en cas d'erreur.
- Règles d'accès dans la base (Row Level Security) : seuls les membres voient une activité ;
  le budget n'est visible que par son propriétaire.

## Environnement
- Flutter (Dart) ; Supabase (PostgreSQL, authentification, stockage, temps réel) ; serveur
  Python FastAPI pour l'IA (assistant, scanner de tickets, description des dépenses, trajets).
- Assistant : Qwen3-4B affiné avec LoRA, avec une base de connaissances (RAG) ; se souvient des
  derniers messages ; lit les soldes de l'utilisateur connecté ; historique gardé si connecté ;
  boutons 👍 / 👎 sous les réponses. Bulle « Support » de l'onglet Profil.
- Couleurs : turquoise (lagon) et orange.

## Assistant : comportements
- Répond en français (comprend aussi l'anglais et la darija), même si l'app est dans une autre
  langue.
- Question sur EquiPay sans réponse connue → support (support@equipay.app, adresse
  provisoire à confirmer).
- Question sans rapport avec EquiPay ni le partage de dépenses → refus poli.
