"""Recherche dans la FAQ : lecture des fichiers, classement, seuil, cache, secours. Aucun appel à Ollama."""
import re

import numpy as np
import pytest

from healthtri import rag
from healthtri.llm import OllamaIndisponible
from healthtri.rag import Index, Passage, charger_faq, index_embeddings, index_tfidf
from healthtri.schema import CATEGORIES

P = [Passage("rdv-01", "rdv", "Prendre rendez-vous", "Appelez le secrétariat."),
     Passage("facture-01", "facture", "Payer", "Payez par carte."),
     Passage("autre-01", "autre", "Wifi", "Le wifi est gratuit.")]


def ecrire_faq(dossier, **contenus):
    for i, cat in enumerate(CATEGORIES):
        defaut = f"## x-{i:02d} · Titre\nTexte.\n"
        (dossier / f"{cat}.md").write_text(contenus.get(cat, defaut), encoding="utf-8")
    return dossier


# ---- la vraie FAQ ----
def test_faq_couvre_toutes_les_categories():
    faq = charger_faq()
    for cat in CATEGORIES:
        assert sum(p.category == cat for p in faq) >= 10, cat


def test_faq_ne_contient_que_des_contacts_fictifs():
    texte = " ".join(p.texte for p in charger_faq())
    telephones = re.findall(r"\b0\d(?: \d{2}){4}\b", texte)
    assert telephones and all(t.startswith("01 99 00 ") for t in telephones)      # plage réservée à la fiction
    assert all(m.endswith("clinique.example") for m in re.findall(r"\S+@[\w.-]+\w", texte))


# ---- lecture ----
@pytest.mark.parametrize("contenu, erreur", [
    ("## rdv-1 - Mauvais titre\nTexte.\n", "n'a pas la forme"),
    ("## rdv-01 · Sans texte\n\n## rdv-02 · Titre\nTexte.\n", "est vide"),
    ("## rdv-01 · Un\nTexte.\n\n## rdv-01 · Deux\nTexte.\n", "en double"),
])
def test_faq_mal_ecrite_refusee(tmp_path, contenu, erreur):
    with pytest.raises(ValueError, match=erreur):
        charger_faq(ecrire_faq(tmp_path, rdv=contenu))


# ---- classement ----
def test_chercher_classe_filtre_et_limite():
    index = Index(P, lambda m: [0.2, 0.9, 0.5], "test", seuil=0.4)
    assert [r["id"] for r in index.chercher("?")] == ["facture-01", "autre-01"]
    assert [r["id"] for r in index.chercher("?", k=1)] == ["facture-01"]


def test_la_categorie_donne_un_bonus_mais_ne_filtre_pas():
    index = Index(P, lambda m: [0.50, 0.55, 0.10], "test", bonus=0.1)
    ids = [r["id"] for r in index.chercher("?", category="rdv")]
    assert ids == ["rdv-01", "facture-01", "autre-01"]
    assert index.chercher("?", category="rdv")[0]["score"] == 0.5      # le bonus n'entre pas dans le score affiché


def test_tfidf_retrouve_les_mots_communs():
    assert index_tfidf(P).chercher("est-ce que le WIFI est gratuit")[0]["id"] == "autre-01"


# ---- vecteurs gardés sur le disque ----
def test_cache_recalcule_seulement_si_la_faq_change(tmp_path):
    appels = []

    def faux_embed(textes):
        appels.append(len(textes))
        return np.array([[len(t), 1.0] for t in textes])

    cache = tmp_path / "index" / "v.npz"
    index_embeddings(P, faux_embed, cache)
    index_embeddings(P, faux_embed, cache)
    assert appels == [3]
    index_embeddings(P[:2], faux_embed, cache)
    assert appels == [3, 2]


# ---- secours ----
def test_sans_ollama_la_recherche_passe_en_tfidf(monkeypatch):
    def panne(moteur="embeddings"):
        if moteur == "embeddings":
            raise OllamaIndisponible("arrêté")
        return index_tfidf(P)

    monkeypatch.setattr(rag, "charger_index", panne)
    passages, moteur = rag.chercher("wifi gratuit ?")
    assert moteur == "tfidf" and passages[0]["id"] == "autre-01"
