# Dini Meak · Soutenance EMSI

Extraire le dossier complet avant de lancer la présentation. Ouvrir Dini-Meak.pdf en plein écran. Le guide séparé contient le texte de prise de parole et quinze questions du jury. Les trois intervenants disposent chacun de dix minutes.

| Temps | Intervenant | Planches | Démonstration |
|---|---|---|---|
| 0–10 min | Aymane Er-Rachidi | 1–15 | Après la planche 3, réserver deux minutes au parcours ou au film. |
| 10–20 min | Oussama Essalhi | 16–30 | Architecture, fiabilité, jeux de données et sélection du classifieur. |
| 20–30 min | Yousser Deraoui | 31–45 | Explicabilité, durée, déploiement, retour arrière et limites. |

## Sans Internet

Lire Dini-Meak.mp4 depuis le disque, avec un lecteur local. Le film de 1 min 59 comporte une narration française de synthèse et des sous-titres incrustés. Le SRT reprend la narration. Les images proviennent du navigateur avec des comptes de démonstration. Le temps est compressé, les conducteurs et leurs mouvements sont simulés et aucun argent ne circule.

Ouvrir Cycle-MLOps.pdf dans le paquet pour agrandir les preuves. Les captures Jupyter reproduisent les commandes et résultats. Les captures graphiques proviennent de KNIME, Orange, MLflow et Prometheus. Les interfaces distantes de cartographie et de routage ne sont pas garanties hors connexion.

## Depuis la racine du projet sur le PC préparé

Les commandes suivantes s’exécutent sous Windows PowerShell. Le dépôt, les images Docker déjà construites, les environnements, Chromium Playwright et les comptes locaux sont nécessaires au mode interactif. Aucun identifiant ni dump de la base ne figure dans le paquet.

~~~powershell
# Répétition locale avec les trois comptes simulés
.\scripts\defense.ps1 -Check
# Vérification supplémentaire de Metro déjà démarré et de l’adresse LAN configurée
.\scripts\defense.ps1 -Check -Mobile
# Ouverture des sessions de démonstration
.\scripts\defense.ps1
# Lecture locale sans contacter les services
.\scripts\defense.ps1 -Offline
~~~

Le script réutilise les services actifs. Si nécessaire, il lance Compose sans téléchargement ni reconstruction. Démarrer Docker Desktop au préalable. Le scénario prépare une offre solidaire si aucun départ de démonstration adéquat n’est disponible. Il ne réserve pas à la place du passager. En cas d’échec, le lancement interactif ouvre le support local. Si la carte seule ne répond plus, utiliser directement le mode hors ligne.

Pour une répétition, saisir Tabriquet et Gare Rabat Ville, comparer les véhicules, vérifier le devis, choisir une offre simulée puis confirmer la montée à bord après l’arrivée. Montrer ensuite Covoiturage, Mon campus et les places gratuites. Côté conducteur, ouvrir Mes trajets pour voir les demandes. Ne pas ouvrir les justificatifs ou les coordonnées personnelles devant le jury.

## Contrôles du 16 décembre 2026

- 23 tests FastAPI réussis sur PostGIS isolé. Un avertissement de dépréciation Starlette. Tests des rôles, rotation, révocation, concurrence, annulation et répétition de requête. Ces tests ne constituent pas un audit de sécurité indépendant.
- Contrôle des types et ESLint Expo, contrôle JSX et compilation React réussis. Le test de coupure Chromium conserve la saisie et retrouve la session. Trois langues et quatre largeurs testées sur la page de réservation, sans débordement horizontal. Les traductions restent partielles.
- Sauvegarde PostgreSQL restaurée séparément, migration 0014_campus_circles et 12 comptes de part et d’autre. La copie privée est conservée sur le poste. Aucune vérification exhaustive ligne par ligne.
- Les bundles Expo iOS et Android ont été servis depuis le PC. Les captures étroites sont des vues web adaptatives. La validation sur appareil physique reste à faire. Pour démarrer Metro, exécuter npm run mobile depuis le dépôt puis ouvrir Expo Go sur le même Wi-Fi. Contrôler connexion, menu de langue, carte, boutons, clavier, passage en arrière-plan et retour réseau avant la présentation.
- Les essais locaux ne démontrent ni la tenue en charge publique ni une MAE marocaine. L’expérience NYC utilise des durées de taxi. Le classeur MENPS sert à suggérer une région.

## Reproduction

~~~powershell
python scripts/check-recovery.py
.\scripts\validate-local.ps1
.\soutenance\Defense\Compiler.ps1
~~~

Pour recompiler depuis l’archive, exécuter Compiler.ps1 dans le dossier extrait. XeLaTeX et les paquets Beamer, fontspec et TikZ doivent être installés. Le thème utilise Segoe UI si disponible.

Données scolaires du ministère marocain de l’Éducation nationale, du Préscolaire et des Sports, [établissements publics primaires](https://data.gov.ma/data/fr/dataset/liste-des-etablissements-publics-primaire), juillet 2026, ODbL 1.0. Trajets [NYC TLC](https://www.nyc.gov/site/tlc/about/tlc-trip-record-data.page), Yellow Taxi, janvier à mars 2024. Carte OpenFreeMap et OpenStreetMap, attribution visible dans le navigateur.
