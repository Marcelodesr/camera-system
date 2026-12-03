"""Varredura ativa da rede local: acha câmeras pela porta RTSP e valida login via ffprobe.

Complementa onvif_discovery (multicast): pega câmera com ONVIF desligado ou atrás de firewall.
"""

import asyncio
import ipaddress
import socket
import subprocess
from urllib.parse import quote

RTSP_PORT = 554
PROBE_PORTS = (554, 80, 8000, 8080, 2020)  # 554=RTSP, 8000/2020=ONVIF comuns
CONNECT_TIMEOUT = 0.6
MAX_HOSTS = 1024  # /22: recusa faixas maiores para não varrer a internet

# Caminhos RTSP por fabricante; o genérico cobre o resto.
RTSP_PATHS = (
    "/cam/realmonitor?channel=1&subtype=0",  # Dahua, Intelbras
    "/Streaming/Channels/101",               # Hikvision
    "/live", "/live/ch00_0", "/video1", "/11", "/h264", "/stream1", "/",
)
# shortcut: só os padrões de fábrica documentados, não força-bruta; troque a senha da câmera depois.
DEFAULT_CREDS = (
    ("admin", "admin"), ("admin", ""), ("admin", "12345"),
    ("admin", "123456"), ("root", "root"),
)


def local_private_networks() -> set[ipaddress.IPv4Network]:
    """/24 de cada IPv4 privado deste host. Dentro do Docker vê só a rede do container:
    nesse caso o usuário informa o CIDR da LAN."""
    try:
        ips = socket.gethostbyname_ex(socket.gethostname())[2]
    except OSError:
        ips = []
    nets = set()
    for ip in ips:
        addr = ipaddress.ip_address(ip)
        if addr.version == 4 and addr.is_private and not addr.is_link_local and not addr.is_loopback:
            nets.add(ipaddress.ip_network(f"{ip}/24", strict=False))
    return nets


def _rtsp(host: str, user: str, pw: str, path: str) -> str:
    cred = f"{quote(user, safe='')}:{quote(pw, safe='')}@" if user else ""
    return f"rtsp://{cred}{host}:{RTSP_PORT}{path}"


def _probe(url: str) -> str:
    """ok (achou vídeo), auth (senha errada), fail (caminho errado) ou timeout."""
    try:
        r = subprocess.run(
            ["ffprobe", "-v", "error", "-rtsp_transport", "tcp", "-rw_timeout", "4000000",
             "-select_streams", "v:0", "-show_entries", "stream=codec_name",
             "-of", "default=nw=1:nk=1", url],
            capture_output=True, text=True, timeout=8,
        )
    except (subprocess.TimeoutExpired, OSError):
        return "timeout"
    if r.stdout.strip():
        return "ok"
    if "401" in r.stderr or "Unauthorized" in r.stderr:
        return "auth"
    return "fail"


def find_login(host: str, creds: list[tuple[str, str]]) -> dict | None:
    """Primeira combinação usuário/senha/caminho que entrega vídeo. None se nada funcionar."""
    for user, pw in creds:
        for path in RTSP_PATHS:
            status = _probe(_rtsp(host, user, pw, path))
            if status == "ok":
                return {"username": user, "password": pw, "rtsp_path": path}
            if status == "auth":
                break  # senha errada: não adianta tentar outros caminhos com ela
    return None


async def _port_open(ip: str, port: int) -> bool:
    try:
        _, writer = await asyncio.wait_for(asyncio.open_connection(ip, port), CONNECT_TIMEOUT)
        writer.close()
        try:
            await writer.wait_closed()
        except OSError:
            pass
        return True
    except (OSError, asyncio.TimeoutError):
        return False


async def _scan_host(ip: str, sem: asyncio.Semaphore) -> dict | None:
    async with sem:
        ports = [p for p in PROBE_PORTS if await _port_open(ip, p)]
    # Classifica como câmera só com RTSP aberto: evita marcar qualquer PC com porta 80.
    return {"ip": ip, "ports": ports} if RTSP_PORT in ports else None


async def scan(
    cidr: str | None = None,
    user_creds: list[tuple[str, str]] | None = None,
    include_defaults: bool = True,
) -> list[dict]:
    if cidr:
        net = ipaddress.ip_network(cidr, strict=False)  # ValueError se malformado
        if not net.is_private:
            raise ValueError("Só faixas privadas podem ser varridas")
        nets = [net]
    else:
        nets = sorted(local_private_networks())

    hosts: list[str] = []
    for net in nets:
        if net.num_addresses > MAX_HOSTS + 2:  # checa pelo prefixo, antes de materializar
            raise ValueError(f"Faixa {net} grande demais (> {MAX_HOSTS} hosts)")
        hosts += [str(a) for a in net.hosts()]

    sem = asyncio.Semaphore(256)
    scanned = await asyncio.gather(*(_scan_host(ip, sem) for ip in hosts))
    found = [r for r in scanned if r]

    creds = list(user_creds or [])
    if include_defaults:
        creds += [c for c in DEFAULT_CREDS if c not in creds]

    loop = asyncio.get_running_loop()
    logins = await asyncio.gather(
        *(loop.run_in_executor(None, find_login, r["ip"], creds) for r in found)
    )
    for r, login in zip(found, logins):
        r["login"] = login
    return found
