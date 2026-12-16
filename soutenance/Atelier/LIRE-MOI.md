# Dini Meak · Soutenance EMSI

Extraire le ZIP avant de lancer les fichiers. Le seul PDF est Dini-Meak-Soutenance.pdf. La vidéo Dini-Meak-App.mp4 dure 2 min 44 et se lit hors connexion. Elle montre uniquement l’application, avec de la musique originale et des légendes en français. Les profils, les déplacements et les offres utilisés pour la soutenance sont fictifs. Aucun appel, paiement ou envoi de justificatif réel. Les écrans de messagerie, de QR et de sécurité montrent les commandes disponibles sans envoyer de message ni scanner de code.

## Ordre de passage

- Aymane Er-Rachidi, planches 1 à 15. Réserver 2 min 44 à la vidéo après la troisième planche, puis commenter les décisions de réservation et de partage des frais.
- Oussama Essalhi, planches 16 à 31. Architecture, données, contrôles, classification marocaine et traçabilité.
- Yousser Deraoui, planches 32 à 50. AutoML, explications, régression temporelle, exploitation et limites.

Le panneau Commentaires du PDF contient les notes et 15 réponses au jury. Un clic sur une capture l’agrandit dans les lecteurs PDF compatibles. Utiliser le retour du lecteur pour revenir à la vue complète. Les notes restent aussi accessibles dans notes.json.

## Repères par travaux pratiques

| Cours | Éléments effectivement utilisés | Planches |
|---|---|---|
| TP 1 à 4 | Outils Python, pandas, scikit-learn, Git, Jupyter, DVC, RustFS et registre MLflow | 22–25, 29–31, 41 |
| TP 5 et 6 | KNIME, deux canevas Orange, comparaison des modèles, FLAML et H2O | 26–28, 32, 37–39 |
| TP 7 et 8 | Prefect, Node-RED, SHAP et LIME | 32–34, 45 |
| TP 9 et 10 | Docker Compose, kind, Kubernetes, FastAPI et Swagger UI | 16–21, 42–44 |
| TP 11 | Clients TypeScript React et React Native avec Expo | 4–16 |
| Compléments | Contrôles locaux avant déploiement, Prometheus, dérive et restauration de modèle | 44–49 |

Les captures de KNIME, Orange, Node-RED, Swagger, MLflow et Prometheus proviennent de leurs interfaces. Les sorties de Jupyter documentent les commandes et exécutions locales. Le cours cite aussi des alternatives telles que Flask et Django. Elles ne sont pas revendiquées dans Dini Meak. Le workflow GitHub Actions n’a pas été exécuté à distance. Les captures au format téléphone viennent du site adaptatif. Un test physique reste à faire.

## Rejouer Orange

Avec Orange 3.41, ouvrir Orange/MENPS.ows. Double-cliquer sur la source « Adresses MENPS » et sélectionner regions.tab fourni dans le même répertoire. Vérifier 7 594 lignes. Les variables sont la région et la partition. La table est dérivée des données du ministère marocain de l’Éducation nationale, du Préscolaire et des Sports, [établissements publics primaires](https://data.gov.ma/data/fr/dataset/liste-des-etablissements-publics-primaire), juillet 2026, ODbL 1.0. La table dérivée reste sous cette licence.

Ouvrir Orange/NYC.ows et sélectionner train.tab pour janvier puis validation.tab pour février. Choisir « Test on test data » dans Test and Score. Vérifier 18 000 lignes et 6 000 lignes. Pour cette expérience l’entrée Test Data représente la validation. Mars reste exclu du choix du modèle. Les noms de fichiers sont à sélectionner sur chaque poste pour éviter des chemins absolus.

Les 7,153 minutes correspondent à la MAE de la forêt dans l’exécution graphique sur février avec les paramètres des widgets. La deuxième capture montre les apprenants Orange paramétrés par Python. Les 8,076 minutes du tableau Python concernent le test de mars et ne constituent pas une performance au Maroc. Source des partitions [NYC TLC](https://www.nyc.gov/site/tlc/about/tlc-trip-record-data.page), Yellow Taxi, premier trimestre 2024.

Le dossier KNIME contient le flux MENPS exécuté. L’importer dans un espace de travail distinct. Pour recompiler le PDF depuis les sources, exécuter Compiler.ps1 sous Windows avec XeLaTeX, TeX Gyre Pagella, TikZ et Python avec PyMuPDF. Manrope est fourni avec sa licence dans fonts. Les cartes portent l’attribution OpenFreeMap et OpenStreetMap.
