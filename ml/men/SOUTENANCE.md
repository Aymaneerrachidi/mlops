# Dini Meak • Démonstration et preuves du cours

## Scénario sur ce PC

Lancer la démo sur http://127.0.0.1:5173 avec le compte passager simulé. Le pilote privé sur 5180 est séparé. Laisser les identifiants hors projection.

1. Dans Réserver, saisir « 02 rue ait baha commune sidi belyout » puis choisir « Estimer la région ». La capture 08 montre Casablanca-Settat avec des fragments de l’adresse. L’aide expérimentale apparaît pour la saisie latine, hors pilote. Elle ne fixe ni lieu, ni prix. Le texte de l’adresse est envoyé à FastAPI.
2. Rechercher Gare Rabat Ville puis Gare de Salé Tabriquet, choisir les deux résultats et confirmer le départ. La capture 09 montre les trois estimations et les places disponibles. Les montants sont identiques avec le barème de base sans relevé essence applicable. La comparaison appelle POST /quotes/compare sans enregistrer de devis. Seul POST /quotes crée ensuite un devis réservable. Le tarif reste indicatif.
3. Sur la vue mobile de réservation, balayer la poignée de 32 points vers le bas pour réduire le panneau, vers le haut pour le rouvrir. Un appui reste possible. Sur la course active, le conducteur peut partager son GPS au premier plan. Vérifier le lien passager, arrêter le partage puis révoquer le lien. Après 60 secondes, les lectures du serveur masquent une position ancienne. Le test automatisé simule son vieillissement et contrôle le refus après révocation. Aucun test sur téléphone physique effectué pendant cette étape.
4. Montrer la comparaison initiale dans MLflow puis le registre et les calculs SHAP. Utiliser les captures 01 à 07 décrites dans README.md et les nouvelles preuves ci-dessous. Les deux notebooks conservent leurs sorties. Un nouvel entraînement ou un nouveau Job changera les identifiants.

## Preuves supplémentaires

| Fichier | Ce que la capture démontre |
|---|---|
| 10-nodered | Le flux local interroge la santé FastAPI et l’état de la base. La latence affichée en 12 correspond à une seule requête. |
| 11-kind | Le Job Kubernetes isolé a vérifié l’empreinte et les 12 classes du modèle, puis effectué une prédiction sur un exemple connu. Ce contrôle ne mesure pas la performance de généralisation. FastAPI reste sous Compose. |
| 12-registry | Le registre MLflow renvoie le candidat v1 et le contrôle SHA-256 réussit. Une copie locale vérifiée sert les requêtes authentifiées. Une absence ou une altération produit HTTP 503. |
| 13-shap | Sur le premier exemple du test, la référence SHAP de −0,93158 et les contributions de +1,25145 donnent le score de décision de 0,31986. Le fond est un échantillon de 100 adresses d’entraînement. Le script vérifie les 12 scores. L’interface affiche des contributions linéaires brutes, distinctes de SHAP. |
| 14-prefect | Les trois tâches ont terminé. Même partition de validation, vocabulaire différent de la première expérience. FLAML obtient 0,2129 et H2O 0,1582 en F1 macro. |

Les recherches AutoML utilisent 160 mots TF-IDF pour limiter la mémoire. FLAML explore deux familles d’arbres sur huit itérations au maximum et optimise le F1 macro. H2O compare jusqu’à trois modèles DRF ou GBM, classés par perte logarithmique. Le SVM utilise des fragments de caractères et reste le candidat retenu. Les écarts ne permettent pas d’isoler l’effet de l’algorithme. Aucun nouveau choix sur le test. La plus petite classe compte seulement deux exemples au test. Les scores concernent des établissements scolaires et ne démontrent aucune précision sur des trajets, des requêtes libres ou la durée au Maroc.

## Reproduction dans PowerShell

Utiliser la racine du projet. Suivre README.md pour les données DVC et les dépendances ML. Les compartiments locaux et les identifiants RustFS doivent déjà être initialisés.

```powershell
. .\scripts\ml-shell-env.ps1
$env:PYTHONUTF8 = '1'
$env:JAVA_HOME = 'C:\Program Files\Java\jdk-11'
$env:PATH = "$env:JAVA_HOME\bin;$env:PATH"
uv venv ml/men/local/tools --python 3.12
uv pip install --python ml/men/local/tools/Scripts/python.exe -r ml/men/tools.txt
# Registre existant sur ce PC
uv run --project ml --frozen python ml/men/restore.py
# Nouveau registre uniquement, après train.py, pour créer une version et son alias
# uv run --project ml --frozen python ml/men/register.py
ml/.venv/Scripts/dvc.exe repro ml/men/dvc.yaml:audit ml/men/dvc.yaml:automl ml/men/dvc.yaml:explain
# Après une nouvelle recherche, consigner ses résultats dans deux nouveaux runs
uv run --project ml --frozen python ml/men/log_tools.py
docker compose -f compose.deploy.yaml up -d --build --no-deps api web
Invoke-RestMethod http://127.0.0.1:8000/health
npm run build:web
npm run check:mobile
npm run lint -w @dini/mobile
uv run --directory services/api pytest -q --tb=short
.\ml\men\kind.ps1
```

Ne créer l’environnement tools que s’il est absent. Le contrôle DVC audit reconstruit les données en mémoire et vérifie le CSV existant. L’entraînement principal et la publication du candidat restent des actions explicites. Le script kind.ps1 cible uniquement kind-mlops-tp, crée au besoin le namespace dini-menps et exécute un nouveau Job. La première cellule de preuves-suite.ipynb référence le Job original. H2O 3.48 demandait une licence dans cet environnement. Le flux a abouti avec la version du cours 3.46.0.12. Les premières tentatives Prefect ont rencontré des erreurs de collecte d’événements. La dernière exécution isolée a enregistré les trois tâches terminées.

Pour relancer Node-RED après arrêt, ouvrir un terminal supplémentaire. L’éditeur local écoute uniquement sur 127.0.0.1. Ne pas l’exposer sur le réseau.

```powershell
npm install --prefix ml/men/local/red --no-audit --no-fund node-red@5.0.10
node ml/men/local/red/node_modules/node-red/red.js --userDir "$pwd/ml/men/local/red-data" --settings "$pwd/ml/men/node-settings.cjs" "$pwd/ml/men/node-red.json"
```

Dans un autre terminal, exécuter `Invoke-RestMethod http://127.0.0.1:1897/dini/status`. Consulter http://127.0.0.1:1897/admin/ pour le flux. Arrêter avec Ctrl+C dans son terminal.

## Couverture du cours et limites

| TP | État vérifiable |
|---|---|
| 1 à 4 | Scripts, partitions, Git local, DVC, RustFS, MLflow et registre. Les changements de cette étape ne sont pas commités. Aucun historique de rendu individuel n’a été fabriqué. |
| 5 et 6 | Orange Distributions, FLAML et H2O exécutés. L’archive DiniMeak_MENPS_Audit.knwf a été générée à partir du modèle KNIME du projet. Sa logique Python a été exécutée indépendamment. Import et exécution dans KNIME restent à vérifier avec l’extension Python. Aucun modèle AutoML n’a été promu. |
| 7 et 8 | Prefect orchestre la comparaison, Node-RED sonde l’API, SHAP explique le candidat. LIME et réentraînement planifié restent à étudier selon le barème. |
| 9 et 10 | Image Docker et Job kind vérifiés. API authentifiée sous Compose. Aucun service Kubernetes permanent, test de charge ou exposition publique. |
| 11 | Clients React et Expo du projet. Pas de démonstration séparée Flask, Django ou Flutter pour ce modèle. |

Les TP de synthèse décrivent des exercices CNOPS. Le barème du projet libre, l’acceptation du sujet MENPS et les technologies imposées pour les clients restent à confirmer. Les fonctionnalités produit restantes comprennent entre autres les notifications push distantes, les communautés vérifiées, le covoiturage récurrent, la localisation complète arabe et darija et la vérification des documents conducteur. Le modèle de durée NYC reste une expérience indépendante.
