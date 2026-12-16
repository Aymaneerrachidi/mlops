# Dini Meak • Soutenance EMSI

## Projection

Ouvrir Dini-Meak-30min.pdf pour les 28 diapositives de la soutenance. Ouvrir Dini-Meak-Integral.pdf à la page 29 pour les annexes. Le guide de 15 pages propose une répartition entre Aymane, Oussama et Yousser. Le minutage doit être répété avec le matériel de la salle.

## Modifier les documents

Les fichiers sont en UTF-8. Le fichier titre.tex porte les noms et logos. Le thème Beamer est dans theme.tex, les diapositives principales dans corps.tex, le schéma dans architecture.tex et les compléments dans annexes.tex. Les interventions sont indépendantes dans Guide-oral.tex. Mettre à jour leurs renvois si l’ordre change.

Extraire le ZIP avant compilation. Sélectionner XeLaTeX et compiler deux fois chaque fichier racine. Dini-Meak-30min.tex inclut Dini-Meak.tex. Dini-Meak-Integral.tex ajoute les annexes. Guide-oral.tex produit le guide imprimable. Avec MiKTeX sous Windows, fermer les PDF générés et exécuter depuis le dossier extrait dans PowerShell.

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File .\Compiler.ps1
```

Les PDF fournis utilisent Segoe UI. Sur un autre système, le repli Latin Modern peut modifier les césures. Vérifier la mise en page avant projection. Les images et logos sont inclus pour permettre une présentation hors connexion.

## Démonstration sur le poste du projet

Cette archive documentaire contient les supports et des résultats agrégés. Le dépôt applicatif configuré est requis pour le direct. Depuis sa racine, avec Docker Desktop actif, les comptes simulés locaux et Playwright déjà installés, utiliser les commandes suivantes.

```powershell
docker compose -f compose.deploy.yaml up -d
Invoke-RestMethod http://127.0.0.1:8000/health
python scripts/demo-campus.py
```

Dans un second terminal, depuis le dépôt ayant déjà la base MLflow des expériences, lancer si nécessaire le serveur local.

```powershell
. .\scripts\ml-shell-env.ps1
uv run --project ml --frozen mlflow ui --backend-store-uri sqlite:///ml/mlflow.db --host 127.0.0.1 --port 5057 --workers 1
```

Ne pas projeter le terminal ni les identifiants. Le scénario de repli se trouve page 13 du guide. Les résultats fournis sont des instantanés. Une nouvelle expérience peut produire des identifiants et mesures différents.

## Provenance

La page 57 fournit les liens cliquables vers les données. Les fichiers figures/01 à 14 viennent de ml/men/captures et 15 à 24 de ml/men/captures-v15. Les deux logos sont issus des sites institutionnels.

- https://emsi.ma/wp-content/uploads/2024/03/logo-emsi.png
- https://honoris.net/wp-content/uploads/2017/03/logo_mobile.png

Les résultats sous preuves/ reprennent les chemins relatifs du dépôt. Le modèle régional et les scores de durée NYC ont des objectifs différents. Aucune métrique de durée locale n’est revendiquée.
