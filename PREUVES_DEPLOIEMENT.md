# Matrice exigences et preuves — 14 décembre 2026

Les preuves de la nouvelle interface et des nouvelles routes figurent dans [MOBILITE.md](MOBILITE.md). Cette matrice antérieure reste un historique.

| Exigence | Preuve vérifiée dans ce dépôt | Limite |
|---|---|---|
| Déploiement reproductible | `docker compose -f compose.deploy.yaml config --quiet`, construction des images web/API et `up -d --no-build` réussis ; `db` et `api` sains, web HTTP 200 | Images de base Docker référencées par tags ; verrouiller les digests pour une reproduction stricte à long terme |
| Migrations | `migrate` termine avec code 0 avant l'API ; `uv run alembic check` : aucune opération en attente ; restauration à `0007_model_monitoring` | La procédure de retour arrière n'est pas automatisée |
| Configuration et données de démo | `.env.example`, `init-env.ps1`, `seed_demo.py` ; quatre comptes et véhicule/annonce simulés créés ; connexion admin HTTP réelle réussie | Identifiants sous `demo-private`, à garder privés |
| API et réseau mobile | `/health` HTTP 200 sur `127.0.0.1` et `192.168.1.114`; `check-connectivity.ps1` confirme URL commune ; bundle web contient l'URL LAN ; `npm run check:mobile` réussi | Ouverture depuis un téléphone physique et clics Expo Go non vérifiés sur cette machine |
| Permissions | `tests/test_auth.py`, `test_engagement_admin.py`, `test_monitoring.py` : refus des accès sans rôle, admin non inscriptible, accès aux prédictions limité | Tests API, non test manuel de tous les écrans |
| Course à la demande | `tests/test_rides.py` : devis serveur, transitions et acceptation concurrente ; `test_engagement_admin.py` : messages, évaluation, historique et reçu | Routage de test simulé ; OSRM public nécessaire pour devis réel de démo |
| Covoiturage | `tests/test_carpools.py` : recherche, demandes répétées, acceptations concurrentes, annulations et places restantes | Recherche des extrémités, aucun détour calculé |
| Version et explication du modèle | `test_ml_inference.py` : version, explication, repli et 503 ; requête HTTP sur le conteneur : version 1, source `registered_model_snapshot`, quatre effets explicatifs et prédiction persistée | Modèle NYC expérimental, non validé pour Rabat–Salé |
| Disponibilité, latence et erreurs | Prometheus cible `dini_api` à l'état `up`; `/metrics` contient les compteurs, histogramme et indicateur de lecture de base ; règles d'alerte chargées | Aucune livraison d'alertes par email/SMS |
| Dérive des entrées | `ml/monitoring_reference.json` généré depuis 18 000 lignes de la partition d'entraînement NYC ; rapport admin : `insufficient_data` avant la prédiction de démonstration | PSI calculé à partir de 200 prédictions récentes, jamais extrapolé au Maroc |
| MAE après observation | `test_monitoring.py` : saisie admin, refus passager, idempotence, exclusion des étiquettes simulées et présence du groupe MAE après une observation de test | Aucune MAE de production tant qu'une durée réelle sourcée n'est pas enregistrée ; la preuve déclarée par admin n'est pas vérifiée automatiquement |
| Sauvegarde et restauration | `backup-db.ps1` a créé une archive `pg_dump -Fc` ; `verify-restore.ps1` a restauré en base isolée, lu `0007_model_monitoring` et comparé 5 comptes à la source | RustFS, Prometheus et MLflow non couverts par ce dump |
| Absence de secrets versionnés | `.env`, les deux `.env` clients et `demo-private/credentials.json` ignorés par Git ; recherche de clés privées/AWS sur fichiers suivis sans résultat | Contrôle par motifs, pas un audit exhaustif de tous les secrets possibles |
| MLflow | Interface locale HTTP 200 et API du registre retournant `DiniMeak_NYC_TLC_Duration_Experimental` ; commande de consultation dans `DEPLOIEMENT.md` | Vérification HTTP du registre, sans inspection visuelle de tous les runs |

Contrôle local final : `uv run pytest -q` : 6 tests réussis ; `uv run alembic check` : aucune opération en attente ; `npm run check:mobile` réussi ; image web compilée par Vite dans Docker. Un avertissement Starlette/httpx de dépréciation subsiste dans les tests. Une tentative de contrôle du navigateur a échoué car son hôte d'accès était indisponible. Le test manuel des parcours web et mobile sur l'appareil de soutenance reste une étape de validation avant présentation.
