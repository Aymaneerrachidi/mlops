# Dini Meak · essai privé avec deux volontaires

Le pilote gratuit utilise sa propre base PostGIS, ses propres clés et des invitations à usage unique. Il écoute sur [le PC de présentation](http://127.0.0.1:5180). Le port 5173 reste réservé à la démonstration avec simulations. Ne jamais y saisir les informations des volontaires.

## Avant la présentation

Depuis la racine du projet sous PowerShell, Docker Desktop démarré, relancer si nécessaire.

```powershell
.\scripts\init-pilot.ps1
Invoke-RestMethod http://127.0.0.1:5180/api/health
$lot = Get-ChildItem .\demo-private\pilot\invitations -Filter 'lot-*.txt' | Sort-Object LastWriteTime -Descending | Select-Object -First 1
notepad.exe $lot.FullName
```

Le premier lancement génère un lot avec un code passager et un code conducteur. Chaque code expire après 24 heures. Ne jamais projeter la liste ni communiquer le dossier. Remettre uniquement le code individuel au volontaire concerné. Après distribution, retirer le fichier du poste si sa conservation est inutile. La base ne stocke que les empreintes des codes. Un code n'est pas lié à une identité. Vérifier les participants en personne. Pour un autre lot, exécuter la commande suivante.

```powershell
docker compose --env-file demo-private/pilot/.env -f compose.pilot.yaml run --rm --no-deps invite --passengers 1 --drivers 1
```

Le compte conducteur doit cocher « Je souhaite aussi être conducteur » pendant l’inscription. Le code passager ne permet pas cette option. Chacun choisit son mot de passe d’au moins 12 caractères et accepte les conditions de l’essai. Les e-mails ne sont pas vérifiés. Utiliser des alias distincts et des lieux publics, jamais les adresses personnelles. Les conducteurs admissibles voient les points de la demande avant attribution. Les participants ne sont pas certifiés par la plateforme.

## Deux écrans

- Sur le même PC, ouvrir deux navigateurs ou une fenêtre normale et une fenêtre privée. Deux onglets ordinaires partagent les identifiants.
- Pour un Android de développement déjà autorisé en USB sur ce PC, utiliser le [transfert inversé ADB](https://reactnative.dev/docs/running-on-device). Le script refuse de remplacer un transfert existant. Garder le câble branché. Le téléphone peut ouvrir http://127.0.0.1:5180 dans son navigateur après transfert. Pour essayer Expo Go compatible SDK 58, choisir directement la variante avec -Expo et ouvrir le lien local Metro sur le téléphone.

```powershell
.\scripts\pilot-phone.ps1 -Expo
# Après la séance, arrêter Metro puis retirer les transferts créés
.\scripts\pilot-phone.ps1 -Expo -Disconnect
```

Pour le navigateur seul, omettre -Expo sur les deux commandes. En cas de plusieurs appareils, préciser -Serial avec le numéro affiché par adb devices. N’autoriser le débogage que sur son propre appareil de développement.

- Pour des téléphones sans câble, prévoir un réseau privé et un domaine HTTPS approuvé. Exemple optionnel avec [Tailscale Serve](https://tailscale.com/kb/1242/tailscale-serve) si le PC et les téléphones sont déjà autorisés dans le même réseau privé et si HTTPS y est activé. Contrôler les droits d’accès avant de lancer `tailscale serve http://127.0.0.1:5180`. Utiliser l’URL HTTPS fournie dans les navigateurs. Fermer le processus à la fin. Cette option n’a pas été activée ici. Ne pas publier le port Docker sur Internet. Pour Expo, définir EXPO_PUBLIC_PRIVATE_PILOT=true et EXPO_PUBLIC_API_URL avec l’URL HTTPS suivie de /api avant de lancer Metro. Un lien de suivi localhost n'est accessible que depuis les appareils disposant du transfert.

## Scénario de cinq minutes

1. Le conducteur crée son véhicule de test, choisit sa position, passe en ligne et garde la vue Conducteur ouverte. La disponibilité expire après 60 secondes sans signal de présence.
2. Le passager cherche Gare Rabat Ville puis Gare de Salé Tabriquet, confirme le départ, choisit voiture et réserve sans paiement. Le montant illustre uniquement le calcul du devis.
3. Le conducteur accepte, puis choisit explicitement de partager sa position. Pour la démonstration, rester à l’arrêt ou marcher avec le téléphone. La carte montre les positions reçues, sans déplacement artificiel. Un téléphone éloigné de Rabat peut donner un délai d’approche sans intérêt pour le scénario. Aucune localisation en arrière-plan n’est requise.
4. Échanger un message, revenir à la course, réactiver la position si nécessaire, annoncer l’arrivée. Seul le passager consulte le PIN et le transmet en personne. Démarrer et terminer. Vérifier le récapitulatif et les avis dans Messages.
5. Fermer le pilote après la séance. La commande ci-dessous conserve les données. Planifier leur suppression avec les participants. Les lieux, comptes, messages et historiques persistent. La dernière position de suivi est vidée à la fin, à l’annulation ou lors de l’arrêt explicite reçu. Le nettoyage périodique traite les positions anciennes. Un arrêt brutal du serveur peut différer ce nettoyage.

```powershell
docker compose --env-file demo-private/pilot/.env -f compose.pilot.yaml down
```

## Contrôles et limites

Sept tests API passés, dont concurrence sur un code, expiration, permissions, refus de simulation et d’espèces. Répétition HTTP sur une base jetable avec deux comptes de test, vraies suggestions Photon et route OSRM, acceptation, position déclarée puis arrêt, message, PIN, fin, avis et absence de paiement. Les appareils et les personnes n’ont pas été testés physiquement. L’export Android vérifie la compilation. Les services publics de démonstration, la récupération de compte, les notifications internes, la vérification des conducteurs, la gouvernance des données, l’assistance et l’absence de validation réglementaire ou d’assurance limitent l’usage à une répétition privée. Aucun lancement commercial.
