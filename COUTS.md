# Dini Meak · Estimer une course à Rabat–Salé

État au 14 décembre 2026. Tous les prix affichés sont indicatifs. Le covoiturage conserve son calcul séparé.

## Références et limites

- [Le360, tableau du 1er décembre 2026](https://fr.le360.ma/economie/carburants-afriquia-creuse-lecart-les-stations-service-concurrentes-montent-au-creneau_NLMO74VE7VD65HXCLONRPQ5POE/) couvre cinq stations du centre de Casablanca. Médianes calculées de 15,74 MAD/L pour le gasoil et 14,29 pour l’essence. Ces références historiques ne décrivent pas les prix actuels de Rabat ou Salé.
- [Dacia Maroc, Logan, p. 17](https://prod.dacia.ma/brochures/old/brochure_logan_ph2.pdf#page=17) indique 5,3 L/100 km en cycle urbain pour la version diesel retenue. [Peugeot Kisbee S 50 cm³, version 45 km/h](https://static.peugeot-motocycles.fr/files/documents/6a0b06996d543125378042.pdf#page=9) indique 1,75 L/100 km. Les cycles diffèrent. Chaque catégorie utilise un exemple constructeur, sans mesure sur la flotte. Le taxi reprend le profil diesel par hypothèse.
- [Guide pratique de Rabat, p. 33](https://smeps.ma/wp-content/uploads/2022/03/guide-rabat-V2-1.pdf#page=33) mentionne 1,60 MAD au départ et une majoration de nuit de 50 %. Grille actuelle complète non vérifiée. La démo reprend uniquement le départ comme repère historique.

## Calcul côté API

Le serveur choisit pour chaque carburant le dernier relevé administrateur des 30 derniers jours, hors dates futures. Les relevés simulés et déclarés sont utilisables et identifiés dans le détail. À défaut, il affiche la référence historique. Le devis enregistre ses hypothèses et montants au moment du calcul. Les anciens devis restent inchangés.

Avec les paramètres initiaux de démonstration, la base est de 8 MAD, le kilomètre de 2 MAD et la minute de 0,50 MAD. Le barème administrateur actif remplace ces valeurs. Chaque poste est arrondi au centime, demi supérieur.

- **cost-v2** (voiture) ou **cost-v3** (moto) multiplie ces trois postes par 1 en voiture et 0,65 en moto. Le facteur moto est un choix commercial simulé. S’ajoutent le carburant (km × L/100 km × prix du litre ÷ 100), l’entretien (0,25 ou 0,12 MAD/km) et le service (1 ou 0,50 MAD). Les deux derniers postes sont des hypothèses de démo. Le prix au kilomètre représente ici la part commerciale hors frais.
- **meter-demo-v1** prend le maximum entre la base administrateur et 1,60 MAD plus les tranches entières de 100 m à un dixième du prix kilométrique, arrondi au centime. Ce minimum et ces tranches sont simulés. Le carburant et l’entretien du conducteur sont indiqués séparément sans les ajouter au compteur. L’attente et la nuit sont exclues. Le calcul ne valide ni les limites municipales ni l’éligibilité d’une traversée Rabat–Salé.

Pour 6 km et 10 minutes avec les références historiques, la voiture donne 8 + 12 + 5 + 5,01 + 1,50 + 1 = 32,51 MAD. La moto donne 5,20 + 7,80 + 3,25 + 1,50 + 0,72 + 0,50 = 18,97 MAD. Le compteur simulé donne 1,60 + 60 × 0,20 = 13,60 MAD.

## Vérifier

Depuis services/api, exécuter `uv run pytest -q tests/test_fares.py`. Sur le web ou le mobile, choisir deux gares, ouvrir « Voir les prix », choisir un véhicule puis « Calculer le devis » et « Détail du prix ». Dans une base de test, ajouter un relevé gasoil récent puis redemander un devis. Seuls le prix voiture et les coûts internes du taxi liés au carburant doivent changer.

Avant une utilisation réelle, obtenir les grilles locales datées pour chaque ville, les règles de zone et d’attente, relever les prix locaux et valider les consommations sur tickets et kilométrages. Assurance, amortissement, financement, impôts, péages, stationnement, kilomètres à vide et rémunération nette ne sont pas calculés séparément. Le solde après carburant ne constitue pas un bénéfice net.
