from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..auth import current_user
from ..crypto import encrypt
from ..database import get_db
from ..models import Camera
from ..schemas import CameraIn, CameraOut
from . import streams

router = APIRouter(prefix="/api/cameras", tags=["cameras"], dependencies=[Depends(current_user)])


def _get(camera_id: int, db: Session) -> Camera:
    cam = db.get(Camera, camera_id)
    if not cam:
        raise HTTPException(404, "Câmera não encontrada")
    return cam


@router.get("", response_model=list[CameraOut])
def list_cameras(db: Session = Depends(get_db)):
    return db.scalars(select(Camera).order_by(Camera.id)).all()


@router.post("", response_model=CameraOut, status_code=201)
def create_camera(data: CameraIn, db: Session = Depends(get_db)):
    cam = Camera(**data.model_dump(exclude={"password"}), password_enc=encrypt(data.password or ""))
    db.add(cam)
    db.commit()
    streams.set_path(cam)
    return cam


@router.put("/{camera_id}", response_model=CameraOut)
def update_camera(camera_id: int, data: CameraIn, db: Session = Depends(get_db)):
    cam = _get(camera_id, db)
    for key, value in data.model_dump(exclude={"password"}).items():
        setattr(cam, key, value)
    if data.password is not None:
        cam.password_enc = encrypt(data.password)
    db.commit()
    streams.set_path(cam)
    return cam


@router.delete("/{camera_id}", status_code=204)
def delete_camera(camera_id: int, db: Session = Depends(get_db)):
    db.delete(_get(camera_id, db))
    db.commit()
    streams.remove_path(camera_id)
