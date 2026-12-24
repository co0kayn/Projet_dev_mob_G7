# Compte rendu · TP10 : MaintAI 1.0, mesuré, expliqué, documenté

**Groupe :** G7  ·  **Membres :** Abderrahman Erritouni  ·  **Date :** 24/12/2026

---

## 1. Mise en place (dans `TP/TP10`)

Dernière ligne de `python -m pytest` avant d'écrire le moindre code :

```
27 failed, 106 passed
```

## 2. Sprint 1 : mesurer, puis choisir le seuil par le coût

**Prédiction.** Avec une panne ratée à 10 000 DH et une fausse alerte à 1 500 DH, le seuil le moins cher sera-t-il plus haut ou plus bas que 0,3 ? Pourquoi ?

Plus **bas** que 0,3. Une panne ratée coûte environ 6,7 fois plus cher qu'une fausse alerte : il vaut mieux alerter
plus souvent, quitte à déranger un technicien pour rien, que laisser passer des pannes. En théorie, il faut alerter dès
que p × 10 000 > (1 − p) × 1 500, soit p > 1 500 / 11 500 ≈ 0,13.

Vos fonctions `matrice_confusion`, `metriques`, `cout`, `meilleur_seuil` et `seuil_theorique` :

```python
def matrice_confusion(y_vrai, proba, seuil: float) -> dict:
    """Les quatre cases : vrais positifs, faux positifs, faux négatifs, vrais négatifs."""
    vp = fp = fn = vn = 0
    for y, p in zip(y_vrai, proba):
        alerte = p >= seuil
        if alerte and y == 1:
            vp += 1
        elif alerte:
            fp += 1
        elif y == 1:
            fn += 1
        else:
            vn += 1
    return {"vp": vp, "fp": fp, "fn": fn, "vn": vn}

def metriques(m: dict) -> dict:
    """Rappel, précision et F1 à partir de la matrice ; 0 quand la division est impossible."""
    vp, fp, fn = m["vp"], m["fp"], m["fn"]
    rappel = vp / (vp + fn) if vp + fn else 0.0
    precision = vp / (vp + fp) if vp + fp else 0.0
    f1 = 2 * rappel * precision / (rappel + precision) if rappel + precision else 0.0
    return {"rappel": round(rappel, 3), "precision": round(precision, 3), "f1": round(f1, 3)}

def cout(m: dict, cout_panne: float, cout_alerte: float) -> float:
    """Une panne ratée coûte cout_panne ; une fausse alerte coûte cout_alerte."""
    return m["fn"] * cout_panne + m["fp"] * cout_alerte

def meilleur_seuil(lignes: list[dict]) -> dict:
    """Le seuil de plus faible coût ; à coût égal, le plus haut (moins d'alertes)."""
    return min(lignes, key=lambda ligne: (ligne["cout"], -ligne["seuil"]))

def seuil_theorique(cout_panne: float, cout_alerte: float) -> float:
    """Le seuil qui minimise le coût si les probabilités du modèle sont justes (bien calibrées)."""
    # p × cout_panne > (1 - p) × cout_alerte  <=>  p > cout_alerte / (cout_alerte + cout_panne)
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

Le F1 est la moyenne harmonique du rappel et de la précision : il traite une panne ratée et une fausse alerte comme si
elles coûtaient pareil. Or ici une panne ratée (10 000 DH) coûte 6,7 fois plus qu'une fausse alerte (1 500 DH).
Le seuil du meilleur F1 (0,35) laisse passer 38 pannes (380 000 DH) pour économiser des fausses alertes peu chères.
À 0,15, on ne rate plus que 17 pannes : on paie 66 fausses alertes de plus (99 000 DH) mais on évite 21 pannes
(210 000 DH), soit 111 000 DH d'économie pour 1 000 relevés.

## 3. Sprint 2 : expliquer le modèle

**Prédiction.** En lisant la règle de `maintai/dataset.py` et en ramenant chaque poids à un écart-type de la
variable : vibration (0,6 × ≈ 2,1 ≈ 1,3) > température (0,08 × 10 = 0,8) > charge (0,03 × ≈ 23 ≈ 0,7) > heures
(0,00008 × ≈ 5 800 ≈ 0,46). Ordre attendu : vibration, température, charge, heures.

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

Oui : vibration > température > charge > heures, pour les coefficients comme pour la permutation, et c'est l'ordre
prédit. La permutation creuse l'écart (0,519 pour la vibration contre 0,171 pour la température) : sans la vibration,
le modèle perd beaucoup plus de qualité qu'avec n'importe quelle autre variable mélangée. Température et charge
sont proches, comme dans la règle.

Vos fonctions `importance_globale`, `contributions` et la route `/v1/explain` :

```python
def importance_globale(model) -> dict:
    """Le coefficient de chaque variable standardisée : l'effet d'un écart-type sur le logit."""
    clf = model.named_steps["clf"]
    return {f: round(float(c), 3) for f, c in zip(FEATURES, clf.coef_[0])}

def contributions(model, releve: dict) -> dict:
    """Valeurs SHAP exactes d'un relevé, sur l'échelle du logit."""
    clf = model.named_steps["clf"]
    z = model.named_steps["scale"].transform(pd.DataFrame([releve])[FEATURES])[0]
    contrib = {f: float(c) * float(v) for f, c, v in zip(FEATURES, clf.coef_[0], z)}
    base = float(clf.intercept_[0])
    logit = base + sum(contrib.values())
    probabilite = 1 / (1 + math.exp(-logit))
    triees = dict(sorted(contrib.items(), key=lambda kv: abs(kv[1]), reverse=True))
    return {
        "base": round(base, 3),
        "contributions": {f: round(v, 3) for f, v in triees.items()},
        "logit": round(logit, 3),
        "probabilite": round(probabilite, 4),
    }


@router.post("/explain", response_model=ExplicationOut)
def explain(reading: SensorReading) -> ExplicationOut:
    """TP10 : la probabilité, et ce que chaque variable y a contribué."""
    predictor = state.get("predictor")
    if predictor is None:
        raise HTTPException(
            status_code=503,
            detail="Modèle non chargé : lancez python -m maintai.train puis redémarrez l'API",
        )
    e = contributions(predictor.model, reading.model_dump())
    return ExplicationOut(probabilite=e["probabilite"], base=e["base"], contributions=e["contributions"])
```

Un relevé de votre choix envoyé à `/v1/explain` (dans `/docs`), et ce que vous diriez au chef d'équipe en une phrase :

```
POST /v1/explain
{"temperature_c": 80, "vibration_mm_s": 7.5, "load_pct": 90, "runtime_hours": 17000}

{"probabilite": 0.9976, "base": -3.728,
 "contributions": {"vibration_mm_s": 4.542, "temperature_c": 2.762, "load_pct": 1.58, "runtime_hours": 0.867}}

(/v1/predict sur le même relevé : failure_probability 0.9976, alert true, threshold 0.15)
```

« Cette machine est signalée à 99,8 % de risque, surtout à cause de sa vibration (7,5 mm/s, bien au-dessus de la
normale) puis de sa température (80 °C) : il faut l'inspecter en priorité, en commençant par les roulements et
l'équilibrage. » (L'explication dit ce qui pousse le modèle, pas la cause physique : c'est au technicien de la confirmer.)

## 4. Sprint 3 : tester le comportement, documenter, livrer

Vos tests de `tests/test_comportement.py` :

```python
@pytest.mark.parametrize("variable", FEATURES)
def test_plus_d_usure_ne_fait_jamais_baisser_le_risque(model, variable):
    plus_use = {**NORMAL, variable: NORMAL[variable] + HAUSSES[variable]}
    assert proba(model, plus_use) > proba(model, NORMAL)


def test_l_ordre_des_champs_ne_change_rien(model):
    inverse = dict(reversed(list(NORMAL.items())))
    assert proba(model, inverse) == pytest.approx(proba(model, NORMAL))


def test_une_machine_tres_usee_declenche_une_alerte(model):
    use = {"temperature_c": 85.0, "vibration_mm_s": 9.0, "load_pct": 95.0, "runtime_hours": 19000}
    assert proba(model, use) >= get_settings().threshold
```

Classez les fichiers de `tests/` par niveau (un fichier peut apparaître deux fois) :

| Niveau | Fichiers |
|---|---|
| données (colonnes attendues, fichier refusé, découpage stratifié) | test_data, test_monitoring |
| modèle (meilleur que la baseline, qualité minimale, direction, invariance, explications) | test_train, test_tracking, test_evaluation, test_explain, test_comportement |
| API (une requête HTTP, son code et sa réponse : 200, 401, 403, 422, 503) | test_api, test_security, test_assistant_api, test_explain_api |
| client et interface (le client Python, l'application Streamlit) | test_client, test_ui, test_cli |
| RAG et LLM (recherche, réponses citées, injections, avec un faux LLM) | test_rag, test_answer, test_llm, test_securite_rag |
| livraison (paquet, Docker, CI, fiche du modèle) | test_package, test_docker, test_ci, test_model_card |

Dernière ligne de `python -m pytest` à la fin du TP :

```
133 passed
```

La fiche `docs/model_card.md` est remplie (`tests/test_model_card.py` passe) : **oui**.

Le tag `v1.0.0` et l'image publiée sur `ghcr.io` (lien) :

ghcr.io/<compte>/maintai:v1.0.0 (à compléter après `git push --tags`)

## 5. Décision : l'ADR 009 « le seuil par le coût »

Fichier `docs/adr/009-seuil-par-le-cout.md`, reproduit ici :

### ADR 009 : choisir le seuil d'alerte par le coût des erreurs

Date : 24/12/2026 · Auteurs : Abderrahman Erritouni

#### Contexte
Le chef d'atelier trouve qu'il y a trop de pannes imprévues. Les deux erreurs du modèle n'ont pas le même prix :
une panne ratée (faux négatif) coûte environ **10 000 DH** (arrêt de ligne, réparation en urgence), une fausse
alerte (faux positif) coûte environ **1 500 DH** (une visite de technicien pour rien). Le seuil 0,3 de l'ADR 004
avait été choisi « à l'œil » dans MLflow ; il faut maintenant le justifier par un calcul.

Coût d'un seuil = FN × 10 000 + FP × 1 500, mesuré sur le jeu de test (1 000 relevés, 136 pannes).
Seuil théorique, si les probabilités étaient parfaitement calibrées : 1 500 / (1 500 + 10 000) = **0,13**.

#### Options étudiées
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

#### Décision
On retient **le seuil 0,15** (option C), mis par défaut dans `maintai/config.py` (`MAINTAI_THRESHOLD`).
Raison principale : c'est le seuil qui minimise le coût réel pour l'atelier, avec les coûts donnés par le chef d'atelier.

#### Conséquences
- Pour l'atelier, sur 1 000 relevés : **238 alertes** (au lieu de 164), dont une sur deux est une vraie panne ;
  **17 pannes ratées** (au lieu de 34) ; un rappel de 0,875. Économie : 84 500 DH par rapport au seuil 0,3.
- Les techniciens recevront plus d'alertes : il faut le leur annoncer, sinon ils risquent de les ignorer.
- Le test `test_qualite_minimale_au_seuil_choisi` garde le modèle à rappel ≥ 0,85 et précision ≥ 0,45 dans la CI.
- Si les coûts changent (prix d'une panne, d'une intervention), relancer
  `python -m maintai.evaluation --cout-panne ... --cout-alerte ...` et réviser cet ADR.
- À surveiller : la calibration des probabilités, et la dérive des données (le seuil vaut pour ces données).

## 6. Questions de compréhension

1. **Le modèle a une exactitude de 0,864, exactement comme la méthode qui ne prédit jamais de panne. Est-il inutile ?**
   Non. L'exactitude trompe quand la panne est rare (13,6 %) : « jamais de panne » a 0,864 mais un rappel de 0, elle
   ne voit aucune panne et coûte 136 × 10 000 = 1 360 000 DH pour 1 000 relevés. Le modèle, au seuil 0,15, voit
   87,5 % des pannes et coûte 348 500 DH ; son AUC (0,944) et son average precision (0,76) montrent qu'il classe
   bien les machines à risque. Il faut le juger au rappel, à la précision et au coût, pas à l'exactitude.

2. **Un collègue propose le seuil 0,5 « parce que c'est le milieu ». Que lui répondez-vous, chiffres à l'appui ?**
   0,5 n'est le bon seuil que si les deux erreurs coûtent pareil. À 0,5, le modèle rate 58 pannes sur 136
   (rappel 0,574) et coûte 622 000 DH pour 1 000 relevés, contre 348 500 DH à 0,15 : 273 500 DH de plus.
   Avec nos coûts, le seuil théorique est 1 500 / 11 500 ≈ 0,13, et le seuil mesuré le moins cher est 0,15.

3. **Pour ce modèle, base + contributions = logit. Pourquoi ce calcul exact ne marcherait-il pas tel quel pour une forêt aléatoire ?**
   Parce que la régression logistique est additive sur le logit : logit = intercept + Σ coefficient × valeur
   standardisée, donc chaque terme est exactement la contribution de sa variable. Une forêt aléatoire n'est pas
   linéaire : elle combine des seuils et des interactions entre variables, il n'y a ni coefficient unique par
   variable ni intercept qui joue le rôle de base. Il faut alors des méthodes spécifiques (TreeSHAP) ou
   approchées (KernelSHAP, LIME).

4. **Un test de comportement échoue après un nouvel entraînement, alors que tous les tests unitaires passent. Que s'est-il probablement passé ?**
   Le code est correct, mais le modèle appris a changé : nouvelles données (dérive, erreur de génération, autre
   graine), autre hyperparamètre ou seuil, ou un problème de données (colonnes mal ordonnées, valeurs aberrantes).
   Le modèle ne respecte plus une propriété attendue (plus de vibration → plus de risque, qualité minimale au seuil).
   Il ne faut pas livrer ce modèle : examiner les données et l'entraînement, et comparer au run précédent dans MLflow.

## 7. Le rendu Git

Branche : `tp10` · Commits : … · Pull request : … · CI : … · Tag : `v1.0.0`

## 8. Ce qui reste flou

…
