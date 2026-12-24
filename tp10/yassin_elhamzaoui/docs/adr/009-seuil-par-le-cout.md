# ADR 009 : Choisir le seuil d'alerte par le coût

Date : 24/12/2026 · Auteurs : Équipe TP10

## Contexte
MaintAI doit signaler les risques de panne sans multiplier les fausses alertes. La panne et la fausse alerte n'ont pas le même coût économique : une panne ratée coûte 10 000 DH contre 1 500 DH pour une fausse alerte.

## Options étudiées
1. Seuil 0,30 : seuil historique, rappel 0,750, précision 0,622 et coût de 433 000 DH pour 1 000 relevés.
2. Meilleur F1 : seuil 0,35, rappel 0,721, précision 0,649, F1 0,683 et coût de 459 500 DH.
3. Coût minimum mesuré : seuil 0,15, rappel 0,875, précision 0,500 et coût de 348 500 DH.

## Décision
Nous retenons le seuil 0,15. Il correspond au plus faible coût sur les seuils testés, est cohérent avec la priorité donnée aux pannes évitées et respecte les exigences de rappel au moins égal à 0,85 et de précision au moins égale à 0,45.

## Conséquences
L'atelier reçoit davantage d'alertes qu'au seuil 0,30 : 119 fausses alertes contre 62, mais seulement 17 pannes sont ratées au lieu de 34. Les équipes doivent disposer d'un processus pour traiter les alertes supplémentaires. Le seuil doit être recalculé si les coûts, les données ou les exigences changent.
