# Dini Meak · Répétition du 16 décembre 2026

## Avant la salle

Ouvrir Docker Desktop puis double-cliquer sur **Demo-Dini-Meak.cmd** à la racine du projet. Garder la console ouverte. Le lanceur ouvre deux fenêtres isolées déjà connectées, passager et conducteur. Les identifiants restent dans demo-private. Fermer les fenêtres à la fin et ne pas partager ce dossier.

Sur le poste configuré, pour ouvrir aussi l’administration sans relancer la pile, utiliser cette commande depuis la racine.

~~~powershell
python scripts/demo-show.py --admin
~~~

Une publication solidaire simulée est créée si aucun départ de démonstration libre et suffisamment éloigné ne convient. Aucun siège n’est réservé automatiquement. Le départ préparé pendant la répétition est prévu le 17 décembre 2026 à 10 h 40, heure de Casablanca, avec deux places.

## Démo en quatre minutes

1. **Photo.** Dans Profil → Photo et codes QR, choisir Ajouter ma photo. Utiliser une image de démonstration. Montrer Mon QR de profil. Dans l’autre fenêtre, ouvrir Profil → Photo et codes QR puis Vérifier un QR et saisir le code affiché. Le résultat montre le nom, la photo et les rôles.
2. **Pass étudiant.** Le compte passager de démonstration dispose déjà d’un pass approuvé. Dans Profil → Pass étudiant, choisir Présenter mon pass étudiant. Côté conducteur, utiliser Vérifier un QR, importer une capture recadrée du QR ou saisir les 16 caractères. Montrer la date de validité et le campus. Le justificatif reste privé. Une deuxième lecture échoue. Le code dure trois minutes au maximum.
3. **Campus.** Covoiturage → Mon campus → Voir les places gratuites → choisir un départ disponible → Demander ma place gratuite. Dans la fenêtre conducteur, Covoiturage → Mes trajets → accepter la demande du bon départ. Vérifier les places restantes. Le QR seul ne réserve pas une place.
4. **Choix du conducteur.** Réserver → Gare Rabat Ville → Gare de Salé Tabriquet → Voir les prix → choisir une catégorie → Demander une course. Attendre les offres de Nabil et Salma. Balayer horizontalement ou utiliser Suivant et Précédent. Comparer portrait, véhicule, note, nombre de courses, distance et délai. Appuyer sur Choisir pour affecter le conducteur. La voiture se déplace jusqu’au départ en 24 secondes de simulation. Appeler ouvre un dialogue écrit fictif, sans audio ni appel téléphonique. À la notification d’arrivée, choisir Je suis à bord · Démarrer. La course se termine automatiquement après 48 secondes de simulation. Prévoir quelques secondes de synchronisation. Nouvelle course revient à la recherche.

   Le compteur en secondes correspond à la démo accélérée. L’heure affichée estime une arrivée à vitesse normale selon le délai du profil pour l’approche, puis la durée routière du devis. Les positions suivent la géométrie routière à vitesse simulée. Si le routage d’approche échoue, le tracé direct est signalé. Les autres scénarios restent manuels.
5. **Données de démonstration.** Portraits générés, profils, notes, historiques et délais fictifs. Distances à vol d’oiseau calculées à partir de positions simulées. Les deux offres acceptent le même devis estimatif du serveur. Le passager peut annuler avant le choix. Pour les autres scénarios, ouvrir Détail du devis et options → Mode de réservation.

## Variante avec conducteur humain

Dans Conducteur, vérifier le véhicule présélectionné et choisir une position, puis passer en ligne. Côté passager, sélectionner la catégorie correspondante et choisir Détail du devis et options → Mode de réservation → Conducteur manuel avant de réserver. Accepter dans l’autre session. Après Je suis arrivé, le passager affiche le QR de départ. Le conducteur choisit Démarrer avec le QR du passager. La lecture démarre la course. Le PIN reste utilisable. Terminer la course depuis la fenêtre conducteur. Le profil de l’autre participant est consultable pendant la course.

Pour montrer un nouveau dossier étudiant, employer un compte passager de démonstration sans pass approuvé et une image fictive. Choisir le campus de démonstration, joindre le justificatif et envoyer. Dans Administration, ouvrir la section de contrôle des pass, examiner puis approuver ou refuser. La validation reste manuelle.

## Téléphone

Sur le même réseau privé de confiance, utiliser l’adresse affichée par le lanceur. Le Wi-Fi public peut isoler les appareils. Le serveur de démo utilise HTTP. Utiliser uniquement les comptes de démonstration. Sur le web, importer une photo du QR ou entrer le code. Pour lancer Expo avec l’adresse LAN actuelle, utiliser la commande suivante.

~~~powershell
powershell -NoProfile -ExecutionPolicy Bypass -File .\scripts\demo-lan.ps1 -Mobile
~~~

Le bouton caméra dépend des permissions et de la version native installée. Le test de la caméra sur téléphone physique reste à effectuer. Le géocodage, le fond de carte et le routage nécessitent un accès réseau.

## Phase 2 · Une demande de trajet vers le campus

Ouvrir les deux comptes simulés. Choisir un créneau futur encore libre pour le conducteur. Les horaires sont ceux du Maroc.

1. **Étudiant avec pass validé.** Dans Covoiturage, ouvrir le menu déroulant puis Mon campus · demander un trajet. Choisir une gare ou un autre point de rencontre public, le jour et l’heure de départ. Autoriser le partage puis publier. La demande peut être retirée. Un seul départ peut être demandé à la fois, sous 14 jours.
2. **Conducteur.** Ouvrir Covoiturage → Demandes étudiantes. Les demandes avec les mêmes coordonnées de départ, de campus et le même horaire sont regroupées. Le conducteur voit le nombre de personnes, les points et le créneau. Les noms et justificatifs restent masqués. Éviter toute adresse personnelle dans une démonstration.
3. **Offre.** Utiliser Proposer ce trajet. Vérifier le véhicule, la date et les places, indiquer le coût estimé à la charge du conducteur et publier à 0 MAD. Les places sont accessibles aux titulaires d’un pass valable pour ce campus. La demande ne garantit aucune place.
4. **Étudiant.** Ouvrir les notifications puis Covoiturage → Mon campus → Voir les places gratuites. Vérifier les détails du trajet marqué comme proche de la demande. Demander la place. Le conducteur accepte dans Mes trajets. Vérifier que la demande correspondante disparaît du tableau.
5. **Autre scénario.** Pour un partage classique, choisir Publier une offre. Avec deux places et 50 MAD de coût déclaré, Appliquer cette part propose 16,66 MAD par personne, conducteur inclus. Le serveur contrôle le plafond.

Le rapprochement utilise deux distances à vol d’oiseau de 500 m au maximum et un écart de départ de 15 minutes au maximum. Il ne calcule ni détour ni heure réelle d’arrivée. L’alerte apparaît dans l’application pour une nouvelle offre compatible. Les demandes de démonstration sont séparées des demandes réelles dans le tableau.

Pour contrôler le rendu avant la répétition, lancer `node scripts/check-native-text.cjs` depuis la racine. Sur le téléphone, recharger Expo Go, ouvrir une course acceptée, déplier Aide et sécurité puis consulter Activité → Filtrer les trajets. Vérifier l’absence d’avertissement de texte hors composant Text. Tester ensuite le sélecteur de date dans Mon campus.

## Vérifier le parcours sur petit écran

Sur le téléphone connecté au même Wi-Fi, utiliser le lien du lanceur. Pour tester le GPS en HTTP local, prévoir le choix manuel sur la carte si le navigateur refuse la localisation.

1. Dans Réserver, agrandir puis réduire la carte. Refuser la localisation, toucher un point sur la carte et vérifier le départ avant de confirmer. Revenir à la recherche et saisir une destination récente.
2. Faire la course simulée décrite plus haut. À destination, ouvrir le récapitulatif, vérifier le montant et la mention de simulation. Choisir une note et l’envoyer une fois. Une note de test reste dans la base de démo.
3. Ouvrir Activité, déplier cette course et vérifier la note après rechargement. Ouvrir la conversation. Depuis Messages, essayer aussi une notification liée à une réservation accessible.
4. Avec un pass validé, ouvrir Profil → Pass étudiant → Trouver un départ solidaire. Les nouvelles offres sont séparées des demandes existantes, accessibles par Mes trajets. Avec un compte sans pass, choisir le campus de démo pour faire apparaître le justificatif. Utiliser uniquement une image fictive.
5. Avec le conducteur hors ligne, indiquer sa position, passer en ligne puis hors ligne. Avec le compte administrateur, ouvrir Réservations, filtrer les dossiers en attente et en cours, revenir à la liste entière puis afficher la suite.
6. Sur Expo, vérifier également le retour depuis l’arrière-plan, le clavier, les gestes sur la carte et la sélection d’une image. Une compilation Android ou une fenêtre de navigateur étroite ne valide pas ces interactions natives.

## Vérifications

~~~powershell
python scripts/demo-show.py --check --admin
Invoke-RestMethod http://127.0.0.1:8000/health
~~~

La migration 0012_demo_cards conserve les photos de profil redimensionnées et les empreintes de codes temporaires dans PostgreSQL. Les routes authentifiées sont GET /cards/me, POST /cards/photo, /cards/issue, /cards/revoke, /cards/verify et GET /cards/ride/{ride_id}. Le scénario de simulation se choisit dans POST /rides avec demo_mode égal à offers (sélection par POST /rides/{ride_id}/offers/{name}), accept, decline ou retry. POST /rides/{ride_id}/demo/{action} est réservé au propriétaire simulé et aux courses automatiques de démonstration. Le pilote privé désactive ces scénarios.

Les 18 tests API ont été exécutés sur une base temporaire. Ne jamais lancer les tests sur la base utilisée en salle. Les scénarios sont dans services/api/tests/test_demo_cards.py.
