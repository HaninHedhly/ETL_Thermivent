"""
=============================================================================
SCRIPT 2 : TRANSFORMATION — CSV bruts → CSV propres
Version Finale Corrigée — 17 tables
Noms de fichiers parfaitement alignés avec le script d'extraction
=============================================================================
"""

import os
import logging
import pandas as pd
import numpy as np

INPUT_DIR  = "raw_data"
OUTPUT_DIR = "clean_data"

os.makedirs("logs", exist_ok=True)
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
    handlers=[
        logging.StreamHandler(),
        logging.FileHandler("logs/02_transform.log", encoding="utf-8"),
    ],
)
log = logging.getLogger(__name__)

# ══════════════════════════════════════════════════════════════════════════════
# RÈGLES DE TRANSFORMATION — 17 TABLES
# Clés EXACTEMENT identiques aux noms de fichiers générés par 01_extract.py
# ══════════════════════════════════════════════════════════════════════════════

REGLES = {
    # ==================== THERMIVENT ====================
    "thermivent__Articles": {
        "garder": ["Code article", "Désignation", "Code famille", "Code sous-famille", "Unité", "Emplacement", "Stock Min", "Prix vente HT", "Prix de revient", "Prix standard", "Prix MP", "Achat", "Vente", "Stock", "Fabrication", "Consommation", "Type gamme", "Code fournisseur"],
        "renommer": {
            "Code article": "code_article", "Désignation": "designation", "Code famille": "code_famille",
            "Code sous-famille": "code_sous_famille", "Unité": "unite", "Emplacement": "emplacement",
            "Stock Min": "stock_min", "Prix vente HT": "prix_vente_ht", "Prix de revient": "prix_revient",
            "Prix standard": "prix_standard", "Prix MP": "prix_mp", "Achat": "achat", "Vente": "vente",
            "Stock": "stock", "Fabrication": "fabrication", "Consommation": "consommation",
            "Type gamme": "type_gamme", "Code fournisseur": "code_frn",
        },
        "types": {
            "code_article": "str", "designation": "str", "code_famille": "str", "code_sous_famille": "str",
            "unite": "str", "emplacement": "str", "stock_min": "float", "prix_vente_ht": "float",
            "prix_revient": "float", "prix_standard": "float", "prix_mp": "float",
            "achat": "bool", "vente": "bool", "stock": "bool", "fabrication": "bool", "consommation": "bool",
            "type_gamme": "str", "code_frn": "str",
        },
        "nulles": {"stock_min": 0.0, "prix_vente_ht": 0.0, "prix_revient": 0.0, "prix_standard": 0.0, "prix_mp": 0.0},
        "cle_dedup": ["code_article"],
    },

    "thermivent__Familles": {
        "garder": ["NUM", "Famille", "NS"],
        "renommer": {"NUM": "code_famille", "Famille": "famille", "NS": "ns"},
        "types": {"code_famille": "str", "famille": "str", "ns": "str"},
        "cle_dedup": ["code_famille"],
    },

    "thermivent__Modespayement": {
        "garder": ["N°", "Mode payement", "Type Mouvement", "Taux RS", "RS", "RAchat", "FClient", "RVente"],
        "renommer": {
            "N°": "id_mode_payement", "Mode payement": "mode_payement", "Type Mouvement": "type_mouvement",
            "Taux RS": "taux_rs", "RS": "rs", "RAchat": "rachat", "FClient": "fclient", "RVente": "rvente",
        },
        "types": {"id_mode_payement": "int", "mode_payement": "str", "type_mouvement": "str", "taux_rs": "float",
                  "rs": "bool", "rachat": "bool", "fclient": "bool", "rvente": "bool"},
        "nulles": {"taux_rs": 0.0},
        "cle_dedup": ["id_mode_payement"],
    },

    "thermivent__Mouvements": {
        "garder": ["Numéro", "Date M", "Code client", "Code fournisseur", "TMouvement", "Code article OF", "TCommande", "Facturable", "Cloturé", "NDépôt", "Numéro Fac", "Numéro Liv", "Numéro Avo", "Numéro Faf", "Numéro Réc", "Numéro Avf", "Numéro Fab", "Numéro Pro", "Numéro Con", "Numéro Ent", "Numéro Sor", "Numéro Inv"],
        "renommer": {
            "Numéro": "id_mouvement", "Date M": "date_mouvement", "Code client": "code_client",
            "Code fournisseur": "code_fournisseur", "TMouvement": "type_mouvement", "Code article OF": "code_article_of",
            "TCommande": "type_commande", "Facturable": "facturable", "Cloturé": "cloture", "NDépôt": "n_depot",
            "Numéro Fac": "num_fac", "Numéro Liv": "num_liv", "Numéro Avo": "num_avo", "Numéro Faf": "num_faf",
            "Numéro Réc": "num_rec", "Numéro Avf": "num_avf", "Numéro Fab": "num_fab", "Numéro Pro": "num_pro",
            "Numéro Con": "num_con", "Numéro Ent": "num_ent", "Numéro Sor": "num_sor", "Numéro Inv": "num_inv",
        },
        "types": {
            "id_mouvement": "int", "date_mouvement": "date", "code_client": "str", "code_fournisseur": "str",
            "type_mouvement": "str", "code_article_of": "str", "type_commande": "str", "facturable": "bool",
            "cloture": "bool", "n_depot": "int", "num_fac": "int", "num_liv": "int", "num_avo": "int",
            "num_faf": "int", "num_rec": "int", "num_avf": "int", "num_fab": "int", "num_pro": "int",
            "num_con": "int", "num_ent": "int", "num_sor": "int", "num_inv": "int",
        },
        "nulles": {"code_client": None, "code_fournisseur": None},
        "cle_dedup": ["id_mouvement"],
    },

    "thermivent__Mouvementslignes": {
        "garder": ["N°", "Numéro", "Code article", "Quantité Liv", "Quantité Fac", "Quantité Fab", "Prix Un", "Remise", "Lot", "Numéro BL", "Taux TVA", "Quantité Pro", "Quantité Faf"],
        "renommer": {
            "N°": "id_mouvement_ligne", "Numéro": "id_mouvement", "Code article": "code_article",
            "Quantité Liv": "qte_liv", "Quantité Fac": "qte_fac", "Quantité Fab": "qte_fab",
            "Prix Un": "prix_un", "Remise": "remise", "Lot": "lot", "Numéro BL": "num_bl",
            "Taux TVA": "taux_tva", "Quantité Pro": "qte_pro", "Quantité Faf": "qte_faf",
        },
        "types": {
            "id_mouvement_ligne": "int", "id_mouvement": "int", "code_article": "str",
            "qte_liv": "float", "qte_fac": "float", "qte_fab": "float", "prix_un": "float",
            "remise": "float", "lot": "str", "num_bl": "int", "taux_tva": "float",
            "qte_pro": "float", "qte_faf": "float",
        },
        "nulles": {"qte_liv": 0.0, "qte_fac": 0.0, "qte_fab": 0.0, "qte_pro": 0.0, "qte_faf": 0.0, "remise": 0.0, "taux_tva": 0.0},
        "cle_dedup": ["id_mouvement_ligne"],
    },

    "thermivent__Ordres": {
        "garder": ["Numéro", "Date début", "Date fin", "Cloturé", "Code client", "Observation"],
        "renommer": {"Numéro": "id_ordres", "Date début": "date_debut", "Date fin": "date_fin", "Cloturé": "cloture", "Code client": "code_client", "Observation": "observation"},
        "types": {"id_ordres": "int", "date_debut": "date", "date_fin": "date", "cloture": "bool", "code_client": "str", "observation": "str"},
        "nulles": {"observation": ""},
        "cle_dedup": ["id_ordres"],
    },

    "thermivent__Ordrescommandes": {
        "garder": ["N°", "Numéro", "Numéro Cde", "Date Cde", "Type Cde", "Code client"],
        "renommer": {"N°": "id_ordre_cde", "Numéro": "id_ordres", "Numéro Cde": "id_cde", "Date Cde": "date_cde", "Type Cde": "type_cde", "Code client": "code_client"},
        "types": {"id_ordre_cde": "int", "id_ordres": "int", "id_cde": "int", "date_cde": "date", "type_cde": "str", "code_client": "str"},
        "cle_dedup": ["id_cde"],
    },

    "thermivent__Ordreslignes": {
        "garder": ["N°", "Numéro", "Code article", "Quantité", "Prix Un"],
        "renommer": {"N°": "id_ordre_ligne", "Numéro": "id_ordres", "Code article": "code_article", "Quantité": "qte", "Prix Un": "prix_un"},
        "types": {"id_ordre_ligne": "int", "id_ordres": "int", "code_article": "str", "qte": "float", "prix_un": "float"},
        "nulles": {"qte": 0.0, "prix_un": 0.0},
        "cle_dedup": ["id_ordre_ligne"],
    },

    "thermivent__Règlements": {
        "garder": ["N°", "Code Client", "Date R", "Montant", "Mode payement", "Echéance", "Date facture"],
        "renommer": {"N°": "id_reglement_clt", "Code Client": "code_client", "Date R": "date_r", "Montant": "montant", "Mode payement": "mode_payement", "Echéance": "echeance", "Date facture": "date_facture"},
        "types": {"id_reglement_clt": "int", "code_client": "str", "date_r": "date", "montant": "float", "mode_payement": "str", "echeance": "date", "date_facture": "date"},
        "nulles": {"montant": 0.0},
        "cle_dedup": ["id_reglement_clt"],
    },

    "thermivent__Règlementsfrn": {
        "garder": ["N°", "Code fournisseur", "Date R", "Montant", "Mode payement", "Echéance", "Montant brut", "Taux retenue"],
        "renommer": {"N°": "id_reglement_frn", "Code fournisseur": "code_frn", "Date R": "date_r", "Montant": "montant", "Mode payement": "mode_payement", "Echéance": "echeance", "Montant brut": "montant_brut", "Taux retenue": "taux_retenue"},
        "types": {"id_reglement_frn": "int", "code_frn": "str", "date_r": "date", "montant": "float", "mode_payement": "str", "echeance": "date", "montant_brut": "float", "taux_retenue": "float"},
        "nulles": {"montant": 0.0, "montant_brut": 0.0, "taux_retenue": 0.0},
        "cle_dedup": ["id_reglement_frn"],
    },

    "thermivent__Sousfamilles": {
        "garder": ["N°", "Sous-famille"],
        "renommer": {"N°": "code_sous_famille", "Sous-famille": "sous_famille"},
        "types": {"code_sous_famille": "str", "sous_famille": "str"},
        "cle_dedup": ["code_sous_famille"],
    },

    # ==================== COMMUNE ====================
    "commune__Activitésclients": {
        "garder": ["N°", "Activité"],
        "renommer": {"N°": "code_activite", "Activité": "activite"},
        "types": {"code_activite": "str", "activite": "str"},
        "cle_dedup": ["code_activite"],
    },

    "commune__Clients": {
        "garder": [
            "Code client", "Nom", "Ville", "Pays", "Remise client",
            "Payement client", "Echéance client", "Régime TVA client",
            "Plafond crédit", "Activité", "Famille", "Région",
            "Date création", "Actif", "Solde initial", "Factures HT",
            "Factures Taxes", "Règlements", "Classe ABC",
        ],
        "renommer": {
            "Code client": "code_client", "Nom": "nom", "Ville": "ville", "Pays": "pays",
            "Remise client": "remise_client", "Payement client": "payement_client",
            "Echéance client": "echeance_client", "Régime TVA client": "regime_tva",
            "Plafond crédit": "plafond_credit", "Activité": "code_activite",
            "Famille": "code_famille_clt", "Région": "code_region_clt",
            "Date création": "date_creation", "Actif": "actif",
            "Solde initial": "solde_init", "Factures HT": "facture_ht",
            "Factures Taxes": "facture_tax", "Règlements": "reglement",
            "Classe ABC": "classe_abc",
        },
        "types": {
            "code_client": "str", "nom": "str", "ville": "str", "pays": "str",
            "remise_client": "float", "payement_client": "str", "echeance_client": "int",
            "regime_tva": "str", "plafond_credit": "float", "code_activite": "str",
            "code_famille_clt": "str", "code_region_clt": "str", "date_creation": "date",
            "actif": "bool", "solde_init": "float", "facture_ht": "float",
            "facture_tax": "float", "reglement": "float", "classe_abc": "str",
        },
        "nulles": {"remise_client": 0.0, "plafond_credit": 0.0, "solde_init": 0.0,
                   "facture_ht": 0.0, "facture_tax": 0.0, "reglement": 0.0},
        "cle_dedup": ["code_client"],
    },

    "commune__Famillesclients": {
        "garder": ["N°", "Famille"],
        "renommer": {"N°": "code_famille_clt", "Famille": "famille"},
        "types": {"code_famille_clt": "str", "famille": "str"},
        "cle_dedup": ["code_famille_clt"],
    },

    "commune__Famillesfournisseurs": {
        "garder": ["N°", "Famille"],
        "renommer": {"N°": "code_famille_frn", "Famille": "famille"},
        "types": {"code_famille_frn": "str", "famille": "str"},
        "cle_dedup": ["code_famille_frn"],
    },

    "commune__Fournisseurs": {
        "garder": ["Code fournisseur", "Nom", "Produits", "Pays", "Famille"],
        "renommer": {
            "Code fournisseur": "code_frn", "Nom": "nom", "Produits": "produits",
            "Pays": "pays", "Famille": "code_famille_frn",
        },
        "types": {"code_frn": "str", "nom": "str", "produits": "str", "pays": "str", "code_famille_frn": "str"},
        "cle_dedup": ["code_frn"],
    },

    "commune__Régionsclients": {
        "garder": ["N°", "Région"],
        "renommer": {"N°": "code_region", "Région": "region"},
        "types": {"code_region": "str", "region": "str"},
        "cle_dedup": ["code_region"],
    },
}

# ══════════════════════════════════════════════════════════════════════════════
# FONCTIONS
# ══════════════════════════════════════════════════════════════════════════════

def selectionner(df, regles, nom):
    garder = regles.get("garder", [])
    if not garder:
        return df.copy()
    
    presentes = [c for c in garder if c in df.columns]
    manquantes = [c for c in garder if c not in df.columns]
    
    if manquantes:
        log.warning(f"     Colonnes manquantes dans [{nom}] : {manquantes}")
    
    return df[presentes].copy()

def renommer(df, regles):
    mapping = {k: v for k, v in regles.get("renommer", {}).items() if k in df.columns}
    return df.rename(columns=mapping)

def strip_strings(df):
    for col in df.select_dtypes(include="object").columns:
        df[col] = df[col].astype(str).str.strip().replace({"nan": np.nan, "None": np.nan, "": np.nan})
    return df

def convertir_types(df, regles, nom):
    for col, t in regles.get("types", {}).items():
        if col not in df.columns:
            continue
        try:
            if t == "int":
                df[col] = pd.to_numeric(df[col], errors="coerce").astype("Int64")
            elif t == "float":
                df[col] = pd.to_numeric(df[col], errors="coerce")
            elif t == "str":
                df[col] = df[col].astype(str).replace({"nan": np.nan, "None": np.nan})
            elif t == "date":
                df[col] = pd.to_datetime(df[col], errors="coerce", dayfirst=True)
            elif t == "bool":
                df[col] = df[col].map(
                    lambda x: True if str(x).strip().lower() in ("1", "-1", "true", "oui", "yes", "o")
                    else False if str(x).strip().lower() in ("0", "false", "non", "no", "n") else np.nan
                )
        except Exception as e:
            log.warning(f"     [{nom}] conversion [{col} → {t}] échouée : {e}")
    return df

def remplir_nulles(df, regles):
    for col, val in regles.get("nulles", {}).items():
        if col in df.columns:
            nb = df[col].isna().sum()
            if nb > 0:
                df[col] = df[col].fillna(val)
                log.info(f"    → [{col}] {nb} valeur(s) nulle(s) remplacée(s) par {repr(val)}")
    return df

def deduplication(df, regles, nom):
    cles = regles.get("cle_dedup")
    avant = len(df)
    cles_valides = [c for c in (cles or []) if c in df.columns]
    df = df.drop_duplicates(subset=cles_valides if cles_valides else None, keep="first")
    if (sup := avant - len(df)) > 0:
        log.warning(f"     [{nom}] {sup} doublon(s) supprimé(s)")
    return df

def rapport_qualite(df, nom):
    nulls = df.isnull().sum()
    nulls = nulls[nulls > 0]
    log.info(f"     {len(df)} lignes | {len(df.columns)} colonnes")
    if len(nulls) > 0:
        log.warning(f"     Valeurs nulles restantes :\n{nulls.to_string()}")
    else:
        log.info("     Aucune valeur nulle restante")

def get_regles(nom_cle):
    """Recherche exacte puis insensible à la casse pour plus de robustesse"""
    if nom_cle in REGLES:
        return REGLES[nom_cle]
    for key in REGLES:
        if key.lower() == nom_cle.lower():
            return REGLES[key]
    return None

def transformer(df, nom_cle):
    regles = get_regles(nom_cle)
    if regles is None:
        log.warning(f"   Aucune règle définie pour [{nom_cle}] — table ignorée")
        return None

    log.info(f"\n   Transformation : [{nom_cle}]")
    df = selectionner(df, regles, nom_cle)
    df = renommer(df, regles)
    df = strip_strings(df)
    df = convertir_types(df, regles, nom_cle)
    df = remplir_nulles(df, regles)
    df = deduplication(df, regles, nom_cle)
    rapport_qualite(df, nom_cle)
    return df

def sauvegarder(df, nom_cle):
    os.makedirs(OUTPUT_DIR, exist_ok=True)
    chemin = os.path.join(OUTPUT_DIR, f"{nom_cle}.csv")
    df.to_csv(chemin, index=False, encoding="utf-8-sig")
    log.info(f"     → {chemin}")

# ══════════════════════════════════════════════════════════════════════════════
# MAIN
# ══════════════════════════════════════════════════════════════════════════════

def main():
    log.info("=" * 65)
    log.info("  TRANSFORMATION — THERMIVENT + COMMUNE (17 tables)")
    log.info("  Noms parfaitement alignés avec le script d'extraction")
    log.info("=" * 65)

    if not os.path.exists(INPUT_DIR):
        log.error(f"Dossier '{INPUT_DIR}' introuvable. Veuillez exécuter d'abord le script d'extraction.")
        return

    fichiers = sorted([f for f in os.listdir(INPUT_DIR) if f.endswith(".csv")])
    if not fichiers:
        log.error("Aucun fichier CSV trouvé dans raw_data/")
        return

    ok = erreur = ignore = 0

    for fichier in fichiers:
        nom_cle = fichier.replace(".csv", "")
        chemin = os.path.join(INPUT_DIR, fichier)
        try:
            df_brut = pd.read_csv(chemin, encoding="utf-8-sig", low_memory=False)
            df_propre = transformer(df_brut, nom_cle)
            if df_propre is None:
                ignore += 1
                continue
            sauvegarder(df_propre, nom_cle)
            ok += 1
        except Exception as e:
            log.error(f"  ✘ Erreur sur [{nom_cle}] : {e}")
            erreur += 1

    log.info("\n" + "=" * 65)
    log.info(f"  TRANSFORMATION TERMINÉE — {ok} OK | {erreur} erreur(s) | {ignore} ignoré(s)")
    log.info("=" * 65 + "\n")


if __name__ == "__main__":
    main()