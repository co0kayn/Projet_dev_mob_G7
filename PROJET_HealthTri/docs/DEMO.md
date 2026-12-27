# Scénario de démonstration (~8 minutes)

Toutes les demandes sont **fictives** (`data/demo/boite_de_reception.csv`, 14 messages).

## Avant la démo

```powershell
ollama list                                   # qwen3-embedding:0.6b et qwen3:8b doivent apparaître
Remove-Item data\healthtri.db -ErrorAction SilentlyContinue   # repartir d'une base vide
.\.venv\Scripts\python.exe -m streamlit run app\streamlit_app.py
```

Ouvrir une demande une première fois avant la démo : le premier calcul des vecteurs de la FAQ prend 1 à 2 minutes.

## Déroulé

| # | Action | Ce qu'on montre | Lien avec l'étude de conception |
|---|---|---|---|
| 1 | Saisir son nom, cliquer « Importer la boîte de réception de démonstration » | 14 demandes classées en quelques secondes, **urgentes en tête**, ⚠️ sur les alertes santé | Sections 2 et 6 : file de tâches triée |
| 2 | Ouvrir **DEMO-02** (plaie qui saigne, fièvre) | Bandeau rouge « orienter vers le 15 », règle `symptome`, brouillon **sans** texte administratif | Section 9 : pas de triage médical, sécurité d'abord |
| 3 | Ouvrir **DEMO-11** (père qui ne mange plus) | Urgence **implicite** : aucune règle, le ML la détecte | Section 3 : règles + ML |
| 4 | Ouvrir **DEMO-01** (déplacer un rendez-vous) | Champs extraits (dossier, nom, date), mots influents, brouillon avec la réponse de la FAQ ; déplier « Passages de FAQ trouvés » | Explicabilité (section 8, question 6), RAG |
| 5 | Ouvrir **DEMO-09** (facture **et** attestation) | Tri manuel (confiance 55 %) : cocher « J'ai relu », préparer le brouillon → deux entrées recopiées ; corriger la catégorie, valider | Section 8, question 8 : confiance faible → tri manuel |
| 6 | Ouvrir **DEMO-06** (arrêter un anticoagulant ?) : le brouillon se prépare tout seul (confiance 80 %, pas de tri manuel) | Pas de réponse de la FAQ : « seul un médecin peut répondre » | Aucune décision médicale automatisée |
| 7 | Ouvrir **DEMO-10** (restaurant), cocher « J'ai relu », préparer le brouillon | Le LLM juge qu'aucune entrée ne répond → simple accusé de réception, rien d'inventé | Le RAG limite les inventions |
| 8 | Onglet **Journal** | Proposition du système et décision finale, qui, quand ; compteurs de corrections ; export CSV | Section 6 : journal des décisions |
| 9 | Onglet **Nouvelle demande** : taper un message en direct | Classement immédiat | – |

## Questions probables du jury

- *Pourquoi le LLM ne rédige-t-il pas la réponse ?* Essais mesurés : il inventait (conseil médical sur un café avant une
  échographie). Il choisit le passage, le texte vient de la FAQ ([RESULTATS_RAG.md](../reports/RESULTATS_RAG.md), § 3).
- *Où partent les données ?* Nulle part : tous les modèles tournent sur le PC (Ollama).
- *Et si le modèle se trompe ?* La secrétaire valide tout ; confiance faible = tri manuel ; tout est journalisé.
- *Pourquoi autant de fausses alertes ?* Choix assumé : rappel urgent maximal (une urgence ratée est l'erreur la plus grave).
  Exemple à montrer : **DEMO-03** (relance de facture) est marquée urgente ; la secrétaire corrige la priorité en un clic
  et retire « appelez le 15 » du brouillon.
