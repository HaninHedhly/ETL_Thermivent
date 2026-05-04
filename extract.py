"""
=============================================================================
SCRIPT 1 : EXTRACTION — Microsoft Access → CSV bruts
=============================================================================
"""

import os, logging
import pandas as pd
import pyodbc
from dotenv import load_dotenv

load_dotenv()

ACCESS_PASSWORD = os.getenv("ACCESS_PASSWORD")

ACCESS_FILES = {
    "thermivent": os.getenv("THERMIVENT_PATH"),
    "commune": os.getenv("COMMUNE_PATH")
}

TABLES_A_EXTRAIRE = {
    "thermivent": [
        "Articles", "Familles", "Modes payement", "Mouvements",
        "Mouvements lignes", "Ordres", "Ordres commandes",
        "Ordres lignes", "Règlements", "Règlements frn", "Sous-familles",
    ],
    "commune": [
        "Activités clients", "Clients", "Familles clients",
        "Familles fournisseurs", "Fournisseurs", "Régions clients",
    ],
}

OUTPUT_DIR = "raw_data"

os.makedirs("logs", exist_ok=True)
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
    handlers=[
        logging.StreamHandler(),
        logging.FileHandler("logs/01_extract.log", encoding="utf-8"),
    ],
)
log = logging.getLogger(__name__)


def connexion_access(chemin):
    conn_str = (
        r"Driver={Microsoft Access Driver (*.mdb, *.accdb)};"
        f"DBQ={chemin};PWD={ACCESS_PASSWORD};"
    )
    return pyodbc.connect(conn_str)


def lire_table(chemin, nom_table):
    conn = connexion_access(chemin)
    try:
        cursor = conn.cursor()
        cursor.execute(f"SELECT * FROM [{nom_table}]")
        colonnes = [col[0] for col in cursor.description]
        lignes   = cursor.fetchall()
        df = pd.DataFrame.from_records(lignes, columns=colonnes)
        log.info(f"     [{nom_table}] — {len(df)} lignes, {len(df.columns)} colonnes")
        return df
    except Exception as e:
        log.error(f"    ✘ Erreur lecture [{nom_table}] : {e}")
        raise
    finally:
        conn.close()


def nom_fichier_safe(nom_table):
    return nom_table.replace(" ", "").replace("-", "")


def sauvegarder_csv(df, alias, nom_table):
    os.makedirs(OUTPUT_DIR, exist_ok=True)
    chemin = os.path.join(OUTPUT_DIR, f"{alias}__{nom_fichier_safe(nom_table)}.csv")
    df.to_csv(chemin, index=False, encoding="utf-8-sig")
    log.info(f"     → {chemin}")
    return chemin


def main():
    log.info("=" * 65)
    log.info("  EXTRACTION — THERMIVENT + COMMUNE → CSV")
    log.info("=" * 65)

    rapport = []

    for alias, chemin in ACCESS_FILES.items():
        log.info(f"\n Fichier : {alias}  ({chemin})")
        if not os.path.exists(chemin):
            log.error(f"  ✘ Fichier introuvable : {chemin}")
            continue

        for nom_table in TABLES_A_EXTRAIRE[alias]:
            log.info(f"  → Extraction : [{nom_table}]")
            try:
                df = lire_table(chemin, nom_table)
                chemin_csv = sauvegarder_csv(df, alias, nom_table)
                rapport.append({"fichier": alias, "table": nom_table,
                                 "lignes": len(df), "statut": "OK"})
            except Exception as e:
                rapport.append({"fichier": alias, "table": nom_table,
                                 "lignes": 0, "statut": f"ERREUR: {e}"})

    log.info("\n" + "=" * 65)
    log.info("  RÉSUMÉ EXTRACTION")
    log.info("=" * 65)
    ok = sum(1 for r in rapport if r["statut"] == "OK")
    for r in rapport:
        icon = "" if r["statut"] == "OK" else "✘"
        log.info(f"  {icon} {r['fichier']}/{r['table']} — {r['lignes']} lignes — {r['statut']}")
    log.info(f"\n  {ok}/{len(rapport)} tables extraites avec succès")
    log.info("  EXTRACTION TERMINÉE\n")


if __name__ == "__main__":   
    main()