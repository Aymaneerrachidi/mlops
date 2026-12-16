# Dini Meak · validation mobilité du 14 décembre 2026

## Lancer la démonstration sous Windows

Depuis la racine avec Docker Desktop, npm et uv, suivre [DEPLOIEMENT.md](DEPLOIEMENT.md) pour initialiser le LAN et pour sauvegarder la base avant migration. Garder les secrets existants. Utiliser une base de démonstration.

```powershell
npm ci
docker compose -f compose.deploy.yaml config --quiet
docker compose -f compose.deploy.yaml up -d --build
Invoke-RestMethod http://127.0.0.1:8000/health
docker compose -f compose.deploy.yaml --profile demo run --rm --no-deps seed
notepad .\demo-private\credentials.json
npm run build:web
npm run check:mobile
npm run lint -w @dini/mobile
uv run --directory services/api alembic check
uv run --directory services/api pytest -q --tb=short
.\services\api\.venv\Scripts\python.exe -X utf8 scripts\demo-mobility.py
Set-Location apps\mobile
npx expo export --platform android --output-dir .expo-check
npx expo start --lan
```

Le script HTTP utilise les comptes simulés de seed. Il laisse une course terminée, une annonce annulée et le conducteur en ligne. Éviter de lancer deux essais avec le même conducteur. Les tests pytest utilisent une base configurée dans l'environnement API avec le barème initial, sans relevé essence actif pour le test du devis de base. Les routes de test unitaires de course sont simulées. Le script HTTP sollicite réellement le réseau.

## Audit et évolution

Avant cette évolution, les formulaires exigeaient des coordonnées, OSRM calculait déjà la route et le serveur sérialisait les acceptations. La recherche PostGIS couvrait les extrémités. L’annonce de démonstration utilisait un état différent de celui attendu par la recherche. Les comptes, tables, historique, contrôles d'accès, prix versionnés et parcours MLOps ont été conservés. La migration 0008 complète le schéma existant. Les anciens panneaux de saisie technique restent hors navigation.

Les nouvelles vues partagent [Mobility.tsx](packages/contracts/src/Mobility.tsx), [la carte](packages/contracts/src/map.ts) et le client HTTP. Les composants de rendu sont propres au [web](apps/web/src/kit.tsx) et à [Expo](apps/mobile/kit.tsx). Manrope est chargé sur le web. Le mobile utilise la police système. Voir [le symbole SVG](apps/web/public/dini.svg) et [l’icône mobile](apps/mobile/assets/dini.png). Contrastes calculés avec la luminance relative de la palette opaque, vert sur citron 9,80:1, texte sur ivoire 14,41:1 et texte secondaire sur ivoire 4,82:1. L’audit complet des états et lecteurs d’écran reste à faire.

## Matrice des preuves

« Intégré » signifie que le code est raccordé. Seule la dernière colonne décrit les contrôles effectués. Aucun essai natif sur appareil ou émulateur n’a été possible.

| Fonction | Web | Mobile | Backend | Validation et limites |
|---|---|---|---|---|
| Accueil et navigation | Intégré | Expo Router | Rôles serveur | Accueil Brave à 375, 768 et 1440 px, pas chaque vue à chaque largeur |
| Comptes, double rôle, profil | Intégré | Intégré | Sessions et permissions | test_auth et connexion passager web. SMTP non essayé |
| Adresses, récents, favoris, GPS | Clavier, carte | Tactile, expo-location | /geo et /places | Suggestions validées au clavier pour deux gares, inverse HTTP. GPS refusé et précision à tester |
| Carte, étapes et route | iframe | WebView | /route et /quotes | Rues, clic sur carte isolée, repères A/B et trajet web visibles. Deux étapes à vérifier sur appareil |
| Devis et réservation | Intégré | Intégré | Devis verrouillé, disponibilité par catégorie | Web connecté, devis de 24,72 DH sans relevé, demande persistante après rechargement puis annulée. test_rides vérifie montant imposé, double envoi et expiration |
| Programmation | Intégré | Intégré | UTC et reprise périodique | test_rides vérifie passé, changement, refus tiers et acceptation trop tôt. Redémarrage en fenêtre de départ à tester |
| Conducteur et PIN | Intégré | Intégré | Mode direct et verrous | Deux acceptations concurrentes donnent 200 et 409. PIN inaccessible au conducteur, démarrage sans PIN refusé. Parcours complet API |
| Position et partage | Suivi et page publique | Suivi, feuille de partage | Position autorisée, jeton haché valable 2 h maximum | Position simulée, révocation puis 404 via HTTP. Pas de suivi arrière-plan |
| Covoiturage | Publication, carte, liste | Intégré | Proximité PostGIS, quantités et transactions | test_carpools et script HTTP, 2 places libres puis 0 puis 2 après annulation. Les demandes en attente ne bloquent aucune place |
| Messages et alertes | Intégré | Intégré | Participants, persistance et identifiant de tentative | test_engagement_admin. Coupure pendant envoi à tester. Notifications internes uniquement |
| Activité, reçu, avis | Intégré | Intégré | Statuts et unicité | test_engagement_admin, reçu HTTP avant et après déclaration d’espèces. Aucun paiement bancaire |
| Administration et assistance | Panneaux et tickets | Panneaux et tickets | Administration, tarifs, relevés, tickets et journal partiel | Tests des permissions et paramètres existants. Traitement d’un ticket et journal à vérifier avec deux sessions |
| Durée et surveillance | Durée routière | Durée routière | OSRM localement utilisé, modèle NYC séparé | test_ml_inference et test_monitoring. Aucun résultat de performance marocain |
| Déploiement | Build Vite et Docker | Typage, lint et export Android | Compose et Alembic | Six tests réussis, avertissement de dépréciation du TestClient. Sauvegarde/restauration non rejouée sur 0008 |

## Services, configuration et données transmises

- [OpenFreeMap](https://openfreemap.org/) fournit le style Liberty et les tuiles vectorielles mondiales sans clé ni quota numérique annoncé. Ce choix remplace les tuiles raster bloquées. [Guide d’intégration](https://openfreemap.org/quick_start/). Le navigateur et la WebView chargent directement tiles.openfreemap.org et MapLibre GL JS 5.6.2 depuis unpkg.com avec contrôle SHA-256. WebGL 2 est nécessaire. Les crédits OpenFreeMap, OpenMapTiles et [OpenStreetMap sous ODbL](https://www.openstreetmap.org/copyright) sont affichés. Les zones consultées sont visibles du fournisseur. Pour héberger le fond, remplacer le style dans map.ts et reconstruire les deux clients.
- [Photon](https://github.com/komoot/photon) propose la [recherche et l’inverse](https://github.com/komoot/photon/blob/master/docs/api-v1.md). PHOTON_URL pointe vers https://photon.komoot.io par défaut. Saisie différée de 550 ms, texte et centre de carte envoyés au fournisseur via FastAPI, priorité Maroc. Seules les sélections sont enregistrées comme récents et favoris, en plus des lieux liés au trajet. Aucun quota garanti sur le serveur de démo. Logiciel Apache 2.0, données issues d’OSM. Prévoir hébergement propre, politique de conservation et suppression avant ouverture.
- [OSRM de démonstration](https://github.com/Project-OSRM/osrm-backend/wiki/Demo-server) reçoit les points ordonnés via OSRM_BASE_URL. Usage universitaire modéré, sans garantie. Limitation locale à environ une requête par seconde pour le serveur public avec un seul processus. Prévoir une instance dédiée avant montée en charge. Profil driving pour toutes les catégories, y compris moto. Aucune matrice ni information trafic en direct. Les trois services fonctionnent sans clé dans cette configuration.
- API_PUBLIC_URL et EXPO_PUBLIC_API_URL doivent désigner la même API accessible du téléphone. Le partage LAN suppose 8000 pour l’API et 5173 pour le web. Configurer CORS_ORIGINS. Le GPS navigateur demande une origine sécurisée, généralement HTTPS ou localhost. HTTP par IP du LAN peut le refuser. Dans ce cas utiliser les suggestions ou toucher la carte et confirmer. N’utiliser le HTTP local qu’avec des comptes de test.
- SMTP_HOST, SMTP_FROM et si nécessaire SMTP_USER et SMTP_PASSWORD dans l’environnement du serveur, STARTTLS sur 587. Sans expéditeur ou hôte, la demande de récupération renvoie 503. Le code expire après 15 minutes. Le module Expo de notifications est configuré, mais l’enregistrement des appareils, l’envoi serveur et les identifiants FCM/APNs manquent. Un build natif et un appareil seront nécessaires.

## Règles et scénario de soutenance

1. Se connecter sur http://127.0.0.1:5173 avec le passager et sur Expo avec le conducteur. Choisir le véhicule de démo et passer en ligne. Garder ASSIGNMENT_MODE=direct. Le premier conducteur admissible qui accepte obtient la course, sans liste de candidats à sélectionner.
2. Chercher Rabat Ville et Salé Tabriquet, sélectionner les gares, confirmer le départ et demander un devis voiture. Le test HTTP a donné 6 463,8 m. Le prix peut varier. Comparer les [prix par véhicule](COUTS.md), puis ouvrir le détail du devis. Le compteur taxi est simulé.
3. Réserver et recharger la page. Accepter depuis le deuxième compte, partager la position au premier plan, annoncer l’arrivée, saisir le PIN du passager puis terminer. Confirmer ensuite les espèces, consulter le reçu et noter le trajet. Les lectures sont périodiques, une position de plus de 60 secondes est ancienne. Un lien révoqué ou une course terminée interrompt le suivi public.
4. Pour une course programmée, saisir une heure future à Casablanca. La demande devient visible 15 minutes avant le départ. L’affectation reste incertaine. Le démarrage anticipé est refusé. Un contrôle au démarrage puis toutes les 30 secondes expire les demandes encore sans conducteur 20 minutes après l’heure prévue ou la création. Les lignes verrouillées sont ignorées jusqu’au passage suivant.
5. Publier un covoiturage futur de deux places, coût déclaré de 60 DH et contribution de 20 DH par personne. Rechercher depuis l’autre compte et faire accepter les deux places, puis annuler. La recherche compare les deux extrémités dans un rayon de 3 km chacune. Aucune compatibilité de détour intermédiaire n’est affirmée.
6. Suivre [la procédure MLflow](DEPLOIEMENT.md) pour la prédiction expliquée NYC, le registre et la surveillance. La durée marocaine provient du routeur. Aucune version du modèle NYC n’est associée artificiellement aux devis marocains. La collecte locale et le rapprochement prédiction/durée observée par course restent à construire.

## Avant une utilisation réelle

Tester sur Android et iOS la WebView, les permissions, le clavier, le retour et la reconnexion. Tester la panne des fournisseurs, la restitution après redémarrage et les liens partagés hors LAN. Le panneau est repliable sans geste de glissement. Les préférences passent principalement par les conditions libres et les favoris. Les filtres avancés, l’édition des rôles, certains contrôles administratifs d’annulation et la vérification documentaire des conducteurs restent incomplets. Ne pas utiliser le prototype comme service de secours. Prévoir TLS, limites d’abus, suivi des dépendances, gouvernance des positions et validation des règles de transport avant usage public.

