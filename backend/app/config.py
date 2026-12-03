import hashlib
import hmac
import os
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]

SECRET_KEY = os.environ.get("SECRET_KEY", "")
if len(SECRET_KEY) < 32:
    raise RuntimeError("SECRET_KEY ausente ou curta (mínimo 32 caracteres). Veja backend/.env.example")

DATA_DIR = Path(os.environ.get("DATA_DIR", ROOT / "data"))
RECORDINGS_DIR = Path(os.environ.get("RECORDINGS_DIR", ROOT / "recordings"))
FRONTEND_DIR = ROOT / "frontend"

MEDIAMTX_API = os.environ.get("MEDIAMTX_API", "http://127.0.0.1:9997")
MEDIAMTX_RTSP = os.environ.get("MEDIAMTX_RTSP", "127.0.0.1:8554")
WEBRTC_PORT = int(os.environ.get("WEBRTC_PORT", "8889"))
HLS_PORT = int(os.environ.get("HLS_PORT", "8888"))

SEGMENT_SECONDS = int(os.environ.get("SEGMENT_SECONDS", "600"))
RETENTION_DAYS = float(os.environ.get("RETENTION_DAYS", "7"))
MIN_FREE_GB = float(os.environ.get("MIN_FREE_GB", "5"))

# Senha que só o gravador FFmpeg usa para ler do MediaMTX; derivada para não exigir outro segredo.
RECORDER_SECRET = hmac.new(SECRET_KEY.encode(), b"recorder", hashlib.sha256).hexdigest()
