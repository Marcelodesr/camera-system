from fastapi import APIRouter, Depends

from ..auth import current_user
from ..services import onvif_discovery

router = APIRouter(prefix="/api/discovery", tags=["discovery"], dependencies=[Depends(current_user)])


@router.get("")
def discover():
    return onvif_discovery.discover()
