# Compte rendu · TP8, partie 1 : un LLM dans MaintAI, et la recherche par le sens

**Groupe :** à compléter  ·  **Membres :** à compléter  ·  **Date :** à compléter

> Remplissez chaque partie dans ce fichier, puis rendez-le avec la pull request du TP8.
> Collez les sorties du terminal entre les lignes ``` (trois accents graves).
> Quand une partie demande une **prédiction**, écrivez-la **avant** d'exécuter, et ne la corrigez pas ensuite.

---

## 1. Mise en place (dans `TP/TP8`)

Sortie de `ollama list` :

```
NAME                    ID              SIZE
qwen3-embedding:0.6b    ac6da0dfba84    639 MB
qwen2.5:1.5b            65ec06548149    986 MB
```

Dernière ligne de `python -m pytest` après implémentation des deux sprints :

```
73 passed, 4 warnings in 48.48s
```

Le résultat initial, avant les modifications, n'a pas été communiqué.

## 2. Sprint 1 : du message du technicien à un incident vérifié

**Prédiction (avant l'essai).** Sans schéma : 3/5 réponses JSON valides. Avec le schéma : 5/5 réponses validées par Pydantic.

Résultat : sans schéma, 0/5 réponses valides (prédiction : 3/5) · avec schéma, 5/5 (prédiction : 5/5).

Votre classe `Incident` et votre fonction `extraire_incident` :

```python
class Incident(BaseModel):
    """Le formulaire que le LLM doit remplir."""

    machine: str
    symptome: Literal["surchauffe", "vibration", "bruit", "fuite", "arret", "autre"]
    urgence: int = Field(ge=1, le=3)
    temperature_c: float | None = Field(default=None, ge=-20, le=150)


def extraire_incident(message: str, llm: LLM) -> Incident:
    consigne = (
        "Extrais l'incident de ce message de technicien. Réponds uniquement en JSON "
        f"avec les champs machine, symptome, urgence (1 à 3), temperature_c.\n\n{message}"
    )
    for essai in range(2):
        brut = llm(consigne)
        try:
            return Incident.model_validate_json(brut)
        except ValidationError as err:
            if essai == 1:
                raise ValueError("Le LLM n'a pas produit de JSON valide") from err
            consigne += (
                "\n\nRéponse invalide : "
                f"{err.errors()[0]['msg']}. Corrige-la et réponds uniquement en JSON."
            )
    raise ValueError("Le LLM n'a pas produit de JSON valide")
```

Sortie de `python -m maintai.llm "..."` pour deux messages, et le temps de réponse :

```
python -m maintai.llm "la presse 3 chauffe, 85 °C, et vibre fort depuis ce matin"
{"machine": "presse 3", "symptome": "surchauffe", "urgence": 2, "temperature_c": 85.0}
Durée : 8,27 s

python -m maintai.llm "Compresseur C2 : bruit métallique au démarrage, rien d'urgent"
{"machine": "Compresseur C2", "symptome": "bruit", "urgence": 1, "temperature_c": null}
Durée : 7,37 s
```

Un incident **valide mais faux** que vous avez obtenu : le message, la réponse, et ce qui est faux.

Message : « la presse 3 chauffe, 85 °C, et vibre fort depuis ce matin ». Réponse structurée obtenue : `{"machine": "la presse", "symptome": "vibration", "urgence": 2, "temperature_c": 85}`. Elle respecte le schéma, mais perd le numéro de la presse et ne retient pas la surchauffe mentionnée dans le message.

## 3. Sprint 2 : chercher par le sens

**Prédiction (avant les mesures).** Je prédis que les morceaux de 30 mots auront un meilleur hit@1, car ils isolent plus précisément un passage; les morceaux de 150 mots pourraient avoir un meilleur hit@3, car ils conservent davantage de contexte autour de la réponse.

Prédiction : 30 mots meilleurs en hit@1 et 150 mots meilleurs en hit@3. Elle est partiellement confirmée : hit@1 est identique; 150 mots a le meilleur hit@3.

Vos fonctions `decouper` et `chercher` :

```python
def decouper(texte: str, taille: int = 60, chevauchement: int = 15) -> list[str]:
    if not 0 <= chevauchement < taille:
        raise ValueError("Il faut 0 <= chevauchement < taille")
    mots = texte.split()
    if not mots:
        return []
    pas = taille - chevauchement
    morceaux = []
    for debut in range(0, len(mots), pas):
        fin = min(debut + taille, len(mots))
        morceaux.append(" ".join(mots[debut:fin]))
        if fin == len(mots):
            break
    return morceaux


def chercher(question: str, index: Index, embed: Embedder, k: int = 3) -> list[dict]:
    if k <= 0:
        return []
    q = normaliser(embed([question]))[0]
    scores = index.vecteurs @ q
    meilleurs = np.argsort(scores)[::-1][:k]
    return [
        {"source": index.morceaux[i]["source"],
         "texte": index.morceaux[i]["texte"],
         "score": round(float(scores[i]), 3)}
        for i in meilleurs
    ]
```

Sorties de `python -m maintai.rag.index` et `python -m maintai.rag.evaluate` (et `-k 1`) pour vos deux tailles :

```
Index standard (60 mots, chevauchement 15) : 55 morceaux, 1024 dimensions, 52 s.
Question vibration >15 mm/s, top 3 :
0.668 procedure_vibration.md — début de la procédure, diagnostic général.
0.634 procedure_vibration.md — passage indiquant que jusqu'à 15 mm/s la machine reste en service et qu'une inspection est programmée.
0.575 procedure_vibration.md — passage sur l'inscription au registre et la remise en service.

Taille 30 / chevauchement 10 : index 118 morceaux, 70 s; hit@3 = 0.73 (11/15), hit@1 = 0.53 (8/15).
Taille 150 / chevauchement 30 : index 22 morceaux, 58 s; hit@3 = 0.87 (13/15), hit@1 = 0.53 (8/15).
```

| Taille, chevauchement | Morceaux | Durée de l'index (s) | hit@1 | hit@3 |
|---|---|---|---|---|
| 30, 10 | 118 | 70 | 0,53 | 0,73 |
| 150, 30 | 22 | 58 | 0,53 | 0,87 |

Une question ratée : quel morceau la recherche a-t-elle rendu à la place, et pourquoi selon vous ?

Pour la question « Que faire si la vibration dépasse 15 mm/s ? », le hit@1 est raté, alors que le passage correct figure dans le top 3 de l'index standard de 60 mots. Le premier résultat est le début de `procedure_vibration.md`, qui décrit le diagnostic général; l'information chiffrée sur le seuil et la décision de laisser la machine en service apparaît dans un morceau classé ensuite. Le classement sémantique rapproche la question du sujet général, mais le premier morceau ne contient pas toute la réponse précise.

## 4. Décision : l'ADR 007 « taille des morceaux »

Voir `docs/adr/007-taille-des-morceaux.md`, rempli avec les mesures et la décision de retenir 150 mots / 30 mots de chevauchement.

## 5. Questions de compréhension

1. `extraire_incident` reçoit le LLM en paramètre pour pouvoir remplacer l'appel réseau par un faux LLM pendant les tests. Sans cela, la CI devrait joindre Ollama et dépendrait d'un serveur et d'un modèle externes ; les tests seraient fragiles ou échoueraient sans accès au service.
2. Non. Le test vérifie que le code renvoie l'erreur au LLM et accepte une seconde réponse valide dans le scénario simulé. Il ne prouve pas que le vrai modèle corrigera toujours ses erreurs.
3. L'index et la question doivent être représentés dans le même espace vectoriel. Des embeddings produits par des modèles différents ne sont pas directement comparables de façon fiable.
4. On ne peut pas le décider avec le score seul : il faut le comparer aux scores des autres passages et vérifier si le contenu répond réellement à la question. Le score mesure une proximité, pas la vérité ni la pertinence garantie.

## 6. Le rendu Git

Branche, commits, lien de la pull request, état de la CI (verte ?) :

Branche, commits, pull request et état CI : non communiqués ; à compléter après le push et l'ouverture de la pull request.

## 7. Ce qui reste flou

À compléter par le groupe.
