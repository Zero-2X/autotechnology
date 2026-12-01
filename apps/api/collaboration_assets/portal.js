'use strict';

const $ = (id) => document.getElementById(id);
const login = $('login');
const responseForm = $('response');
const projects = $('projects');
const deliveries = $('deliveries');
const labels = { proposal: '修改建议', approved: '通过', changes_requested: '请求修改' };
let csrf = '';
let project;
let deliveryPath = '';

function setStatus(message = '') {
  $('status').textContent = message;
}

function clearDelivery() {
  deliveryPath = '';
  $('delivery').hidden = true;
  $('title').textContent = '';
  $('body').textContent = '';
  $('feedback').replaceChildren();
  responseForm.reset();
}

function showSession(session) {
  csrf = session.csrf_token || '';
  $('workspace').hidden = !csrf;
  $('logout').hidden = !csrf;
  login.hidden = Boolean(csrf);
  if (!csrf) {
    clearDelivery();
    project = undefined;
    $('project').hidden = true;
    projects.replaceChildren();
    deliveries.replaceChildren();
  }
}

async function request(path, { method = 'GET', body } = {}) {
  const headers = {};
  if (body !== undefined) headers['Content-Type'] = 'application/json';
  if (csrf && method !== 'GET') headers['X-CSRF-Token'] = csrf;
  const result = await fetch(`api/${path}`, {
    method, headers, body: body === undefined ? undefined : JSON.stringify(body),
    credentials: 'same-origin', cache: 'no-store',
  });
  const payload = await result.json();
  if (!result.ok) {
    if (result.status === 401 && path !== 'login') showSession({});
    throw new Error(payload.detail?.message || (typeof payload.detail === 'string' ? payload.detail : '操作未完成，请检查输入后重试'));
  }
  return payload.data;
}

async function perform(action) {
  if (document.body.getAttribute('aria-busy') === 'true') return;
  document.body.setAttribute('aria-busy', 'true');
  const controls = [...document.querySelectorAll('button, select, input, textarea')];
  controls.forEach((control) => { control.disabled = true; });
  setStatus();
  try {
    await action();
  } catch (error) {
    setStatus(error.message);
  } finally {
    controls.forEach((control) => { control.disabled = false; });
    document.body.removeAttribute('aria-busy');
  }
}

async function loadProjects() {
  clearDelivery();
  $('project').hidden = true;
  projects.replaceChildren();
  const list = await request('projects');
  projects.replaceChildren(new Option('选择项目', ''), ...list.map((item) => new Option(item.name, item.id)));
  if (!list.length) setStatus('暂无已授权的项目。');
}

async function loadDelivery(path) {
  const value = await request(path);
  $('version').textContent = `共享版本 ${value.version}`;
  $('title').textContent = value.title;
  $('body').textContent = value.body;
  $('feedback').replaceChildren(...value.feedback.map((entry) => {
    const item = document.createElement('li');
    item.textContent = entry.note ? `${labels[entry.kind]} · ${entry.note}` : labels[entry.kind];
    return item;
  }));
  if (!value.feedback.length) {
    const item = document.createElement('li');
    item.textContent = '暂无反馈';
    $('feedback').append(item);
  }
  const kinds = project.role === 'creator' ? ['proposal'] : ['approved', 'changes_requested'];
  responseForm.elements.kind.replaceChildren(...kinds.map((kind) => new Option(labels[kind], kind)));
  deliveryPath = path;
  $('delivery').hidden = false;
}

login.addEventListener('submit', (event) => {
  event.preventDefault();
  const body = Object.fromEntries(new FormData(login));
  perform(async () => {
    login.elements.password.value = '';
    showSession(await request('login', { method: 'POST', body }));
    await loadProjects();
  });
});

$('logout').addEventListener('click', () => perform(async () => {
  await request('logout', { method: 'POST' });
  showSession({});
}));

projects.addEventListener('change', () => perform(async () => {
  clearDelivery();
  $('project').hidden = true;
  if (!projects.value) return;
  project = await request(`projects/${projects.value}`);
  $('role').textContent = project.role === 'creator' ? '项目角色 · 合作创作者' : '项目角色 · 客户';
  deliveries.replaceChildren(new Option('选择共享稿件', ''), ...project.deliveries.map((item) =>
    new Option(`${item.title} · 版本 ${item.version}`, `${item.delivery_id}/versions/${item.version}`)));
  $('project').hidden = false;
}));

deliveries.addEventListener('change', () => perform(async () => {
  clearDelivery();
  if (deliveries.value) await loadDelivery(`projects/${project.id}/deliveries/${deliveries.value}`);
}));

responseForm.addEventListener('submit', (event) => {
  event.preventDefault();
  const body = { kind: responseForm.elements.kind.value, note: responseForm.elements.note.value };
  perform(async () => {
    const path = deliveryPath;
    await request(`${path}/feedback`, { method: 'POST', body });
    responseForm.reset();
    await loadDelivery(path);
    setStatus('反馈已保存。');
  });
});

perform(async () => {
  showSession(await request('session'));
  if (csrf) await loadProjects();
});
