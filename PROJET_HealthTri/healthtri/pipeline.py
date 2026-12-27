"""Chaîne complète (Partie 4) : demande -> prétraitement -> extraction -> classification -> (brouillon) -> stockage.

    from healthtri.pipeline import traiter, ajouter_brouillon
    demande, infos = traiter("Bonjour, ma facture de 120 € est fausse. Dossier HT-482913.")
    demande, infos = ajouter_brouillon(demande, infos)      # à l'ouverture de la demande dans l'interface

En ligne de commande (importe un fichier de demandes dans la base) :
    python -m healthtri.pipeline data/demo/boite_de_reception.csv [--base data/healthtri.db]

Repli en cas de panne (étude de conception, section 8, question 8) : si la classification échoue, la demande part en
tri manuel ; si le brouillon échoue, la demande reste traitable sans brouillon. Rien n'est jamais envoyé au patient
sans validation par la secrétaire.
"""
import argparse
import re
import sys
import uuid
from pathlib import Path

from . import draft as module_brouillon
from .classify import classify
from .extract import extract
from .schema import Demande, Explication

LONGUEUR_MAX = 5000            # au-delà, le message est tronqué pour l'analyse (le texte complet reste stocké)


def pretraiter(text: str) -> str:
    """Espaces normalisés, caractères de contrôle retirés. Le texte reste lisible par la secrétaire."""
    text = re.sub(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]", " ", text or "")
    return re.sub(r"[ \t]+", " ", text).strip()


def alerte_sante(rules_fired: list):
    return module_brouillon.ALERTE_SECRETAIRE if set(rules_fired) & module_brouillon.REGLES_SANTE else None


def traiter(text: str, id: str = None, received_at: str = None, classifier=classify) -> tuple:
    """(Demande, infos). infos : alerte santé, remarques, erreurs ; complété par ajouter_brouillon()."""
    from .storage import maintenant
    text = pretraiter(text)
    if not text:
        raise ValueError("Demande vide")
    d = Demande(id=id or f"D-{uuid.uuid4().hex[:8]}", text=text, received_at=received_at or maintenant())
    d.extracted = extract(text)
    infos = {"alerte": None, "remarques": [], "passages": [], "sources": [], "classification": None}
    try:
        c = classifier(text[:LONGUEUR_MAX])
    except Exception as err:                          # modèle absent ou cassé : tri manuel, jamais de blocage
        d.status = "tri_manuel"
        infos["remarques"].append(f"Classification impossible ({err}) : demande en tri manuel.")
        return d, infos
    d.category, d.priority, d.confidence, d.status = c["category"], c["priority"], c["confidence"], c["status"]
    d.explanation = Explication(**c["explanation"])
    infos["classification"] = c
    infos["alerte"] = alerte_sante(c["explanation"]["rules_fired"])
    return d, infos


def ajouter_brouillon(d: Demande, infos: dict, category: str = None, relu: bool = False, rediger=None) -> tuple:
    """Rédige le brouillon (Partie 3). Pour une demande en tri manuel, seulement après relecture (relu=True)."""
    rediger = rediger or module_brouillon.draft_reply
    c = infos.get("classification")
    if c is None:
        infos["remarques"].append("Pas de classification : pas de brouillon automatique.")
        return d, infos
    try:
        r = rediger(d.text, c, category=category, relu=relu, nom=d.extracted.nom)
    except Exception as err:                          # Ollama, FAQ… : la demande reste traitable à la main
        infos["remarques"].append(f"Brouillon impossible ({err}) : réponse à rédiger.")
        return d, infos
    d.draft_reply = r["draft_reply"]
    infos.update(alerte=r["alerte"] or infos.get("alerte"), passages=r["passages"], sources=r["sources"],
                 mode=r["mode"], verification=r.get("verification"))
    infos["remarques"] = list(dict.fromkeys(infos.get("remarques", []) + r["remarques"]))
    return d, infos


def importer_csv(base, chemin, classifier=classify) -> int:
    """Importe un CSV (colonnes text, et en option id, received_at). Les demandes déjà en base sont ignorées."""
    import pandas as pd
    df = pd.read_csv(chemin, keep_default_na=False, encoding="utf-8-sig")
    n = 0
    for _, row in df.iterrows():
        if row.get("id") and base.existe(row["id"]):
            continue
        d, infos = traiter(row["text"], id=row.get("id") or None, received_at=row.get("received_at") or None,
                           classifier=classifier)
        base.enregistrer(d, infos)
        n += 1
    return n


def main(argv=None) -> int:
    from .storage import Base
    ap = argparse.ArgumentParser(prog="python -m healthtri.pipeline")
    ap.add_argument("csv", help="fichier de demandes (colonnes : text, et en option id, received_at)")
    ap.add_argument("--base", default=str(Path(__file__).resolve().parents[1] / "data" / "healthtri.db"))
    args = ap.parse_args(argv)
    base = Base(args.base)
    n = importer_csv(base, args.csv)
    print(f"{n} demande(s) importée(s) dans {args.base} ; {len(base.file_attente())} à traiter.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
