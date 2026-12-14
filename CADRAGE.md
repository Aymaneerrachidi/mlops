# Dini Meak — cadrage provisoire

**Statut :** document de travail, à valider contre les consignes du professeur avant de figer le périmètre.  
**Zone pilote :** Rabat–Salé. **Langue :** français. **Devise :** MAD.  
**Temps :** stockage en UTC (`timestamptz`), affichage dans `Africa/Casablanca`.  
**Règle de preuve :** toute donnée et tout résultat affiché portent une provenance `réelle`, `calculée` ou `simulée` lorsque cette distinction compte pour la démonstration.

## 0. État du dossier et de l'environnement au 13 décembre 2026

- Dossier courant vide : aucun code, document de consignes, fichier de données ou dépôt Git trouvé. Aucune application n'a été créée.
- Windows / PowerShell. Git, Node.js 22.17.0, npm 11.4.2, Python 3.13.5, uv 0.10.8, Docker CLI 29.6.2 et Compose v5.3.1 sont accessibles.
- Le moteur Docker ne répond pas : Docker Desktop devra être démarré ou réparé avant la vérification des conteneurs.
- PostgreSQL 18, KNIME et Orange sont présents dans les répertoires d'installation. Leur fonctionnement, leurs versions exactes pour KNIME/Orange et la disponibilité de PostGIS restent à vérifier.
- DVC, MLflow, RustFS, `psql`, `adb`, l'émulateur Android et Expo ne sont pas accessibles par commande dans la session actuelle. Cela ne prouve pas qu'aucun émulateur ou téléphone ne soit disponible.

## 1. Parcours par rôle et plateforme

| Rôle | Web React | Mobile Expo |
|---|---|---|
| Passager | Créer un compte, gérer le profil, saisir départ/destination et heure, voir durée et devis avec méthode/source, demander une course immédiate ou programmée, chercher et réserver une place de covoiturage, suivre les changements d'état, échanger des messages, consulter notifications/historique et évaluer. | Même parcours essentiel, adapté à la localisation et aux notifications du téléphone si permissions et configuration disponibles. La réservation et son suivi doivent fonctionner même si ces permissions sont refusées. |
| Conducteur | Gérer compte et véhicule, déclarer sa disponibilité, recevoir/accepter/refuser des demandes, gérer les courses programmées, publier un trajet de covoiturage avec places et participation par place, confirmer les réservations, faire avancer les états, échanger, consulter historique et évaluations. | Même cycle opérationnel : disponibilité, demandes, acceptation, étapes de prise en charge et de trajet, réservations de places, messagerie et notifications. |
| Administrateur | Tableau de bord, recherche et consultation des comptes/véhicules/courses/trajets/réservations, modération et suspension motivée, consultation d'événements et d'indicateurs, gestion des paramètres métier autorisés. | Vue d'administration essentielle : consulter les signalements/objets, prendre les décisions de modération permises et vérifier leur effet. Une interface avancée d'analyse reste sur web. |

**Contrôle commun :** l'API attribue le rôle et contrôle chaque action et chaque objet côté serveur. Une interface masquée ne constitue pas une autorisation. Les décisions d'administration sont journalisées sans secret.

## 2. Deux produits de transport distincts

| Aspect | Course à la demande | Covoiturage |
|---|---|---|
| Initiative | Le passager crée une demande de transport, immédiate ou programmée. | Le conducteur publie un trajet prévu et un nombre de places. Le passager réserve des places. |
| Attribution | Un conducteur disponible accepte une demande selon des règles explicites. | Le passager choisit un trajet compatible ; la confirmation dépend des places et de la règle d'acceptation. |
| Prix | Un moteur métier calcule un **devis estimatif** en MAD à partir d'entrées traçables, dont la durée prédite si un modèle valide est disponible. Ce n'est pas un tarif officiel. | Une règle distincte calcule une **participation aux frais** et le montant par place, en respectant les contraintes à confirmer. Aucune tarification de course individuelle n'est réutilisée implicitement. |
| Capacité | Une demande peut préciser des passagers ; le véhicule doit avoir une capacité suffisante. | Stock de places réservable avec verrouillage transactionnel pour éviter la surréservation. |
| Cycle | Demande → acceptation → approche → prise en charge → trajet → fin. | Publication → réservation de place(s) → confirmation → départ → fin. |

Le calcul de durée, le calcul du devis de course et le partage des frais sont trois composants séparés, versionnés et explicables. Les coordonnées et distances doivent provenir d'une source déclarée ; aucune API de géocodage, de routage ou de trafic n'est présumée disponible.

## 3. Matrice fonctionnelle

**P0 = nécessaire à une démonstration complète du cahier exprimé. P1 = amélioration facultative.** Un critère est satisfait par un parcours réel entre interface, API et stockage ; ni bouton inactif ni réponse codée en dur ne valent validation.

| Fonction | Priorité | Critère d'acceptation vérifiable |
|---|---|---|
| Compte, connexion, rôles | P0 | Un utilisateur s'inscrit/se connecte ; les trois rôles voient leurs parcours ; une requête interdite reçoit une erreur côté API. |
| Profil et véhicules | P0 | Le conducteur crée/modifie un véhicule ; capacité et statut sont persistés et contrôlés lors d'une demande/réservation. |
| Adresses et zone pilote | P0 | Le départ et l'arrivée sont enregistrés avec coordonnées/source ; l'API refuse ou signale clairement une demande hors zone selon la règle validée. |
| Durée et devis transparents | P0 | La réponse expose entrées, provenance, version du calcul et montant estimatif en MAD ; aucune estimation n'est libellée « tarif officiel ». |
| Course immédiate | P0 | Un passager demande ; un conducteur disponible accepte ; les deux voient le même état et la fin est persistée. |
| Course programmée | P0 | Un horaire futur est enregistré en UTC ; l'affichage Casablanca est correct ; acceptation et exécution suivent le cycle prévu. |
| Trajet de covoiturage | P0 | Un conducteur publie trajet/horaire/places/participation ; un passager le retrouve par critères cohérents. |
| Réservation covoiturage | P0 | Une place est réservée/confirmée/annulée selon la règle ; deux demandes concurrentes ne dépassent jamais la capacité. |
| Suivi | P0 | Chaque transition autorisée émet un événement persistant visible aux deux parties, avec actualisation de l'interface. |
| Messagerie | P0 | Passager et conducteur liés à une course/réservation échangent des messages persistés ; un tiers est refusé. |
| Notifications | P0 | Un changement pertinent crée une notification persistée, consultable et marquable comme lue sur web/mobile. |
| Historique | P0 | Chaque rôle retrouve ses courses/trajets/réservations terminés ou annulés avec états, dates et montants. |
| Évaluations | P0 | Après une prestation terminée, chaque partie autorisée peut déposer une évaluation unique, liée à la prestation. |
| Administration | P0 | Un admin consulte et modère comptes, véhicules et prestations ; l'effet est visible dans l'API et une trace d'audit est conservée. |
| MLOps et explicabilité | P0 | Une version de données autorisées, un entraînement reproductible, des métriques réelles, un modèle enregistré, une explication et un rapport de surveillance sont démontrés ; si les données manquent, l'état est explicitement « simulation » et la conformité académique reste ouverte. |
| GPS en direct et carte animée | P1 | Après consentement, des positions réelles sont diffusées avec fréquence/rétention définies ; l'interface indique la dernière mise à jour. |
| Push système, paiement, optimisation avancée | P1 | Chaque intégration dispose d'un fournisseur/contrat validé et de tests de bout en bout propres ; aucun faux succès. |

Les notifications P0 sont **dans l'application**. Les push système sont facultatifs. Le suivi P0 porte sur des événements véridiques ; le GPS temps réel est facultatif et ne doit pas être suggéré par l'interface tant qu'il n'existe pas.

## 4. Architecture et dépôt cible

Une API FastAPI unique dessert le web et le mobile. PostgreSQL/PostGIS conserve les données métier et spatiales ; migrations versionnées. Les changements d'état, réservations de places et événements de notification utilisent des transactions. Un canal WebSocket ou une actualisation régulière lit les mêmes événements persistés. Les tâches longues (notifications, inférence asynchrone éventuelle) sont séparées de la transaction métier sans perdre les événements.

Le service d'estimation de durée charge un artefact identifié et retourne valeur, unité, version, provenance et explication. Le moteur métier calcule le devis ; le moteur de covoiturage calcule séparément la participation. Si aucun modèle valide n'est disponible, l'API indique explicitement l'indisponibilité ou une simulation autorisée, sans inventer une prédiction.

```text
dini-meak/
  apps/
    web/                 # React + TypeScript
    mobile/              # React Native + Expo + TypeScript
  services/
    api/                 # FastAPI, règles métier, permissions, migrations
  packages/
    contracts/           # Schémas API, génération des types clients
  ml/
    data/                # métadonnées / pointeurs DVC, jamais de secret
    pipelines/           # préparation, entraînement, évaluation, explication
    knime/               # workflow exporté et notice de reproduction
    orange/              # workflow exporté et notice de reproduction
    monitoring/          # qualité des données, dérive, performance si vérité terrain
  infra/
    compose/             # PostgreSQL/PostGIS, RustFS, MLflow, API
  docs/                  # consignes, décisions, provenance, protocole de démo
  tests/                 # parcours de bout en bout et contrats critiques
  .dvc/                  # après initialisation
  dvc.yaml
  README.md
  .env.example           # noms des variables uniquement
```

**Chaîne MLOps visée :** Git versionne code/configuration/workflows ; DVC versionne les données et étapes ; RustFS sert de stockage objet compatible avec la configuration retenue ; KNIME et Orange documentent l'exploration et les comparaisons ; MLflow consigne expériences, métriques et artefacts ; Docker Compose reproduit les services ; un rapport d'explicabilité décrit les facteurs utilisés et limites ; la surveillance suit qualité des entrées, dérive et erreurs quand les durées observées existent. Les droits/licences des données et la compatibilité exacte des outils seront vérifiés avant intégration.

## 5. Entités et relations principales

| Entité | Relations et règles clés |
|---|---|
| `user`, `role`, `profile` | Un compte a un ou plusieurs rôles autorisés ; profil et statut de modération. |
| `vehicle` | Appartient à un conducteur ; capacité, informations déclarées et statut de validation. |
| `place` | Nom facultatif, point PostGIS, adresse/source/provenance ; utilisé pour départ et arrivée. |
| `ride_request` | Créée par un passager ; départ, arrivée, `requested_at` UTC, type immédiat/programmé, effectif et statut. |
| `ride` | Issue d'une demande acceptée ; conducteur, véhicule, durée/devis figés à l'acceptation, statut et horodatages. |
| `ride_quote` | Entrées, durée et version du modèle ou méthode, version de règle, montant MAD, validité et provenance. |
| `carpool_trip` | Publié par un conducteur ; véhicule, itinéraire/étapes éventuelles, horaire, places offertes, règle de frais et statut. |
| `carpool_booking` | Lie passager et trajet ; nombre de places, montant de participation figé, statut. Somme des places actives ≤ capacité offerte. |
| `status_event` | Lie une course ou une réservation à ancien/nouvel état, acteur, date et motif ; source du suivi et de l'audit métier. |
| `message`, `notification` | Liés à un objet et à des participants autorisés ; lecture et horodatage. |
| `rating` | Lie évaluateur, évalué et prestation terminée ; unicité par auteur/prestation. |
| `admin_action` | Administrateur, cible, décision, motif et date ; append only. |
| `model_version`, `prediction`, `observed_duration` | Traçabilité de l'inférence, de l'explication et, si mesurable, de l'erreur réelle. |

Identifiants stables, montants en valeur décimale ou centimes de MAD, contraintes d'unicité et clés étrangères. Les dates sont stockées en UTC ; le fuseau Casablanca sert uniquement à l'affichage et à l'interprétation d'une heure saisie localement.

## 6. États et transitions

### Course à la demande

`demandée` → `proposée` → `acceptée` → `conducteur_en_approche` → `passager_à_bord` → `en_cours` → `terminée`.

- Une course programmée commence `programmée`, puis rejoint `proposée` à l'heure/règle de diffusion retenue. La demande immédiate commence `demandée`.
- `demandée`, `programmée` ou `proposée` peuvent devenir `annulée` ou `expirée` selon acteur, délai et règles à confirmer.
- Après acceptation, une annulation reste possible uniquement selon la politique validée, avec motif enregistré. Les états `terminée`, `annulée`, `expirée` sont terminaux.
- Le serveur valide acteur, ancien état et transition atomiquement ; chaque succès crée un `status_event`.

### Réservation de covoiturage

Le trajet publié possède son propre cycle : `publié` → `ouvert` → `départ_effectué` → `terminé`, ou `annulé`. La réservation suit : `demandée` → `confirmée` → `embarquée` → `terminée`, avec sorties `refusée`, `annulée` et `expirée` selon la politique. Une confirmation réserve les places dans la même transaction ; une annulation autorisée les libère. Un trajet annulé entraîne la clôture cohérente des réservations actives et des notifications.

La règle « confirmation automatique ou par conducteur », les délais, les absences et les pénalités sont à confirmer. Aucun paiement ou remboursement n'est supposé.

## 7. Plan par étapes et preuves

| Étape | Livrable vérifiable | Vérification / sortie |
|---|---|
| 0. Consignes et données | Consignes du professeur, critères de notation, inventaire des données/licences et décisions de périmètre. | Sources conservées ; chaque incertitude bloquante est résolue ou explicitement acceptée comme simulation. |
| 1. Socle reproductible | Git, structure, Compose, PostgreSQL/PostGIS, RustFS, MLflow et configuration sans secret ; documentation PowerShell. | Démarrage local, migration, connexion aux services et redémarrage avec données persistées. |
| 2. Contrats et sécurité | Modèle de données, migrations, FastAPI, authentification, rôles, permissions objet, contrats typés. | Tests API de permissions, contraintes et sérialisation UTC ; une action interdite est refusée. |
| 3. Course individuelle | Devis explicite, immédiat/programmé, affectation, transitions, historique ; web et mobile branchés sur l'API. | Scénario passager → conducteur → fin depuis les deux clients, avec données persistées. |
| 4. Covoiturage | Publication, recherche, calcul des frais distinct, réservation et capacité transactionnelle. | Scénario complet et test de réservation concurrente sans surréservation. |
| 5. Communication et administration | Événements de suivi, messages, notifications internes, évaluations et modération sur web/mobile. | Scénarios entre deux comptes et admin ; contrôle d'accès d'un tiers. |
| 6. Données et MLOps | Jeu de données autorisé ou simulation identifiée ; DVC/RustFS, workflows KNIME/Orange, entraînement/évaluation MLflow, explication, surveillance. | Reproduction depuis révision Git + version DVC ; métriques et limites issues d'une exécution réelle. |
| 7. Intégration et démonstration | Conteneurs, scripts PowerShell, tests de bout en bout, scénario de présentation et inventaire des limites. | Installation à partir du dépôt, démonstration web/mobile/API/ML, vérification des dates et du marquage réel/calculé/simulé. |

À **chaque étape** : implémenter le seul périmètre demandé, exécuter les vérifications pertinentes et fournir les commandes PowerShell ainsi que le résultat observé. Aucun jalon n'est déclaré fini à cause d'une interface seule ou de données factices non signalées.

## 8. Incertitudes et informations manquantes

### Bloquantes avant gel du périmètre ou du modèle

1. Consignes exactes du professeur : livrables, barème, échéance, technologies imposées, niveau de démonstration MLOps, conditions d'usage de données simulées, exigences de déploiement et de rapport.
2. Données de trajets Rabat–Salé : source, accès, licence, période, volume, variables, qualité, droit de redistribution et vérité terrain des durées. Aucun jeu de données n'est actuellement fourni dans le dossier.
3. Source autorisée pour géocodage, routage, distances et éventuellement trafic ; quotas, licence et couverture locale. Aucun fournisseur n'est choisi.
4. Référence réglementaire et règles de fonctionnement applicables au service, surtout transport rémunéré, covoiturage et données personnelles. À faire valider ; ce cadrage ne présume aucune conformité.

### Décisions produit et de démonstration

5. Profils exacts, création/validation des comptes conducteurs, véhicules et administration.
6. Règles de prix de course, majorations éventuelles, validité d'un devis, paiement hors application ou intégré ; taux/limites de partage des frais.
7. Politique de disponibilité, attribution, réservation automatique ou manuelle, annulation, retard, absence, expiration et pénalités.
8. Frontière géographique précise de la zone pilote et disponibilité de points/adresses de démonstration.
9. Matériel de test mobile : téléphone Android/iOS, simulateur, réseau local, permissions de localisation et notifications.
10. Hébergement cible, budget, noms de domaine, comptes/services externes, gestion des secrets et politique de sauvegarde.
11. Définition attendue de « suivi » et « notifications » par le professeur : événements dans l'application, GPS temps réel, push système ou combinaison.
12. Règles de conservation des messages, positions, évaluations et données d'entraînement ; consentement et anonymisation.

**Prochaine décision nécessaire :** obtenir les consignes du professeur et les sources de données avant de verrouiller la portée académique, les métriques de modèle et la démonstration. Le reste du document est une proposition de conception, pas une affirmation sur des données, API, licences ou résultats existants.
