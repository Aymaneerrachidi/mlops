# Dini Meak • Soutenance EMSI

Projeter Dini-Meak-30min.pdf (34 pages). Le Guide-oral.pdf accompagne les trois interventions de dix minutes. Le minutage reste à répéter. La version intégrale reprend les 34 pages et continue avec les annexes. Ouvrir la page 35 puis cliquer sur l’index des TP aux pages 87 et 88.

Certaines captures documentent une version antérieure de l’interface. Les pages 39 et 47 à 51 explicitent le nouveau calcul. Le scénario de 6 km sert au test de la formule, celui de 5,026 km vient de l’API. Pour les données et les outils, distinguer les résultats enregistrés, la logique KNIME exécutée en Python et la validation graphique encore attendue.

## Recompiler

Extraire l’archive. Avec XeLaTeX installé, fermer les PDF puis exécuter dans PowerShell depuis le dossier extrait.

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File .\Compiler.ps1
```

Modifier titre.tex pour la couverture, theme.tex pour les styles, corps.tex pour l’exposé et annexes.tex pour les pages techniques. Le guide est indépendant. Adapter son minutage et les renvois de l’index si les numéros changent.
