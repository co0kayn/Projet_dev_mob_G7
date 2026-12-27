"""Extraction par expressions régulières (Partie 4) : date, numéro de dossier, nom du patient.

    from healthtri.extract import extract
    extract("Bonjour, je voudrais décaler mon rendez-vous du 12/11. Dossier HT-482913. Cordialement, Sophie Martin")
    -> Extraction(date="12/11", dossier="HT-482913", nom="Sophie Martin")

Les formats sont réguliers (étude de conception, section 3) : pas besoin de ML.
- dossier : « HT-123456 » (aussi « ht 123456 », « HT123456 ») -> toujours rendu sous la forme « HT-123456 » ;
- date    : la première date écrite en clair : « 12/11 », « 12/11/2026 », « 12-11 », « 12 novembre », « 1er mars 2027 » ;
            les dates relatives (« demain », « jeudi ») ne sont pas converties : la secrétaire les lit dans le message ;
- nom     : « Prénom Nom » en signature (dernière ligne / après la formule de politesse), ou après « je suis »,
            « je m'appelle », « de la part de (ma mère,) », « pour mon fils », « au nom de ».
Une valeur absente vaut None : l'interface laisse la secrétaire la compléter.
"""
import re

from .schema import Extraction

MOIS = ("janvier|fevrier|février|mars|avril|mai|juin|juillet|aout|août|septembre|octobre|novembre|decembre|décembre"
        "|janv|fevr|févr|sept|oct|nov|dec|déc")

DOSSIER = re.compile(r"\bHT[\s-]?(\d{6})\b", re.I)
DATE_CHIFFRES = re.compile(r"(?<![\d/.-])(0?[1-9]|[12]\d|3[01])[/.-](0?[1-9]|1[0-2])(?:[/.-]((?:19|20)?\d{2}))?(?![\d/-]|\.\d)")
DATE_LETTRES = re.compile(rf"\b(1er|0?[1-9]|[12]\d|3[01])\s+({MOIS})\.?(?:\s+((?:19|20)\d{{2}}))?\b", re.I)

# Un mot de nom propre : majuscule initiale, lettres (accents, tiret, apostrophe : « Lefèvre », « El Idrissi », « N'Diaye »)
_MOT = (r"(?:[A-ZÀ-ÖØ-Þ]'[A-ZÀ-ÖØ-Þ][a-zà-öø-ÿ]+"
        r"|[A-ZÀ-ÖØ-Þ][a-zà-öø-ÿ]+(?:[-'][A-ZÀ-ÖØ-Þa-zà-öø-ÿ][a-zà-öø-ÿ]+)?)")
_PARTICULE = r"(?:(?:El|Ben|Ait|Aït|Le|La|De|Du|Van|Von)\s+)"
NOM_PROPRE = rf"{_MOT}\s+{_PARTICULE}?{_MOT}"
# Mots en majuscule qui ne sont pas des noms (début de phrase, formules)
PAS_UN_NOM = {"bonjour", "bonsoir", "madame", "monsieur", "merci", "cordialement", "dossier", "docteur", "dr", "le",
              "la", "les", "mon", "ma", "mes", "je", "nous", "vous", "il", "elle", "bien", "dans", "urgent", "rendez",
              "service", "clinique", "patient", "patiente", "numéro", "réf", "objet", "salut", "bonne", "bon"}

INTRODUCTEURS = re.compile(
    rf"(?:je suis|je m'appelle|moi c'est|de la part de|au nom de|pour)\s+"
    rf"(?:(?:ma|mon|notre)\s+\w+\s*,?\s+)?(?:(?:madame|monsieur|mme|m\.)\s+)?(?P<nom>{NOM_PROPRE})", re.I)
FORMULES = r"cordialement|bien à vous|bien a vous|merci d'avance|merci beaucoup|merci|sincères salutations|salutations|bonne journée"
SIGNATURE = re.compile(rf"(?:{FORMULES})[\s,.!]*(?P<nom>{NOM_PROPRE})\s*[.!]?\s*$", re.I)
DERNIERE_LIGNE = re.compile(rf"(?:^|\n|[.!?,]\s)\s*(?P<nom>{NOM_PROPRE})\s*\.?\s*$")


def _est_nom(candidat: str) -> bool:
    mots = re.split(r"\s+", candidat)
    return not any(m.lower().strip(".,") in PAS_UN_NOM for m in mots) and all(m[0].isupper() for m in mots)


def extraire_dossier(text: str):
    m = DOSSIER.search(text)
    return f"HT-{m.group(1)}" if m else None


def extraire_date(text: str):
    sans_dossier = DOSSIER.sub(" ", text)                 # « HT-120312 » ne doit pas donner « 12/03 »
    candidats = [(m.start(), m.group(0)) for m in DATE_CHIFFRES.finditer(sans_dossier)]
    candidats += [(m.start(), m.group(0)) for m in DATE_LETTRES.finditer(sans_dossier)]
    return min(candidats)[1] if candidats else None


def extraire_nom(text: str):
    texte = text.strip()
    for motif in (SIGNATURE, DERNIERE_LIGNE):
        m = motif.search(texte)
        if m and _est_nom(m.group("nom")):
            return m.group("nom")
    for m in INTRODUCTEURS.finditer(texte):
        # « pour » seul est trop fréquent : on exige alors un lien de parenté (« pour mon fils Lucas Martin »)
        if m.group(0).lower().startswith("pour") and not re.match(r"pour\s+(?:ma|mon|notre)\s", m.group(0), re.I):
            continue
        if _est_nom(m.group("nom")):
            return m.group("nom")
    return None


def extract(text: str) -> Extraction:
    return Extraction(date=extraire_date(text), dossier=extraire_dossier(text), nom=extraire_nom(text))
