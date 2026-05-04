"""
=============================================================================
SCRIPT 3 : CHARGEMENT — CSV propres → PostgreSQL
=============================================================================
Version finale - Noms alignés avec transform.py
Ordre respectant les clés étrangères + UPSERT
=============================================================================
"""

import os
import logging
import pandas as pd
from sqlalchemy import create_engine, text
from sqlalchemy.exc import SQLAlchemyError
from dotenv import load_dotenv

load_dotenv()
# ──────────────────────────────────────────────────────────────────────────────
# CONFIGURATION PostgreSQL
# ──────────────────────────────────────────────────────────────────────────────
PG_CONFIG = {
    "host": os.getenv("DB_HOST"),
    "port": int(os.getenv("DB_PORT")),
    "database": os.getenv("DB_NAME"),
    "user": os.getenv("DB_USER"),
    "password": os.getenv("DB_PASSWORD"),
    "schema": os.getenv("DB_SCHEMA")
}

INPUT_DIR = "clean_data"

# Ordre crucial : tables référencées en PREMIER (respect des FK)
# Ordre crucial : tables référencées en PREMIER (respect des clés étrangères)
# Ordre crucial : tables référencées en PREMIER (respect des clés étrangères)
TABLES_CIBLES = [
    # ── Tables de référence (pas de FK) ─────────────────────────────────────
    {"csv": "commune__Régionsclients",        "table_pg": "region_clients",        "cle": ["code_region"]},
    {"csv": "commune__Activitésclients",      "table_pg": "activites_clients",     "cle": ["code_activite"]},
    {"csv": "commune__Famillesclients",       "table_pg": "familles_clients",      "cle": ["code_famille_clt"]},
    {"csv": "commune__Famillesfournisseurs",  "table_pg": "familles_fournisseurs", "cle": ["code_famille_frn"]},

    {"csv": "thermivent__Familles",           "table_pg": "famille_articles",      "cle": ["code_famille"]},
    {"csv": "thermivent__Sousfamilles",       "table_pg": "sous_famille",          "cle": ["code_sous_famille"]},
    {"csv": "thermivent__Modespayement",      "table_pg": "mode_payement",         "cle": ["id_mode_payement"]},

    # ── Tables principales (avec FK) ────────────────────────────────────────
    {"csv": "commune__Clients",               "table_pg": "clients",               "cle": ["code_client"]},
    {"csv": "commune__Fournisseurs",          "table_pg": "fournisseurs",          "cle": ["code_frn"]},
    {"csv": "thermivent__Articles",           "table_pg": "articles",              "cle": ["code_article"]},

    # ── Mouvements ───────────────────────────────────────────────────────────
    {"csv": "thermivent__Mouvements",         "table_pg": "mouvement",             "cle": ["id_mouvement"]},
    {"csv": "thermivent__Mouvementslignes",   "table_pg": "mouvement_ligne",       "cle": ["id_mouvement_ligne"]},

    # ── Ordres ───────────────────────────────────────────────────────────────
    {"csv": "thermivent__Ordres",             "table_pg": "ordres",                "cle": ["id_ordres"]},
    {"csv": "thermivent__Ordreslignes",       "table_pg": "ordres_ligne",          "cle": ["id_ordre_ligne"]},
    {"csv": "thermivent__Ordrescommandes",    "table_pg": "ordres_commandes",      "cle": ["id_cde"]},

    # ── Règlements ───────────────────────────────────────────────────────────
    {"csv": "thermivent__Règlements",         "table_pg": "reglement_client",      "cle": ["id_reglement_clt"]},
    {"csv": "thermivent__Règlementsfrn",      "table_pg": "reglement_fournisseur", "cle": ["id_reglement_frn"]},
]

# ──────────────────────────────────────────────────────────────────────────────
# LOGGING
# ──────────────────────────────────────────────────────────────────────────────
os.makedirs("logs", exist_ok=True)
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
    handlers=[
        logging.StreamHandler(),
        logging.FileHandler("logs/03_load.log", encoding="utf-8"),
    ],
)
log = logging.getLogger(__name__)

# ──────────────────────────────────────────────────────────────────────────────
# Mapping des types pandas → PostgreSQL
# ──────────────────────────────────────────────────────────────────────────────
DTYPE_MAP = {
    "int64":          "BIGINT",
    "Int64":          "BIGINT",
    "float64":        "DOUBLE PRECISION",
    "object":         "TEXT",
    "bool":           "BOOLEAN",
    "boolean":        "BOOLEAN",
    "datetime64[ns]": "TIMESTAMP",
}

def pg_type(dtype):
    s = str(dtype)
    for k, v in DTYPE_MAP.items():
        if k in s:
            return v
    return "TEXT"

# ──────────────────────────────────────────────────────────────────────────────
def creer_moteur():
    url = (
        f"postgresql+psycopg2://{PG_CONFIG['user']}:{PG_CONFIG['password']}"
        f"@{PG_CONFIG['host']}:{PG_CONFIG['port']}/{PG_CONFIG['database']}"
    )
    engine = create_engine(url, echo=False)
    with engine.connect() as conn:
        conn.execute(text("SELECT 1"))
    log.info(f" Connexion PostgreSQL OK → {PG_CONFIG['database']}")
    return engine

# ──────────────────────────────────────────────────────────────────────────────
def creer_table(engine, df, schema, table, cles):
    """Crée la table avec PRIMARY KEY explicite (DROP + CREATE)."""
    cols = ",\n".join([f'    "{c}" {pg_type(df[c].dtype)}' for c in df.columns])
    pk   = ", ".join([f'"{c}"' for c in cles])

    ddl = f"""
        DROP TABLE IF EXISTS {schema}."{table}" CASCADE;
        CREATE TABLE {schema}."{table}" (
            {cols},
            PRIMARY KEY ({pk})
        );
    """

    with engine.begin() as conn:
        conn.execute(text(ddl))

    log.info(f"     Table {table} créée (PK: {pk})")

# ──────────────────────────────────────────────────────────────────────────────
def upsert(engine, df, schema, table, cles, chunksize=2000):
    """Effectue un UPSERT (ON CONFLICT DO UPDATE)."""
    cols     = list(df.columns)
    cols_sql = ", ".join([f'"{c}"' for c in cols])
    vals_sql = ", ".join([f":{c}" for c in cols])
    pk_sql   = ", ".join([f'"{c}"' for c in cles])
    upd_cols = [c for c in cols if c not in cles]

    if upd_cols:
        upd_sql = ", ".join([f'"{c}" = EXCLUDED."{c}"' for c in upd_cols])
        sql = f"""
            INSERT INTO {schema}."{table}" ({cols_sql})
            VALUES ({vals_sql})
            ON CONFLICT ({pk_sql}) DO UPDATE SET {upd_sql}
        """
    else:
        sql = f"""
            INSERT INTO {schema}."{table}" ({cols_sql})
            VALUES ({vals_sql})
            ON CONFLICT ({pk_sql}) DO NOTHING
        """

    total = 0
    with engine.begin() as conn:
        for i in range(0, len(df), chunksize):
            batch = df.iloc[i:i + chunksize]
            records = batch.where(pd.notnull(batch), None).to_dict(orient="records")
            conn.execute(text(sql), records)
            total += len(batch)

    log.info(f"     {total} lignes upsertées dans {table}")

# ──────────────────────────────────────────────────────────────────────────────
def charger(engine, cfg):
    nom_csv  = cfg["csv"]
    table_pg = cfg["table_pg"]
    cles     = cfg["cle"]
    schema   = PG_CONFIG["schema"]
    chemin   = os.path.join(INPUT_DIR, f"{nom_csv}.csv")

    if not os.path.exists(chemin):
        log.error(f"  ✘ CSV introuvable : {chemin}")
        return False

    log.info(f"\n   {nom_csv} → {schema}.{table_pg}")

    try:
        df = pd.read_csv(chemin, encoding="utf-8-sig", low_memory=False)
        df = df.where(pd.notnull(df), None)   # NaN → None pour PostgreSQL
        log.info(f"    → {len(df)} lignes lues")

        creer_table(engine, df, schema, table_pg, cles)
        upsert(engine, df, schema, table_pg, cles)

        # Vérification finale
        with engine.connect() as conn:
            nb = conn.execute(text(f'SELECT COUNT(*) FROM {schema}."{table_pg}"')).scalar()

        log.info(f"     Vérification : {nb} lignes en base")
        return True

    except SQLAlchemyError as e:
        log.error(f"    ✘ Erreur SQL [{table_pg}] : {e}")
        return False
    except Exception as e:
        log.error(f"    ✘ Erreur générale [{table_pg}] : {e}")
        return False

# ──────────────────────────────────────────────────────────────────────────────
def main():
    log.info("=" * 65)
    log.info("  CHARGEMENT → PostgreSQL")
    log.info("=" * 65)

    try:
        engine = creer_moteur()
    except Exception as e:
        log.error(f"✘ Connexion impossible : {e}")
        return

    rapport = []
    ok = erreur = 0

    for cfg in TABLES_CIBLES:
        succes = charger(engine, cfg)
        if succes:
            rapport.append({"table": cfg["table_pg"], "statut": "OK"})
            ok += 1
        else:
            rapport.append({"table": cfg["table_pg"], "statut": "ERREUR"})
            erreur += 1

    log.info("\n" + "=" * 65)
    log.info("  RÉSUMÉ CHARGEMENT")
    log.info("=" * 65)
    for r in rapport:
        icon = "" if r["statut"] == "OK" else "✘"
        log.info(f"  {icon} {r['table']:35s} | {r['statut']}")
    log.info(f"\n  Total : {ok} succès, {erreur} erreur(s)")
    log.info("  CHARGEMENT TERMINÉ\n")

    engine.dispose()


if __name__ == "__main__":
    main()