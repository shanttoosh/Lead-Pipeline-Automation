"""
logger.py – Rich-powered structured logger used across all modules
"""
import logging
import sys
from pathlib import Path
from rich.logging import RichHandler
from rich.console import Console

console = Console()

def get_logger(name: str) -> logging.Logger:
    log_path = Path(__file__).parent / "logs" / f"{name}.log"
    logger = logging.getLogger(name)
    logger.setLevel(logging.DEBUG)

    if not logger.handlers:
        # ── Rich console handler ───────────────────────────────────────────
        rich_handler = RichHandler(console=console, rich_tracebacks=True, markup=True)
        rich_handler.setLevel(logging.INFO)
        logger.addHandler(rich_handler)

        # ── File handler ──────────────────────────────────────────────────
        file_handler = logging.FileHandler(log_path, encoding="utf-8")
        file_handler.setLevel(logging.DEBUG)
        file_handler.setFormatter(
            logging.Formatter("%(asctime)s | %(levelname)s | %(message)s")
        )
        logger.addHandler(file_handler)

    return logger
