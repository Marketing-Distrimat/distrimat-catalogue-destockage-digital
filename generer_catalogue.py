#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
generer_catalogue.py
====================
Régénère index.html à partir du CSV Distrimat.

Usage :
    python generer_catalogue.py [--csv CHEMIN_CSV] [--src CHEMIN_INDEX_SOURCE] [--out CHEMIN_OUTPUT]

Valeurs par défaut :
    --csv  LISTE_Produits_pour_import_HTML___04-11-26.csv   (même dossier que ce script)
    --src  index.html                                        (même dossier que ce script)
    --out  index.html                                        (même dossier que ce script = écrase le fichier source)
"""

import argparse
import csv
import os
import re
import sys
from collections import OrderedDict
from html import escape

# ─────────────────────────────────────────────────────────────────────────────
# CORRESPONDANCE CSV → Catalogue
# ─────────────────────────────────────────────────────────────────────────────
# Colonne CSV (après strip)   → clé interne
COL_CODE    = "Code Article"       # BOM retiré au chargement
COL_DESIG   = "Libellé"
COL_SECTION = "Type"
COL_GAMME   = "Famille"
COL_BORD    = "Bord"
COL_SURFACE = "Surface"
COL_KGUV    = "KG/UV"
COL_CDTUB   = "CDT/UB"            # = Cdt UB/Pal
COL_CDTUV   = "CDT/UV"            # = Cdt UV/Pal
COL_PRIX    = "PV Distrimat"       # (avec espaces – on strip)

# ─────────────────────────────────────────────────────────────────────────────
# ORDRE DES SECTIONS (Type CSV → position dans le catalogue)
# Les valeurs du CSV sont mappées vers des noms d'affichage + un rang.
# Clé = valeur exacte dans la colonne "Type" du CSV
# ─────────────────────────────────────────────────────────────────────────────
SECTION_CONFIG = {
    # (rang, nom affiché, icône)
    "Dallage":          (1,  "Dallage",                  "⊞"),
    "Margelle/Marche":  (2,  "Margelle / Marche",         "⊟"),
    "Pavé":             (3,  "Pavés",                     "⬡"),
    "Parement":         (4,  "Parements",                 "▦"),
    "Mosaique":         (5,  "Mosaïques",                 "⊠"),
    "Outdoor Ceramic":  (6,  "Outdoor Céramique",         "◫"),
    "Split Face XXL":   (7,  "Split Face XXL",            "◧"),
    "Split Face":       (8,  "Split Face",                "◨"),
    "Paysage":          (9,  "Paysage",                   "▭"),
    "Accessoire":       (10, "Accessoires",               "◆"),
    "Tranche":          (11, "Tranches",                  "▬"),
}

# Ordre des gammes (Famille CSV → position dans la section)
GAMME_ORDRE = [
    "Cappadoce Premium Light",
    "Cappadoce Classic Mix",
    "Cappadoce Rustic Mix",
    "Cappadoce Classic Light",
    "Cappadoce Commercial",
    "Cappadoce Adouci Rebouché",
    "Cappadoce Eco",
    "Cappadoce Country",
    "Evora",
    "London Gris Perle 603J",
    "London Anthracite G684",
    "London Gris 654S",
    "Victoria",
    "Vulcano Black",
    "Vulcano Mix",
    "Vivo",
    "Blue Stone",
    "Luxor",
    "Philadelphia Classic",
    "Arctic Bleu",
    "Ankara Mix",
    "Ankara Light",
    "Ankara Light Adouci Rebouché",
    "Bali Mix Grey",
    "Bali Mix Gold",
    "Bali Mix Green",
    "Barrette",
    "All Mix",
    "Royal Beige",
    "Royal Grey",
    "Silver Titanium",
    "Silver Contract",
    "Silver Commercial",
    "Natura Gold",
    "Imperos",
    "Gascogne",
    "Seabed",
    "White Marble",
]
# Index de tri pour les gammes (insensible à la casse)
GAMME_RANG = {g.lower(): i for i, g in enumerate(GAMME_ORDRE)}

# Icônes (raccourci pour compatibilité)
SECTION_ICONS = {k: v[2] for k, v in SECTION_CONFIG.items()}

# Valeurs à considérer comme « vides » → champ non affiché
EMPTY_VALUES = {"0", "0,00", "0.00", ""}

# ─────────────────────────────────────────────────────────────────────────────
# CODES ARTICLES EXCLUS DU CATALOGUE (stock épuisé, retrait, etc.)
# ─────────────────────────────────────────────────────────────────────────────
CODES_EXCLUS = {
    "DIS0815",
    "DIS1065",
}


# ─────────────────────────────────────────────────────────────────────────────
# LECTURE DU CSV
# ─────────────────────────────────────────────────────────────────────────────

def lire_csv(chemin_csv: str) -> list[dict]:
    """Lit le CSV et retourne une liste de dicts nettoyés."""
    if not os.path.isfile(chemin_csv):
        sys.exit(f"[ERREUR] Fichier CSV introuvable : {chemin_csv}")

    with open(chemin_csv, newline="", encoding="utf-8-sig") as f:
        # Détection automatique du séparateur
        sample = f.read(4096)
        f.seek(0)
        sep = ";" if sample.count(";") > sample.count(",") else ","
        reader = csv.DictReader(f, delimiter=sep)

        # Nettoyer les noms de colonnes (strip des espaces + BOM)
        raw_rows = list(reader)

    if not raw_rows:
        sys.exit("[ERREUR] Le CSV est vide.")

    # Mapper les colonnes (strip sur les clés)
    cleaned = []
    for row in raw_rows:
        clean_row = {k.strip().lstrip("﻿"): str(v).strip() for k, v in row.items()}
        cleaned.append(clean_row)

    # Vérifier que les colonnes obligatoires existent
    required = [COL_CODE, COL_DESIG, COL_SECTION, COL_GAMME, COL_PRIX]
    first = cleaned[0]
    missing = [c for c in required if c not in first]
    if missing:
        print("[INFO] Colonnes trouvées :", list(first.keys()))
        sys.exit(f"[ERREUR] Colonnes manquantes dans le CSV : {missing}")

    # Exclure les codes articles retirés du catalogue
    avant = len(cleaned)
    cleaned = [r for r in cleaned if r.get(COL_CODE, "").upper() not in {c.upper() for c in CODES_EXCLUS}]
    exclus = avant - len(cleaned)
    if exclus:
        print(f"[INFO] {exclus} produit(s) exclu(s) du catalogue : {CODES_EXCLUS}")

    return cleaned


# ─────────────────────────────────────────────────────────────────────────────
# EXTRACTION DES BLOCS STATIQUES DE L'INDEX.HTML SOURCE
# ─────────────────────────────────────────────────────────────────────────────

def extraire_blocs_html(chemin_src: str) -> tuple[str, str]:
    """
    Retourne (entete, pied) :
    - entete : tout depuis <!DOCTYPE> jusqu'à <body> inclus (CSS + head)
    - pied   : tout depuis la fin des cartes (admin + lightbox + JS + </html>)
    """
    if not os.path.isfile(chemin_src):
        sys.exit(f"[ERREUR] Fichier HTML source introuvable : {chemin_src}")

    with open(chemin_src, encoding="utf-8") as f:
        lines = f.readlines()

    # Trouver la ligne <body>
    body_line = None
    for i, l in enumerate(lines):
        if l.strip() == "<body>":
            body_line = i
            break
    if body_line is None:
        sys.exit("[ERREUR] Impossible de trouver <body> dans le HTML source.")

    # Trouver la ligne de début du bloc admin (<!-- ── ADMIN ── -->)
    admin_line = None
    for i in range(body_line, len(lines)):
        if "<!-- ── ADMIN ── -->" in lines[i]:
            admin_line = i
            break
    if admin_line is None:
        # Fallback : chercher le bouton adm-fab
        for i in range(body_line, len(lines)):
            if 'class="adm-fab"' in lines[i]:
                admin_line = i
                break
    if admin_line is None:
        sys.exit("[ERREUR] Impossible de trouver le bloc admin dans le HTML source.")

    entete = "".join(lines[:body_line + 1])   # jusqu'à <body> inclus
    pied   = "".join(lines[admin_line:])       # admin + lightbox + JS + </html>

    return entete, pied


# ─────────────────────────────────────────────────────────────────────────────
# GÉNÉRATION DU HTML D'UNE CARTE
# ─────────────────────────────────────────────────────────────────────────────

def est_vide(valeur: str) -> bool:
    return valeur.strip() in EMPTY_VALUES


def html_carte(produit: dict) -> str:
    code_brut = produit["code"]
    code    = escape(code_brut)
    sec     = escape(produit["sec"])
    sf      = escape(produit["sf"])
    prix    = escape(produit["prix"])

    # ── Produit défectueux : code se terminant par "D" ────────────────────
    # On met en orange/gras la partie du libellé qui décrit le défaut.
    # Heuristique : on cherche les virgules du libellé pour isoler le segment
    # qui mentionne un défaut (mots-clés courants).
    MOTS_DEFAUT = [
        "abimé", "abîmé", "défaut", "defaut", "emballage", "teinte",
        "trop claire", "trop foncé", "cassé", "casse", "rayé", "raye",
        "ébréché", "ebreche", "fissure", "fissuré", "tâche", "tache",
        "lot", "2ème choix", "2eme choix", "second choix",
    ]
    est_defectueux = code_brut.upper().endswith("D") and len(code_brut) > 1

    desig_raw = produit["desig"]
    if est_defectueux:
        # Chercher le segment contenant un mot-clé de défaut
        segments = desig_raw.split(",")
        segments_html = []
        for seg in segments:
            seg_lower = seg.lower()
            if any(mot in seg_lower for mot in MOTS_DEFAUT):
                segments_html.append(
                    f'<span style="color:#C0392B;font-weight:700">{escape(seg)}</span>'
                )
            else:
                segments_html.append(escape(seg))
        desig = ",".join(segments_html)
        # Badge défaut visible sur la carte
        badge_defaut = '<span class="defaut-badge">⚠ Défaut</span>'
    else:
        desig = escape(desig_raw)
        badge_defaut = ""

    # Construction des info-rows (seulement les champs non vides)
    # Regroupement par paires : [Bord, Surface], [Kg/UV], [Cdt UB/Pal, Cdt UV/Pal]
    champs_ligne1 = []
    if not est_vide(produit.get("bord", "")):
        champs_ligne1.append(("Bord", escape(produit["bord"])))
    if not est_vide(produit.get("surface", "")):
        champs_ligne1.append(("Surface", escape(produit["surface"])))

    champs_ligne2 = []
    if not est_vide(produit.get("kguv", "")):
        champs_ligne2.append(("Kg/UV", escape(produit["kguv"])))

    # Pas de Kg/Pal. — absent du CSV volontairement

    champs_ligne3 = []
    if not est_vide(produit.get("cdtub", "")):
        champs_ligne3.append(("Cdt UB/Pal", escape(produit["cdtub"])))
    if not est_vide(produit.get("cdtuv", "")):
        champs_ligne3.append(("Cdt UV/Pal", escape(produit["cdtuv"])))

    def cellule(label, valeur):
        return (f'<div class="info-cell">'
                f'<span class="fl">{label}</span>'
                f'<span class="fv">{valeur}</span>'
                f'</div>')

    def row(champs):
        if not champs:
            return ""
        cells = "".join(cellule(l, v) for l, v in champs)
        return f'<div class="info-row">{cells}</div>'

    info_rows = ""
    info_rows += row(champs_ligne1)
    info_rows += row(champs_ligne2)
    info_rows += row(champs_ligne3)

    card_info = f'<div class="card-info">{info_rows}</div>' if info_rows else ""

    # Classe CSS supplémentaire pour les défectueux
    extra_class = ' card--defaut' if est_defectueux else ''

    return (
        f'      <div class="card{extra_class}" data-code="{code}" data-sec="{sec}" data-sf="{sf}">\n'
        f'        <div class="card-photo">\n'
        f'          <img src="assets/products/{code}.jpg" alt="{code}"\n'
        f'               onerror="this.onerror=null;this.src=\'assets/placeholder.png\'" loading="lazy"/>\n'
        f'          <div class="card-photo-ph"><span>{code}</span></div>\n'
        f'          {badge_defaut}\n'
        f'        </div>\n'
        f'        <div class="card-body">\n'
        f'          <div class="card-code">{code}</div>\n'
        f'          <div class="card-desc" title="{escape(desig_raw)}">{desig}</div>\n'
        f'          {card_info}\n'
        f'          <div class="card-page" style="font-size:14px;font-weight:800;color:var(--or)">{prix}</div>\n'
        f'        </div>\n'
        f'      </div>\n'
    )


# ─────────────────────────────────────────────────────────────────────────────
# GÉNÉRATION DU CORPS DE LA PAGE
# ─────────────────────────────────────────────────────────────────────────────

def generer_corps(produits: list[dict]) -> str:
    """Génère le HTML entre <body> et le bloc admin."""

    # Organiser par section → gamme → liste de produits
    sections_raw: dict[str, dict[str, list]] = {}
    for p in produits:
        sec = p["sec"]
        sf  = p["sf"]
        if sec not in sections_raw:
            sections_raw[sec] = {}
        if sf not in sections_raw[sec]:
            sections_raw[sec][sf] = []
        sections_raw[sec][sf].append(p)

    # Trier les sections selon SECTION_CONFIG (rang défini), inconnues à la fin
    def rang_section(sec):
        return SECTION_CONFIG.get(sec, (999, sec, "◆"))[0]

    sections_triees = sorted(sections_raw.keys(), key=rang_section)

    # Pour chaque section, trier les gammes selon GAMME_ORDRE
    def rang_gamme(sf):
        return GAMME_RANG.get(sf.lower(), 999)

    sections: OrderedDict[str, OrderedDict[str, list]] = OrderedDict()
    for sec in sections_triees:
        gammes_triees = sorted(sections_raw[sec].keys(), key=rang_gamme)
        sections[sec] = OrderedDict((sf, sections_raw[sec][sf]) for sf in gammes_triees)

    total = len(produits)

    # ── Sidenav ──────────────────────────────────────────────────────────────
    nav_items = []
    for idx, (sec, gammes) in enumerate(sections.items()):
        count = sum(len(v) for v in gammes.values())
        cfg   = SECTION_CONFIG.get(sec, (999, sec.upper(), "◆"))
        icon  = cfg[2]
        nom   = cfg[1].upper()
        nav_items.append(
            f'    <a href="#sec-{idx}" class="nav-item">'
            f'<span class="nav-icon">{icon}</span>'
            f'{escape(nom)}'
            f'<span class="nav-count">{count}</span>'
            f'</a>'
        )
    sidenav = "\n".join(nav_items)

    # ── Sections + cartes ────────────────────────────────────────────────────
    sections_html = []
    for idx, (sec, gammes) in enumerate(sections.items()):
        sec_count = sum(len(v) for v in gammes.values())
        cfg  = SECTION_CONFIG.get(sec, (999, sec.upper(), "◆"))
        icon = cfg[2]
        nom  = cfg[1].upper()

        range_blocks = []
        for sf, prods in gammes.items():
            cartes = "".join(html_carte(p) for p in prods)
            range_blocks.append(
                f'  <div class="range-block">\n'
                f'    <div class="range-head">{escape(sf.upper())}'
                f'<span class="range-count"> ({len(prods)})</span></div>\n'
                f'    <div class="grid">\n'
                f'{cartes}'
                f'    </div>\n'
                f'  </div>'
            )

        sections_html.append(
            f'\n    <section class="type-block" id="sec-{idx}">\n'
            f'  <div class="type-header">'
            f'<span class="type-icon">{icon}</span>'
            f'<span class="type-name">{escape(nom)}</span>'
            f'<span class="type-count">{sec_count} références</span>'
            f'</div>\n'
            + "\n".join(range_blocks)
            + "\n    </section>"
        )

    sections_str = "\n".join(sections_html)

    return f"""\n<!-- Couverture print -->
<div class="print-cover" aria-hidden="true">
  <div class="print-cover-photo"></div>
  <div class="print-cover-bar"></div>
  <div class="print-cover-logo-wrap"></div>
  <div class="print-cover-text">
    <p class="print-cover-kicker">CATALOGUE</p>
    <h1 class="print-cover-title">DÉSTOCKAGE</h1>
    <div class="print-cover-rule"></div>
    <p class="print-cover-sub">PIERRE NATURELLE<br>OFFRES PROFESSIONNELLES<br><strong>STOCKS LIMITÉS</strong></p>
  </div>
</div>

<!-- Topbar -->
<header class="topbar">
  <div class="topbar-brand">DISTRIMAT<small>PIERRES DU MONDE</small></div>
  <input class="topbar-search" type="search" id="search"
         placeholder="🔍  Rechercher un produit, une référence…" autocomplete="off"/>
  <span class="topbar-count" id="count">{total} références</span>
</header>

<div class="layout">

  <!-- Sidebar -->
  <nav class="sidenav">
{sidenav}
  </nav>

  <!-- Contenu -->
  <main class="main">

    <!-- Cover screen -->
    <div class="screen-cover">
      <div class="cover-photo"></div>
      <div class="cover-content">
        <p class="cover-kicker">CATALOGUE</p>
        <h1 class="cover-title">DÉSTOCKAGE</h1>
        <p class="cover-sub">PIERRE NATURELLE &nbsp;·&nbsp; OFFRES PROFESSIONNELLES &nbsp;·&nbsp; STOCKS LIMITÉS</p>
        <div class="cover-badges">
          <span class="cover-badge">DISPONIBLE IMMÉDIATEMENT</span>
          <span class="cover-badge">QUANTITÉS LIMITÉES</span>
          <span class="cover-badge">RÉSERVÉ AUX PROFESSIONNELS</span>
        </div>
      </div>
    </div>

    <div class="no-results" id="no-results">Aucun produit ne correspond à votre recherche.</div>
{sections_str}

  </main>
</div>

"""


# ─────────────────────────────────────────────────────────────────────────────
# MISE À JOUR DU PANNEAU ADMIN pour refléter les nouvelles sections
# ─────────────────────────────────────────────────────────────────────────────

def mettre_a_jour_admin(pied_html: str, sections: list[str]) -> str:
    """
    Remplace la liste <select id="fSec"> dans le bloc admin
    pour qu'elle corresponde aux sections du nouveau CSV.
    """
    options = ['                  <option value="">— Choisir —</option>']
    for sec in sections:
        options.append(f'                  <option>{escape(sec.upper())}</option>')
    options_html = "\n".join(options)

    # Remplacer le bloc select#fSec
    nouveau_select = (
        f'                <select class="adm-select" id="fSec">\n'
        f'{options_html}\n'
        f'                </select>'
    )

    # Pattern pour trouver le <select id="fSec">...</select>
    pattern = re.compile(
        r'<select class="adm-select" id="fSec">.*?</select>',
        re.DOTALL
    )
    nouveau_pied, n = pattern.subn(nouveau_select, pied_html)
    if n == 0:
        print("[AVERTISSEMENT] select#fSec non trouvé dans le HTML — admin non mis à jour.")
        return pied_html
    return nouveau_pied


# ─────────────────────────────────────────────────────────────────────────────
# MISE À JOUR DU TOTAL dans le JS (CARDS.length affiché au démarrage)
# ─────────────────────────────────────────────────────────────────────────────

def mettre_a_jour_js(pied_html: str, total: int) -> str:
    """
    Dans le JS, la lightbox lit les champs depuis data-* et .card-page,
    mais .card-page contient désormais le prix.
    On met à jour la ligne qui parse 'Catalogue p.' pour ne pas planter.
    """
    # Remplacer : pageText.replace('Catalogue p.', '').trim()
    # par        : pageText   (afficher le prix tel quel dans la lightbox)
    ancien = "lbPage.textContent = pageText.replace('Catalogue p.', '').trim();"
    nouveau = "lbPage.textContent = pageText;  // Prix de vente"
    return pied_html.replace(ancien, nouveau)


def mettre_a_jour_label_lightbox(pied_html: str) -> str:
    """
    Changer le label 'Page catalogue' dans la lightbox en 'Prix de vente'.
    """
    ancien = '<div class="lb-cat-ref-lbl">Page catalogue</div>'
    nouveau = '<div class="lb-cat-ref-lbl">Prix de vente</div>'
    return pied_html.replace(ancien, nouveau)


# ─────────────────────────────────────────────────────────────────────────────
# POINT D'ENTRÉE
# ─────────────────────────────────────────────────────────────────────────────

def main():
    # ── Arguments ────────────────────────────────────────────────────────────
    script_dir = os.path.dirname(os.path.abspath(__file__))

    parser = argparse.ArgumentParser(description="Régénère index.html depuis le CSV Distrimat.")
    parser.add_argument("--csv", default=os.path.join(script_dir,
        "LISTE_Produits_pour_import_HTML___04-11-26.csv"),
        help="Chemin du fichier CSV source")
    parser.add_argument("--src", default=os.path.join(script_dir, "index.html"),
        help="Chemin du fichier HTML source (pour récupérer CSS + JS)")
    parser.add_argument("--out", default=os.path.join(script_dir, "index.html"),
        help="Chemin du fichier HTML de sortie")
    args = parser.parse_args()

    print(f"[1/5] Lecture du CSV : {args.csv}")
    lignes = lire_csv(args.csv)
    print(f"      → {len(lignes)} produits lus.")

    # ── Conversion CSV → liste de produits ───────────────────────────────────
    produits = []
    for row in lignes:
        code    = row.get(COL_CODE, "").strip()
        desig   = row.get(COL_DESIG, "").strip()
        sec_raw = row.get(COL_SECTION, "").strip()
        sf_raw  = row.get(COL_GAMME, "").strip()
        bord    = row.get(COL_BORD, "").strip()
        surface = row.get(COL_SURFACE, "").strip()
        kguv    = row.get(COL_KGUV, "").strip()
        cdtub   = row.get(COL_CDTUB, "").strip()
        cdtuv   = row.get(COL_CDTUV, "").strip()
        prix    = row.get(COL_PRIX, "").strip()

        if not code or not desig:
            continue  # Ignorer les lignes vides

        produits.append({
            "code":    code.upper(),
            "desig":   desig,
            "sec":     sec_raw,
            "sf":      sf_raw,
            "bord":    bord,
            "surface": surface,
            "kguv":    kguv,
            "cdtub":   cdtub,
            "cdtuv":   cdtuv,
            "prix":    prix,
        })

    print(f"      → {len(produits)} produits valides après nettoyage.")

    # Statistiques sur les valeurs "0"
    n_bord0    = sum(1 for p in produits if est_vide(p["bord"]))
    n_surface0 = sum(1 for p in produits if est_vide(p["surface"]))
    n_cdtub0   = sum(1 for p in produits if est_vide(p["cdtub"]))
    n_cdtuv0   = sum(1 for p in produits if est_vide(p["cdtuv"]))
    print(f"      → Champs masqués : Bord=0 ({n_bord0}), Surface=0 ({n_surface0}), "
          f"CdtUB=0 ({n_cdtub0}), CdtUV=0 ({n_cdtuv0})")

    print(f"[2/5] Extraction des blocs statiques depuis : {args.src}")
    entete, pied = extraire_blocs_html(args.src)
    # Injecter le CSS du badge défaut juste avant </style>
    css_defaut = """
/* ── Produits défectueux ── */
.defaut-badge{
  position:absolute;top:6px;left:6px;
  background:#C0392B;color:#fff;
  font-size:9px;font-weight:700;
  padding:2px 6px;border-radius:3px;
  letter-spacing:.4px;text-transform:uppercase;
  z-index:2;pointer-events:none;
}
.card--defaut{border-color:#C0392B !important;}
"""
    entete = entete.replace("</style>", css_defaut + "</style>", 1)
    print(f"      → En-tête : {len(entete):,} octets | Pied : {len(pied):,} octets")

    print(f"[3/5] Génération des cartes produits…")
    sections_uniques = list(OrderedDict.fromkeys(p["sec"] for p in produits))
    corps = generer_corps(produits)
    n_defaut = sum(1 for p in produits if p["code"].upper().endswith("D") and len(p["code"]) > 1)
    print(f"      → {len(sections_uniques)} sections : {sections_uniques}")
    print(f"      → {n_defaut} produits avec défaut (code finissant par D)")

    print(f"[4/5] Mise à jour du panneau admin et de la lightbox…")
    pied = mettre_a_jour_admin(pied, sections_uniques)
    pied = mettre_a_jour_js(pied, len(produits))
    pied = mettre_a_jour_label_lightbox(pied)

    print(f"[5/5] Écriture du fichier : {args.out}")
    contenu_final = entete + corps + pied
    with open(args.out, "w", encoding="utf-8") as f:
        f.write(contenu_final)

    taille_ko = os.path.getsize(args.out) // 1024
    print(f"\n✅  Catalogue régénéré avec succès !")
    print(f"    Fichier : {args.out}")
    print(f"    Taille  : {taille_ko} Ko")
    print(f"    Produits: {len(produits)} références dans {len(sections_uniques)} sections")
    print(f"\n    Pour mettre en ligne, remplace index.html sur GitHub Pages.")


if __name__ == "__main__":
    main()
