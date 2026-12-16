# Dini Meak | Suggérer une région à partir d’une adresse

Expérience intégrée à la démo pour la recherche de points de rendez-vous. Une suggestion doit rester modifiable. Le modèle ne fournit ni coordonnées GPS, ni durée, ni demande de covoiturage. Ce sujet complémentaire reste à valider avec l’enseignant.

## Source et méthode

[Liste MENPS de juillet 2026](https://data.gov.ma/data/fr/dataset/liste-des-etablissements-publics-primaire) · [Classeur XLSX](https://data.gov.ma/data/fr/dataset/4de8f7dc-c536-44e8-93a8-3efd2aca2c52/resource/f98bdb47-19a8-4f4d-8407-ae08b56305d5/download/etablissements_publics_primaire_juillet-2026.xlsx) · Ministère de l’Éducation nationale, du Préscolaire et des Sports, Maroc · [ODbL](https://opendatacommons.org/licenses/odbl/1-0/). Même licence pour la table dérivée. Fréquence non confirmée. Empreinte SHA-256 du classeur vérifiée dans prepare.py.

Le fichier contient 7 963 établissements publics primaires, les noms NOM_ETABL et NOM_ETABA, les adresses AdresseL et AdresseA, la commune LL_COM, la province LL_PROV et la région LL_REG. Trois AdresseA sont absentes. Certains libellés de province semblent tronqués. La seule entrée est AdresseL, en caractères latins. La cible observée est LL_REG. Aucune ligne simulée.

Normalisation en minuscules ASCII, suppression de la ponctuation, exclusion des adresses de moins de quatre caractères et de celles associées à plusieurs régions, dédoublonnage exact. Sur 7 594 adresses uniques, répartition stratifiée par région avec graine 42 en 5 315 / 1 139 / 1 140. La vectorisation TF-IDF par fragments de 3 à 5 caractères apprend son vocabulaire uniquement sur l’entraînement.

Les noms de localités sont disponibles à la saisie et peuvent simplifier la tâche. Le test de masquage retire une liste partielle de mots géographiques. Il ne garantit pas la généralisation à des villes inédites. Des variantes proches peuvent traverser les partitions. Une seule édition ne permet pas de validation temporelle. Les adresses scolaires diffèrent des requêtes de passagers, en particulier en arabe ou en darija. Ce modèle ne distingue pas Rabat de Salé, qui partagent la même région.

## Légendes pour le PowerPoint

Ordre de présentation conseillé, avec les fichiers du dossier captures.

1. **01-source** — Le classeur officiel contient sept champs. Après filtrage, aucune adresse normalisée ne se répète dans la partition.
2. **05-dvc** — Les deux fichiers suivis par DVC sont synchronisés avec RustFS sous Docker. La commande du notebook utilise des accolades doublées pour IPython.
3. **02-orange** — Le widget Distributions d’Orange montre un déséquilibre important, de 16 à 1 137 adresses par région. Le F1 macro donne le même poids à chaque région. Les scores des plus petites classes restent fragiles.
4. **03-mlflow** — Les trois exécutions utilisent les mêmes données. Le modèle majoritaire donne la référence.
5. **06-comparison** — En validation, le F1 macro passe de 0,0216 pour la référence à 0,5959 pour Naive Bayes puis 0,6971 pour LinearSVC. Les NaN indiquent que seul le meilleur modèle a été évalué sur le test.
6. **04-svm** — Sur 1 140 adresses réservées, LinearSVC atteint 75,26 % d’exactitude et 0,6825 de F1 macro. Après masquage partiel, le F1 macro descend à 0,6531.
7. **07-xai** — Les fragments de « Belyout » soutiennent la classe Casablanca-Settat. La capture affiche les huit contributions les plus élevées. Le script vérifie que la somme de toutes les contributions et de la constante reproduit le score de décision. Ce score ne représente pas une probabilité.

Les captures 01 et 05 à 07 proviennent du notebook exécuté, 02 du widget Orange piloté en Python, 03 et 04 de l’interface MLflow. results.json contient les identifiants des runs. Le candidat est inscrit au registre MLflow. FastAPI charge une copie locale vérifiée.

## Rejouer sous PowerShell à la racine

L’environnement local utilise Docker Desktop, les deux environnements uv du dépôt et les compartiments déjà initialisés selon ml/README.md. Conserver les identifiants dans .env uniquement.

```powershell
docker compose -f compose.ml.yaml up -d
. .\scripts\ml-shell-env.ps1
$env:PYTHONUTF8 = '1'
uv sync --project ml --frozen
uv sync --project ml/orange --frozen
uv run --project ml --frozen dvc pull ml/men/menps_2026.xlsx.dvc ml/men/addresses.csv.dvc
uv run --project ml --frozen --with openpyxl==3.1.5 python ml/men/prepare.py
uv run --project ml --frozen dvc status -c ml/men/menps_2026.xlsx.dvc ml/men/addresses.csv.dvc
uv run --project ml/orange --frozen python ml/men/explore.py
uv run --project ml --frozen python ml/men/train.py
```

Sans copie distante, prepare.py télécharge le fichier officiel et reconstruit le CSV. Chaque entraînement crée trois nouveaux runs et remplace results.json et les sorties locales. Les captures documentent le premier essai. Si le serveur MLflow local est arrêté, le relancer dans un autre terminal à la racine après chargement de ml-shell-env.ps1.

```powershell
uv run --project ml --frozen mlflow ui --backend-store-uri sqlite:///ml/mlflow.db --host 127.0.0.1 --port 5057 --workers 1
```

Consulter http://127.0.0.1:5057 et choisir DiniMeak_MENPS_Regions. Ouvrir preuves.ipynb depuis ml/men avec un noyau Jupyter disposant de pandas, requests et openpyxl, DVC et Docker dans le PATH et les variables de ml-shell-env.ps1 chargées.

## Correspondance avec le cours

Les deux TP de synthèse concernent la CNOPS. Le second demande aussi un travail individuel, une graine personnelle, un historique Git et des preuves par question. Aucun de ces TP ne confirme les règles du projet libre Dini Meak. La graine 42 est expérimentale. Ne pas présenter ce dossier comme la remise du TP CNOPS.


Consulter [SOUTENANCE.md](SOUTENANCE.md) pour les captures 08 à 14, la matrice des TP et les commandes du registre, de DVC, de Prefect, de Node-RED et du Job Kubernetes.
