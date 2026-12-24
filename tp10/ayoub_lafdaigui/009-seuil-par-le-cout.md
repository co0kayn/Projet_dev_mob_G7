# ADR 009 : choisir le seuil d'alerte par le coût

Date : 24/12/2026 · Auteurs : LAFDAIGUI AYOUB

## Contexte
Le seuil 0,3 (ADR 004) avait été choisi en comparant des runs MLflow, sans parler d'argent. Or les deux erreurs du modèle n'ont pas le même prix : une panne ratée coûte 10 000 DH, une fausse alerte 1 500 DH. Il faut un seuil que l'on puisse justifier devant le chef d'atelier, et qui respecte les exigences du TP : rappel ≥ 0,85 et précision ≥ 0,45.

Coût d'un seuil = FN × 10 000 + FP × 1 500, mesuré sur le jeu de test (1 000 relevés, 136 pannes).

## Options étudiées
| Option | Seuil | VP | FP | FN | Rappel | Précision | F1 | Coût (DH) |
|---|---|---|---|---|---|---|---|---|
| 1. Garder le seuil actuel | 0,30 | 102 | 62 | 34 | 0,750 | 0,622 | 0,680 | 433 000 |
| 2. Le meilleur F1 | 0,35 | 98 | 53 | 38 | 0,721 | 0,649 | 0,683 | 459 500 |
| **3. Le moins cher** | **0,15** | 119 | 119 | 17 | 0,875 | 0,500 | 0,636 | **348 500** |

1. **0,30** : 164 alertes seulement, mais une panne sur quatre est ratée. Rappel insuffisant.
2. **0,35** : le meilleur F1, mais le F1 ne connaît pas les prix. C'est l'option la plus chère des trois.
3. **0,15** : 74 alertes de plus qu'à 0,30, dont 17 vraies pannes et 57 fausses alertes. On dépense 85 500 DH de visites inutiles pour éviter 170 000 DH de pannes.

Les voisins de 0,15 ne conviennent pas : 0,10 a une précision de 0,434 et 0,20 un rappel de 0,838. Sur les 19 seuils testés, 0,15 est le seul qui respecte les deux exigences.

## Décision
Le seuil d'alerte est **0,15**. Il devient la valeur par défaut de `MAINTAI_THRESHOLD` dans `maintai/config.py`.

Raison principale : c'est le seuil le moins cher pour l'atelier, 84 500 DH de moins que 0,30 pour 1 000 relevés.

Trois vérifications soutiennent ce choix :
- **La théorie :** 1 500 / (1 500 + 10 000) = 0,13, tout près de 0,15.
- **Un choix fait sans le jeu de test :** en validation croisée sur les 4 000 relevés d'entraînement, le seuil le moins cher est aussi 0,15.
- **La calibration :** les probabilités sont fiables (entre 0,15 et 0,30, le modèle annonce 22,1 % de pannes en moyenne et on en observe 23,0 %), donc la formule théorique s'applique.

## Conséquences
- Pour 1 000 relevés, l'atelier reçoit 238 alertes au lieu de 164, et **une sur deux est fausse**. Il faut prévenir les techniciens, sinon ils finiront par ignorer les alertes.
- 17 pannes sur 136 restent ratées. Quatre d'entre elles ont une probabilité inférieure à 0,05 : même le plus bas des seuils testés ne les attrape pas.
- La valeur exacte dépend de l'échantillon : sur 2 000 tirages avec remise du jeu de test, le meilleur seuil est entre 0,10 et 0,20 dans 88 % des cas, et il atteint 0,30 dans moins de 1 % des cas. La zone est solide, pas la deuxième décimale.
- Le seuil suit les coûts : il passe à 0,20 si une panne ne coûte que 5 000 DH, et à 0,05 si elle en coûte 20 000. À recalculer avec `python -m maintai.evaluation --cout-panne … --cout-alerte …` si les prix, les données ou le modèle changent.
