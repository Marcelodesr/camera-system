from sqlalchemy.orm import Mapped, mapped_column

from .database import Base


class User(Base):
    __tablename__ = "users"

    id: Mapped[int] = mapped_column(primary_key=True)
    username: Mapped[str] = mapped_column(unique=True)
    password_hash: Mapped[str]


class Camera(Base):
    __tablename__ = "cameras"

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str]
    host: Mapped[str]
    rtsp_port: Mapped[int] = mapped_column(default=554)
    rtsp_path: Mapped[str] = mapped_column(default="/")
    username: Mapped[str] = mapped_column(default="")
    password_enc: Mapped[str]
    record: Mapped[bool] = mapped_column(default=False)
