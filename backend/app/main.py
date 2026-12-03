import logging
import os
import threading
import time
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles
from sqlalchemy import select

from . import auth
from .config import FRONTEND_DIR
from .database import Base, SessionLocal, engine
from .models import Camera, User
from .routers import cameras, discovery, streams
from .services import cleanup, recorder

logging.basicConfig(level=logging.INFO)
log = logging.getLogger(__name__)


def _seed_admin() -> None:
    with SessionLocal() as db:
        if db.scalar(select(User)):
            return
        username = os.environ.get("ADMIN_USER", "admin")
        password = os.environ.get("ADMIN_PASSWORD", "")
        if len(password) < 8:
            raise RuntimeError("Defina ADMIN_PASSWORD (mínimo 8 caracteres) para criar o primeiro usuário")
        db.add(User(username=username, password_hash=auth.hash_password(password)))
        db.commit()


def _worker(stop: threading.Event) -> None:
    # Rode com um único processo uvicorn: cada processo teria seus próprios gravadores.
    last_cleanup = 0.0
    while not stop.is_set():
        try:
            with SessionLocal() as db:
                cams = db.scalars(select(Camera)).all()
            streams.reconcile(cams)
            recorder.sync({c.id for c in cams if c.record})
            if time.time() - last_cleanup > 3600:
                cleanup.run()
                last_cleanup = time.time()
        except Exception as e:
            log.warning("Sincronização falhou (tenta de novo em 15 s): %s", e)
        stop.wait(15)


@asynccontextmanager
async def lifespan(app: FastAPI):
    Base.metadata.create_all(engine)
    _seed_admin()
    stop = threading.Event()
    thread = threading.Thread(target=_worker, args=(stop,), daemon=True)
    thread.start()
    yield
    stop.set()
    thread.join(10)
    recorder.stop_all()


app = FastAPI(title="Camera System", lifespan=lifespan)
app.include_router(auth.router)
app.include_router(cameras.router)
app.include_router(discovery.router)
app.include_router(streams.router)
app.mount("/", StaticFiles(directory=FRONTEND_DIR, html=True), name="frontend")
