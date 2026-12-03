"""Integração com o MediaMTX: caminhos via API, URLs do player e autorização de leitura."""

import hmac
import json
import logging
import re
import urllib.request
from urllib.parse import parse_qs, quote

from fastapi import APIRouter, Depends, HTTPException, Request
from sqlalchemy.orm import Session

from ..auth import current_user, verify_token
from ..config import HLS_PORT, MEDIAMTX_API, MEDIAMTX_RTSP, RECORDER_SECRET, WEBRTC_PORT
from ..crypto import decrypt
from ..database import get_db
from ..models import Camera

log = logging.getLogger(__name__)
router = APIRouter(prefix="/api/streams", tags=["streams"])


def path_name(camera_id: int) -> str:
    return f"cam{camera_id}"


def source_url(cam: Camera) -> str:
    cred = ""
    if cam.username:
        cred = f"{quote(cam.username, safe='')}:{quote(decrypt(cam.password_enc), safe='')}@"
    return f"rtsp://{cred}{cam.host}:{cam.rtsp_port}{cam.rtsp_path}"


def internal_rtsp_url(camera_id: int) -> str:
    return f"rtsp://recorder:{RECORDER_SECRET}@{MEDIAMTX_RTSP}/{path_name(camera_id)}"


def _mtx(method: str, path: str, body: dict | None = None):
    req = urllib.request.Request(
        MEDIAMTX_API + path,
        method=method,
        data=None if body is None else json.dumps(body).encode(),
        headers={"Content-Type": "application/json"},
    )
    with urllib.request.urlopen(req, timeout=5) as res:
        return json.loads(res.read() or b"null")


def _add(cam: Camera) -> None:
    _mtx(
        "POST",
        f"/v3/config/paths/add/{path_name(cam.id)}",
        {"source": source_url(cam), "sourceOnDemand": True},
    )


def set_path(cam: Camera) -> None:
    """Cria ou substitui o caminho. Falha só é registrada: reconcile() repete depois."""
    remove_path(cam.id)
    try:
        _add(cam)
    except OSError as e:
        log.warning("MediaMTX: falha ao criar %s: %s", path_name(cam.id), e)


def remove_path(camera_id: int) -> None:
    try:
        _mtx("DELETE", f"/v3/config/paths/delete/{path_name(camera_id)}")
    except OSError:
        pass  # não existia, ou MediaMTX fora do ar


def reconcile(cams: list[Camera]) -> None:
    """O MediaMTX esquece caminhos criados via API ao reiniciar; isto os recria."""
    items = _mtx("GET", "/v3/config/paths/list?itemsPerPage=1000")["items"]
    existing = {i["name"] for i in items}
    wanted = {path_name(c.id): c for c in cams}
    for name in wanted.keys() - existing:
        _add(wanted[name])
    for name in existing - wanted.keys():
        if re.fullmatch(r"cam\d+", name):
            _mtx("DELETE", f"/v3/config/paths/delete/{name}")


@router.get("/{camera_id}", dependencies=[Depends(current_user)])
def stream_urls(camera_id: int, request: Request, db: Session = Depends(get_db)):
    if not db.get(Camera, camera_id):
        raise HTTPException(404, "Câmera não encontrada")
    host, name = request.url.hostname, path_name(camera_id)
    return {
        "webrtc": f"http://{host}:{WEBRTC_PORT}/{name}/whep",
        "hls": f"http://{host}:{HLS_PORT}/{name}/index.m3u8",
    }


@router.post("/auth", include_in_schema=False)
def mediamtx_auth(body: dict):
    """Chamado pelo MediaMTX (authMethod: http) a cada conexão. 2xx libera."""
    if body.get("action") != "read":
        raise HTTPException(403)
    password = str(body.get("password") or "")
    if body.get("user") == "recorder" and hmac.compare_digest(
        password.encode(), RECORDER_SECRET.encode()
    ):
        return {}
    # O JWT do painel chega em campos diferentes conforme protocolo e versão do MediaMTX.
    query = parse_qs(str(body.get("query") or ""))
    for token in (str(body.get("token") or ""), password, *query.get("token", [])):
        if token and verify_token(token):
            return {}
    raise HTTPException(401)
