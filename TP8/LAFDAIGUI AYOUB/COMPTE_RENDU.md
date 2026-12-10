# Compte rendu · TP8, partie 1 : un LLM dans MaintAI, et la recherche par le sens

**Groupe :** 1 ·  **Nom complet  :** Lafdaigui Ayoub  ·  **Date :** 10/12/2026

## 1. Mise en place (dans `TP/TP8`)

Sortie de `ollama list` (les deux modèles) :

```
NAME                    ID              SIZE      MODIFIED     
qwen3-embedding:0.6b    ac6da0dfba84    639 MB    9 seconds ago   
qwen2.5:1.5b            65ec06548149    986 MB    14 seconds ago
```

Dernière ligne de `python -m pytest` avant d'écrire le moindre code :

```
16 failed, 57 passed
```

## 2. Sprint 1 : du message du technicien à un incident vérifié

**Prédiction.** Sur les 5 messages de `messages.txt`, combien de réponses du LLM seront valides **sans** le schéma imposé ? Et avec ?

Sans : 2 ou 3 sur 5 (le modèle est petit, il risque d'oublier un champ ou d'écrire un symptôme hors liste)  ·  Avec : 5 sur 5 (le format impose la forme du JSON)

**Mesure.** Même consigne, `qwen2.5:1.5b`, température 0 :


|                                                          | Réponses valides (Pydantic) |
| -------------------------------------------------------- | ---------------------------- |
| Sans schéma (`ollama(consigne)`)                        | **0 / 5**                    |
| Avec schéma (`format` = `Incident.model_json_schema()`) | **5 / 5**                    |

Sans schéma, les 5 réponses sont refusées : le modèle encadre son JSON par ` ```json ... ``` ` (`Invalid JSON: expected value at line 1 column 1`), et même sans ce cadre il écrit `symptom` / `urgency` en anglais et des symptômes libres (« chauffe, 85 °C, et vibre fort… », « bruit métallique au démarrage ») au lieu d'une des six valeurs. Ma prédiction était trop optimiste : sans contrainte, un petit LLM écrit du texte « pour un humain », pas un formulaire.

Votre classe `Incident` et votre fonction `extraire_incident` :

```python
class Incident(BaseModel):
    """Le formulaire que le LLM doit remplir."""

    machine: str
    symptome: Literal["surchauffe", "vibration", "bruit", "fuite", "arret", "autre"]
    urgence: int = Field(ge=1, le=3)
    temperature_c: float | None = Field(default=None, ge=-20, le=150)


def extraire_incident(message: str, llm: LLM) -> Incident:
    """Demande au LLM de remplir le formulaire ; vérifie ; renvoie l'erreur une fois ; abandonne."""
    consigne = (
        "Extrais l'incident de ce message de technicien. Réponds uniquement en JSON "
        f"avec les champs machine, symptome, urgence (1 à 3), temperature_c.\n\n{message}"
    )
    for _essai in range(2):
        brut = llm(consigne)
        try:
            return Incident.model_validate_json(brut)
        except ValidationError as err:
            consigne += f"\n\nRéponse invalide : {err.errors()[0]['msg']}. Corrige et réponds en JSON."
    raise ValueError("Le LLM n'a pas produit de JSON valide")
```

Sortie de `python -m maintai.llm "..."` pour les cinq messages, et le temps de réponse :

```
> python -m maintai.llm "la presse 3 chauffe, 85 °C, et vibre fort depuis ce matin"
{"machine": "la presse 3", "symptome": "vibration", "urgence": 3, "temperature_c": 85.0}
(7.1 s)

> python -m maintai.llm "Compresseur C2 : bruit métallique au démarrage, rien d'urgent"
{"machine": "Compresseur C2", "symptome": "bruit", "urgence": 1, "temperature_c": null}
(4.6 s)

> python -m maintai.llm "fuite d'huile sous le tour T1, la flaque grandit, j'ai arrêté la machine"
{"machine": "T1", "symptome": "fuite", "urgence": 2, "temperature_c": null}
(4.4 s)

> python -m maintai.llm "convoyeur 4 à l'arrêt complet, la ligne est bloquée"
{"machine": "Convoyeur 4", "symptome": "arret", "urgence": 3, "temperature_c": null}
(4.4 s)

> python -m maintai.llm "pompe P7 un peu chaude (62 degrés) mais tourne normalement"
{"machine": "Pompe P7", "symptome": "autre", "urgence": 2, "temperature_c": 62.0}
(5.0 s)
```

Toutes les réponses sont arrivées en 4 à 7 s ; la première est la plus lente (7,1 s), le temps de charger le modèle en mémoire.

Un incident **valide mais faux** que vous avez obtenu : le message, la réponse, et ce qui est faux.

- Message : `pompe P7 un peu chaude (62 degrés) mais tourne normalement`
- Réponse : `{"machine": "Pompe P7", "symptome": "autre", "urgence": 2, "temperature_c": 62.0}`
- Ce qui est faux : le technicien dit que la pompe « tourne normalement » et 62 °C est sous le seuil de 70 °C de la procédure de surchauffe : l'urgence devrait être **1**, pas 2. Et le symptôme décrit est une chaleur, donc plutôt `surchauffe` que `autre`.
- Deuxième cas : `la presse 3 chauffe, 85 °C, et vibre fort` donne `symptome: "vibration"`. Or 85 °C est exactement le seuil d'arrêt de la procédure de surchauffe : le formulaire n'accepte qu'un symptôme, et le modèle a choisi le moins grave des deux.

Pydantic a accepté ces réponses parce qu'il vérifie la **forme** (type, bornes, valeur dans la liste), pas la **vérité** par rapport au message.

## 3. Sprint 2 : chercher par le sens

**Prédiction.** Avec des morceaux de 30 mots, puis de 150 mots : lequel aura le meilleur hit@3 ? le meilleur hit@1 ? Pourquoi ?

30 mots aura le meilleur hit@1 : un petit morceau parle d'une seule idée, donc son vecteur est précis. 150 mots aura le meilleur hit@3 : un gros morceau a plus de chances de contenir la phrase attendue, et 3 gros morceaux couvrent une grande partie d'un document.

Vos fonctions `decouper` et `chercher` :

```python
def decouper(texte: str, taille: int = 60, chevauchement: int = 15) -> list[str]:
    """Des morceaux de `taille` mots ; deux morceaux voisins partagent `chevauchement` mots."""
    if not 0 <= chevauchement < taille:
        raise ValueError("Il faut 0 <= chevauchement < taille")
    mots = texte.split()
    if len(mots) <= taille:
        return [" ".join(mots)] if mots else []
    pas = taille - chevauchement
    morceaux = []
    for debut in range(0, len(mots), pas):
        morceaux.append(" ".join(mots[debut:debut + taille]))
        if debut + taille >= len(mots):      # le dernier morceau atteint la fin : aucun mot perdu
            break
    return morceaux


def chercher(question: str, index: Index, embed: Embedder, k: int = 3) -> list[dict]:
    """Les k morceaux les plus proches de la question, du plus proche au moins proche."""
    q = normaliser(embed([question]))[0]
    scores = index.vecteurs @ q
    meilleurs = np.argsort(scores)[::-1][:k]
    return [
        {"source": index.morceaux[i]["source"], "texte": index.morceaux[i]["texte"],
         "score": round(float(scores[i]), 3)}
        for i in meilleurs
    ]
```

Sorties de `python -m maintai.rag.index` et `python -m maintai.rag.evaluate` (et `-k 1`) pour les tailles :

```
> python -m maintai.rag.index
55 morceaux de 60 mots (chevauchement 15), vecteurs de 1024 nombres, 21 s -> /home/claude/tp8/maintai-starter-tp8/index

> python -m maintai.rag.index --question Que faire si la vibration dépasse 15 mm/s ?
0.672  procedure_vibration.md           # Procédure : vibration anormale Cette procédure s'applique à toutes l...
0.636  procedure_vibration.md           et 15 mm/s, la machine reste en service mais une inspection est progra...
0.584  procedure_vibration.md           dans le registre de maintenance. La remise en service n'est autorisée ...

> python -m maintai.rag.evaluate
hit@3 = 0.87 (13/15 questions)
  ratée : Le moteur de la presse est brûlant, faut-il l'arrêter ?
  ratée : Tous les combien faut-il vidanger l'huile de la presse hydraulique ?

> python -m maintai.rag.evaluate -k 1
hit@1 = 0.60 (9/15 questions)
  ratée : Que faire si la vibration dépasse 15 mm/s ?
  ratée : Le moteur de la presse est brûlant, faut-il l'arrêter ?
  ratée : Tous les combien faut-il vidanger l'huile de la presse hydraulique ?
  ratée : Le compresseur fait un bruit de métal quand il démarre, d'où ça vient ?
  ratée : La bande transporteuse ne bouge plus, que vérifier en premier ?
  ratée : Quelles sont les étapes pour mettre une machine en sécurité avant de la réparer ?

> python -m maintai.rag.index --taille 30 --chevauchement 10
118 morceaux de 30 mots (chevauchement 10), vecteurs de 1024 nombres, 23 s -> /home/claude/tp8/maintai-starter-tp8/index

> python -m maintai.rag.evaluate
hit@3 = 0.80 (12/15 questions)
  ratée : Tous les combien faut-il vidanger l'huile de la presse hydraulique ?
  ratée : Pourquoi la presse 3 est-elle tombée en panne en 2024 ?
  ratée : Quelle pression doit-on avoir aux prises d'air de l'atelier ?

> python -m maintai.rag.evaluate -k 1
hit@1 = 0.53 (8/15 questions)
  ratée : Que faire si la vibration dépasse 15 mm/s ?
  ratée : Le moteur de la presse est brûlant, faut-il l'arrêter ?
  ratée : Tous les combien faut-il vidanger l'huile de la presse hydraulique ?
  ratée : Quelles sont les étapes pour mettre une machine en sécurité avant de la réparer ?
  ratée : Pourquoi la presse 3 est-elle tombée en panne en 2024 ?
  ratée : Quelle pression doit-on avoir aux prises d'air de l'atelier ?
  ratée : Combien de temps faut-il pour recharger un chariot élévateur ?

> python -m maintai.rag.index --taille 150 --chevauchement 30
22 morceaux de 150 mots (chevauchement 30), vecteurs de 1024 nombres, 15 s -> /home/claude/tp8/maintai-starter-tp8/index

> python -m maintai.rag.evaluate
hit@3 = 0.87 (13/15 questions)
  ratée : Où faut-il jeter les chiffons pleins d'huile ?
  ratée : Quand a-t-on changé la courroie du compresseur C1 ?

> python -m maintai.rag.evaluate -k 1
hit@1 = 0.67 (10/15 questions)
  ratée : Le moteur de la presse est brûlant, faut-il l'arrêter ?
  ratée : Le compresseur fait un bruit de métal quand il démarre, d'où ça vient ?
  ratée : Que se passe-t-il si la pompe tourne sans eau ?
  ratée : Où faut-il jeter les chiffons pleins d'huile ?
  ratée : Quand a-t-on changé la courroie du compresseur C1 ?
```


| Taille, chevauchement | Morceaux | Durée de l'index (s) | hit@1        | hit@3        |
| --------------------- | -------- | --------------------- | ------------ | ------------ |
| 30, 10                | 118      | 23                    | 0,53 (8/15)  | 0,80 (12/15) |
| 60, 15 (défaut)      | 55       | 21                    | 0,60 (9/15)  | 0,87 (13/15) |
| 150, 30               | 22       | 15                    | 0,67 (10/15) | 0,87 (13/15) |

Ma prédiction sur hit@1 était fausse : les morceaux de 30 mots ont le **plus mauvais** hit@1 et hit@3. Un morceau de 30 mots coupe souvent la réponse de son sujet (le seuil sans le nom de la machine, ou la machine sans le seuil), et `evaluate` exige que le morceau contienne la phrase attendue en entier. Sur hit@3, 60 et 150 mots font jeu égal (13/15).

Une question ratée : quel morceau la recherche a-t-elle rendu à la place, et pourquoi selon vous ?

Question : « Le moteur de la presse est brûlant, faut-il l'arrêter ? » (attendu : `procedure_surchauffe.md`, « 85 °C »). Avec 60 mots, top 3 obtenu :

```
0.594  rapport_incident_2024_03.md      # Rapport d'incident : presse 3, mars 2024 ## Faits Le 12 mars, la pre...
0.583  notice_compresseur.md            d'air supérieure à 100 °C déclenche l'arrêt automatique : vérifier le ...
0.558  notice_convoyeur.md              glissé. Si le moteur ne tourne pas, vérifier d'abord l'arrêt d'urgence...
```

Le bon morceau (« Au-delà de 85 °C, arrêter la machine ») n'arrive qu'en **6ᵉ** position (score 0,504). La question ne contient ni « température », ni « surchauffe », ni « °C » : elle dit « brûlant ». Le modèle rapproche donc la question des morceaux qui partagent ses mots concrets : « presse » (rapport d'incident de la presse 3), « arrêt » et « °C » (notice du compresseur), « moteur » et « arrêt » (notice du convoyeur). Le sens « brûlant = température trop haute » est capté, mais pas assez fort pour battre ces mots communs. Les écarts de score sont faibles (0,594 contre 0,504) : la recherche par le sens n'est pas une compréhension.

## 4. Décision : l'ADR 007 « taille des morceaux »

Voir `docs/adr/007-taille-des-morceaux.md` : **60 mots, chevauchement 15**.

## 5. Questions de compréhension

1. **Pourquoi `extraire_incident` reçoit-elle le LLM en paramètre ? Que se passerait-il dans la CI de GitHub sinon ?** Pour séparer la logique (consigne, vérification Pydantic, seconde chance, abandon) du modèle. Les tests passent un faux LLM qui rend des réponses connues : ils sont rapides, reproductibles, et testent exactement les cas difficiles (réponse invalide puis valide, deux échecs). On peut aussi changer de modèle (Ollama local, API) sans toucher au code. Sans ce paramètre, la CI appellerait `localhost:11434`, où aucun Ollama ne tourne sur la machine de GitHub : `ConnectError`, tests rouges.
2. **Le test de la seconde chance prouve-t-il que le vrai modèle corrige ses erreurs ?** Non. Il prouve que **notre code** renvoie la consigne une seule fois avec le message d'erreur et accepte ensuite une réponse valide. Le faux LLM « se corrige » parce qu'on l'a programmé ainsi. Le vrai modèle peut répéter la même erreur : la mesure sans schéma (0/5, toujours le même cadre ` ```json`) montre qu'il le ferait sans doute.
3. **Pourquoi le même modèle d'embedding pour l'index et pour les questions ?** Chaque modèle construit son propre espace de vecteurs : la 37ᵉ dimension de `qwen3-embedding` ne veut rien dire pour un autre modèle, et la taille peut même différer (1024 ici). Un cosinus entre deux vecteurs de modèles différents ne mesure rien. Changer de modèle oblige à reconstruire l'index.
4. **Un score de 0,40, est-ce une bonne correspondance ?** Pas en soi. Le score ne se lit que par comparaison : le polycopié montre 0,38 entre deux phrases sans rapport, et dans mes mesures le bon morceau sur la surchauffe n'avait que 0,504 alors que des morceaux hors sujet avaient 0,594. Ce qui compte, c'est le **rang** du bon morceau et l'écart avec les autres ; on le mesure avec hit@k sur des questions de test.

## 6. Le rendu

Code des sprints 1 et 2 dans `maintai/llm.py` et `maintai/rag/index.py` ; `python -m pytest` : **73 passed**.

## 7. Ce qui reste flou

Comment faire mieux que la recherche par le sens seule pour des questions qui n'emploient aucun mot du document (« brûlant » contre « température ») : reformuler la question avec le LLM avant de chercher, ou combiner avec une recherche par mots-clés ?
