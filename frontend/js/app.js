// Painel: login, mosaico 1/4/9/16 com WebRTC (WHEP) e HLS como reserva, gestão de câmeras.

const $ = (sel) => document.querySelector(sel);
let token = localStorage.getItem("token");
let cameras = [];
let gridSize = 4;
let page = 0;
const players = new Map(); // camera.id -> função que encerra o player

// ---------- API ----------

async function api(method, path, body) {
  const res = await fetch(path, {
    method,
    headers: { "Content-Type": "application/json", Authorization: `Bearer ${token}` },
    body: body === undefined ? undefined : JSON.stringify(body),
  });
  if (res.status === 401) {
    logout();
    throw new Error("Sessão expirada");
  }
  if (!res.ok) {
    const data = await res.json().catch(() => ({}));
    throw new Error(data.detail?.[0]?.msg || data.detail || `Erro ${res.status}`);
  }
  return res.status === 204 ? null : res.json();
}

// ---------- Login ----------

function logout() {
  localStorage.removeItem("token");
  token = null;
  stopAllPlayers();
  $("#app").hidden = true;
  $("#login").hidden = false;
}

$("#login-form").addEventListener("submit", async (e) => {
  e.preventDefault();
  const form = new FormData(e.target);
  const res = await fetch("/api/auth/login", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(Object.fromEntries(form)),
  });
  if (!res.ok) {
    $("#login-error").textContent = "Usuário ou senha inválidos";
    return;
  }
  token = (await res.json()).token;
  localStorage.setItem("token", token);
  e.target.reset();
  $("#login-error").textContent = "";
  start();
});

$("#logout-btn").addEventListener("click", logout);

// ---------- Players ----------

async function playWebRTC(video, url) {
  const pc = new RTCPeerConnection();
  pc.addTransceiver("video", { direction: "recvonly" });
  pc.addTransceiver("audio", { direction: "recvonly" });
  pc.ontrack = (ev) => { video.srcObject = ev.streams[0]; };
  const offer = await pc.createOffer();
  await pc.setLocalDescription(offer);
  const res = await fetch(url, {
    method: "POST",
    headers: { "Content-Type": "application/sdp", Authorization: `Bearer ${token}` },
    body: offer.sdp,
  });
  if (!res.ok) {
    pc.close();
    throw new Error(`WHEP ${res.status}`);
  }
  await pc.setRemoteDescription({ type: "answer", sdp: await res.text() });
  return () => pc.close();
}

function playHLS(video, url) {
  const src = `${url}?token=${encodeURIComponent(token)}`;
  if (video.canPlayType("application/vnd.apple.mpegurl")) {
    video.src = src;
    return () => { video.src = ""; };
  }
  const hls = new Hls({ lowLatencyMode: true });
  hls.loadSource(src);
  hls.attachMedia(video);
  return () => hls.destroy();
}

async function startPlayer(cam, tile) {
  const video = tile.querySelector("video");
  const label = tile.querySelector(".label");
  try {
    const urls = await api("GET", `/api/streams/${cam.id}`);
    let stop;
    try {
      stop = await playWebRTC(video, urls.webrtc);
    } catch {
      stop = playHLS(video, urls.hls); // sem WebRTC (rede/navegador): HLS
    }
    players.set(cam.id, stop);
  } catch (err) {
    label.textContent = `${cam.name} — offline`;
    label.classList.add("offline");
  }
}

function stopAllPlayers() {
  for (const stop of players.values()) stop();
  players.clear();
}

// ---------- Mosaico ----------

function renderMosaic() {
  stopAllPlayers();
  const mosaic = $("#mosaic");
  mosaic.className = `mosaic grid-${gridSize}`;
  mosaic.replaceChildren();
  const pages = Math.max(1, Math.ceil(cameras.length / gridSize));
  page = Math.min(page, pages - 1);
  const shown = cameras.slice(page * gridSize, (page + 1) * gridSize);

  for (let i = 0; i < gridSize; i++) {
    const tile = document.createElement("div");
    tile.className = "tile";
    const cam = shown[i];
    if (!cam) {
      tile.classList.add("empty");
    } else {
      tile.innerHTML = `<video autoplay muted playsinline></video><span class="label"></span>`;
      tile.querySelector(".label").textContent = cam.name;
      startPlayer(cam, tile);
    }
    if (i === gridSize - 1 && pages > 1) {
      const pager = document.createElement("button");
      pager.className = "pager";
      pager.textContent = `Página ${page + 1}/${pages} ›`;
      pager.onclick = () => { page = (page + 1) % pages; renderMosaic(); };
      tile.append(pager);
    }
    mosaic.append(tile);
  }
}

document.querySelectorAll("[data-grid]").forEach((btn) => {
  btn.addEventListener("click", () => {
    document.querySelectorAll("[data-grid]").forEach((b) => b.classList.toggle("active", b === btn));
    gridSize = Number(btn.dataset.grid);
    page = 0;
    renderMosaic();
  });
});

// ---------- Gestão ----------

const dialog = $("#manage");
const form = $("#camera-form");

function renderRows() {
  const tbody = $("#camera-rows");
  tbody.replaceChildren();
  for (const cam of cameras) {
    const tr = document.createElement("tr");
    const cells = [cam.name, `${cam.host}:${cam.rtsp_port}${cam.rtsp_path}`, cam.record ? "sim" : "não"];
    for (const text of cells) {
      const td = document.createElement("td");
      td.textContent = text;
      tr.append(td);
    }
    const td = document.createElement("td");
    const edit = document.createElement("button");
    edit.textContent = "Editar";
    edit.onclick = () => fillForm(cam);
    const del = document.createElement("button");
    del.textContent = "Excluir";
    del.onclick = async () => {
      if (!confirm(`Excluir "${cam.name}"?`)) return;
      await api("DELETE", `/api/cameras/${cam.id}`);
      await reload();
    };
    td.append(edit, del);
    tr.append(td);
    tbody.append(tr);
  }
}

function fillForm(cam) {
  form.reset();
  for (const [key, value] of Object.entries(cam)) {
    const field = form.elements[key];
    if (!field) continue;
    if (field.type === "checkbox") field.checked = value;
    else field.value = value;
  }
  $("#form-title").textContent = cam.id ? `Editar: ${cam.name}` : "Nova câmera";
  $("#cancel-edit").hidden = !cam.id;
}

$("#cancel-edit").addEventListener("click", () => fillForm({}));

form.addEventListener("submit", async (e) => {
  e.preventDefault();
  const data = Object.fromEntries(new FormData(form));
  const id = data.id;
  delete data.id;
  data.rtsp_port = Number(data.rtsp_port);
  data.record = form.elements.record.checked;
  if (id && !data.password) data.password = null; // manter a senha atual
  try {
    if (id) await api("PUT", `/api/cameras/${id}`, data);
    else await api("POST", "/api/cameras", data);
    $("#form-error").textContent = "";
    fillForm({});
    await reload();
  } catch (err) {
    $("#form-error").textContent = err.message;
  }
});

$("#discover-btn").addEventListener("click", async (e) => {
  const list = $("#discovered");
  e.target.disabled = true;
  list.replaceChildren();
  try {
    const found = await api("GET", "/api/discovery");
    if (!found.length) list.textContent = "Nenhuma câmera ONVIF respondeu.";
    for (const dev of found) {
      const li = document.createElement("li");
      li.textContent = `${dev.ip} ${dev.name}`;
      const use = document.createElement("button");
      use.textContent = "Usar";
      use.onclick = () => fillForm({ name: dev.name || dev.ip, host: dev.ip });
      li.append(use);
      list.append(li);
    }
  } catch (err) {
    list.textContent = err.message;
  } finally {
    e.target.disabled = false;
  }
});

$("#scan-btn").addEventListener("click", async (e) => {
  const list = $("#discovered");
  e.target.disabled = true;
  e.target.textContent = "Varrendo…";
  list.replaceChildren();
  const creds = [];
  if (form.elements.username.value || form.elements.password.value) {
    creds.push({ username: form.elements.username.value, password: form.elements.password.value });
  }
  try {
    const found = await api("POST", "/api/discovery/scan", {
      cidr: $("#scan-cidr").value.trim() || null,
      credentials: creds,
    });
    if (!found.length) list.textContent = "Nenhuma câmera (porta RTSP) encontrada.";
    for (const dev of found) {
      const li = document.createElement("li");
      const ok = dev.login;
      li.textContent = ok
        ? `${dev.ip} — vídeo OK (usuário "${ok.username}")`
        : `${dev.ip} — porta 554 aberta, login não encontrado`;
      const use = document.createElement("button");
      use.textContent = "Usar";
      use.onclick = () => fillForm({
        name: dev.ip,
        host: dev.ip,
        username: ok ? ok.username : "",
        password: ok ? ok.password : "",
        rtsp_path: ok ? ok.rtsp_path : "/",
      });
      li.append(" ", use);
      list.append(li);
    }
  } catch (err) {
    list.textContent = err.message;
  } finally {
    e.target.disabled = false;
    e.target.textContent = "Varrer rede";
  }
});

$("#manage-btn").addEventListener("click", () => { fillForm({}); dialog.showModal(); });
$("#close-manage").addEventListener("click", () => dialog.close());
dialog.addEventListener("close", renderMosaic);

// ---------- Início ----------

async function reload() {
  cameras = await api("GET", "/api/cameras");
  renderRows();
}

async function start() {
  $("#login").hidden = true;
  $("#app").hidden = false;
  try {
    await reload();
    renderMosaic();
  } catch (err) {
    if (token) alert(err.message);
  }
}

if (token) start();
else $("#login").hidden = false;
