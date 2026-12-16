# Dini Meak • Contrôles du 14 décembre 2026

## Périmètre du cours

Le TP de synthèse sur les médicaments évalue la comparaison d’algorithmes, un pipeline MLflow, un refus, une promotion et un retour arrière. Sa cible, ses noms imposés et son seuil de F1 de 0,75 concernent la classification binaire de médicaments. Le laboratoire ici reprend la démarche sur les douze régions MENPS. La forêt reste cantonnée à d’autres expériences. L’équivalence avec les travaux CNOPS doit être confirmée par l’enseignant.

## Rejouer sur Windows

Depuis la racine du projet avec uv et Python disponibles, lancer dans PowerShell les commandes indépendantes suivantes. Le fichier XLSX est contrôlé par empreinte avant toute préparation. L’accès réseau est nécessaire si le classeur et les dépendances ne sont pas en cache.

~~~powershell
powershell -NoProfile -ExecutionPolicy Bypass -File .\scripts\lab.ps1
docker exec dinimeak-api-1 python -m app.local_evaluation
python .\scripts\restore-check.py
docker run --rm --network none --entrypoint /bin/promtool --mount "type=bind,source=$((Resolve-Path ops).Path),target=/checks,readonly" prom/prometheus:v3.5.0 test rules /checks/alerts.test.yml
~~~

Les deux commandes relatives à l’application utilisent la pile locale compose.deploy.yaml déjà démarrée. Vérifier la restauration pendant une période sans écriture. Le script crée puis retire uniquement sa base et son archive temporaires. Il contrôle la révision Alembic, les effectifs de neuf tables et une requête PostGIS. Il ne compare pas chaque champ et ne restaure pas RustFS.

Pour ouvrir les expériences du laboratoire sur le poste de soutenance, conserver le chemin du projet et lancer la commande suivante. Ouvrir ensuite http://127.0.0.1:5055 et sélectionner DiniMeak_Region_Lab.

~~~powershell
$uri = 'sqlite:///' + (Resolve-Path ml/men/local/lab/tracking.db).Path.Replace('\','/')
& .\ml\.venv\Scripts\mlflow.exe ui --backend-store-uri $uri --host 127.0.0.1 --port 5055
~~~

## Interprétation

Le script prépare les mêmes 5 315 adresses d’entraînement et 1 139 adresses de validation. Les 1 140 adresses de test sont réservées. La comparaison rapporte le F1, la précision et le rappel macro ainsi que le temps d’ajustement et de prédiction. Les temps dépendent du poste. Chaque expérience comprend préparation, apprentissage et validation. Les fragments de caractères sont appris uniquement sur l’entraînement.

Le seuil de 0,65 est une hypothèse de démonstration définie après les premiers essais. Il permet d’exercer les chemins d’acceptation et de refus. Il ne valide ni la qualité d’un service public ni une amélioration statistiquement significative entre SVM. La commande mlflow run doit échouer sur nb. Le script contrôle le statut FAILED, le tag rejected, le score, les trois étapes et l’absence de ce run au registre. Le succès final est indiqué par HTTP 200 400 et OK. Les deux versions portent une signature. Chaque répétition ajoute deux versions dans un registre de laboratoire distinct du service.

La diapositive 27 montre la première répétition, versions 1 puis 2 puis 1. Le modèle sélectionné de l’application reste inchangé. Les résultats locaux sont dans ml/men/local/lab. Le dossier de validation ne contient ni modèle sérialisé, ni base MLflow, ni données des utilisateurs.

## Application et exploitation

- 13 tests API réussis sur une base temporaire PostgreSQL/PostGIS, dont permissions, acceptations simultanées, tarification, soldes conducteur, repli du modèle et surveillance. Un avertissement de dépréciation concerne le client de test Starlette.
- Construction web, vérification TypeScript et lint mobile réussis. La page Administration affiche les nombres de trajets et de jours admissibles. Vérification navigateur à 390 px, sans débordement horizontal.
- Le solde conducteur soustrait les coûts estimés de carburant et d’entretien de toutes les courses terminées aux paiements déclarés. Les devis historiques incomplets donnent un solde indisponible. Le calcul exclut les autres charges.
- Les cinq alertes Prometheus ont été exercées sur séries synthétiques, avec retour à la normale pour indisponibilité et dérive. L’envoi d’alertes à un destinataire externe reste à tester.
- Le workflow GitHub Actions proposé contrôle les clients, les alertes, les migrations, les tests métier et la construction Docker. Les deux modules d’intégration qui nécessitent les artefacts ML locaux sont exclus du job distant. Le workflow n’a pas été exécuté sur GitHub.
- Les 300 courses et 30 jours distincts sont des seuils expérimentaux. Le rapport local évalue la prédiction à la réservation avec heure demandée ou programmée. Il écarte les trajets traversant une coupure, réserve la calibration et compare le candidat au routage sur le test. Gain positif en minutes si la MAE du candidat est inférieure. Les agrégats par distance et heure exigent au moins cinq observations. Aucun score local ne peut être annoncé à ce jour.
- KNIME 5.12 est installé. Le composant de création de nœuds Python requis pour les deux workflows du projet est absent des extensions détectées. Seule la logique Python d’audit a été exécutée. Les tests physiques et la collecte restent à organiser selon terrain.md.

## Fichiers joints

premier-essai.json documente les versions 1 → 2 → 1. audit.json et comparison.json correspondent à la répétition complète sur les versions 3 → 4 → 3. Les deux essais ont donné les codes HTTP 200 et 400 attendus. MLflow a averti que la version de pip ne figurait pas dans son export conda. La reproduction vérifiée utilise uv.lock et l’environnement local. Aucune reproduction Conda indépendante n’est revendiquée.

Pour rejouer le laboratoire seul, extraire le ZIP à la racine d’un dossier vide, puis lancer la commande lab.ps1 indiquée plus haut. Les vérifications de restauration et de l’API nécessitent le reste du dépôt.
