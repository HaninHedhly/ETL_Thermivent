"""
Pipeline ETL complet — lance les 3 scripts dans l'ordre.
Usage : python run_etl.py
"""

import sys
import importlib.util
import logging
import os

# Configuration du logging (très important pour voir ce qui se passe)
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
    handlers=[
        logging.StreamHandler(),                    # Affichage console
        logging.FileHandler("logs/run_etl.log", encoding="utf-8", mode="w"),
    ]
)
log = logging.getLogger(__name__)

def run_script(nom: str, chemin: str):
    """Exécute un script en important dynamiquement son module."""
    log.info(f"\n{'='*70}")
    log.info(f"   {nom:^60}")
    log.info(f"{'='*70}\n")

    try:
        spec = importlib.util.spec_from_file_location(nom, chemin)
        if spec is None or spec.loader is None:
            raise ImportError(f"Impossible de charger le fichier {chemin}")

        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)

        if hasattr(mod, "main"):
            mod.main()
        else:
            log.warning(f"Le script {nom} ne contient pas de fonction main()")

    except Exception as e:
        log.error(f"✘ {nom} a échoué : {e}")
        sys.exit(1)


if __name__ == "__main__":
    os.makedirs("logs", exist_ok=True)

    scripts = [
        ("01_EXTRACT",   "extract.py"),      # ou "01_extract.py" selon votre nom de fichier
        ("02_TRANSFORM", "transform.py"),
        ("03_LOAD",      "load.py"),
    ]

    log.info("Démarrage du Pipeline ETL complet...\n")

    for nom, chemin in scripts:
        if not os.path.exists(chemin):
            log.error(f"✘ Fichier script introuvable : {chemin}")
            sys.exit(1)
        run_script(nom, chemin)

    log.info("\n" + "="*70)
    log.info(" Pipeline ETL terminé avec succès !")
    log.info("="*70)