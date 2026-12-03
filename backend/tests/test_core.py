"""Rode com: python tests/test_core.py (dentro de backend/)."""

import os
import sys
import tempfile
import time
from pathlib import Path

os.environ["SECRET_KEY"] = "x" * 40
os.environ["DATA_DIR"] = tempfile.mkdtemp()
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from fastapi import HTTPException  # noqa: E402

from app import auth, crypto  # noqa: E402
from app.config import RECORDER_SECRET  # noqa: E402
from app.models import Camera  # noqa: E402
from app.routers import streams  # noqa: E402
import asyncio  # noqa: E402

from app.services import cleanup, onvif_discovery, scan  # noqa: E402


def denied(body: dict) -> bool:
    try:
        streams.mediamtx_auth(body)
        return False
    except HTTPException:
        return True


def test_crypto_and_passwords():
    assert crypto.decrypt(crypto.encrypt("s3nh@")) == "s3nh@"
    hashed = auth.hash_password("correta")
    assert auth.verify_password("correta", hashed)
    assert not auth.verify_password("errada", hashed)
    assert auth.verify_token(auth.create_token("ana")) == "ana"
    assert auth.verify_token("lixo") is None


def test_source_url_escapes_credentials():
    cam = Camera(id=1, host="192.168.0.10", rtsp_port=554, rtsp_path="/s1",
                 username="a@b", password_enc=crypto.encrypt("p:/@ss"))
    assert streams.source_url(cam) == "rtsp://a%40b:p%3A%2F%40ss@192.168.0.10:554/s1"


def test_mediamtx_auth():
    token = auth.create_token("ana")
    assert not denied({"action": "read", "token": token})
    assert not denied({"action": "read", "password": token})
    assert not denied({"action": "read", "query": f"token={token}"})
    assert not denied({"action": "read", "user": "recorder", "password": RECORDER_SECRET})
    assert denied({"action": "read"})
    assert denied({"action": "read", "user": "recorder", "password": "errada"})
    assert denied({"action": "publish", "token": token})


def test_discovery_parse():
    info = onvif_discovery.parse(
        "<d:Scopes>onvif://www.onvif.org/name/Cam%20Sala onvif://www.onvif.org/type/video</d:Scopes>"
        "<d:XAddrs>http://192.168.0.10/onvif/device_service</d:XAddrs>"
    )
    assert info == {"name": "Cam Sala", "xaddrs": ["http://192.168.0.10/onvif/device_service"]}


def test_cleanup_removes_only_expired():
    root = Path(tempfile.mkdtemp())
    old, recent = root / "cam1" / "old.mp4", root / "cam1" / "recent.mp4"
    old.parent.mkdir()
    old.touch()
    recent.touch()
    os.utime(old, (time.time() - 10 * 86400,) * 2)
    os.utime(recent, (time.time() - 3600,) * 2)
    assert cleanup.run(root, retention_days=7, min_free_gb=0) == 1
    assert not old.exists() and recent.exists()


def test_scan_rtsp_url_escapes():
    assert scan._rtsp("10.0.0.5", "a@b", "p:/@ss", "/s") == "rtsp://a%40b:p%3A%2F%40ss@10.0.0.5:554/s"
    assert scan._rtsp("10.0.0.5", "", "", "/") == "rtsp://10.0.0.5:554/"


def test_scan_rejects_public_and_oversized():
    for bad in ("8.8.8.0/24", "10.0.0.0/8"):
        try:
            asyncio.run(scan.scan(cidr=bad))
            assert False, f"deveria recusar {bad}"
        except ValueError:
            pass


def test_find_login_stops_on_auth(monkeypatch=None):
    # Senha errada (auth) corta os outros caminhos; só a combinação certa devolve o login.
    calls = []

    def fake_probe(url):
        calls.append(url)
        if "boa" in url and "realmonitor" in url:
            return "ok"
        return "auth" if "ruim" in url else "fail"

    scan._probe = fake_probe
    assert scan.find_login("10.0.0.9", [("x", "ruim"), ("x", "boa")]) == {
        "username": "x", "password": "boa", "rtsp_path": "/cam/realmonitor?channel=1&subtype=0"
    }
    assert sum("ruim" in c for c in calls) == 1  # parou no primeiro "auth"


if __name__ == "__main__":
    for name, fn in list(globals().items()):
        if name.startswith("test_"):
            fn()
            print("ok", name)
