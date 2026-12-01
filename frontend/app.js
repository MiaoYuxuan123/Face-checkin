const tabs = document.querySelectorAll(".tabs button");
const registerTab = document.querySelector('[data-tab="register"]');
const accountTab = document.querySelector('[data-tab="account"]');
api("/api/health").then(({ demo_mode }) => {
  document.getElementById("demo-notice").hidden = !demo_mode;
}).catch(() => {});
tabs.forEach(button => button.addEventListener("click", () => {
  tabs.forEach(tab => tab.classList.toggle("active", tab === button));
  document.querySelectorAll(".panel").forEach(panel => panel.classList.toggle("active", panel.id === button.dataset.tab));
  stopCamera();
  if (button.dataset.tab === "account") refreshAccount();
}));

async function api(path, options = {}) {
  const response = await fetch(path, { credentials: "same-origin", ...options });
  const body = await response.json().catch(() => ({}));
  if (!response.ok) {
    const fallback = response.status === 413 ? "照片不能超过 5 MB" : "请求失败，请稍后重试";
    const error = new Error(typeof body.detail === "string" ? body.detail : fallback);
    error.status = response.status;
    throw error;
  }
  return body;
}

function show(id, message, isError = false) {
  const element = document.getElementById(id);
  element.textContent = message;
  element.classList.toggle("error", isError);
  element.hidden = false;
}

async function submit(form, action) {
  const button = form.querySelector("button[type=submit]");
  button.disabled = true;
  try { await action(); } finally { button.disabled = false; }
}

function setupFilePreview(input, container) {
  const image = container.querySelector("img");
  const remove = container.querySelector("button");
  let url;
  let file;
  function clear() {
    file = undefined;
    input.value = "";
    if (url) URL.revokeObjectURL(url);
    url = undefined;
    image.removeAttribute("src");
    container.hidden = true;
  }
  input.addEventListener("change", () => {
    if (!input.files.length) {
      clear();
      return;
    }
    setFile(input.files[0]);
  });
  function setFile(selected) {
    file = selected;
    if (url) URL.revokeObjectURL(url);
    url = URL.createObjectURL(file);
    image.src = url;
    container.hidden = false;
  }
  remove.addEventListener("click", clear);
  return { clear, remove, setFile, get file() { return file; } };
}

const registerPhoto = document.getElementById("register-photo");
const registerPreview = setupFilePreview(registerPhoto, document.getElementById("register-preview"));

const libraryPhoto = document.getElementById("library-photo");
const preview = document.getElementById("checkin-preview");
const previewContainer = document.getElementById("preview-container");
const removePhoto = document.getElementById("remove-photo");
const openCamera = document.getElementById("open-camera");
const registerCamera = document.getElementById("register-camera");
const cameraView = document.getElementById("camera-view");
const cameraVideo = document.getElementById("camera-video");
const takePhoto = document.getElementById("take-photo");
const cameraMessage = document.getElementById("camera-message");
let selectedPhoto;
let previewUrl;
let cameraStream;
let cameraRequest = 0;
let cameraTarget = "checkin";

function stopCamera() {
  cameraRequest++;
  if (cameraStream) cameraStream.getTracks().forEach(track => track.stop());
  cameraStream = null;
  cameraVideo.srcObject = null;
  cameraView.hidden = true;
  document.body.style.overflow = "";
  takePhoto.disabled = true;
  openCamera.disabled = false;
  registerCamera.disabled = false;
}

function selectPhoto(file) {
  selectedPhoto = file;
  if (previewUrl) URL.revokeObjectURL(previewUrl);
  previewUrl = URL.createObjectURL(file);
  preview.src = previewUrl;
  previewContainer.hidden = false;
  document.getElementById("checkin-result").hidden = true;
}

removePhoto.addEventListener("click", () => {
  selectedPhoto = undefined;
  libraryPhoto.value = "";
  if (previewUrl) URL.revokeObjectURL(previewUrl);
  previewUrl = undefined;
  preview.removeAttribute("src");
  previewContainer.hidden = true;
  document.getElementById("checkin-result").hidden = true;
});

libraryPhoto.addEventListener("change", () => {
  if (!libraryPhoto.files.length) return;
  stopCamera();
  selectPhoto(libraryPhoto.files[0]);
});

async function startCamera(target) {
  cameraTarget = target;
  const resultId = target === "register" ? "register-result" : "checkin-result";
  if (!navigator.mediaDevices?.getUserMedia) {
    show(resultId, "无法打开摄像头，请使用 HTTPS 访问或从相册选取照片", true);
    return;
  }
  const request = ++cameraRequest;
  openCamera.disabled = true;
  registerCamera.disabled = true;
  try {
    const stream = await navigator.mediaDevices.getUserMedia({
      video: { facingMode: "user" },
      audio: false
    });
    if (request !== cameraRequest) {
      stream.getTracks().forEach(track => track.stop());
      return;
    }
    cameraStream = stream;
    cameraVideo.srcObject = stream;
    cameraView.hidden = false;
    document.body.style.overflow = "hidden";
    cameraMessage.textContent = "请将面部置于画面中央";
    document.getElementById("close-camera").focus();
    document.getElementById("camera-title").textContent = target === "register" ? "拍摄标准照片" : "拍照签到";
    document.getElementById(resultId).hidden = true;
    await cameraVideo.play();
    if (request === cameraRequest) takePhoto.disabled = false;
  } catch (error) {
    if (request !== cameraRequest) return;
    stopCamera();
    show(resultId, "无法打开摄像头，请检查浏览器相机权限或从相册选取照片", true);
  }
}
openCamera.addEventListener("click", () => startCamera("checkin"));
registerCamera.addEventListener("click", () => startCamera("register"));

document.getElementById("close-camera").addEventListener("click", stopCamera);
window.addEventListener("pagehide", stopCamera);

takePhoto.addEventListener("click", () => {
  if (!cameraVideo.videoWidth || !cameraVideo.videoHeight) {
    cameraMessage.textContent = "摄像头正在准备，请稍后再拍";
    return;
  }
  takePhoto.disabled = true;
  const request = cameraRequest;
  const canvas = document.createElement("canvas");
  const scale = Math.min(1, 1280 / Math.max(cameraVideo.videoWidth, cameraVideo.videoHeight));
  canvas.width = Math.round(cameraVideo.videoWidth * scale);
  canvas.height = Math.round(cameraVideo.videoHeight * scale);
  const context = canvas.getContext("2d");
  context.translate(canvas.width, 0);
  context.scale(-1, 1);
  context.drawImage(cameraVideo, 0, 0, canvas.width, canvas.height);
  canvas.toBlob(blob => {
    if (request !== cameraRequest) return;
    if (!blob) {
      takePhoto.disabled = false;
      cameraMessage.textContent = "拍照失败，请重试";
      return;
    }
    const file = new File([blob], "face.jpg", { type: "image/jpeg" });
    if (cameraTarget === "register") {
      registerPhoto.value = "";
      registerPreview.setFile(file);
    } else {
      libraryPhoto.value = "";
      selectPhoto(file);
    }
    stopCamera();
  }, "image/jpeg", 0.85);
});

document.getElementById("add-enrollment").addEventListener("click", () => {
  document.querySelector('.tabs button[data-tab="register"]').click();
});

document.getElementById("checkin-form").addEventListener("submit", async event => {
  event.preventDefault();
  const form = event.currentTarget;
  if (!selectedPhoto) {
    show("checkin-result", "请先拍照或选择一张照片", true);
    return;
  }
  await submit(form, async () => {
    stopCamera();
    libraryPhoto.disabled = true;
    removePhoto.disabled = true;
    openCamera.disabled = true;
    takePhoto.disabled = true;
    show("checkin-result", "正在上传照片并识别…");
    try {
      const body = new FormData();
      body.set("photo", selectedPhoto);
      const data = await api("/api/checkins", { method: "POST", body });
      const message = data.status === "success"
        ? `签到成功：${data.full_name}，${formatTime(data.checked_at)}`
        : data.status === "already_checked_in"
          ? `今天已签到：${data.full_name}，${formatTime(data.checked_at)}`
          : data.message;
      show("checkin-result", message, data.status === "unregistered" || data.status === "no_face");
    } catch (error) {
      show("checkin-result", error.message, true);
    } finally {
      libraryPhoto.disabled = false;
      removePhoto.disabled = false;
      openCamera.disabled = false;
      takePhoto.disabled = !cameraStream;
    }
  });
});

document.getElementById("register-form").addEventListener("submit", async event => {
  event.preventDefault();
  const form = event.currentTarget;
  if (!registerPreview.file) {
    show("register-result", "请拍摄或选择标准人脸照片", true);
    return;
  }
  await submit(form, async () => {
    const body = new FormData(form);
    body.set("photo", registerPreview.file);
    registerPhoto.disabled = true;
    registerCamera.disabled = true;
    registerPreview.remove.disabled = true;
    show("register-result", "正在录入人脸，请稍候…");
    try {
      const data = await api("/api/register", { method: "POST", body });
      show("register-result", `${data.full_name}（${data.student_id}）注册成功，人脸已录入。`);
      form.reset();
      registerPreview.clear();
    } catch (error) {
      show("register-result", error.message, true);
    } finally {
      registerPhoto.disabled = false;
      registerCamera.disabled = false;
      registerPreview.remove.disabled = false;
    }
  });
});

function formatTime(timestamp) {
  return timestamp.slice(0, 19).replace("T", " ");
}

let accountRefresh = 0;
let adminPreviews = [];
function setSignedIn(signedIn) {
  registerTab.hidden = signedIn;
  accountTab.textContent = signedIn ? "我的记录" : "登录";
  if (signedIn && registerTab.classList.contains("active")) {
    registerTab.classList.remove("active");
    accountTab.classList.add("active");
    document.getElementById("register").classList.remove("active");
    document.getElementById("account").classList.add("active");
  }
}

async function refreshAccount() {
  const revision = ++accountRefresh;
  adminPreviews.forEach(preview => preview.clear());
  adminPreviews = [];
  for (const id of ["records", "admin-users", "admin-records"]) {
    document.getElementById(id).replaceChildren();
  }
  let user;
  try {
    user = await api("/api/me");
  } catch (error) {
    if (revision !== accountRefresh) return;
    if (error.status === 401) {
      setSignedIn(false);
      document.getElementById("signed-out").hidden = false;
      document.getElementById("signed-in").hidden = true;
    } else {
      show("account-result", error.message, true);
    }
    return;
  }
  if (revision !== accountRefresh) return;
  setSignedIn(true);
  document.getElementById("signed-out").hidden = true;
  document.getElementById("signed-in").hidden = false;
  document.getElementById("welcome").textContent = `你好，${user.full_name}`;
  document.getElementById("admin-area").hidden = !user.is_admin;
  try {
    const data = await api("/api/records");
    if (revision !== accountRefresh) return;
    renderRows("records", data.records, item => [item.day, item.checked_at.slice(11, 19)]);
    if (user.is_admin) {
      const [people, allRecords] = await Promise.all([api("/api/admin/users"), api("/api/admin/records")]);
      if (revision !== accountRefresh) return;
      renderRows("admin-users", people.users, person => [`${person.full_name} · ${person.student_id}`, person.face_enrolled ? "已录入" : "未录入"], addPhotoActions);
      renderRows("admin-records", allRecords.records, item => [item.full_name, formatTime(item.checked_at)]);
    }
  } catch (error) {
    if (revision === accountRefresh) show("account-result", error.message, true);
  }
}

function renderRows(id, items, parts, addActions) {
    const list = document.getElementById(id);
    list.replaceChildren();
    if (!items.length) { list.textContent = "暂无记录"; return; }
    items.forEach(record => {
      const item = document.createElement("div");
      item.className = "record";
      const date = document.createElement("span");
      const [left, right] = parts(record);
      date.textContent = left;
      const time = document.createElement("strong");
      time.textContent = right;
      item.append(date, time);
      if (addActions) addActions(item, record);
      list.append(item);
    });
}

function addPhotoActions(row, person) {
  const actions = document.createElement("div");
  actions.className = "photo-actions";
  const form = document.createElement("form");
  const file = document.createElement("input");
  file.type = "file";
  file.name = "photo";
  file.accept = "image/jpeg,image/png";
  file.required = true;
  file.setAttribute("aria-label", `${person.full_name}的登记照片`);
  const previewContainer = document.createElement("div");
  previewContainer.className = "preview-container";
  previewContainer.hidden = true;
  const previewImage = document.createElement("img");
  previewImage.className = "preview";
  previewImage.alt = `${person.full_name}的新登记照预览`;
  const removePreview = document.createElement("button");
  removePreview.className = "remove-photo";
  removePreview.type = "button";
  removePreview.setAttribute("aria-label", "删除已选照片");
  removePreview.textContent = "×";
  previewContainer.append(previewImage, removePreview);
  const filePreview = setupFilePreview(file, previewContainer);
  adminPreviews.push(filePreview);
  const save = document.createElement("button");
  save.className = "text-button";
  save.type = "submit";
  save.textContent = person.face_enrolled ? "替换登记照" : "录入登记照";
  const remove = document.createElement("button");
  remove.className = "text-button";
  remove.type = "button";
  remove.textContent = "删除登记照";
  remove.hidden = !person.face_enrolled;
  const cleanup = document.createElement("button");
  cleanup.className = "text-button";
  cleanup.type = "button";
  cleanup.textContent = "重试云端清理";
  cleanup.hidden = !person.cleanup_pending;
  const result = document.createElement("div");
  result.className = "result";
  result.setAttribute("role", "status");
  result.hidden = true;
  async function change(method, body) {
    save.disabled = remove.disabled = cleanup.disabled = file.disabled = removePreview.disabled = true;
    result.hidden = false;
    result.classList.remove("error");
    result.textContent = "正在更新照片库…";
    try {
      const suffix = method === "POST" ? "/cleanup" : "";
      const data = await api(`/api/admin/users/${person.id}/face${suffix}`, { method, body });
      if (data.cleanup_pending) {
        show("account-result", "旧登记照已停用，云端清理待重试", true);
      } else {
        const messages = { DELETE: "已删除登记照", PUT: "登记照已保存", POST: "云端清理已完成" };
        show("account-result", messages[method]);
      }
      await refreshAccount();
    } catch (error) {
      result.classList.add("error");
      result.textContent = error.message;
    } finally {
      save.disabled = remove.disabled = cleanup.disabled = file.disabled = removePreview.disabled = false;
    }
  }
  form.addEventListener("submit", event => {
    event.preventDefault();
    change("PUT", new FormData(form));
  });
  remove.addEventListener("click", () => {
    if (confirm(`删除${person.full_name}的登记照？`)) change("DELETE");
  });
  cleanup.addEventListener("click", () => change("POST"));
  const deleteUser = document.createElement("button");
  deleteUser.className = "delete-button";
  deleteUser.type = "button";
  deleteUser.textContent = "删除人员";
  deleteUser.addEventListener("click", async () => {
    if (!confirm(`确认删除 ${person.full_name}（${person.student_id}）的账号、人脸和签到记录？此操作无法恢复。`)) return;
    deleteUser.disabled = true;
    try {
      await api(`/api/admin/users/${encodeURIComponent(person.username)}`, { method: "DELETE" });
      show("account-result", "人员及其记录已删除");
      await refreshAccount();
    } catch (error) {
      show("account-result", error.message, true);
      deleteUser.disabled = false;
    }
  });
  form.append(file, previewContainer, save, result);
  actions.append(form, remove, cleanup, deleteUser);
  row.append(actions);
}

document.getElementById("login-form").addEventListener("submit", async event => {
  event.preventDefault();
  const form = event.currentTarget;
  await submit(form, async () => {
    const values = Object.fromEntries(new FormData(form));
    try {
      await api("/api/login", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(values) });
      show("account-result", "登录成功");
      await refreshAccount();
    } catch (error) { show("account-result", error.message, true); }
  });
});

document.getElementById("logout").addEventListener("click", async () => {
  try {
    await api("/api/logout", { method: "POST" });
    document.getElementById("login-form").reset();
    show("account-result", "已退出登录");
    await refreshAccount();
  } catch (error) {
    show("account-result", error.message, true);
  }
});

refreshAccount();
