# Compte rendu · TP10 : MaintAI 1.0, mesuré, expliqué, documenté

**Groupe :**G1·  **Membres :SAFAA HASSNAI  ·  **Date :** 24/12/2026 12:10

## 1. Mise en place

Le projet a été installé dans un environnement virtuel local, les données générées, puis le modèle entraîné.

Résultat final :

```
133 passed
```

## 2. Sprint 1 : mesurer, puis choisir le seuil par le coût

**Prédiction.** Le seuil le moins cher sera plus bas que 0,30 : une panne ratée coûte 10 000 DH contre 1 500 DH pour une fausse alerte, donc il faut prendre plus de risques d'alerte pour rater moins de pannes.

Sortie de `python -m maintai.evaluation` :

```
Seuil théorique : 0.130 ; seuil mesuré le moins cher : 0.15
```

| | Seuil 0,3 (avant) | Meilleur F1 | Le moins cher |
|---|---|---|---|
| seuil | 0,30 | 0,35 | 0,15 |
| rappel / précision | 0,750 / 0,622 | 0,721 / 0,649 | 0,875 / 0,500 |
| coût pour 1 000 relevés (DH) | 433 000 | 459 500 | 348 500 |

Le seuil 0,35 maximise le F1, mais ne minimise pas le coût parce que le F1 donne le même poids à la précision et au rappel. Le seuil 0,15 a davantage de fausses alertes, mais rattrape assez de pannes pour être moins cher.

## 3. Sprint 2 : expliquer le modèle

Sortie de `python -m maintai.explain` :

```
Coefficients : vibration_mm_s 2.164, temperature_c 1.370,
load_pct 1.248, runtime_hours 0.718
Permutation : vibration_mm_s 0.519, temperature_c 0.171,
load_pct 0.162, runtime_hours 0.055
```

Les deux classements donnent la vibration, puis la température, la charge et les heures de fonctionnement. Cet ordre correspond à la règle du jeu de données.

Relevé expliqué :

```
72,5 °C, 6,1 mm/s, 85 %, 15 000 h
base -3,728 ; vibration +3,125 ; température +1,733 ;
charge +1,313 ; heures +0,619 ; logit 3,062 ; probabilité 0,9553
```

Phrase au chef d'équipe : « Cette machine est signalée à 95,53 % surtout à cause de sa vibration élevée, suivie de sa température, de sa charge et de ses heures d'utilisation; l'explication décrit le modèle, pas la cause physique. »

## 4. Sprint 3 : tester le comportement, documenter, livrer

Les tests de direction vérifient chacune des quatre variables, l'invariance vérifie l'ordre des champs et le test machine très usée vérifie le seuil. La fiche est complète et les tests passent.

| Niveau | Fichiers |
|---|---|
| données | test_data.py |
| modèle | test_train.py, test_comportement.py, test_evaluation.py, test_explain.py |
| API | test_api.py, test_assistant_api.py, test_explain_api.py, test_security.py |
| client et interface | test_client.py, test_cli.py, test_ui.py |
| RAG et LLM | test_answer.py, test_llm.py, test_rag.py, test_securite_rag.py |
| livraison | test_package.py, test_docker.py, test_ci.py, test_model_card.py |

## 5. Décision : l'ADR 009

L'ADR 009 choisit le seuil 0,15. À ce seuil, le jeu de test donne 119 vrais positifs, 119 faux positifs, 17 faux négatifs et 745 vrais négatifs, pour un coût de 348 500 DH sur 1 000 relevés.

## 6. Questions de compréhension

1. L'exactitude ne suffit pas : elle est la même que celle de la baseline qui ne détecte aucune panne. Le rappel et la précision montrent l'utilité du modèle.
2. À 0,50, MaintAI voit moins de pannes : rappel 0,574, précision 0,736 et coût 622 000 DH, contre rappel 0,875 et coût 348 500 DH à 0,15.
3. Une forêt aléatoire additionne les décisions de plusieurs arbres et ses probabilités sont les moyennes de leurs sorties; elle n'a pas un logit linéaire et un seul intercept donnant une décomposition additive exacte comme la régression logistique.
4. Un comportement peut avoir dérivé si les données, l'entraînement, le prétraitement ou le seuil ont changé. Il faut comparer les artefacts du modèle, les métriques et les données, pas seulement les tests unitaires.

## 7. Résultat Git

La branche, la pull request, la CI, le tag `v1.0.0` et l'image publiée restent à renseigner dans l'environnement Git réel.
