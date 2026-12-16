# Dini Meak · Contrôle des preuves MLOps

Vérification locale du 16/12/2026 à 01 h 08 UTC.

## Maroc · région à partir d’une adresse

Le fichier préparé contient 7594 adresses distinctes. Le découpage comprend 5315 adresses pour l’entraînement, 1139 pour la validation et 1140 pour le test.

Le meilleur score de validation revient à LinearSVC. Sur le test, le F1 macro vaut 0.6825 et l’exactitude 75.26%. Le F1 macro du contrôle avec masquage vaut 0.6531. Ces scores proviennent de MLflow.

Registre local `DiniMeak_MENPS_Region` v1 · exécution `0a6eee07a0d544c1ae5ce6655bfe062d`.

## New York · durée en minutes

Les quatre exports contiennent les mêmes 6000 observations de test, dans le même ordre. Les MAE de test recalculées concordent avec les rapports et MLflow.

| Modèle | MAE validation | MAE test |
|---|---:|---:|
| simple_reference | 9.093 | 9.545 |
| linear_regression | 8.115 | 8.442 |
| random_forest | 8.002 | 8.076 |
| gradient_boosting | 8.132 | 8.380 |

Choix sur la validation uniquement · random_forest. Registre `DiniMeak_NYC_TLC_Duration_Experimental` v1 · exécution `1e83661218ed4ae4b3b93772b548a1cf`.

Les durées de New York ne valident aucune estimation sur Rabat–Salé. Le modèle marocain classe des adresses. Il ne prédit ni la durée ni le prix.

## Portée du contrôle

Les deux empreintes DVC locales du MENPS, les trois SHA-256 des modèles, les versions du registre SQLite et les métriques ont été vérifiés. Les archives KNIME sont lisibles et le fichier Orange est analysable.

Ce contrôle ne réentraîne aucun modèle, ne relance pas les workflows graphiques et ne vérifie pas le stockage distant RustFS.

Depuis la racine avec Python 3.11 ou plus récent, exécuter `python scripts/verify-defense.py`.
