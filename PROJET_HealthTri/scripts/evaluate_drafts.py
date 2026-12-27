"""Rédige les brouillons complets (recherche + vérification par le LLM) et les enregistre pour une relecture humaine.

Usage : python scripts/evaluate_drafts.py [--split test|reglage] [--n 12] [--sans-verification] [--avec-reformulation]

« bonne_reponse » est calculée automatiquement (entrée attendue recopiée, ou accusé de réception hors FAQ).
La relecture humaine se fait dans reports/brouillons_<split>.csv : colonnes « juste », « fidele », « utilisable »
(voir docs/NOTES_SUITE.md) et « reformulation_juste » si la reformulation est activée.
"""
import argparse
import sys
import time

import numpy as np
import pandas as pd

from evaluate_rag import ROOT, charger_questions
from healthtri import llm
from healthtri.classify import classify
from healthtri.draft import draft_reply


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--split", choices=["test", "reglage"], default="test")
    ap.add_argument("--n", type=int, help="aperçu à l'écran sur n demandes, sans écrire le fichier")
    ap.add_argument("--sans-verification", action="store_true", help="recopier la 1re entrée (ancien comportement)")
    ap.add_argument("--avec-reformulation", action="store_true", help="ajouter la phrase du petit LLM")
    args = ap.parse_args()
    df = charger_questions(args.split)
    if args.n and args.n < len(df):
        df = df.iloc[np.linspace(0, len(df) - 1, args.n).round().astype(int)]
    try:
        llm.embed(["test"])
    except llm.OllamaIndisponible as err:
        sys.exit(f"Il faut Ollama pour cette évaluation. {err}")

    lignes = []
    for _, q in df.iterrows():
        debut = time.perf_counter()
        # Comme dans la vraie vie : une demande en tri manuel est relue et sa catégorie corrigée
        r = draft_reply(q.question, classify(q.question), category=q.cat_pipeline, relu=True,
                        utiliser_llm=args.avec_reformulation, verification=not args.sans_verification)
        duree = time.perf_counter() - debut
        bonne = (bool(q.attendus & set(r["sources"])) if q.attendus else r["mode"] == "accuse")
        lignes.append({"id": q.id, "question": q.question, "mode": r["mode"], "source": ";".join(r["sources"]),
                       "attendus": ";".join(sorted(q.attendus)), "bonne_reponse": "oui" if bonne else "non",
                       "verification": r["verification"] or "", "juste": "", "fidele": "", "utilisable": "",
                       "reformulation": r["reformulation"] or "", "reformulation_juste": "", "remarques": " ".join(r["remarques"]),
                       "duree_s": round(duree, 1), "brouillon": r["draft_reply"]})
        print(f"{q.id} {r['mode']} {lignes[-1]['source'] or '-'} (attendu {lignes[-1]['attendus'] or 'hors FAQ'})\n"
              f"   {q.question}\n   >> {r['reformulation'] or ' '.join(r['remarques'])}", flush=True)

    out = pd.DataFrame(lignes)
    dans = out[out.attendus != ""]
    verif = "sans vérification" if args.sans_verification else f"vérification {llm.MODELE_JUGE}"
    print(f"\n=== {len(out)} brouillons ({verif}) ===")
    print(f"Bonne réponse : {(dans.bonne_reponse == 'oui').sum()}/{len(dans)} dans la FAQ, "
          f"{(out[out.attendus == ''].bonne_reponse == 'oui').sum()}/{len(out) - len(dans)} hors FAQ (accusé de réception)")
    print(f"Deux entrées recopiées : {(out.source.str.contains(';')).sum()} | vérification : "
          f"{out.verification.value_counts().to_dict()}")
    if args.avec_reformulation:
        print(f"Phrases du LLM acceptées par les contrôles : {(out.reformulation != '').sum()} sur "
              f"{out.question.str.contains('?', regex=False).sum()} questions directes")
    print(f"Durée : médiane {out.duree_s.median():.0f} s, maximum {out.duree_s.max():.0f} s")
    if args.n:
        return                      # simple aperçu : ne pas remplacer le fichier complet
    chemin = ROOT / "reports" / f"brouillons_{args.split}.csv"
    if chemin.exists():             # garder les avis déjà saisis tant que le brouillon n'a pas changé
        ancien = pd.read_csv(chemin, encoding="utf-8-sig", keep_default_na=False, dtype=str)
        for col in ["juste", "fidele", "utilisable", "reformulation_juste"]:
            if col in ancien:
                avis = {(a["id"], a["brouillon"]): a[col] for _, a in ancien.iterrows()}
                out[col] = [avis.get(cle, "") for cle in zip(out.id, out.brouillon)]
    out.to_csv(chemin, index=False, encoding="utf-8-sig")
    print(f"-> reports/{chemin.name} : relire et remplir « juste », « fidele », « utilisable » (oui / non)")


if __name__ == "__main__":
    main()
