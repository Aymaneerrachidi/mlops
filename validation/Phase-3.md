# Dini Meak · Cercles campus et contrôle de soutenance

Recette locale du 16 décembre 2026. Les personnes, positions GPS et départs de démonstration sont simulés. Les captures au format téléphone proviennent de Chromium à 390 px de large.

## Démonstration en trois minutes

1. **Étudiant.** Ouvrir Covoiturage → menu Covoiturage → Cercles campus. Le compte passager de démonstration est déjà inscrit au cercle Gare Rabat Ville → Campus démo Agdal. Déplier Calendrier. Les quatre mardis à 07 h 35 vont du 22 décembre 2026 au 12 janvier 2027, heure de Casablanca.
2. **Réservation.** Choisir Voir les départs du cercle, puis Réserver plusieurs semaines sur la première carte. Retirer le 29 décembre. Trois demandes gratuites restent sélectionnées. Le conducteur traite chaque date séparément. La recette navigateur s’est arrêtée avant l’envoi afin de garder les deux places par date pour la soutenance. L’envoi groupé a été testé sur une base éphémère.
3. **Conducteur.** Dans le même menu, consulter le calendrier et les offres. Après envoi des demandes, ouvrir Mes trajets, accepter une date et vérifier son état côté passager. Les réservations suivantes restent indépendantes.
4. **Créer un autre cercle.** Un étudiant dont le pass couvre la dernière date peut publier un point de rencontre public et un premier départ dans les 28 jours. Le campus vient du pass. Choisir 4, 8 ou 16 semaines. Un conducteur rejoint le cercle comme volontaire, choisit sa première date, la fréquence, le véhicule, le nombre de places et son coût. Les séries comportent au maximum huit départs par publication. Les montants demandés aux étudiants sont de zéro MAD.
5. **Quitter.** Quitter le cercle enlève l’adhésion. Vérifier séparément les offres et réservations déjà enregistrées dans Mes trajets.

Le cercle sert à organiser et signaler des départs. Les offres solidaires restent visibles aux autres titulaires d’un pass compatible. Les cartes du cercle affichent les effectifs, le lieu public et l’horaire. Ne pas utiliser un domicile. Les comptes de simulation sont séparés des autres dans l’annuaire.

## Suivi et sécurité

Avec deux comptes simulés et une course en mode conducteur manuel, accepter puis partager la position depuis le conducteur. Vérifier l’âge du dernier point. Le passager peut générer un lien de suivi temporaire. L’arrêt du GPS efface le point partagé. La révocation invalide le lien et retire le suivi du proche. L’API filtre les positions de plus de 60 secondes. La géolocalisation est prévue au premier plan.

La recette navigateur a utilisé deux sessions, des coordonnées de test et des appels API pour préparer la course et récupérer le PIN. Le partage de position, la révocation, l’arrivée, le démarrage et la fin ont été actionnés dans l’interface. Aucun lien privé ni code n’est inclus dans les captures.

## Preuves techniques

- Les 23 tests API ont réussi après migration sur une base PostGIS éphémère. Une alerte de dépréciation concerne le client de test Starlette.
- La compilation web, TypeScript mobile, le lint Expo et le contrôle de texte JSX sont passés. Les deux bundles Expo servis contenaient le nouveau code.
- Le registre MLflow local a renvoyé les modèles MENPS et NYC. DVC a indiqué que le cache et RustFS étaient synchronisés pour le classeur et la table préparée du MENPS.
- Sur l’API authentifiée, l’adresse d’exemple MENPS a renvoyé Casablanca-Settat avec quatre indices. Le test NYC de la zone 162 vers la zone 75 le 12 mars 2024 à 04 h 05 UTC a renvoyé environ 11,59 minutes avec le modèle enregistré v1 et quatre variations explicatives. Ce sont deux contrôles de fonctionnement. Les performances de test figurent dans [Preuves-ML.md](Preuves-ML.md).

## Rejouer depuis PowerShell à la racine

~~~powershell
python -X utf8 scripts/verify-defense.py
node scripts/check-native-text.cjs
npm run check:mobile
npm run lint -w @dini/mobile
Invoke-RestMethod http://127.0.0.1:8000/health
. ./scripts/ml-shell-env.ps1
ml/.venv/Scripts/dvc.exe status -c ml/men/menps_2026.xlsx.dvc ml/men/addresses.csv.dvc
~~~

Pour rouvrir le registre si le serveur local est arrêté, lancer dans un terminal dédié.

~~~powershell
ml/.venv/Scripts/mlflow.exe ui --backend-store-uri sqlite:///ml/mlflow.db --host 127.0.0.1 --port 5057 --workers 1
~~~

## Reste à valider sur téléphone

Un appareil physique n’était pas accessible pendant cette recette. Sur le même Wi-Fi, recharger Expo Go. Vérifier la sélection tactile de dates, le clavier, le retour après mise en arrière-plan, le refus de localisation, la reprise et l’arrêt du suivi. Ne pas lancer les tests API sur la base de soutenance.
