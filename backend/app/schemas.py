from pydantic import BaseModel, ConfigDict, Field


class LoginIn(BaseModel):
    username: str
    password: str


class CameraIn(BaseModel):
    name: str = Field(min_length=1, max_length=80)
    # Só hostname/IPv4: o valor vai para dentro de uma URL RTSP.
    host: str = Field(pattern=r"^[A-Za-z0-9.-]+$", max_length=253)
    rtsp_port: int = Field(default=554, ge=1, le=65535)
    rtsp_path: str = Field(default="/", pattern=r"^/\S*$", max_length=500)
    username: str = Field(default="", max_length=100)
    # None ao atualizar = manter a senha atual.
    password: str | None = Field(default=None, max_length=200)
    record: bool = False


class CredIn(BaseModel):
    username: str = Field(max_length=100)
    password: str = Field(default="", max_length=200)


class ScanIn(BaseModel):
    # Vazio = detectar as faixas /24 do próprio host. No Docker, informe o CIDR da LAN.
    cidr: str | None = Field(default=None, max_length=64)
    credentials: list[CredIn] = Field(default_factory=list, max_length=10)
    include_defaults: bool = True


class CameraOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    host: str
    rtsp_port: int
    rtsp_path: str
    username: str
    record: bool
