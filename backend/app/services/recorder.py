"""Gravação contínua: um FFmpeg por câmera, lendo do MediaMTX (uma só conexão com a câmera)."""

import logging
import subprocess

from ..config import RECORDINGS_DIR, SEGMENT_SECONDS
from ..routers.streams import internal_rtsp_url, path_name

log = logging.getLogger(__name__)
_procs: dict[int, subprocess.Popen] = {}


def _start(camera_id: int) -> subprocess.Popen:
    out = RECORDINGS_DIR / path_name(camera_id)
    out.mkdir(parents=True, exist_ok=True)
    return subprocess.Popen(
        [
            "ffmpeg", "-nostdin", "-loglevel", "error",
            "-rtsp_transport", "tcp", "-i", internal_rtsp_url(camera_id),
            # Áudio vira AAC: muitas câmeras mandam G.711, que o MP4 não aceita em cópia.
            "-c:v", "copy", "-c:a", "aac",
            "-f", "segment", "-segment_time", str(SEGMENT_SECONDS),
            "-reset_timestamps", "1", "-strftime", "1",
            # MP4 fragmentado: o arquivo continua legível se o FFmpeg for morto no meio.
            "-segment_format_options", "movflags=+frag_keyframe+empty_moov",
            str(out / "%Y%m%d-%H%M%S.mp4"),
        ],
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )


def _stop(camera_id: int) -> None:
    proc = _procs.pop(camera_id)
    proc.terminate()
    try:
        proc.wait(5)
    except subprocess.TimeoutExpired:
        proc.kill()


def sync(camera_ids: set[int]) -> None:
    """Chamado periodicamente: para o que saiu da lista, (re)inicia o que falta ou morreu."""
    for camera_id in set(_procs) - camera_ids:
        _stop(camera_id)
    for camera_id in camera_ids:
        proc = _procs.get(camera_id)
        if proc is None or proc.poll() is not None:
            if proc is not None:
                log.warning("Gravador da câmera %s caiu (código %s); reiniciando", camera_id, proc.returncode)
            _procs[camera_id] = _start(camera_id)


def stop_all() -> None:
    sync(set())
