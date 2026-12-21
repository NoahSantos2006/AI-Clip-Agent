import logging
from pathlib import Path
import sys

def setup_logging():

    logs_dir = Path(__file__).resolve().parent / "logs"

    logs_dir.mkdir(exist_ok=True)

    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s %(levelname)-7s %(name)s: %(message)s",
        handlers=[
            logging.StreamHandler(sys.stdout),                                    # console
            logging.FileHandler(logs_dir / "clipbot.log", encoding="utf-8"),      # file
        ],
    )