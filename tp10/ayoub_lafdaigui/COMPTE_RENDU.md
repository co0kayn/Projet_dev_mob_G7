# Compte rendu · TP10 : MaintAI 1.0, mesuré, expliqué, documenté

**Groupe :** G1  ·  **Membres :** LAFDAIGUI AYOUB  ·  **Date :** 24/12/2026

> Mesures faites sous Windows 11, Python 3.13.3, scikit-learn 1.8.0, pandas 3.0.3, MLflow 3.18.0.
> Base utilisée : MaintAI du TP6 avec mes fichiers du TP6, puis le code du TP10. Les sorties sont collées telles qu'affichées.

---

## 1. Mise en place (dans `TP/TP10`)

Dernière ligne de `python -m pytest` avant d'écrire le moindre code :

```
(à compléter : lancer python -m pytest dans le dossier TP10 de départ)
```

Données et modèle : `python -m maintai.dataset` écrit 5 000 relevés (taux de panne : 13,6 %), puis `python -m maintai.train` entraîne sur 4 000 relevés et teste sur 1 000, dont 136 pannes.

## 2. Sprint 1 : mesurer, puis choisir le seuil par le coût

**Prédiction.** Avec une panne ratée à 10 000 DH et une fausse alerte à 1 500 DH, le seuil le moins cher sera-t-il plus haut ou plus bas que 0,3 ? Pourquoi ?

Plus **bas**. Pour le prix d'une panne ratée, on peut payer 6 fausses alertes (9 000 DH) et il reste de l'argent. Il est donc rentable d'alerter même quand la panne est peu probable. Le calcul donne la limite : alerter coûte (1 − p) × 1 500 en moyenne, se taire coûte p × 10 000, et les deux s'équilibrent à p = 1 500 / 11 500 ≈ 0,13.

Vos fonctions `matrice_confusion`, `metriques`, `cout`, `meilleur_seuil` et `seuil_theorique` :

```python
def matrice_confusion(y_vrai, proba, seuil: float) -> dict:
    """Les quatre cases : vrais positifs, faux positifs, faux négatifs, vrais négatifs."""
    panne = np.asarray(y_vrai) == 1
    alerte = np.asarray(proba) >= seuil          # >= : la même règle que Predictor.predict dans l'API
    # int() : json.dumps refuse les entiers de numpy
    return {
        "vp": int(np.sum(alerte & panne)),
        "fp": int(np.sum(alerte & ~panne)),
        "fn": int(np.sum(~alerte & panne)),
        "vn": int(np.sum(~alerte & ~panne)),
    }


def _ratio(numerateur: float, denominateur: float) -> float:
    """Une division qui rend 0 quand elle est impossible (aucune alerte, aucune panne)."""
    return numerateur / denominateur if denominateur else 0.0


def metriques(m: dict) -> dict:
    """Rappel, précision et F1 à partir de la matrice ; 0 quand la division est impossible."""
    return {
        "rappel": round(_ratio(m["vp"], m["vp"] + m["fn"]), 3),
        "precision": round(_ratio(m["vp"], m["vp"] + m["fp"]), 3),
        # F1 écrit avec les cases : pas d'arrondi intermédiaire du rappel et de la précision
        "f1": round(_ratio(2 * m["vp"], 2 * m["vp"] + m["fp"] + m["fn"]), 3),
    }


def cout(m: dict, cout_panne: float, cout_alerte: float) -> float:
    """Une panne ratée coûte cout_panne ; une fausse alerte coûte cout_alerte."""
    return cout_panne * m["fn"] + cout_alerte * m["fp"]


def meilleur_seuil(lignes: list[dict]) -> dict:
    """Le seuil de plus faible coût ; à coût égal, le plus haut (moins d'alertes)."""
    cout_min = min(ligne["cout"] for ligne in lignes)
    return max((ligne for ligne in lignes if ligne["cout"] == cout_min), key=lambda ligne: ligne["seuil"])


def seuil_theorique(cout_panne: float, cout_alerte: float) -> float:
    """Le seuil qui minimise le coût si les probabilités du modèle sont justes (bien calibrées)."""
    # Alerter coûte (1 - p) × cout_alerte en moyenne, se taire coûte p × cout_panne : on alerte dès que
    # le second dépasse le premier, donc à partir de p = cout_alerte / (cout_alerte + cout_panne)
    return cout_alerte / (cout_alerte + cout_panne)
```

Sortie de `python -m maintai.evaluation` :

```
 seuil   VP   FP   FN   VN  rappel précision     F1   coût (DH)
  0.05  132  229    4  635   0.971     0.366  0.531     383,500
  0.10  125  163   11  701   0.919     0.434  0.590     354,500
  0.15  119  119   17  745   0.875     0.500  0.636     348,500  <- le moins cher
  0.20  114   96   22  768   0.838     0.543  0.659     364,000
  0.25  108   78   28  786   0.794     0.581  0.671     397,000
  0.30  102   62   34  802   0.750     0.622  0.680     433,000
  0.35   98   53   38  811   0.721     0.649  0.683     459,500
  0.40   93   47   43  817   0.684     0.664  0.674     500,500
  0.45   87   37   49  827   0.640     0.702  0.669     545,500
  0.50   78   28   58  836   0.574     0.736  0.645     622,000
  0.55   72   22   64  842   0.529     0.766  0.626     673,000
  0.60   65   18   71  846   0.478     0.783  0.594     737,000
  0.65   62   15   74  849   0.456     0.805  0.582     762,500
  0.70   55   10   81  854   0.404     0.846  0.547     825,000
  0.75   49    5   87  859   0.360     0.907  0.516     877,500
  0.80   37    4   99  860   0.272     0.902  0.418     996,000
  0.85   33    2  103  862   0.243     0.943  0.386   1,033,000
  0.90   22    1  114  863   0.162     0.957  0.277   1,141,500
  0.95   13    0  123  864   0.096     1.000  0.174   1,230,000
Seuil théorique : 0.130 ; seuil mesuré le moins cher : 0.15
Pour l'adopter : python -m maintai.train --threshold 0.15
```

| | Seuil 0,3 (avant) | Meilleur F1 | Le moins cher |
|---|---|---|---|
| seuil | 0,30 | 0,35 | 0,15 |
| rappel / précision | 0,750 / 0,622 | 0,721 / 0,649 | 0,875 / 0,500 |
| coût pour 1 000 relevés (DH) | 433 000 | 459 500 | 348 500 |

Pourquoi le seuil du meilleur F1 n'est-il pas le moins cher ?

Le F1 vaut 2 VP / (2 VP + FP + FN) : une fausse alerte et une panne ratée y pèsent exactement pareil. Dans l'atelier, la seconde coûte 6,7 fois plus cher. En passant de 0,35 à 0,15, on ajoute 66 fausses alertes (99 000 DH) et on évite 21 pannes ratées (210 000 DH) : le F1 baisse de 0,683 à 0,636, mais on gagne 111 000 DH.

**Le choix de 0,15 tient-il ?** Le seuil est choisi sur le jeu de test, ce qui peut l'avantager. J'ai donc fait trois vérifications de plus :

| Vérification | Résultat |
|---|---|
| Choisir le seuil sans le jeu de test (validation croisée, 5 plis, sur les 4 000 relevés d'entraînement) | encore 0,15 (rappel 0,869, précision 0,519, 341 000 DH pour 1 000 relevés) |
| Refaire le choix sur 2 000 tirages avec remise du jeu de test | 0,15 dans 39,5 % des tirages, entre 0,10 et 0,20 dans 88 %, 0,30 ou plus dans moins de 1 % |
| Changer le prix d'une panne ratée (fausse alerte à 1 500 DH) | 3 000 DH → 0,35 ; 5 000 DH → 0,20 ; 20 000 DH → 0,05 |

La zone 0,10 à 0,20 est donc sûre, mais pas la deuxième décimale. Et le seuil dépend surtout des prix : si le chef d'atelier se trompe sur le coût d'une panne, le seuil est faux.

## 3. Sprint 2 : expliquer le modèle

**Prédiction.** Ordre attendu : vibration, température, charge, heures. Les poids de la règle de `maintai/dataset.py` ne se comparent pas directement, car les unités sont différentes. Je les multiplie par l'écart-type de chaque variable :

| Variable | Poids dans la règle × écart-type | Effet | Coefficient appris |
|---|---|---|---|
| vibration | 0,6 × 2,14 | 1,28 | 2,164 |
| température | 0,08 × 9,99 | 0,80 | 1,370 |
| charge | 0,03 × 23,42 | 0,70 | 1,248 |
| heures | 0,00008 × 5 785 | 0,46 | 0,718 |

Sortie de `python -m maintai.explain` :

```
Coefficients (effet d'un écart-type sur le logit) : {'temperature_c': 1.37, 'vibration_mm_s': 2.164, 'load_pct': 1.248, 'runtime_hours': 0.718}
Importance par permutation (baisse de l'average precision) : {'temperature_c': 0.171, 'vibration_mm_s': 0.519, 'load_pct': 0.162, 'runtime_hours': 0.055}
Relevé : {'temperature_c': 72.5, 'vibration_mm_s': 6.1, 'load_pct': 85.0, 'runtime_hours': 15000}
  base (relevé moyen) : -3.728
  vibration_mm_s   +3.125
  temperature_c    +1.733
  load_pct         +1.313
  runtime_hours    +0.619
  logit = +3.062  ->  probabilité 0.9553
  le modèle donne : 0.9553
```

L'ordre des variables (coefficients, puis permutation) est-il le même ? Est-il celui que vous attendiez en lisant `maintai/dataset.py` ?

Oui, les deux classements donnent l'ordre attendu. Les coefficients gardent même à peu près les proportions de la règle : le modèle a bien retrouvé la façon dont les données ont été fabriquées. Les deux mesures ne disent pourtant pas la même chose. Le coefficient donne l'effet d'un écart-type sur le logit ; la permutation donne ce que le modèle perd sans l'information. Mélanger la vibration fait perdre 0,519 d'average precision sur 0,76, trois fois plus que la température.

Vos fonctions `importance_globale`, `contributions` et la route `/v1/explain` :

```python
def importance_globale(model) -> dict:
    """Le coefficient de chaque variable standardisée : l'effet d'un écart-type sur le logit."""
    coefficients = model.named_steps["clf"].coef_[0].tolist()
    return {variable: round(c, 3) for variable, c in zip(FEATURES, coefficients, strict=True)}


def contributions(model, releve: dict) -> dict:
    """Valeurs SHAP exactes d'un relevé, sur l'échelle du logit."""
    clf = model.named_steps["clf"]
    # [FEATURES] remet les colonnes dans l'ordre de l'entraînement, quel que soit l'ordre des champs reçus
    standardise = model.named_steps["scale"].transform(pd.DataFrame([releve])[FEATURES])[0]
    parts = dict(zip(FEATURES, (clf.coef_[0] * standardise).tolist(), strict=True))
    base = float(clf.intercept_[0])
    logit = base + sum(parts.values())          # on additionne avant d'arrondir
    ordre = sorted(parts, key=lambda variable: abs(parts[variable]), reverse=True)
    return {
        "base": round(base, 3),
        "contributions": {variable: round(parts[variable], 3) for variable in ordre},
        "logit": round(logit, 3),
        "probabilite": round(1 / (1 + math.exp(-logit)), 4),
    }
```

```python
@router.post("/explain", response_model=ExplicationOut)
def explain(reading: SensorReading) -> ExplicationOut:
    """Pourquoi ce relevé est signalé (ou non) : la part de chaque variable dans le risque."""
    predictor = state.get("predictor")
    if predictor is None:
        raise HTTPException(
            status_code=503,
            detail="Modèle non chargé : lancez python -m maintai.train puis redémarrez l'API",
        )
    detail = contributions(predictor.model, reading.model_dump())
    return ExplicationOut(**{champ: detail[champ] for champ in ExplicationOut.model_fields})
```

Un relevé de votre choix envoyé à `/v1/explain`, et ce que vous diriez au chef d'équipe en une phrase :

J'ai choisi une machine plutôt froide et peu chargée, mais qui vibre beaucoup :

```
POST /v1/explain
{"temperature_c": 52, "vibration_mm_s": 7.2, "load_pct": 55, "runtime_hours": 8000}

{"probabilite":0.2491,"base":-3.728,
 "contributions":{"vibration_mm_s":4.238,"temperature_c":-1.078,"load_pct":-0.286,"runtime_hours":-0.25}}

(/v1/predict sur le même relevé : failure_probability 0.2491, alert true, threshold 0.15)
```

« Cette machine a environ une chance sur quatre de tomber en panne, et c'est seulement sa vibration qui la fait signaler (7,2 mm/s, contre 3 en moyenne) : tout le reste est rassurant, donc contrôlez d'abord la vibration. »

Ce relevé montre aussi l'effet du nouveau seuil : à 0,30, la machine n'aurait pas été signalée. L'explication décrit le calcul du modèle, pas la cause physique ; c'est au technicien de la trouver.

Sans clé, la route répond 401 ; avec une charge de 140 %, 422 ; sans modèle entraîné, 503.

## 4. Sprint 3 : tester le comportement, documenter, livrer

Vos tests de `tests/test_comportement.py` :

```python
MOYEN = {"temperature_c": 60.0, "vibration_mm_s": 3.0, "load_pct": 60.0, "runtime_hours": 10000}
NEUVE = {"temperature_c": 45.0, "vibration_mm_s": 0.8, "load_pct": 30.0, "runtime_hours": 500}
USEE = {"temperature_c": 85.0, "vibration_mm_s": 9.0, "load_pct": 95.0, "runtime_hours": 19000}
PLAGES = {
    "temperature_c": [40, 50, 60, 70, 80, 90],
    "vibration_mm_s": [0.5, 2, 4, 6, 8, 10],
    "load_pct": [20, 40, 60, 80, 100],
    "runtime_hours": [0, 5000, 10000, 15000, 20000],
}


@pytest.mark.parametrize("variable", FEATURES)
def test_direction_le_risque_monte_sur_toute_la_plage(model, variable):
    risques = [proba(model, {**MOYEN, variable: valeur}) for valeur in PLAGES[variable]]
    assert all(avant < apres for avant, apres in zip(risques, risques[1:]))


def test_invariance_l_ordre_des_champs_ne_change_rien(model):
    melange = {variable: USEE[variable] for variable in sorted(USEE, reverse=True)}
    assert list(melange) != list(USEE)
    assert proba(model, melange) == proba(model, USEE)


def test_cas_evidents_de_part_et_d_autre_du_seuil(model):
    seuil = get_settings().threshold
    assert proba(model, NEUVE) < seuil <= proba(model, USEE)
```

- **Direction :** le risque doit monter sur toute la plage de chaque variable, pas seulement entre deux points.
- **Invariance :** l'ordre des champs du JSON ne change pas la probabilité.
- **Cas évidents :** une machine neuve n'alerte pas et une machine très usée alerte. Tester les deux côtés évite d'accepter un modèle qui alerte toujours.

Classez les fichiers de `tests/` par niveau (un fichier peut apparaître deux fois) :

| Niveau | Fichiers |
|---|---|
| données (colonnes attendues, fichier refusé, découpage stratifié) | test_data, test_monitoring (dérive des données) |
| modèle (meilleur que la baseline, qualité minimale, direction, invariance, explications) | test_train, test_tracking, test_evaluation, test_explain, test_comportement |
| API (une requête HTTP, son code et sa réponse : 200, 401, 403, 422, 503) | test_api, test_security, test_assistant_api, test_explain_api |
| client et interface (le client Python, l'application Streamlit) | test_client, test_cli, test_ui |
| RAG et LLM (recherche, réponses citées, injections, avec un faux LLM) | test_rag, test_answer, test_llm, test_securite_rag, test_assistant_api |
| livraison (paquet, Docker, CI, fiche du modèle) | test_package, test_docker, test_ci, test_model_card |

Résultat de `python -m pytest` sur la base du TP6 avec mon code du TP10 :

```
62 passed   (24 tests écrits pour le TP10 + 38 tests du TP6)
```

Dernière ligne de `python -m pytest` à la fin du TP, dans le dossier TP10 complet : (à compléter)

La fiche `docs/model_card.md` est remplie (`tests/test_model_card.py` passe) : (à compléter)

Le tag `v1.0.0` et l'image publiée sur `ghcr.io` (lien) : (à compléter)

## 5. Décision : l'ADR 009 « le seuil par le coût »

Voir [009-seuil-par-le-cout.md](009-seuil-par-le-cout.md). Résumé : le seuil d'alerte passe de 0,30 à **0,15**. Pour 1 000 relevés, on économise 84 500 DH et on rate 17 pannes au lieu de 34, mais l'atelier reçoit 238 alertes au lieu de 164, dont une sur deux est fausse. Parmi les 19 seuils testés, c'est le seul qui respecte à la fois rappel ≥ 0,85 et précision ≥ 0,45.

## 6. Questions de compréhension

1. **Le modèle a une exactitude de 0,864, exactement comme la méthode qui ne prédit jamais de panne. Est-il inutile ?**
   Non. Les deux méthodes se trompent 136 fois sur 1 000, mais pas de la même façon. « Jamais de panne » rate les 136 pannes et coûte 1 360 000 DH. Le modèle à 0,15 en rate 17, avec 119 fausses alertes, et coûte 348 500 DH : presque quatre fois moins. L'exactitude compte les erreurs sans regarder leur prix, et elle trompe quand les pannes sont rares.

2. **Un collègue propose le seuil 0,5 « parce que c'est le milieu ». Que lui répondez-vous, chiffres à l'appui ?**
   0,5 est le bon seuil quand les deux erreurs coûtent pareil, ce qui n'est pas notre cas. Il donne une meilleure exactitude (0,914 contre 0,864), et c'est justement le piège : il rate 58 pannes sur 136 et coûte 622 000 DH, soit 273 500 DH de plus que 0,15.

3. **Pour ce modèle, base + contributions = logit. Pourquoi ce calcul exact ne marcherait-il pas tel quel pour une forêt aléatoire ?**
   La régression logistique est une somme : chaque variable ajoute son coefficient × sa valeur standardisée, quelles que soient les autres. Une forêt fait la moyenne de nombreux arbres, où l'effet d'une variable dépend des questions posées avant elle (« vibration > 5 » ne pèse pas pareil si la machine est froide ou chaude). Il n'y a ni `coef_` ni `intercept_` à lire. Il faut partager l'effet entre les variables, ce que fait TreeSHAP pour les arbres.

4. **Un test de comportement échoue après un nouvel entraînement, alors que tous les tests unitaires passent. Que s'est-il probablement passé ?**
   Le code n'a pas changé, c'est le modèle appris qui a changé, donc probablement les données : étiquettes inversées, unité modifiée, colonne abîmée, ou trop peu de pannes dans le nouveau fichier. Les tests unitaires vérifient que les fonctions calculent bien, pas que le modèle a appris quelque chose de sensé. Je ne livre pas ce modèle : je compare le `data_md5` et les métriques du run avec le précédent dans MLflow, puis je regarde les données.

## 7. Le rendu Git

Dossier `tp10/ayoub_lafdaigui/` du dépôt : `COMPTE_RENDU.md`, `009-seuil-par-le-cout.md`, `evaluation.py`, `explain.py`.

Pull request : (à compléter) · CI : (à compléter) · Tag : (à compléter)

## 8. Ce qui reste flou

- 9 des 17 pannes ratées ont une vibration sous la moyenne : le modèle s'appuie surtout sur cette variable. Faut-il une autre mesure pour voir ces pannes, ou est-ce seulement le hasard ajouté dans les données synthétiques ?
- Combien de fausses alertes un technicien accepte-t-il avant de ne plus les regarder ? Ce coût n'est pas dans les 1 500 DH.
- Ici, les variables sont tirées indépendamment. Dans un vrai atelier, la charge fait monter la température : comment lire alors les contributions de deux variables liées ?
