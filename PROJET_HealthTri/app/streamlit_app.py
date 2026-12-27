"""Interface de la secrétaire (Partie 4).

Lancer :  .\\.venv\\Scripts\\python.exe -m streamlit run app\\streamlit_app.py

- File d'attente triée par priorité (urgentes d'abord), puis par date de réception.
- Pour chaque demande : alerte santé, proposition du système et son explication, champs extraits,
  brouillon de réponse modifiable (généré à l'ouverture), passages de FAQ trouvés.
- La secrétaire valide, corrige la catégorie / la priorité, ou remet en tri manuel : tout est journalisé (SQLite).
Rien n'est envoyé au patient par l'application : le brouillon validé est à copier dans la messagerie habituelle.
"""
import sys
from pathlib import Path

import pandas as pd
import streamlit as st

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from healthtri.pipeline import ajouter_brouillon, importer_csv, traiter  # noqa: E402
from healthtri.schema import CATEGORIES, PRIORITES  # noqa: E402
from healthtri.storage import Base  # noqa: E402

BASE = ROOT / "data" / "healthtri.db"
DEMO = ROOT / "data" / "demo" / "boite_de_reception.csv"
PASTILLE = {"urgente": "🔴 urgente", "normale": "🟡 normale", "basse": "🟢 basse", None: "⚪ ?"}
LIBELLE = {"rdv": "Rendez-vous", "facture": "Facture", "certificat": "Certificat",
           "rectification_dossier": "Rectification du dossier", "reclamation": "Réclamation", "autre": "Autre"}

st.set_page_config(page_title="HealthTri – tri des demandes", page_icon="🏥", layout="wide")


@st.cache_resource
def base() -> Base:
    return Base(BASE)


def barre_laterale(b: Base) -> str:
    st.sidebar.title("🏥 HealthTri")
    st.sidebar.caption("Tri des demandes administratives – données fictives")
    nom = st.sidebar.text_input("Votre nom (obligatoire pour valider)", key="secretaire")
    stats = b.statistiques()
    st.sidebar.metric("À traiter", stats["par_statut"].get("a_valider", 0) + stats["par_statut"].get("tri_manuel", 0))
    st.sidebar.metric("Validées", stats["par_statut"].get("valide", 0))
    if DEMO.exists() and st.sidebar.button("Importer la boîte de réception de démonstration"):
        with st.spinner("Classification des demandes…"):
            n = importer_csv(b, DEMO)
        st.sidebar.success(f"{n} demande(s) importée(s).")
    st.sidebar.divider()
    st.sidebar.caption("Le système **propose**, la secrétaire **décide**. Aucune décision médicale n'est automatisée.")
    return nom


def file_attente(b: Base):
    demandes = b.file_attente()
    if not demandes:
        st.info("Aucune demande à traiter. Importez la boîte de réception de démonstration ou saisissez une demande.")
        return None
    filtre = st.multiselect("Priorités affichées", PRIORITES, default=PRIORITES)
    demandes = [x for x in demandes if (x[0].priority or "normale") in filtre]
    tableau = pd.DataFrame([{
        "Priorité": PASTILLE.get(d.priority, d.priority), "Catégorie": LIBELLE.get(d.category, "—"),
        "Confiance": f"{d.confidence:.0%}" if d.confidence is not None else "—",
        "Statut": "tri manuel" if d.status == "tri_manuel" else "à valider",
        "Alerte": "⚠️" if infos.get("alerte") else "", "Reçue": (d.received_at or "").replace("T", " ")[:16],
        "Début du message": d.text[:90] + ("…" if len(d.text) > 90 else ""), "id": d.id,
    } for d, infos in demandes])
    st.dataframe(tableau.drop(columns="id"), hide_index=True, use_container_width=True)
    ids = list(tableau["id"])
    choix = st.selectbox("Ouvrir la demande", ids, format_func=lambda i: f"{i} – {tableau.set_index('id').loc[i, 'Début du message']}")
    return choix


def detail(b: Base, demande_id: str, secretaire: str):
    d, infos = b.lire(demande_id)
    if infos.get("alerte"):
        st.error(f"⚠️ {infos['alerte']}")
    gauche, droite = st.columns([3, 2])
    with gauche:
        st.subheader("Message du patient")
        st.write(d.text)
        e = d.extracted
        st.caption(f"Reçu le {(d.received_at or '').replace('T', ' ')} · Dossier : {e.dossier or '—'} · "
                   f"Nom : {e.nom or '—'} · Date citée : {e.date or '—'}")
    with droite:
        st.subheader("Proposition du système")
        st.write(f"**{LIBELLE.get(d.category, '—')}** · {PASTILLE.get(d.priority)} · confiance "
                 f"{d.confidence:.0%}" if d.confidence is not None else "Pas de proposition (classification impossible)")
        if d.status == "tri_manuel":
            st.warning("Confiance insuffisante : **tri manuel**. Vérifiez la catégorie avant de demander un brouillon.")
        if d.explanation.rules_fired:
            st.write("Règles d'alerte déclenchées : " + ", ".join(f"`{r}`" for r in d.explanation.rules_fired))
        if d.explanation.top_words:
            st.write("Mots les plus influents : " + ", ".join(f"`{m}`" for m in d.explanation.top_words))

    st.divider()
    c1, c2 = st.columns(2)
    category = c1.selectbox("Catégorie", CATEGORIES, index=CATEGORIES.index(d.category) if d.category in CATEGORIES else 5,
                            format_func=LIBELLE.get, key=f"cat-{d.id}")
    priority = c2.selectbox("Priorité", PRIORITES, index=PRIORITES.index(d.priority) if d.priority in PRIORITES else 1,
                            format_func=PASTILLE.get, key=f"prio-{d.id}")

    # Brouillon : généré à l'ouverture pour une demande « à valider », après relecture pour une demande en tri manuel
    if d.draft_reply is None and not infos.get("mode"):
        relu = d.status != "tri_manuel" or st.checkbox("J'ai relu la demande et vérifié la catégorie", key=f"relu-{d.id}")
        if relu and st.button("Préparer le brouillon", key=f"gen-{d.id}", type="primary") or (d.status == "a_valider"):
            with st.spinner("Recherche dans la FAQ et vérification…"):
                d, infos = ajouter_brouillon(d, infos, category=category if category != d.category else None,
                                             relu=d.status == "tri_manuel")
            b.mettre_a_jour(d.id, draft_reply=d.draft_reply, infos=infos)
            st.rerun()

    for remarque in infos.get("remarques", []):
        st.info(remarque)
    brouillon = st.text_area("Brouillon de réponse (modifiable, rien n'est envoyé automatiquement)",
                             value=d.draft_reply or "", height=260,
                             key=f"brouillon-{d.id}-{abs(hash(d.draft_reply or ''))}")   # nouveau brouillon -> zone remise à jour
    if infos.get("passages"):
        with st.expander(f"Passages de FAQ trouvés ({len(infos['passages'])}) – source recopiée : "
                         f"{', '.join(infos.get('sources') or []) or 'aucune'}"):
            for p in infos["passages"]:
                st.markdown(f"**{p['id']} · {p['titre']}** (score {p['score']})  \n{p['texte']}")

    a, z, _ = st.columns([1, 1, 3])
    if a.button("✅ Valider", key=f"ok-{d.id}", type="primary", disabled=not secretaire):
        b.decider(d.id, "valider", par=secretaire, category=category, priority=priority, draft_reply=brouillon)
        st.success("Décision enregistrée.")
        st.rerun()
    if z.button("↩️ Tri manuel", key=f"tm-{d.id}", disabled=not secretaire):
        b.decider(d.id, "tri_manuel", par=secretaire, category=category, priority=priority, draft_reply=brouillon)
        st.rerun()
    if not secretaire:
        st.caption("Saisissez votre nom dans la barre latérale pour pouvoir valider.")


def nouvelle_demande(b: Base):
    texte = st.text_area("Texte de la demande (fictive)", height=160)
    if st.button("Analyser et ajouter à la file", type="primary", disabled=not texte.strip()):
        d, infos = traiter(texte)
        b.enregistrer(d, infos)
        st.success(f"Demande {d.id} ajoutée : {LIBELLE.get(d.category, '—')} · {PASTILLE.get(d.priority)} · "
                   f"{'tri manuel' if d.status == 'tri_manuel' else 'à valider'}")


def journal(b: Base):
    s = b.statistiques()
    c = st.columns(4)
    c[0].metric("Décisions", s["decisions"])
    c[1].metric("Catégorie corrigée", s["categorie_corrigee"])
    c[2].metric("Priorité corrigée", s["priorite_corrigee"])
    c[3].metric("Brouillon modifié", s["brouillon_modifie"])
    lignes = b.journal()
    if lignes:
        df = pd.DataFrame(lignes)[["horodatage", "par", "action", "demande_id", "category_proposee", "category_finale",
                                   "priority_proposee", "priority_finale", "text"]]
        st.dataframe(df, hide_index=True, use_container_width=True)
        st.download_button("Télécharger le journal (CSV)", df.to_csv(index=False).encode("utf-8-sig"),
                           "journal_healthtri.csv", "text/csv")
    else:
        st.info("Aucune décision pour l'instant.")


def main():
    b = base()
    secretaire = barre_laterale(b)
    onglet_file, onglet_nouvelle, onglet_journal = st.tabs(["📥 File d'attente", "✍️ Nouvelle demande", "📒 Journal"])
    with onglet_file:
        choix = file_attente(b)
        if choix:
            st.divider()
            detail(b, choix, secretaire)
    with onglet_nouvelle:
        nouvelle_demande(b)
    with onglet_journal:
        journal(b)


main()
