# Dini Meak · Soutenance intégrée

Ouvrir Dini-Meak-Soutenance.pdf. Les 48 planches rassemblent les 18 vues de l’application et les 22 preuves MLOps. Les deux autres images sont les logos des établissements. La version annotée contient une note par page et 15 questions du jury avec leurs réponses. Les commentaires sont accessibles dans un lecteur PDF compatible. Dans les lecteurs prenant en charge les liens internes, cliquer sur une capture permet de l’agrandir. La commande de retour du lecteur ou la fonction « Ajuster la page » rétablit la vue générale.

| Temps | Intervenant | Planches |
|---|---|---|
| 0 à 10 minutes | Aymane Er-Rachidi | 1 à 15 |
| 10 à 20 minutes | Oussama Essalhi | 16 à 31 |
| 20 à 30 minutes | Yousser Deraoui | 32 à 48 |

Pour la soutenance de 30 minutes, réserver deux minutes à la manipulation après la troisième planche. Le film intégral de 22 minutes 14 est un support de répétition ou de secours. Éviter de le jouer intégralement en plus de l’oral. Ses 48 chapitres suivent les planches. La voix française est synthétique et les sous-titres sont sélectionnables. Narration.txt reprend le texte.

Les profils et les déplacements du parcours sont fictifs. Aucun débit réel. Les captures étroites montrent le site web adaptatif. La vérification sur appareil physique reste à faire. Les durées NYC ne valident pas un modèle de durée au Maroc.

Les captures KNIME, Orange, MLflow et Prometheus proviennent des interfaces. Les autres preuves MLOps montrent des cellules Jupyter exécutées. Le F1 mesure la classification des adresses marocaines, la MAE mesure les erreurs de durée à New York.

## Sources de données

Ministère de l’Éducation nationale, du Préscolaire et des Sports, Maroc. [Établissements publics primaires](https://data.gov.ma/data/fr/dataset/liste-des-etablissements-publics-primaire), juillet 2026, ODbL 1.0.

[NYC Taxi and Limousine Commission](https://www.nyc.gov/site/tlc/about/tlc-trip-record-data.page), courses Yellow Taxi du premier trimestre 2024. Cartes OpenFreeMap et OpenStreetMap.

## Reconstruction

Depuis le dossier extrait sous Windows, lancer Compiler.ps1 avec PowerShell. Prévoir XeLaTeX, TikZ, fontspec, TeX Gyre Pagella et Python avec PyMuPDF. Manrope est fourni sous licence SIL OFL dans fonts. Le document principal est Soutenance.tex. Les planches sont dans planches.tex et les commentaires dans notes.json. Le script finaliser.py ajoute le sommaire, les annotations et les liens au PDF final.
