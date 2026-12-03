# Camera System

Painel web para câmeras IP (RTSP/ONVIF) na rede local: mosaico 1/4/9/16 ao vivo (WebRTC, com HLS de reserva), cadastro de câmeras, descoberta ONVIF, gravação contínua em MP4 e limpeza automática do disco.

## Como funciona

- **MediaMTX** puxa o RTSP de cada câmera (uma só conexão por câmera) e entrega WebRTC/HLS ao navegador.
- **Backend (FastAPI)** faz login (JWT), guarda as câmeras em SQLite com as senhas cifradas, cria os caminhos no MediaMTX, autoriza cada leitura de stream e roda um FFmpeg por câmera marcada para gravar.
- **Frontend** é HTML/CSS/JS puro, servido pelo próprio backend em `http://<host>:8000`.

## Rodar com Docker

```sh
cp backend/.env.example backend/.env   # preencha SECRET_KEY e ADMIN_PASSWORD
docker compose up -d
```

Abra `http://localhost:8000`.

## Varredura da rede

No painel, em **Gerenciar → Varrer a rede**, o sistema procura câmeras pela porta RTSP (554) em cada IP da faixa e tenta entrar com o usuário/senha do formulário e com os padrões de fábrica mais comuns; quando entra, já descobre o caminho RTSP. Só varre faixas privadas e recusa mais de 1024 hosts (`/22`).

- **Fora do Docker:** detecta sozinho as faixas `/24` das placas do computador (deixe o campo CIDR vazio).
- **No Docker:** o container não está na sua Wi-Fi, então informe o CIDR da LAN (ex.: `192.168.15.0/24`); o container alcança a LAN por NAT.

> Testar senhas de fábrica é uma forma leve de teste de credencial. Rode apenas na sua própria rede.

## Rodar sem Docker (Windows/Mac, ou para descoberta ONVIF)

Requisitos: Python 3.12, FFmpeg no PATH, [MediaMTX](https://github.com/bluenviron/mediamtx/releases).

```sh
# 1. MediaMTX, em outro terminal. Antes, no mediamtx.yml troque
#    authHTTPAddress para http://127.0.0.1:8000/api/streams/auth
mediamtx media-server/mediamtx.yml

# 2. Backend
cd backend
pip install -r requirements.txt
cp .env.example .env            # preencha SECRET_KEY e ADMIN_PASSWORD
python -m dotenv run -- uvicorn app.main:app --port 8000
```

Use só um processo do uvicorn (sem `--workers`): os gravadores vivem dentro dele.

## Testes

```sh
cd backend && python tests/test_core.py
```

## Gravação

- Um arquivo MP4 por câmera a cada `SEGMENT_SECONDS` (padrão 10 min) em `recordings/cam<id>/AAAAMMDD-HHMMSS.mp4`.
- Apaga o que passar de `RETENTION_DAYS` e, se o disco livre cair abaixo de `MIN_FREE_GB`, os arquivos mais antigos primeiro.
- Vídeo copiado sem recodificar (H.264/H.265); áudio convertido para AAC.

## Segurança

- Acesso pensado para a rede local. Para expor na internet, coloque um proxy com HTTPS na frente e troque `webrtcAllowOrigins`/`hlsAllowOrigins` no `mediamtx.yml`.
- `SECRET_KEY` assina os logins e cifra as senhas das câmeras: se perder, recadastre as senhas.
- A API do MediaMTX (porta 9997) fica só em `127.0.0.1`.
