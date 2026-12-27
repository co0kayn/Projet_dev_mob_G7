"""Partie 4 : chaîne de traitement et stockage SQLite. Sans Ollama, sans le vrai modèle (faux classifieur)."""
import pytest

from healthtri import draft
from healthtri.pipeline import ajouter_brouillon, importer_csv, pretraiter, traiter
from healthtri.storage import Base


def faux_classifieur(priority="normale", status="a_valider", rules=(), category="facture"):
    return lambda text: {"category": category, "priority": priority, "confidence": 0.93, "status": status,
                         "explanation": {"top_words": ["facture"], "rules_fired": list(rules)}}


def panne(*args, **kwargs):
    raise RuntimeError("panne simulée")


@pytest.fixture
def base():
    b = Base(":memory:")
    yield b
    b.fermer()


def test_pretraitement():
    assert pretraiter("  Bonjour\x00   la\tclinique \n merci ") == "Bonjour la clinique \n merci"


def test_demande_vide_refusee():
    with pytest.raises(ValueError):
        traiter("   ", classifier=faux_classifieur())


def test_traiter_remplit_le_contrat_commun():
    d, infos = traiter("Ma facture de 120 € est fausse. Dossier HT-482913. Cordialement, Sophie Martin",
                       id="X-1", classifier=faux_classifieur())
    assert (d.category, d.priority, d.status, d.confidence) == ("facture", "normale", "a_valider", 0.93)
    assert (d.extracted.dossier, d.extracted.nom) == ("HT-482913", "Sophie Martin")
    assert d.explanation.top_words == ["facture"] and d.draft_reply is None and infos["alerte"] is None


def test_alerte_sante_visible_des_l_arrivee():
    d, infos = traiter("Je saigne beaucoup", classifier=faux_classifieur("urgente", rules=["symptome"]))
    assert infos["alerte"] == draft.ALERTE_SECRETAIRE


def test_classification_en_panne_tri_manuel():
    d, infos = traiter("Bonjour", classifier=panne)
    assert d.status == "tri_manuel" and d.category is None
    assert any("Classification impossible" in r for r in infos["remarques"])


def test_brouillon_en_panne_la_demande_reste_traitable():
    d, infos = traiter("Ma facture est fausse", classifier=faux_classifieur())
    d, infos = ajouter_brouillon(d, infos, rediger=panne)
    assert d.draft_reply is None and any("Brouillon impossible" in r for r in infos["remarques"])


def test_brouillon_recoit_le_nom_extrait_et_la_categorie_corrigee():
    vu = {}

    def rediger(text, c, category=None, relu=False, nom=None):
        vu.update(category=category, relu=relu, nom=nom)
        return {"draft_reply": f"Bonjour {nom},", "alerte": None, "passages": [], "sources": ["facture-04"],
                "mode": "faq", "verification": "ok", "remarques": []}
    d, infos = traiter("Ma facture est fausse. Merci. Sophie Martin", classifier=faux_classifieur(status="tri_manuel"))
    d, infos = ajouter_brouillon(d, infos, category="reclamation", relu=True, rediger=rediger)
    assert vu == {"category": "reclamation", "relu": True, "nom": "Sophie Martin"}
    assert d.draft_reply == "Bonjour Sophie Martin," and infos["sources"] == ["facture-04"]


def test_enregistrer_et_relire(base):
    d, infos = traiter("Ma facture est fausse. HT-482913", id="X-1", classifier=faux_classifieur())
    base.enregistrer(d, infos)
    d2, infos2 = base.lire("X-1")
    assert d2 == d and infos2["alerte"] is None


def test_file_attente_urgentes_d_abord_puis_les_plus_anciennes(base):
    for i, (prio, heure) in enumerate([("basse", "08:00"), ("normale", "07:00"), ("urgente", "09:00"),
                                       ("normale", "06:00")]):
        d, infos = traiter(f"demande {i}", id=f"X-{i}", received_at=f"2026-12-28T{heure}",
                           classifier=faux_classifieur(prio))
        base.enregistrer(d, infos)
    assert [d.id for d, _ in base.file_attente()] == ["X-2", "X-3", "X-1", "X-0"]


def test_valider_corriger_et_journal(base):
    for i in range(3):
        d, infos = traiter(f"demande {i}", id=f"X-{i}", classifier=faux_classifieur())
        d.draft_reply = "Bonjour"
        base.enregistrer(d, infos)
    base.decider("X-0", "valider", par="Mme Roux")
    base.decider("X-1", "valider", par="Mme Roux", category="reclamation", draft_reply="Bonjour, modifié")
    base.decider("X-2", "tri_manuel", par="Mme Roux")
    assert [d.id for d, _ in base.file_attente()] == ["X-2"]           # seule la demande remise en tri manuel reste
    j = {e["demande_id"]: e for e in base.journal()}
    assert j["X-0"]["action"] == "valider" and j["X-1"]["action"] == "corriger"
    assert (j["X-1"]["category_proposee"], j["X-1"]["category_finale"]) == ("facture", "reclamation")
    assert base.lire("X-1")[0].validated_by == "Mme Roux"
    s = base.statistiques()
    assert (s["decisions"], s["categorie_corrigee"], s["brouillon_modifie"]) == (2, 1, 1)


def test_decision_sans_nom_ou_valeur_inconnue_refusee(base):
    d, infos = traiter("demande", id="X-1", classifier=faux_classifieur())
    base.enregistrer(d, infos)
    with pytest.raises(ValueError):
        base.decider("X-1", "valider", par="")
    with pytest.raises(ValueError):
        base.decider("X-1", "valider", par="Mme Roux", category="inconnue")


def test_import_csv_sans_doublon(base, tmp_path):
    f = tmp_path / "boite.csv"
    f.write_text("id,received_at,text\nA-1,2026-12-28T08:00,Ma facture\nA-2,,Mon rendez-vous\n", encoding="utf-8")
    assert importer_csv(base, f, classifier=faux_classifieur()) == 2
    assert importer_csv(base, f, classifier=faux_classifieur()) == 0
    assert len(base.file_attente()) == 2
