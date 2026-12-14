# Chaîne ML expérimentale — durée de trajet

Cette chaîne utilise les trajets **Yellow Taxi de New York, janvier à mars 2024**, car l'audit n'a trouvé aucun jeu local de trajets individuels avec départ et arrivée observés à Rabat–Salé. Les scores ci-dessous mesurent New York. Ils ne valident aucune précision au Maroc et le modèle n'alimente pas les devis marocains. Les fichiers bruts viennent de la [NYC Taxi and Limousine Commission](https://www.nyc.gov/site/tlc/about/tlc-trip-record-data.page) ; consulter sa page et la [politique des données NYC](https://cityofnewyork.github.io/opendatatsm/publicpolicies.html) avant redistribution. Les sommes de contrôle et URL exactes figurent dans `data/raw/nyc_tlc_yellow_2024_q1/source_manifest.json`. Les conditions de redistribution propres à chaque fichier ne sont pas attestées ici.

## Reproduire sous Windows PowerShell

Prérequis : Git, Docker Desktop, Python 3.12, `uv` et une connexion pour le premier téléchargement. Depuis la racine du dépôt :

```powershell
.\scripts\init-env.ps1 -LanIp 192.168.1.114  # remplacer par l'IPv4 locale du PC, ou omettre si .env existe deja
uv sync --project ml --frozen
.\scripts\init-ml-env.ps1
docker compose -f compose.ml.yaml up -d
. .\scripts\ml-shell-env.ps1
uv run --project ml python ml/create_buckets.py
uv run --project ml dvc pull
uv run --project ml dvc repro
uv run --project ml dvc push
uv run --project ml dvc status
```

Le script d'initialisation crée des identifiants RustFS aléatoires dans `.env`, ignoré par Git. Le script chargé avec le point initial charge ces valeurs en mémoire sans les afficher. Le dépôt DVC S3 `s3://dini-meak-dvc` et les artefacts MLflow `s3://dini-meak-mlflow` utilisent le même RustFS local ; les secrets ne figurent pas dans `.dvc/config`. Les ports RustFS 9000 et 9001 sont liés à `localhost`. Pour récupérer les sources brutes sans DVC, exécuter `uv run --project ml python ml/download_tlc.py`, puis `uv run --project ml dvc add data/raw/nyc_tlc_yellow_2024_q1` et `dvc push`. Le script vérifie les SHA-256 attendus, sans les remplacer en cas de changement distant. [Configuration DVC S3](https://doc.dvc.org/user-guide/data-management/remote-storage/amazon-s3) ; [RustFS Docker](https://docs.rustfs.com/en/installation/container/docker).

`dvc repro` prépare les partitions, entraîne les quatre modèles et exporte les données visuelles. Il **crée de nouveaux runs MLflow et une nouvelle version du registre** si l'étape d'entraînement est invalidée ; conserver `dvc.lock` et les runs pour tracer chaque exécution. Une simple commande `dvc status` ne réentraîne rien. Pour consulter les runs :

```powershell
uv run --project ml mlflow ui --backend-store-uri sqlite:///ml/mlflow.db --host 127.0.0.1 --port 5000
```

Le serveur MLflow ne doit pas être exposé publiquement avec cette configuration locale. Le registre `DiniMeak_NYC_TLC_Duration_Experimental` contient une version `candidate` marquée `validated_for_morocco=false`. Les artefacts servis sont des copies locales avec SHA-256 dans `ml/serving/metadata.json` ; la version indiquée correspond à cette copie du modèle enregistré. Le registre et l'API n'effectuent pas de promotion automatique vers les devis Rabat–Salé.

## Préparation et évaluation

La cible `duree_reelle_minutes` est la différence observée entre horodatage de prise en charge et horodatage de dépose, en minutes. Les seules variables du modèle sont les zones de départ et d'arrivée TLC, l'heure et le jour de semaine du départ. Les colonnes connues seulement après le trajet (heure de dépose, distance compteur, montant, pourboire, etc.) sont exclues des prédicteurs. Les partitions sont chronologiques et disjointes : entraînement en janvier, validation en février, test du 12 au 31 mars 2024 ; le passage à l'heure d'été de New York est évité dans la fenêtre de test. Les tirages déterministes portent sur 18 000, 6 000 et 6 000 trajets. Les fenêtres et la graine sont dans `ml/params.yaml`, les contrôles et empreintes dans `data/processed/nyc_tlc_yellow_2024_q1/preparation_report.json`.

La sélection utilise **uniquement la MAE de validation** ; le test sert au bilan final. Les quatre modèles utilisent les mêmes partitions Python. Les scores calculés lors de l'exécution présente sont dans `ml/reports/comparison.csv` :

| Modèle Python | MAE validation, min | MAE test, min |
| --- | ---: | ---: |
| Référence médiane | 9,093 | 9,545 |
| Régression linéaire | 8,115 | 8,442 |
| Random Forest, retenue | 8,002 | 8,076 |
| Gradient boosting | 8,132 | 8,380 |

Les décimales affichées sont arrondies ; le CSV et MLflow gardent les valeurs calculées. `ml/reports/segment_errors.csv` donne effectif, MAE et biais pour heures de pointe, fin de semaine, même zone et durées observées supérieures à 180 minutes. Le segment rare est signalé `low_support` lorsque son effectif est inférieur à 30. Les observations très longues restent dans l'évaluation ; la durée maximale proche de 24 heures impose une lecture prudente. `ml/reports/test_predictions_*.csv` contient les prédictions réelles du test.

Pour la forêt, `ml/reports/explanations.json` et la réponse API remplacent une variable à la fois par une valeur de référence du train et mesurent le changement de prédiction. Ces différences sont **locales, non additives et non causales** ; elles sont compatibles avec le modèle sans supposer des coefficients linéaires.

## KNIME et Orange

Le workflow KNIME `ml/knime/DiniMeak_NYC_Split_Audit.knwf` lance un nœud d'extension Python qui lit les partitions DVC et affiche effectifs, cible positive, schéma et SHA-256. Pour installer l'extension locale, exécuter `.\scripts\configure-knime.ps1`, ajouter la propriété `-Dknime.python.extension.config=<chemin absolu vers ml/knime/config.local.yml>` à `knime.ini`, redémarrer KNIME Analytics Platform, importer le `.knwf`, puis exécuter le nœud. Le fichier de configuration local est ignoré par Git. La logique d'audit a été exécutée en Python et le fichier `.knwf` a été vérifié comme archive ; **l'exécution dans le bureau KNIME reste à vérifier sur une machine équipée de KNIME**. [Documentation des extensions Python KNIME](https://docs.knime.com/developers/latest/create_a_node_with_python/).

Orange dispose d'un workflow `ml/orange/nyc_duration_validation.ows` pour explorer la distribution, voir les lignes et comparer les apprenants par MAE sur un ensemble de validation séparé. Installer Orange puis ouvrir ce fichier :

```powershell
uv sync --project ml/orange --frozen
uv run --project ml/orange python ml/orange/compare.py
uv run --project ml/orange orange-canvas ml/orange/nyc_duration_validation.ows
```

Dans les deux widgets **File**, choisir respectivement `data/visual/nyc_tlc_yellow_2024_q1/train.tab` et `validation.tab`. Garder le mode *separate test data* dans **Test and Score**. `compare.py` exécute réellement les quatre apprenants Orange sur les mêmes partitions temporelles et écrit `ml/orange/comparison.json`. Orange applique ses propres prétraitements et sa référence est une **moyenne**, donc ses scores diffèrent des runs Python/MLflow. Le `.ows` est analysable par Orange, mais son ouverture et son exécution graphique restent à vérifier dans le bureau Orange. [Format des fichiers Orange](https://orange3.readthedocs.io/projects/orange-data-mining-library/en/latest/reference/data.io.html).

## Inférence API et repli visible

Après connexion, `GET /ml/status` expose le domaine, le modèle et la version. `POST /ml/nyc-duration/estimate` accepte `pickup_zone_id`, `dropoff_zone_id` et `pickup_at_utc` avec fuseau. Il retourne durée estimée, version servie, source, domaine et explication. Il refuse les identifiants de zones hors plage et les dates sans fuseau. Cette route est **réservée à l'expérience NYC**. Si l'artefact retenu manque ou échoue à la vérification SHA-256, la référence médiane vérifiée est utilisée avec `source=simple_reference_fallback`, sa propre empreinte et `fallback_reason`. Si les deux manquent, l'API répond 503. Les devis Rabat–Salé continuent de renvoyer `duration_source=routing_fallback`, `model_version=null` et un motif explicite ; aucune durée new-yorkaise n'y est injectée.

```powershell
cd services/api
uv sync --extra test --frozen
uv run pytest -q
cd ../..
uv run --project ml dvc status
```

## Limites et suite de collecte

Les zones TLC et la demande de taxis new-yorkaise ne décrivent pas Rabat–Salé. La cible mesure les horodatages de la source, dont les erreurs et trajets aberrants peuvent contaminer les scores. Avant une mise en service locale, collecter des trajets consentis avec identifiants pseudonymisés, départ et arrivée horodatés en UTC, coordonnées et provenance de la position, conditions de trajet connues avant départ, puis produire un audit de qualité et un découpage temporel local. Les règles de conservation, consentement, accès et validation académique restent à décider avec le professeur. Ne pas présenter les scores NYC comme une précision marocaine.
