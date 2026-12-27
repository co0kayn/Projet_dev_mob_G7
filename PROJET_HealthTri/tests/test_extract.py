"""Extraction par regex (Partie 4) : ~30 exemples écrits à la main, dont des pièges."""
import pytest

from healthtri.extract import extract, extraire_date, extraire_dossier, extraire_nom


@pytest.mark.parametrize("texte, attendu", [
    ("Mon numéro de dossier est HT-482913.", "HT-482913"),
    ("dossier ht 482913 merci", "HT-482913"),
    ("(réf. dossier HT482913)", "HT-482913"),
    ("N° patient HT-000123, je vous écris pour…", "HT-000123"),
    ("Mon dossier HT-12345 a une erreur", None),          # 5 chiffres : pas un numéro valide
    ("Appelez le 01 99 00 12 00", None),
    ("Bonjour, je voudrais un rendez-vous.", None),
])
def test_dossier(texte, attendu):
    assert extraire_dossier(texte) == attendu


@pytest.mark.parametrize("texte, attendu", [
    ("Je voudrais décaler mon rendez-vous du 12/11 avec le Dr Martin.", "12/11"),
    ("hospitalisation du 03/02/2026, facture reçue", "03/02/2026"),
    ("consultation du 5-3", "5-3"),
    ("mon séjour du 14 novembre en cardiologie", "14 novembre"),
    ("opéré le 1er mars 2027", "1er mars 2027"),
    ("rdv le 2 févr. à 9h", "2 févr"),
    ("Dossier HT-120312, rien d'autre", None),            # les chiffres du dossier ne sont pas une date
    ("Je suis né en 1985, pas en 1958.", None),
    ("j'ai payé 120 € le mois dernier", None),
    ("rdv de jeudi à décaler", None),                    # date relative : laissée à la secrétaire
    ("mes séances du 12/11 et du 19/11", "12/11"),        # la première date écrite
])
def test_date(texte, attendu):
    assert extraire_date(texte) == attendu


@pytest.mark.parametrize("texte, attendu", [
    ("Bonjour, ma facture est fausse. Cordialement, Sophie Martin", "Sophie Martin"),
    ("Merci d'avance.\nKarim El Idrissi", "Karim El Idrissi"),
    ("Je vous écris de la part de ma mère, Fatima Benali. Elle a besoin d'un certificat.", "Fatima Benali"),
    ("Bonjour, je m'appelle Lucas Lefèvre et je souhaite un rendez-vous.", "Lucas Lefèvre"),
    ("je suis Inès Haddad, patiente du Dr Roux", "Inès Haddad"),
    ("J'appelle pour mon fils Hugo Garnier qui doit voir un pédiatre.", "Hugo Garnier"),
    ("Bien à vous, Jean-Pierre Moreau", "Jean-Pierre Moreau"),
    ("Merci beaucoup. Leïla N'Diaye", "Leïla N'Diaye"),
    ("Bonjour, je voudrais un rendez-vous avec le Dr Martin.", None),   # un médecin n'est pas le patient
    ("bjr jveu chnger mon rdv svp", None),
    ("Merci de votre retour. Cordialement,", None),
    ("Je passe pour un contrôle demain. Bonne Journée", None),
])
def test_nom(texte, attendu):
    assert extraire_nom(texte) == attendu


def test_extraction_complete():
    e = extract("Bonjour, je voudrais décaler mon rendez-vous du 12/11. Dossier : HT-482913. "
                "Merci d'avance. Sophie Martin")
    assert (e.date, e.dossier, e.nom) == ("12/11", "HT-482913", "Sophie Martin")


def test_rien_a_extraire():
    e = extract("Quels sont vos horaires ?")
    assert (e.date, e.dossier, e.nom) == (None, None, None)
