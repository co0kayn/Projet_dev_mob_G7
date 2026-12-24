# ADR 009 : choisir le seuil d'alerte par le coût des erreurs

Date : 24/12/2026 · Auteurs : Abderrahman Erritouni

## Contexte
Le chef d'atelier trouve qu'il y a trop de pannes imprévues. Les deux erreurs du modèle n'ont pas le même prix :
une panne ratée (faux négatif) coûte environ **10 000 DH** (arrêt de ligne, réparation en urgence), une fausse
alerte (faux positif) coûte environ **1 500 DH** (une visite de technicien pour rien). Le seuil 0,3 de l'ADR 004
avait été choisi « à l'œil » dans MLflow ; il faut maintenant le justifier par un calcul.

Coût d'un seuil = FN × 10 000 + FP × 1 500, mesuré sur le jeu de test (1 000 relevés, 136 pannes).
Seuil théorique, si les probabilités étaient parfaitement calibrées : 1 500 / (1 500 + 10 000) = **0,13**.

## Options étudiées
| Option | Seuil | VP | FP | FN | Rappel | Précision | F1 | Coût / 1 000 relevés |
|---|---|---|---|---|---|---|---|---|
| A. Garder l'ancien seuil (ADR 004) | 0,30 | 102 | 62 | 34 | 0,750 | 0,622 | 0,680 | 433 000 DH |
| B. Le meilleur F1 | 0,35 | 98 | 53 | 38 | 0,721 | 0,649 | 0,683 | 459 500 DH |
| C. Le moins cher | **0,15** | 119 | 119 | 17 | 0,875 | 0,500 | 0,636 | **348 500 DH** |

1. **A (0,30)** : moins d'alertes, mais 34 pannes ratées sur 136 ; 84 500 DH de plus que C.
2. **B (0,35)** : le meilleur F1, mais le F1 compte une panne ratée et une fausse alerte comme si elles coûtaient
   pareil ; c'est l'option la plus chère des trois (111 000 DH de plus que C).
3. **C (0,15)** : deux fois plus de fausses alertes, mais deux fois moins de pannes ratées ; le coût le plus faible
   du balayage 0,05 → 0,95, et proche du seuil théorique 0,13.

## Décision
On retient **le seuil 0,15** (option C), mis par défaut dans `maintai/config.py` (`MAINTAI_THRESHOLD`).
Raison principale : c'est le seuil qui minimise le coût réel pour l'atelier, avec les coûts donnés par le chef d'atelier.

## Conséquences
- Pour l'atelier, sur 1 000 relevés : **238 alertes** (au lieu de 164), dont une sur deux est une vraie panne ;
  **17 pannes ratées** (au lieu de 34) ; un rappel de 0,875. Économie : 84 500 DH par rapport au seuil 0,3.
- Les techniciens recevront plus d'alertes : il faut le leur annoncer, sinon ils risquent de les ignorer.
- Le test `test_qualite_minimale_au_seuil_choisi` garde le modèle à rappel ≥ 0,85 et précision ≥ 0,45 dans la CI.
- Si les coûts changent (prix d'une panne, d'une intervention), relancer
  `python -m maintai.evaluation --cout-panne ... --cout-alerte ...` et réviser cet ADR.
- À surveiller : la calibration des probabilités, et la dérive des données (le seuil vaut pour ces données).
