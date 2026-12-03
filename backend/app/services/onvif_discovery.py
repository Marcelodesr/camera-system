"""Descoberta ONVIF (WS-Discovery) restrita à rede local."""

import ipaddress
import re
import socket
import time
import uuid
from urllib.parse import unquote

_PROBE = """<?xml version="1.0" encoding="UTF-8"?>
<e:Envelope xmlns:e="http://www.w3.org/2003/05/soap-envelope"
 xmlns:w="http://schemas.xmlsoap.org/ws/2004/08/addressing"
 xmlns:d="http://schemas.xmlsoap.org/ws/2005/04/discovery"
 xmlns:dn="http://www.onvif.org/ver10/network/wsdl">
<e:Header>
<w:MessageID>uuid:{}</w:MessageID>
<w:To e:mustUnderstand="true">urn:schemas-xmlsoap-org:ws:2005:04:discovery</w:To>
<w:Action e:mustUnderstand="true">http://schemas.xmlsoap.org/ws/2005/04/discovery/Probe</w:Action>
</e:Header>
<e:Body><d:Probe><d:Types>dn:NetworkVideoTransmitter</d:Types></d:Probe></e:Body>
</e:Envelope>"""


def parse(text: str) -> dict:
    # Regex em vez de parser XML: a resposta vem de qualquer aparelho da rede.
    xaddrs = re.search(r"XAddrs>([^<]*)<", text)
    name = re.search(r"onvif://www\.onvif\.org/name/([^\s<]+)", text)
    return {
        "name": unquote(name.group(1)) if name else "",
        "xaddrs": xaddrs.group(1).split() if xaddrs else [],
    }


def discover(timeout: float = 3.0) -> list[dict]:
    # shortcut: o probe sai só pela interface padrão; em máquina com várias redes, enviar por interface.
    sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM, socket.IPPROTO_UDP)
    sock.setsockopt(socket.IPPROTO_IP, socket.IP_MULTICAST_TTL, 1)  # TTL 1: não atravessa roteador
    sock.settimeout(0.5)
    found: dict[str, dict] = {}
    try:
        sock.sendto(_PROBE.format(uuid.uuid4()).encode(), ("239.255.255.250", 3702))
        deadline = time.monotonic() + timeout
        while time.monotonic() < deadline:
            try:
                data, (ip, _) = sock.recvfrom(65535)
            except socket.timeout:
                continue
            if ipaddress.ip_address(ip).is_private:
                found.setdefault(ip, parse(data.decode("utf-8", "replace")))
    finally:
        sock.close()
    return [{"ip": ip, **info} for ip, info in sorted(found.items())]
