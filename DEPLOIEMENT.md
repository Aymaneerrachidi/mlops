# Déploiement et soutenance — Dini Meak

## Reproduire sur Windows PowerShell

Prérequis : Docker Desktop, Docker Compose, Node/npm, Python 3.12 et `uv`. Le PC et le téléphone doivent être sur le même réseau ; autoriser les ports TCP 5173 et 8000 dans le pare-feu du PC. Remplacer l'adresse ci-dessous par l'IPv4 Wi-Fi du PC.

```powershell
Get-NetIPAddress -AddressFamily IPv4 | Select-Object InterfaceAlias,IPAddress
.\scripts\init-env.ps1 -LanIp 192.168.1.114
docker compose -f compose.deploy.yaml config --quiet
docker compose -f compose.deploy.yaml up -d --build
docker compose -f compose.deploy.yaml ps
Invoke-RestMethod http://127.0.0.1:8000/health
curl.exe -f http://127.0.0.1:5173/health
```

`init-env.ps1` génère `.env` et les URL des clients sans publier les secrets. Si `.env` existait déjà, le script conserve les secrets : vérifier `CORS_ORIGINS` et `API_PUBLIC_URL` après un changement d'adresse IP. `API_PUBLIC_URL` est injectée **à la compilation** du web : reconstruire `web` après modification. Les variables sont décrites dans `.env.example`. Compose attend `db` sain, exécute `alembic upgrade head` dans `migrate`, puis démarre API, web et Prometheus. `docker compose -f compose.deploy.yaml logs migrate` vérifie la migration. Le modèle expérimental est monté en lecture seule depuis `ml/serving`; sa version et ses sommes SHA sont dans `ml/serving/metadata.json`. Une absence d'artefact produit un repli explicite ou une erreur 503.

Les URL depuis le PC sont `http://127.0.0.1:5173`, `http://127.0.0.1:8000/docs` et `http://127.0.0.1:9090`. Utiliser `127.0.0.1` évite de confondre un éventuel ancien serveur Vite lié à `localhost` en IPv6. Depuis le téléphone, ouvrir `http://<IP_DU_PC>:8000/health` dans son navigateur, puis `http://<IP_DU_PC>:5173`. La configuration Expo pointe vers **la même API** :

```powershell
.\scripts\check-connectivity.ps1
npm ci
npm run check:mobile
cd apps\mobile
npx expo start --lan
```

Scanner le QR avec Expo Go. L'essai sur téléphone physique exige la présence du téléphone et ne peut pas être déduit d'un test exécuté sur le PC. Les données de démo sont toutes simulées ; elles ne fournissent ni durée réelle ni tarif officiel :

```powershell
docker compose -f compose.deploy.yaml --profile demo run --rm --no-deps seed
notepad .\demo-private\credentials.json
```

Le fichier `demo-private/credentials.json` est créé aléatoirement, ignoré par Git et ne doit pas être partagé. Le script est idempotent : comptes passager, conducteur, administrateur et double rôle, véhicule, disponibilité et annonce de covoiturage à trois jours. Le rôle admin est inséré par le script de démo dans la base, jamais par l'inscription publique. Les positions et le conducteur de démo sont marqués `simulated`. La commande `seed` suppose les migrations terminées ; `--no-deps` évite de recréer le service de migration.

## Surveillance

Prometheus collecte `/metrics` toutes les 15 secondes. `up{job="dini_api"}` mesure la disponibilité de la cible. `dini_api_requests_total{status=~"5.."}` compte les erreurs serveur par route normalisée ; `dini_api_request_duration_seconds` donne la latence. Les règles dans `ops/alerts.yml` couvrent indisponibilité, échec de lecture de la base par la surveillance, taux d'erreurs, latence p95 et dérive NYC. Les règles sont visibles dans l'interface Prometheus sur le PC ; aucun canal d'envoi d'alerte n'est configuré.

`GET /admin/monitoring` exige le rôle admin. Il renvoie la version du modèle expérimental, le nombre de prédictions persistées, la MAE par source/version et un PSI catégoriel des entrées récentes. La référence `ml/monitoring_reference.json` provient de la partition DVC d'entraînement NYC et peut être régénérée avec `uv run --project ml python ml/build_monitoring_reference.py`. La dérive reste `insufficient_data` avant 200 prédictions du modèle enregistré sur la version courante. La valeur 0,2 est un seuil heuristique de démonstration, pas une validation statistique marocaine. Les entrées sont des zones NYC ; cette dérive ne décrit pas Rabat–Salé.

Chaque réponse de `POST /ml/nyc-duration/estimate` fournit `prediction_id`, la version, la source et une explication locale non additive. Une durée effective peut ensuite être associée par un administrateur via `POST /ml/predictions/{id}/actual` avec `actual_minutes`, `actual_kind` (`observed` ou `simulated`) et `source_note`. Seules les durées marquées `observed` entrent dans la MAE ; l'API ne valide pas indépendamment la preuve fournie par l'administrateur. Avant ces observations, aucune MAE de production n'est affichée. `GET /metrics` est accessible sans compte pour Prometheus : garder le port 8000 dans un réseau de démonstration contrôlé.

## Sauvegarde et restauration vérifiée

```powershell
.\scripts\backup-db.ps1
.\scripts\verify-restore.ps1 -BackupPath .\backups\dini-AAAAMMJJ-HHMMSS.dump
```

La sauvegarde utilise `pg_dump -Fc` dans le conteneur puis `docker cp`, ce qui conserve le format binaire sous PowerShell. La vérification restaure dans une **nouvelle** base `dini_restore_*`, lit `alembic_version` et laisse cette base pour inspection. Les sauvegardes et bases restaurées contiennent des données de compte : conserver les fichiers dans un lieu privé. Cette procédure couvre PostgreSQL ; les volumes RustFS, Prometheus et le magasin local MLflow nécessitent une sauvegarde séparée si leurs données sont indispensables. Ne pas lancer `docker compose down -v` pour conserver les volumes.

## Scénario de soutenance

1. Ouvrir web sur le PC avec le compte passager de démo ; montrer le devis Rabat–Salé (distance/durée OSRM théoriques, montant calculé en MAD et mention « estimation non officielle »), puis créer la demande.
2. Ouvrir Expo Go sur le téléphone avec le compte conducteur de démo ; vérifier la disponibilité, accepter la course, annoncer l'arrivée, démarrer, terminer. Revenir au web pour historique, messages, évaluation et récapitulatif sans preuve de paiement.
3. Rechercher l'annonce Rabat–Salé simulée, demander une place avec le passager, puis accepter dans le mobile conducteur. Montrer la place restante, l'annulation et la contribution de partage des frais distincte du devis de course.
4. Depuis `/docs`, avec un jeton, appeler `/ml/nyc-duration/estimate` et montrer domaine `NYC_TLC`, version, `prediction_id`, explication et éventuel repli explicite. Ne pas présenter ce modèle comme validé pour le Maroc. Avec le compte admin, consulter `/admin/monitoring` et expliquer pourquoi la MAE ou la dérive peuvent être indisponibles.
5. Ouvrir MLflow local : `uv run --project ml mlflow ui --backend-store-uri sqlite:///ml/mlflow.db --host 127.0.0.1 --port 5000`, puis `http://localhost:5000`. Montrer runs et registre de l'expérience NYC. Le fichier SQLite et les artefacts doivent être présents localement ; sinon cette partie est à préparer avec `ml/README.md`.
6. Montrer Prometheus (`up`, erreurs, latence), la migration courante et la restauration de contrôle. Les preuves automatiques et limites sont dans `PREUVES_DEPLOIEMENT.md`.

## Limites connues

Le routeur OSRM public peut être indisponible ; aucune garantie de routage hors ligne. Le web/Expo utilisent HTTP sur le LAN pour la démonstration, sans TLS ni publication Internet. Les notifications sont internes à l'application, actualisées à la demande. Il n'y a pas de paiement intégré, de course programmée ni de modèle de durée validé Rabat–Salé. La recherche de covoiturage utilise la proximité des extrémités, sans calcul de détour. Les durées observées et le suivi GPS réel doivent être collectés et gouvernés avant une évaluation locale. Le scénario sur téléphone et les clics du navigateur exigent un essai manuel avec les appareils disponibles.
