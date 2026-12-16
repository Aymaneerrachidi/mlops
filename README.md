# Dini Meak — socle technique

[Présentation PDF](soutenance/Atelier/Dini-Meak-Soutenance.pdf) · [Vidéo de l’application](soutenance/Atelier/Dini-Meak-App.mp4) · [Vidéo détaillée](soutenance/Soutenance/Dini-Meak.mp4)

[Preuves MLOps](validation/preuves-cycle/) · [Workflows Orange et données](soutenance/Atelier/Orange.zip) · [Dossier de soutenance](soutenance/Atelier/Dini-Meak-Complet.zip)

[Essai privé avec deux volontaires](PILOTE.md) · port 5180, invitations individuelles, sans paiement.

Le déploiement Docker Compose, la surveillance, la sauvegarde et le scénario de soutenance sont documentés dans [DEPLOIEMENT.md](DEPLOIEMENT.md). La matrice exigences/preuves et les limites vérifiées figurent dans [PREUVES_DEPLOIEMENT.md](PREUVES_DEPLOIEMENT.md).

Le dépôt comprend le web React/TypeScript, le mobile Expo/TypeScript, une API FastAPI partagée, PostgreSQL/PostGIS et Alembic. L'identité, les véhicules, les **courses immédiates** et les **covoiturages** sont implémentés. La chaîne ML expérimentale sur des données de New York est décrite dans [ml/README.md](ml/README.md). Voir [Mobilité et preuves](MOBILITE.md) pour la carte, les courses programmées, le PIN et les espèces. Voir [CADRAGE.md](CADRAGE.md) et [AUDIT_DONNEES.md](AUDIT_DONNEES.md).

## Préparer l'environnement (Windows PowerShell)

Prérequis : Git, Node.js/npm, Python/uv, Docker Desktop démarré ; Expo Go sur un téléphone pour l'essai physique. Téléphone et PC doivent être sur le même réseau Wi-Fi et ce réseau doit autoriser la communication entre appareils.

Depuis la racine du dépôt :

```powershell
Get-NetIPAddress -AddressFamily IPv4 | Where-Object { $_.IPAddress -notmatch '^(127|169\.254)\.' } | Select-Object InterfaceAlias,IPAddress
.\scripts\init-env.ps1 -LanIp 192.168.1.114  # remplacer par l'IPv4 Wi-Fi de votre PC
npm install
docker compose up -d db
cd services\api
uv sync --extra test
uv run alembic upgrade head
cd ..\..
```

Le script crée `.env` avec des secrets aléatoires non affichés et configure **la même URL d'API** dans `apps/web/.env` et `apps/mobile/.env`. Ces trois fichiers sont ignorés par Git. `.env.example`, `apps/web/.env.example` et `apps/mobile/.env.example` ne contiennent que des valeurs d'exemple. Si l'adresse LAN change, relancer le script met à jour les clients ; vérifier également `CORS_ORIGINS` dans `.env` avant de redémarrer l'API. Le port hôte PostgreSQL est **55432** pour éviter un conflit local sur 5432.

## Lancer les services

Dans trois terminaux PowerShell distincts, depuis la racine :

```powershell
cd services\api
uv run uvicorn app.main:app --host 0.0.0.0 --port 8000 --reload
```

```powershell
npm run web
```

```powershell
cd apps\mobile
npx expo start --lan
```

Web : `http://localhost:5173` sur le PC, ou `http://<IP_DU_PC>:5173` depuis le téléphone. Mobile : scanner le QR d'Expo avec Expo Go. L'API et sa documentation sont sur `http://<IP_DU_PC>:8000` et `/docs`.

## Contrôles

```powershell
Invoke-RestMethod http://localhost:8000/health
.\scripts\check-connectivity.ps1
cd services\api
uv run pytest -q
uv run alembic current
cd ..\..
npm run build:web
npm run check:mobile
```

Le contrôle de santé renvoie `{"status":"ok","database":"ok"}` uniquement si PostgreSQL répond. Le script compare les URL web/mobile et interroge l'API par l'adresse LAN. Pour la **vérification physique**, ouvrir `http://<IP_DU_PC>:8000/health` dans le navigateur du téléphone, puis créer un compte sur le web et s'y connecter dans Expo Go ; modifier le profil depuis l'un et vérifier le changement dans l'autre. Un test depuis le PC seul ne prouve pas la connectivité du téléphone.

Si la page de santé n'est pas accessible depuis le téléphone, vérifier le Wi-Fi commun, l'isolation des clients sur le routeur et le pare-feu Windows. Si nécessaire, dans un PowerShell administrateur, autoriser **uniquement le sous-réseau local** sur les ports 8000 (API), 5173 (web) et 8081 (Metro) :

```powershell
New-NetFirewallRule -DisplayName 'Dini Meak local dev' -Direction Inbound -Action Allow -Protocol TCP -LocalPort 8000,5173,8081 -RemoteAddress LocalSubnet
```

Supprimer cette règle après les essais réseau : `Remove-NetFirewallRule -DisplayName 'Dini Meak local dev'`. L'accès HTTP sur le LAN est destiné au développement uniquement ; utiliser HTTPS et une configuration de déploiement adaptée avant toute exposition publique.

## Identité et permissions

- `POST /auth/register` : passager, conducteur, ou les deux ; rôle `admin` refusé côté API.
- `POST /auth/login`, `/auth/refresh`, `/auth/logout` : jeton d'accès court, jeton de renouvellement opaque stocké uniquement sous forme de hachage dans la base ; rotation et révocation.
- `GET /me`, `PATCH /me/profile` : compte connecté uniquement.
- `GET /driver/portal` : rôle conducteur ; `GET /admin/users` : rôle administrateur.
- Le web conserve sa session dans le stockage local du navigateur ; le mobile utilise Expo SecureStore. La protection contre les scripts injectés et la configuration HTTPS restent indispensables avant un déploiement public.

Créer le premier administrateur **hors inscription publique**, après la migration :

```powershell
cd services\api
uv run python -m app.cli
```

La commande demande l'adresse, le nom et le mot de passe ; le mot de passe n'est pas affiché. Aucun administrateur par défaut n'est créé.

## Course immédiate

1. Créer un compte passager, un compte conducteur et un véhicule depuis le web ou le mobile. Un même compte peut porter les deux rôles, mais il ne peut pas accepter sa propre demande.
2. Le conducteur choisit son véhicule et sa position, puis passe **en ligne**. Il peut activer le partage au premier plan une fois affecté. Une position transmise par le client reste déclarative.
3. Le passager choisit deux lieux par suggestion, GPS ou carte, puis demande un itinéraire et un devis. Le serveur appelle OSRM et enregistre distance, durée **théorique**, géométrie, voies de l'itinéraire, provenance et version du prix. Le mode d'essai utilise le [serveur de démonstration OSRM](https://github.com/Project-OSRM/osrm-backend/wiki/Demo-server) ; il est réservé à un usage raisonnable et ne garantit pas sa disponibilité. Les coordonnées saisies lui sont transmises. Pour une exploitation durable, régler `OSRM_BASE_URL` vers une instance propre. Les données routières OpenStreetMap demandent une attribution visible.
4. Le devis est une [estimation non officielle par véhicule](COUTS.md). Sa durée de validité initiale est de 10 minutes. La réservation utilise le devis et éventuellement une heure de départ locale.
5. Le conducteur voit les demandes ouvertes et peut en accepter une s'il est disponible. La ligne de course est verrouillée en transaction : une seule acceptation réussit. Il marque son arrivée, saisit le PIN donné par le passager et termine la course. Le règlement en espèces se confirme séparément.
6. Le passager ou le conducteur affecté peut annuler avant démarrage avec motif. Pendant le trajet, l'annulation est réservée à l'administrateur. Fin et annulation sont terminales. Un conducteur doit se rendre de nouveau disponible après sa course.

Routes principales : `POST /vehicles`, `GET /vehicles/me`, `GET/PUT /driver/availability`, `POST /quotes`, `POST/GET /rides`, `GET /rides/available`, `GET /rides/{id}`, puis `POST /rides/{id}/accept|arrive|start|complete|cancel`. Les détails sont aussi visibles sur `/docs`.

L'administrateur peut marquer un compte conducteur comme **simulé** avec `PATCH /admin/users/{id}/simulation` depuis la liste des comptes web/mobile. Ce champ est inscrit sur la course à l'acceptation et affiché aux deux participants. Les positions exemples sont marquées `simulated` dans le devis et restent signalées dans la course. Le chargement facultatif `seed` décrit dans [DEPLOIEMENT.md](DEPLOIEMENT.md) crée un conducteur de démonstration explicitement simulé.

## Covoiturage

1. Le conducteur crée d'abord un véhicule, puis publie un trajet avec départ, destination, date et heure **locales à Casablanca**, nombre de places, véhicule, coût total estimé, contribution par passager et conditions. L'API convertit l'horaire en UTC pour le stockage et refuse les heures locales ambiguës ou inexistantes lors des changements d'heure. Elle vérifie que le véhicule lui appartient et que les places proposées ne dépassent pas sa capacité.
2. La contribution suit une règle **distincte du devis des courses immédiates** (`share-2026-12-v1`). Le conducteur déclare un coût estimé, qui n'est pas vérifié. La contribution publiée par passager ne peut dépasser `coût estimé / (places proposées + conducteur)`, arrondi à la baisse au centime. Les places non occupées restent à la charge du conducteur. Il s'agit d'un partage de frais proposé, **pas d'un tarif officiel** ni d'un paiement intégré.
3. Le passager recherche un départ et une destination avec un rayon de 100 m à 20 km autour de **chacun** des deux points, et éventuellement une date et une heure minimale à Casablanca. La recherche utilise `ST_DWithin` sur des points PostGIS en mètres, avec un rayon de 3 km par défaut. Elle retourne les trajets publiés, futurs et ayant une place libre. La recherche du client utilise 3 km. Le détail peut afficher un tracé OSRM. Aucun détour n’est calculé.
4. Une demande de place reste **en attente** et ne réserve pas de siège. Le conducteur peut l'accepter ou la refuser. Seules les réservations acceptées occupent une place. Le passager ou le conducteur peut annuler une réservation en attente ou acceptée, avec motif, avant le départ. Le conducteur peut annuler le trajet avant le départ : toutes ses réservations en attente ou acceptées passent alors à `cancelled`. L'historique du trajet et de chaque réservation reste consultable.
5. La base impose une réservation par passager et par trajet. Répéter la même demande, acceptation ou annulation renvoie l'état existant sans créer d'autre réservation ni consommer une seconde place. Après refus ou annulation, une nouvelle demande pour le même trajet renvoie cet état final. Une publication identique pour le même conducteur, véhicule et horaire renvoie aussi l'annonce existante ; un contenu différent à cet horaire est refusé. Les décisions de réservation verrouillent la ligne du trajet avant de compter les places acceptées, ce qui sérialise les acceptations concurrentes.

Routes : `POST /carpools`, `GET /carpools/search`, `GET /carpools/mine`, `GET /carpools/bookings/mine`, `GET /carpools/{id}`, `POST /carpools/{id}/bookings`, `POST /carpools/{id}/cancel`, puis `POST /carpool-bookings/{id}/accept|refuse|cancel`. Les permissions sont contrôlées côté API.

Pour essayer depuis le web ou le mobile : connecter un conducteur, créer son véhicule, publier un trajet futur avec les positions d'exemple ; connecter deux passagers et rechercher ces points avec un rayon de 3 km ; demander une place depuis chacun ; accepter une demande, vérifier les places restantes, annuler cette réservation, puis accepter l'autre. L'actualisation des listes affiche les nouveaux états et l'historique. Depuis PowerShell, après `uv run alembic upgrade head`, lancer `cd services\api; uv run pytest tests/test_carpools.py -q` pour vérifier aussi les demandes répétées, les acceptations simultanées et les annulations. La disponibilité d'une API sur le PC ne remplace pas l'essai sur un téléphone physique.

## Échanges, suivi et administration

Appliquer les migrations `0005_engagement_admin` et `0006_carpool_completion` avec `cd services\api; uv run alembic upgrade head`. Les conversations sont liées à une **course acceptée** ou à une **réservation de covoiturage** ; seuls le passager et le conducteur concernés peuvent lire et envoyer des messages. Une conversation refusée ou annulée reste lisible, mais fermée à l'envoi. Les notifications sont enregistrées en base lors des messages et des changements d'état, puis consultées et marquées comme lues dans les deux clients. Il s'agit de **notifications dans l'application**, actualisées à la demande ; aucune notification push n'est annoncée.

Chaque participant peut évaluer **une fois** l'autre après la fin d'une course à la demande. Le conducteur peut déclarer un covoiturage terminé après l'heure prévue du départ : les réservations acceptées deviennent `completed`, les demandes restées en attente sont refusées et les deux participants des réservations terminées peuvent ensuite s'évaluer une fois. Cette déclaration du conducteur **ne vérifie pas indépendamment** que le trajet a eu lieu. L'historique affiche courses, réservations et trajets publiés récents. Le récapitulatif d'une course terminée reprend le devis enregistré et celui d'une réservation acceptée ou terminée reprend la contribution publiée. Le statut passe de `not_recorded` à `cash_received` sur déclaration du conducteur après la fin : **ce ne sont pas des preuves de paiement ni des tarifs officiels**. Le web peut imprimer le récapitulatif affiché.

Le tableau administrateur montre les comptes, véhicules, réservations et indicateurs calculés sur les lignes de la base. Il permet de créer une version inactive de paramètres de devis, puis de l'activer ; les versions et anciens devis ne sont pas modifiés. Les relevés carburant contiennent date UTC, type, prix MAD/L, source et nature **observée, déclarée ou simulée**. Le formulaire demande une date UTC et l'affichage utilise `Africa/Casablanca`. Le calcul distingue gasoil et essence et affiche une référence historique en l’absence de relevé récent. La désactivation d'un véhicule utilisé par une course active ou un covoiturage futur est refusée. Toutes ces routes vérifient le rôle administrateur côté API.

Pour vérifier les parcours avec comptes passager, conducteur et administrateur, et les refus d'accès :

```powershell
cd services\api
uv run alembic upgrade head
uv run pytest tests/test_engagement_admin.py -q
uv run pytest -q
uv run alembic check
cd ..\..
npm run build:web
npm run check:mobile
cd apps\mobile
npx expo lint
```

Le test d'intégration crée des comptes temporaires, exerce les routes et nettoie ses données. L'administrateur du test reçoit son rôle directement en base, jamais par inscription publique. Les interfaces affichent chargement, liste vide, erreur réseau, permission refusée et session expirée ; un renouvellement simultané est partagé entre requêtes. Un essai manuel des interactions web et sur téléphone reste nécessaire avant une démonstration publique.
