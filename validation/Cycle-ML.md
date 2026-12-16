# Dini Meak · cycle MLOps du 16 décembre 2026

[Livret PDF](preuves-cycle/Cycle-MLOps.pdf) · [Notebook exécuté](preuves-cycle/Cycle-execute.html) · [Workflow KNIME avec données](preuves-cycle/Dini-Meak-MENPS-execute.knwf)

**Deux tâches distinctes.** Le modèle marocain suggère une région à partir d’une adresse scolaire. Le modèle NYC estime une durée. Sur les 6 000 observations de test new-yorkaises, son erreur absolue moyenne est de 8,076 minutes. Aucune performance de durée à Rabat–Salé ne peut en être déduite.

Les captures de KNIME, des widgets Orange, de MLflow et de Prometheus proviennent des interfaces. Les autres montrent les cellules du notebook exécuté, exporté en HTML. Les cellules AutoML et CI relisent les traces des exécutions locales. Les cellules SHAP et LIME relancent les explications.

| Preuve | Lecture pour la soutenance |
|---|---|
| [Git · historique local](preuves-cycle/Git.png) | Les changements sont regroupés par sujet. Le statut porte sur le dépôt local au moment de la capture. Le guide est ajouté ensuite. |
| [DVC et RustFS · restauration](preuves-cycle/DVC-RustFS.png) | Deux fichiers sont récupérés dans un dossier vide avec un cache indépendant. Chaque empreinte SHA-256 est comparée à la copie de référence. |
| [DVC · préparation et sélection](preuves-cycle/DVC-reproduction.png) | La préparation régénère les adresses MENPS. Le second tableau compare les rapports NYC existants sur les mêmes partitions. La forêt aléatoire minimise la MAE de validation. |
| [KNIME · contrôle des partitions](preuves-cycle/KNIME-36.jpg) | Les quatre nœuds exécutés produisent 36 couples région–partition distincts. Les 12 régions apparaissent dans chacun des trois ensembles. Ce contrôle seul ne détecte pas les fuites de données. |
| [Orange · adresses marocaines](preuves-cycle/Orange-MENPS.png) | Examiner la répartition des régions dans les données MENPS. Les adresses d’établissements ne représentent pas tous les lieux saisis par des passagers. |
| [Orange · comparaison sur validation](preuves-cycle/Orange-NYC-validation.png) | Comparer les erreurs des quatre approches de durée avant de consulter le test. Les durées observées proviennent de New York. |
| [MLflow · expériences](preuves-cycle/MLflow-experiences.png) | L’historique conserve les essais précédents. Les recherches AutoML relancées pour cette démonstration ont leurs propres fichiers de résultats. |
| [Prefect · FLAML et H2O](preuves-cycle/AutoML.png) | Les recherches utilisent 160 variables TF-IDF. F1 macro de validation de 0,2129 pour FLAML et 0,3651 pour H2O. Le classement interne H2O utilise la logloss. Aucun score de test pour ces deux essais. |
| [MLflow · exécution retenue](preuves-cycle/MLflow-mesures.png) | Le modèle LinearSVC attribue une région à une adresse. L’identifiant de cette exécution permet de retrouver ses paramètres et ses mesures. |
| [MLflow · évaluation du classifieur](preuves-cycle/MLflow-metriques.png) | Le F1 macro de test atteint 0,6825 sur 1 140 adresses. Chaque région contribue autant à cette moyenne. Le score descend à 0,6531 lors du contrôle par masquage. |
| [MLflow · registre](preuves-cycle/MLflow-registre.png) | Le modèle de région MENPS et le modèle expérimental de durée NYC ont deux registres distincts. Les numéros de version de la répétition du rollback sont indépendants. |
| [SHAP · expliquer une marge](preuves-cycle/SHAP.png) | La somme des contributions et de la valeur de référence retrouve la marge du classifieur. Seuls les huit fragments les plus influents sont détaillés. La marge ne donne pas une probabilité. |
| [LIME · vérifier l’explication locale](preuves-cycle/LIME.png) | Sur la même adresse, LIME ajuste un modèle local à partir de 127 perturbations. Le R² de 0,9384 décrit la fidélité locale de cette approximation. |
| [Docker Compose · services locaux](preuves-cycle/Docker.png) | Les conteneurs sont observés sur le poste de démonstration. Le contrôle de santé interroge FastAPI et PostgreSQL. |
| [CI/CD · validation et déploiement local](preuves-cycle/CI-CD.png) | Les contrôles incluent le web, Expo, 23 tests API avec PostGIS, les modèles et les règles Prometheus. Le déploiement local suit leur réussite. Aucune exécution GitHub Actions distante. |
| [Kubernetes · accès au service](preuves-cycle/Kubernetes.png) | Le cluster local kind héberge uniquement le service MENPS. Une requête via le proxy Kubernetes confirme la version 1, les 12 classes et la réponse Casablanca-Settat. |
| [Prometheus · requête en direct](preuves-cycle/Prometheus.png) | Les séries proviennent du serveur de démonstration. Les valeurs dépendent de la fenêtre et de la charge au moment de la requête. |
| [Prometheus · règles chargées](preuves-cycle/Prometheus-alertes.png) | Les règles sont chargées dans Prometheus. Leur déclenchement est vérifié séparément avec promtool et des séries synthétiques. |
| [Supervision · disponibilité et dérive](preuves-cycle/Monitoring.png) | La latence p95 et les erreurs sont observées localement. Deux prédictions NYC pour un minimum de 200 ne permettent pas de conclure sur la dérive des entrées. |
| [Rejet · seuil de validation](preuves-cycle/MLflow-rejet.png) | Dans le laboratoire isolé, le candidat Naive Bayes reste sous le seuil de F1 macro de 0,65. Le refus est volontaire et le processus renvoie le code 2. |
| [Retour arrière · alias MLflow](preuves-cycle/MLflow-rollback.png) | Dans le registre du laboratoire, la version 5 retrouve l’alias de production après la promotion temporaire de la version 6. |
| [Retour arrière · contrôle du service](preuves-cycle/Rollback.png) | La séquence 5 → 6 → 5 est contrôlée avec la même adresse. Les tests vérifient également les réponses HTTP 200 et 400. Le registre principal reste en version 1. |

## Rejouer sur le poste Windows du projet

Utiliser Windows PowerShell 5.1 depuis la racine, avec les environnements Python existants, Docker Desktop, les données DVC, les services Compose et MLflow démarrés, le contexte kind-mlops-tp et les outils du notebook installés. Les fichiers privés restent locaux. Le livret documente une exécution sur ce poste. Une nouvelle machine demande la configuration des services et des dépendances décrites dans README.md et ml/men/README.md.

```powershell
. ./scripts/ml-shell-env.ps1
./scripts/test-rustfs-restore.ps1
ml/.venv/Scripts/python.exe ml/men/prepare.py
powershell -NoProfile -ExecutionPolicy Bypass -File scripts/refresh-experiments.ps1
powershell -NoProfile -ExecutionPolicy Bypass -File scripts/validate-local.ps1 -Deploy *> ml/men/local/phase3-proof/ci.log
if ($LASTEXITCODE) { throw 'Validation locale en échec' }
python -X utf8 scripts/capture-cycle.py
```

Le dernier script requiert les résultats du laboratoire existant. Pour refaire la répétition, utiliser les commandes suivantes avant la capture. Elles créent de nouvelles versions dans le registre local du laboratoire. Les numéros et les résultats AutoML peuvent changer.

```powershell
ml/.venv/Scripts/python.exe ml/men/lab/pipeline.py rehearse
ml/.venv/Scripts/python.exe ml/men/lab/pipeline.py nb
if ($LASTEXITCODE -ne 2) { throw 'Rejet attendu non vérifié' }
ml/.venv/Scripts/python.exe ml/men/lab/audit.py
```

Le script de capture renouvelle les onze vues du notebook. Pour actualiser les interfaces, importer le fichier .knwf dans un espace KNIME vide, ouvrir les widgets Orange et consulter MLflow sur les ports 5057 et 5058 et Prometheus sur 9090. Le dossier resultats du paquet contient les sorties JSON. SHA256SUMS.txt contrôle les fichiers extraits.

## Provenance de la table KNIME

[Liste MENPS de juillet 2026](https://data.gov.ma/data/fr/dataset/liste-des-etablissements-publics-primaire) · [Classeur XLSX](https://data.gov.ma/data/fr/dataset/4de8f7dc-c536-44e8-93a8-3efd2aca2c52/resource/f98bdb47-19a8-4f4d-8407-ae08b56305d5/download/etablissements_publics_primaire_juillet-2026.xlsx) · Ministère de l’Éducation nationale, du Préscolaire et des Sports, Maroc · [ODbL](https://opendatacommons.org/licenses/odbl/1-0/). Même licence pour la table dérivée. Fréquence non confirmée. Empreinte SHA-256 du classeur vérifiée dans prepare.py.
