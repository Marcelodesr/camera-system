from fastapi import APIRouter, Depends, HTTPException

from ..auth import current_user
from ..schemas import ScanIn
from ..services import onvif_discovery, scan

router = APIRouter(prefix="/api/discovery", tags=["discovery"], dependencies=[Depends(current_user)])


@router.get("")
def discover():
    return onvif_discovery.discover()


@router.post("/scan")
async def scan_network(body: ScanIn):
    try:
        return await scan.scan(
            body.cidr,
            [(c.username, c.password) for c in body.credentials],
            body.include_defaults,
        )
    except ValueError as e:
        raise HTTPException(400, str(e))
