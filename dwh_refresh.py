"""
=============================================================================
SCRIPT 4 : DWH REFRESH — Création du Data Warehouse (Star Schema)
Version Finale Unifiée et Robuste — Corrigée pour colonnes existantes
=============================================================================
"""

import logging
from sqlalchemy import create_engine, text

# ==================== CONFIGURATION ====================
DB_CONFIG = "postgresql://postgres:hanin123@localhost:5432/thermivent_db"

logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(message)s")
log = logging.getLogger(__name__)


def refresh_dwh():
    engine = create_engine(DB_CONFIG)
    log.info("🚀 Début du rafraîchissement du DWH Thermivent...")

    queries = [
        "CREATE SCHEMA IF NOT EXISTS dwh;",

        # ==================== ÉTAPE 1 : DIMENSIONS ====================

        # 1. DIM_ARTICLES
        """
        DROP TABLE IF EXISTS dwh.dim_articles CASCADE;

        CREATE TABLE dwh.dim_articles AS
        SELECT 
            a.code_article::TEXT AS code_article,
            COALESCE(a.designation, 'Désignation Inconnue') AS designation,
            a.unite,
            a.emplacement,
            COALESCE(a.stock_min, 0) AS stock_min,
            a.code_frn::TEXT AS code_fournisseur,
            f.famille AS famille_nom,
            sf.sous_famille AS sous_famille_nom
        FROM public.articles a
        LEFT JOIN public.famille_articles f ON a.code_famille = f.code_famille
        LEFT JOIN public.sous_famille sf ON a.code_sous_famille = sf.code_sous_famille;

        ALTER TABLE dwh.dim_articles ADD PRIMARY KEY (code_article);

        INSERT INTO dwh.dim_articles (code_article, designation, code_fournisseur)
        VALUES ('INCONNU', 'ARTICLE INCONNU', 'INCONNU')
        ON CONFLICT (code_article) DO NOTHING;

        -- Orphelins mouvement_ligne
        INSERT INTO dwh.dim_articles (code_article, designation, code_fournisseur)
        SELECT DISTINCT TRIM(ml.code_article::TEXT), 'ARTICLE ORPHELIN (Mouvement)', 'INCONNU'
        FROM public.mouvement_ligne ml
        WHERE ml.code_article IS NOT NULL
          AND TRIM(ml.code_article::TEXT) != ''
          AND TRIM(ml.code_article::TEXT) NOT IN (SELECT code_article FROM dwh.dim_articles)
        ON CONFLICT (code_article) DO NOTHING;

        -- Orphelins ordres_ligne avec LPAD prioritaire
        INSERT INTO dwh.dim_articles (code_article, designation, code_fournisseur)
        SELECT DISTINCT TRIM(ol.code_article::TEXT), 'ARTICLE ORPHELIN (Ordres)', 'INCONNU'
        FROM public.ordres_ligne ol
        WHERE ol.code_article IS NOT NULL
          AND TRIM(ol.code_article::TEXT) != ''
          AND TRIM(ol.code_article::TEXT) NOT IN (SELECT code_article FROM dwh.dim_articles)
          AND LPAD(TRIM(ol.code_article::TEXT), 12, '0') NOT IN (SELECT code_article FROM dwh.dim_articles)
        ON CONFLICT (code_article) DO NOTHING;
        """,

        # 2. DIM_CLIENTS
        """
        DROP TABLE IF EXISTS dwh.dim_clients CASCADE;
        CREATE TABLE dwh.dim_clients AS
        SELECT c.code_client::TEXT AS code_client, c.nom, c.ville, c.pays, r.region, act.activite
        FROM public.clients c
        LEFT JOIN public.region_clients r ON c.code_region_clt = r.code_region
        LEFT JOIN public.activites_clients act ON c.code_activite = act.code_activite;
        ALTER TABLE dwh.dim_clients ADD PRIMARY KEY (code_client);
        INSERT INTO dwh.dim_clients (code_client, nom) VALUES ('INCONNU', 'CLIENT INCONNU') ON CONFLICT DO NOTHING;
        """,

        # 3. DIM_FOURNISSEURS
        """
        DROP TABLE IF EXISTS dwh.dim_fournisseurs CASCADE;
        CREATE TABLE dwh.dim_fournisseurs AS
        SELECT f.code_frn::TEXT AS code_fournisseur, f.nom, f.pays, ff.famille AS famille_fournisseur
        FROM public.fournisseurs f
        LEFT JOIN public.familles_fournisseurs ff ON f.code_famille_frn = ff.code_famille_frn;
        ALTER TABLE dwh.dim_fournisseurs ADD PRIMARY KEY (code_fournisseur);
        INSERT INTO dwh.dim_fournisseurs (code_fournisseur, nom) VALUES ('INCONNU', 'FOURNISSEUR INCONNU') ON CONFLICT DO NOTHING;
        """,

        # 4. DIM_CALENDRIER
        """
        DROP TABLE IF EXISTS dwh.dim_calendrier CASCADE;
        CREATE TABLE dwh.dim_calendrier AS
        SELECT 
            datum AS date_jour,
            EXTRACT(YEAR FROM datum)::INT AS annee,
            EXTRACT(MONTH FROM datum)::INT AS mois,
            TO_CHAR(datum, 'TMMonth') AS mois_nom,
            EXTRACT(QUARTER FROM datum)::INT AS trimestre,
            EXTRACT(ISODOW FROM datum)::INT AS jour_semaine,
            TO_CHAR(datum, 'TMDay') AS jour_nom
        FROM generate_series('2010-01-01'::DATE, '2030-12-31'::DATE, '1 day'::interval) AS datum;
        ALTER TABLE dwh.dim_calendrier ADD PRIMARY KEY (date_jour);
        """,

        # ==================== ÉTAPE 2 : TABLES DE FAITS ====================

        # 1. FACT_VENTES
        """
        DROP TABLE IF EXISTS dwh.fact_ventes CASCADE;
        CREATE TABLE dwh.fact_ventes AS
        SELECT 
            m.date_mouvement::DATE AS date_mouvement,
            COALESCE(NULLIF(TRIM(m.code_client::TEXT), ''), 'INCONNU') AS code_client,
            COALESCE(NULLIF(TRIM(ml.code_article::TEXT), ''), 'INCONNU') AS code_article,
            COALESCE(ml.qte_fac, 0)::NUMERIC AS qte_vendu,
            ROUND(
                (COALESCE(ml.qte_fac, 0) * COALESCE(NULLIF(ml.prix_un, 'NaN'::numeric), 0)
                * (1 - COALESCE(ml.remise, 0)/100))::NUMERIC,
                2
            )::DECIMAL(18,2) AS montant_ht_net
        FROM public.mouvement m 
        JOIN public.mouvement_ligne ml ON m.id_mouvement = ml.id_mouvement
        WHERE COALESCE(m.code_client::TEXT, '') NOT IN ('', 'NaN', 'nan')
          AND COALESCE(ml.qte_fac, 0) > 0
          AND m.date_mouvement IS NOT NULL
          AND m.date_mouvement::TEXT NOT IN ('NaN', 'nan', '')
          AND m.date_mouvement::TEXT ~ '^[0-9]{4}-[0-9]{2}-[0-9]{2}';

        ALTER TABLE dwh.fact_ventes ADD COLUMN id_vente SERIAL PRIMARY KEY;
        """,

        # 2. FACT_ACHATS
        """
        DROP TABLE IF EXISTS dwh.fact_achats CASCADE;
        CREATE TABLE dwh.fact_achats AS
        SELECT 
            m.date_mouvement::DATE AS date_mouvement,
            COALESCE(NULLIF(TRIM(m.code_fournisseur::TEXT), ''), 'INCONNU') AS code_fournisseur,
            COALESCE(NULLIF(TRIM(ml.code_article::TEXT), ''), 'INCONNU') AS code_article,
            COALESCE(ml.qte_faf, 0)::NUMERIC AS qte_achetee,
            ROUND(
                (COALESCE(ml.qte_faf, 0) * COALESCE(NULLIF(ml.prix_un, 'NaN'::numeric), 0)
                * (1 - COALESCE(ml.remise, 0)/100))::NUMERIC,
                2
            )::DECIMAL(18,2) AS montant_achat_ht
        FROM public.mouvement m 
        JOIN public.mouvement_ligne ml ON m.id_mouvement = ml.id_mouvement
        WHERE COALESCE(m.code_fournisseur::TEXT, '') NOT IN ('', 'NaN', 'nan')
          AND COALESCE(ml.qte_faf, 0) > 0
          AND m.date_mouvement IS NOT NULL
          AND m.date_mouvement::TEXT NOT IN ('NaN', 'nan', '')
          AND m.date_mouvement::TEXT ~ '^[0-9]{4}-[0-9]{2}-[0-9]{2}';

        ALTER TABLE dwh.fact_achats ADD COLUMN id_achat SERIAL PRIMARY KEY;
        """,

        # 3. FACT_PRODUCTION
        """
        DROP TABLE IF EXISTS dwh.fact_production CASCADE;
        CREATE TABLE dwh.fact_production AS
        SELECT 
            m.date_mouvement::DATE AS date_mouvement,
            COALESCE(NULLIF(TRIM(ml.code_article::TEXT), ''), 'INCONNU') AS code_article,
            CASE 
                WHEN m.type_mouvement IS NULL OR m.type_mouvement IN ('NaN', 'nan', '') 
                    THEN 'Production Réelle'
                ELSE m.type_mouvement
            END AS type_mouvement,
            COALESCE(ml.qte_fab, 0)::NUMERIC AS qte_produite,
            COALESCE(
                NULLIF(ml.prix_un, 'NaN'::numeric),
                NULLIF(ml.prix_un, 0),
                (SELECT a.prix_revient FROM public.articles a 
                 WHERE a.code_article::TEXT = ml.code_article::TEXT LIMIT 1),
                (SELECT a.prix_standard FROM public.articles a 
                 WHERE a.code_article::TEXT = ml.code_article::TEXT LIMIT 1),
                0
            )::NUMERIC AS cout_unitaire
        FROM public.mouvement_ligne ml
        JOIN public.mouvement m ON ml.id_mouvement = m.id_mouvement
        WHERE COALESCE(ml.qte_fab, 0) > 0
          AND m.date_mouvement IS NOT NULL
          AND m.date_mouvement::TEXT NOT IN ('NaN', 'nan', '')
          AND m.date_mouvement::TEXT ~ '^[0-9]{4}-[0-9]{2}-[0-9]{2}';

        ALTER TABLE dwh.fact_production ADD COLUMN id_production SERIAL PRIMARY KEY;
        """,

        # 4. FACT_ORDRES
        """
        DROP TABLE IF EXISTS dwh.fact_ordres CASCADE;
        CREATE TABLE dwh.fact_ordres AS
        SELECT 
            o.id_ordres,
            oc.id_ordre_cde,
            o.date_debut::DATE AS date_debut,
            o.date_fin::DATE AS date_fin,
            CASE 
                WHEN LPAD(TRIM(ol.code_article::TEXT), 12, '0') IN (SELECT code_article FROM dwh.dim_articles)
                    THEN LPAD(TRIM(ol.code_article::TEXT), 12, '0')
                WHEN TRIM(ol.code_article::TEXT) IN (SELECT code_article FROM dwh.dim_articles)
                    THEN TRIM(ol.code_article::TEXT)
                ELSE 'INCONNU'
            END AS code_article,
            SUM(COALESCE(ol.qte, 0))::NUMERIC AS qte_prevue,
            MAX(COALESCE(ol.prix_un, 0))::NUMERIC AS prix_unitaire
        FROM public.ordres o
        JOIN public.ordres_ligne ol ON o.id_ordres = ol.id_ordres
        LEFT JOIN public.ordres_commandes oc ON o.id_ordres = oc.id_ordres
        WHERE ol.code_article IS NOT NULL
          AND o.date_debut IS NOT NULL
          AND o.date_debut::TEXT NOT IN ('NaN', 'nan', '')
          AND o.date_debut::TEXT ~ '^[0-9]{4}-[0-9]{2}-[0-9]{2}'
        GROUP BY o.id_ordres, oc.id_ordre_cde, o.date_debut, o.date_fin, ol.code_article;

        ALTER TABLE dwh.fact_ordres ADD COLUMN id_fact_ordre SERIAL PRIMARY KEY;
        """,

        # 5. FACT_STOCK_MOUVEMENTS (version simplifiée et sécurisée)
        """
        DROP TABLE IF EXISTS dwh.fact_stock_mouvements CASCADE;
        CREATE TABLE dwh.fact_stock_mouvements AS
        SELECT 
            m.date_mouvement::DATE AS date_mouvement,
            COALESCE(NULLIF(TRIM(ml.code_article::TEXT), ''), 'INCONNU') AS code_article,
            m.type_mouvement,
            COALESCE(ml.qte_liv, 0) + COALESCE(ml.qte_fab, 0) + COALESCE(ml.qte_pro, 0) AS quantite
        FROM public.mouvement m
        JOIN public.mouvement_ligne ml ON m.id_mouvement = ml.id_mouvement
        WHERE (COALESCE(ml.qte_liv, 0) + COALESCE(ml.qte_fab, 0) + COALESCE(ml.qte_pro, 0)) != 0
          AND m.date_mouvement IS NOT NULL
          AND m.date_mouvement::TEXT NOT IN ('NaN', 'nan', '')
          AND m.date_mouvement::TEXT ~ '^[0-9]{4}-[0-9]{2}-[0-9]{2}'
          AND m.type_mouvement IS NOT NULL;

        DELETE FROM dwh.fact_stock_mouvements WHERE quantite = 0;
        """,

        # 6. FACT_STOCKS (cumul correct)
        """
        DROP TABLE IF EXISTS dwh.fact_stocks CASCADE;
        CREATE TABLE dwh.fact_stocks AS
        WITH mouvements_signes AS (
            SELECT 
                date_mouvement,
                code_article,
                quantite AS qte_signee   -- signe positif par défaut (à affiner plus tard si besoin)
            FROM dwh.fact_stock_mouvements
            WHERE date_mouvement >= '2019-01-01'
        ),
        cumul AS (
            SELECT 
                date_mouvement AS date_jour,
                code_article,
                SUM(qte_signee) OVER (
                    PARTITION BY code_article
                    ORDER BY date_mouvement
                    ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW
                ) AS stock_physique
            FROM mouvements_signes
        )
        SELECT date_jour, code_article, MAX(stock_physique) AS stock_physique
        FROM cumul
        GROUP BY date_jour, code_article;

        ALTER TABLE dwh.fact_stocks ADD PRIMARY KEY (date_jour, code_article);
        """,

        # ==================== ÉTAPE 3 : FOREIGN KEYS ====================
        """
        DO $$ 
        BEGIN
            ALTER TABLE dwh.fact_ventes DROP CONSTRAINT IF EXISTS fk_v_date;
            ALTER TABLE dwh.fact_ventes DROP CONSTRAINT IF EXISTS fk_v_clt;
            ALTER TABLE dwh.fact_ventes DROP CONSTRAINT IF EXISTS fk_v_art;
            ALTER TABLE dwh.fact_achats DROP CONSTRAINT IF EXISTS fk_a_date;
            ALTER TABLE dwh.fact_achats DROP CONSTRAINT IF EXISTS fk_a_frn;
            ALTER TABLE dwh.fact_achats DROP CONSTRAINT IF EXISTS fk_a_art;
            ALTER TABLE dwh.fact_production DROP CONSTRAINT IF EXISTS fk_p_date;
            ALTER TABLE dwh.fact_production DROP CONSTRAINT IF EXISTS fk_p_art;
            ALTER TABLE dwh.fact_ordres DROP CONSTRAINT IF EXISTS fk_o_date;
            ALTER TABLE dwh.fact_ordres DROP CONSTRAINT IF EXISTS fk_o_art;
            ALTER TABLE dwh.fact_stock_mouvements DROP CONSTRAINT IF EXISTS fk_sm_date;
            ALTER TABLE dwh.fact_stock_mouvements DROP CONSTRAINT IF EXISTS fk_sm_art;
            ALTER TABLE dwh.fact_stocks DROP CONSTRAINT IF EXISTS fk_st_date;
            ALTER TABLE dwh.fact_stocks DROP CONSTRAINT IF EXISTS fk_st_art;
        END $$;

        ALTER TABLE dwh.fact_ventes
            ADD CONSTRAINT fk_v_date FOREIGN KEY (date_mouvement) REFERENCES dwh.dim_calendrier(date_jour),
            ADD CONSTRAINT fk_v_clt  FOREIGN KEY (code_client)    REFERENCES dwh.dim_clients(code_client),
            ADD CONSTRAINT fk_v_art  FOREIGN KEY (code_article)   REFERENCES dwh.dim_articles(code_article);

        ALTER TABLE dwh.fact_achats
            ADD CONSTRAINT fk_a_date FOREIGN KEY (date_mouvement)   REFERENCES dwh.dim_calendrier(date_jour),
            ADD CONSTRAINT fk_a_frn  FOREIGN KEY (code_fournisseur) REFERENCES dwh.dim_fournisseurs(code_fournisseur),
            ADD CONSTRAINT fk_a_art  FOREIGN KEY (code_article)     REFERENCES dwh.dim_articles(code_article);

        ALTER TABLE dwh.fact_production
            ADD CONSTRAINT fk_p_date FOREIGN KEY (date_mouvement) REFERENCES dwh.dim_calendrier(date_jour),
            ADD CONSTRAINT fk_p_art  FOREIGN KEY (code_article)   REFERENCES dwh.dim_articles(code_article);

        ALTER TABLE dwh.fact_ordres
            ADD CONSTRAINT fk_o_date FOREIGN KEY (date_debut)   REFERENCES dwh.dim_calendrier(date_jour),
            ADD CONSTRAINT fk_o_art  FOREIGN KEY (code_article) REFERENCES dwh.dim_articles(code_article);

        ALTER TABLE dwh.fact_stock_mouvements
            ADD CONSTRAINT fk_sm_date FOREIGN KEY (date_mouvement) REFERENCES dwh.dim_calendrier(date_jour),
            ADD CONSTRAINT fk_sm_art  FOREIGN KEY (code_article)   REFERENCES dwh.dim_articles(code_article);

        ALTER TABLE dwh.fact_stocks
            ADD CONSTRAINT fk_st_date FOREIGN KEY (date_jour)   REFERENCES dwh.dim_calendrier(date_jour),
            ADD CONSTRAINT fk_st_art  FOREIGN KEY (code_article) REFERENCES dwh.dim_articles(code_article);
        """
    ]

    with engine.begin() as conn:
        for i, query in enumerate(queries, 1):
            try:
                conn.execute(text(query))
                log.info(f"✅ [{i}/{len(queries)}] Succès")
            except Exception as e:
                log.error(f"❌ Erreur à l'étape {i} : {e}")
                raise

    log.info("🚀 DWH Thermivent rafraîchi avec succès !")


def main():
    refresh_dwh()


if __name__ == "__main__":
    main()