"""Limpeza de disco: apaga gravações vencidas e, se faltar espaço, as mais antigas."""

import logging
import shutil
import time
from pathlib import Path

from ..config import MIN_FREE_GB, RECORDINGS_DIR, RETENTION_DAYS

log = logging.getLogger(__name__)


def run(
    root: Path = RECORDINGS_DIR,
    retention_days: float = RETENTION_DAYS,
    min_free_gb: float = MIN_FREE_GB,
) -> int:
    if not root.is_dir():
        return 0
    now = time.time()
    files = sorted(root.rglob("*.mp4"), key=lambda f: f.stat().st_mtime)
    deleted = 0
    for f in files:
        age = now - f.stat().st_mtime
        if age < 120:
            break  # o resto é recente demais: pode estar sendo gravado agora
        if age > retention_days * 86400 or shutil.disk_usage(root).free < min_free_gb * 1e9:
            f.unlink()
            deleted += 1
    if deleted:
        log.info("Limpeza: %s gravações apagadas", deleted)
    return deleted
