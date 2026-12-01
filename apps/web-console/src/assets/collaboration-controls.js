(() => {
  'use strict';
  const settings = document.querySelector('#view-settings .settings-grid');
  const base = window.__workflowRuntimeConfig?.apiBase;
  if (!settings || !base || window.__workflowRuntimeConfig.authenticationRequired === false) return;

  const panel = document.createElement('section');
  panel.className = 'setting-card';
  panel.hidden = true;
  panel.innerHTML = `
    <h3>合作项目</h3>
    <p>向指定合作成员共享纯文本稿件，按版本收集建议和确认。</p>
    <a class="text-link" data-portal target="_blank" rel="noopener noreferrer">打开合作工作区</a>
    <details>
      <summary>管理项目</summary>
      <div class="field"><label>项目<select data-projects></select></label></div>
      <form data-create>
        <div class="field"><label>新项目名称<input name="name" required maxlength="120"></label></div>
        <button class="ghost-btn" type="submit">创建项目</button>
      </form>
      <div data-project hidden>
        <hr>
        <form data-membership>
          <div class="field"><label>合作身份<select name="identity" required></select></label></div>
          <div class="field"><label>项目权限<select name="role"><option value="">撤销访问</option><option value="creator">合作创作者</option><option value="client">客户</option></select></label></div>
          <button class="ghost-btn" type="submit">保存成员权限</button>
        </form>
        <hr>
        <form data-share>
          <div class="field"><label for="collaboration-delivery">稿件</label><select id="collaboration-delivery" name="delivery"></select></div>
          <div class="field"><label>稿件标题<input name="title" required maxlength="512"></label></div>
          <div class="field"><label>稿件正文<textarea name="body" rows="6" required maxlength="20000"></textarea></label></div>
          <label class="approval-check"><input type="checkbox" name="confirmed" required>我已核对内容，可以向本项目成员共享。</label>
          <button class="primary-btn" type="submit">共享新版本</button>
        </form>
        <h4>所选版本反馈</h4>
        <button class="ghost-btn" type="button" data-refresh-feedback hidden>刷新版本反馈</button>
        <ul data-feedback></ul>
      </div>
      <p role="status" data-status></p>
    </details>`;
  settings.append(panel);

  const find = (selector) => panel.querySelector(selector);
  const details = find('details');
  const projectSelect = find('[data-projects]');
  const create = find('[data-create]');
  const projectFields = find('[data-project]');
  const membership = find('[data-membership]');
  const share = find('[data-share]');
  const identity = membership.elements.identity;
  const delivery = share.elements.delivery;
  const feedback = find('[data-feedback]');
  const refreshFeedback = find('[data-refresh-feedback]');
  const status = find('[data-status]');
  const api = new URL('/internal/collaboration/', base);
  find('[data-portal]').href = new URL('/collaboration/', base);
  const labels = { creator: '合作创作者', client: '客户', proposal: '修改建议', approved: '通过', changes_requested: '请求修改' };
  let project, identities = [], currentVersion = 0, pending;
  let createAttempt, shareAttempt;

  function resetDelivery() {
    currentVersion = 0;
    share.elements.title.value = '';
    share.elements.body.value = '';
    share.elements.confirmed.checked = false;
    feedback.replaceChildren();
    refreshFeedback.hidden = true;
    shareAttempt = undefined;
  }

  function clearProject() {
    project = undefined;
    projectFields.hidden = true;
    membership.reset();
    identity.replaceChildren();
    delivery.replaceChildren();
    resetDelivery();
  }

  function updateAccess() {
    panel.hidden = !window.__consoleIsOwner?.();
    if (!panel.hidden) return;
    pending?.abort();
    details.open = false;
    status.textContent = '';
    create.reset();
    createAttempt = undefined;
    projectSelect.replaceChildren();
    clearProject();
    identities = [];
  }

  async function request(path, method = 'GET', body) {
    const signal = pending.signal;
    const response = await fetch(new URL(path, api), {
      method, signal, cache: 'no-store',
      headers: body === undefined ? {} : { 'Content-Type': 'application/json' },
      body: body === undefined ? undefined : JSON.stringify(body),
    });
    const payload = await response.json();
    signal.throwIfAborted();
    if (!response.ok) {
      throw new Error(payload.detail?.message || (typeof payload.detail === 'string' ? payload.detail : '操作未完成，请检查输入后重试'));
    }
    return payload.data;
  }

  async function run(action) {
    if (panel.hidden || pending) return;
    pending = new AbortController();
    const controls = [...panel.querySelectorAll('button, select, input, textarea')];
    controls.forEach((control) => { control.disabled = true; });
    status.textContent = '';
    try {
      await action();
    } catch (error) {
      if (!pending.signal.aborted) status.textContent = error.message;
    } finally {
      controls.forEach((control) => { control.disabled = false; });
      pending = undefined;
    }
  }

  async function loadLists(selected = '') {
    const [projects, users] = await Promise.all([request('projects'), request('identities')]);
    identities = users;
    projectSelect.replaceChildren(new Option('选择项目', ''), ...projects.map((item) => new Option(item.name, item.id)));
    projectSelect.value = selected;
    await loadProject();
  }

  function selectIdentity() {
    membership.elements.role.value = project?.members.find((item) => item.member_id === identity.value)?.role || '';
  }

  function renderMembership(selectedIdentity) {
    identity.replaceChildren(new Option('选择合作身份', ''), ...identities
      .filter((user) => user.active || project.members.some((member) => member.member_id === user.id && member.role))
      .map((user) => {
        const role = project.members.find((member) => member.member_id === user.id)?.role;
        return new Option(`${user.username} · ${labels[role] || '未授权'}${user.active ? '' : '（已停用）'}`, user.id);
      }));
    identity.value = selectedIdentity;
    selectIdentity();
  }

  async function loadProject(selectedDelivery = '', selectedIdentity = '') {
    clearProject();
    if (!projectSelect.value) return;
    project = await request(`projects/${projectSelect.value}`);
    renderMembership(selectedIdentity);
    delivery.replaceChildren(new Option('新稿件', ''), ...project.deliveries.map((item) =>
      new Option(`${item.title} · 版本 ${item.version}`, item.delivery_id)));
    delivery.value = selectedDelivery;
    projectFields.hidden = false;
    if (selectedDelivery) await loadDelivery();
  }

  async function loadDelivery() {
    resetDelivery();
    const item = project?.deliveries.find((row) => row.delivery_id === delivery.value);
    if (!item) return;
    const value = await request(`projects/${project.id}/deliveries/${item.delivery_id}/versions/${item.version}`);
    share.elements.title.value = value.title;
    share.elements.body.value = value.body;
    currentVersion = value.version;
    refreshFeedback.hidden = false;
    renderFeedback(value.feedback);
  }

  function renderFeedback(entries) {
    feedback.replaceChildren();
    for (const entry of entries) {
      const li = document.createElement('li');
      const actor = identities.find((user) => user.id === entry.actor_id)?.username || '合作成员';
      li.textContent = `${actor} · ${labels[entry.kind]}${entry.note ? ` · ${entry.note}` : ''}`;
      feedback.append(li);
    }
    if (!entries.length) {
      const li = document.createElement('li');
      li.textContent = '暂无反馈';
      feedback.append(li);
    }
  }

  document.addEventListener('workflow-console-auth-changed', updateAccess);
  updateAccess();
  details.addEventListener('toggle', () => {
    if (details.open) run(() => loadLists(projectSelect.value));
  });
  projectSelect.addEventListener('change', () => run(() => loadProject()));
  delivery.addEventListener('change', () => run(loadDelivery));
  refreshFeedback.addEventListener('click', () => run(async () => {
    const value = await request(`projects/${project.id}/deliveries/${delivery.value}/versions/${currentVersion}`);
    renderFeedback(value.feedback);
    status.textContent = '反馈已刷新。';
  }));
  identity.addEventListener('change', selectIdentity);
  create.addEventListener('submit', (event) => {
    event.preventDefault();
    run(async () => {
      const name = create.elements.name.value.trim();
      if (createAttempt?.name !== name) createAttempt = { id: crypto.randomUUID(), name };
      const result = await request('projects', 'POST', createAttempt);
      create.reset();
      createAttempt = undefined;
      await loadLists(result.id);
      status.textContent = '项目已创建。';
    });
  });
  membership.addEventListener('submit', (event) => {
    event.preventDefault();
    run(async () => {
      const memberId = identity.value;
      const previous = project.members.find((item) => item.member_id === memberId);
      const next = await request(`projects/${project.id}/members/${memberId}`, 'PUT',
        { role: membership.elements.role.value || null, expected_version: previous?.version || 0 });
      project.members = [...project.members.filter((item) => item.member_id !== memberId), next];
      renderMembership(memberId);
      status.textContent = '成员权限已保存。';
    });
  });
  share.addEventListener('submit', (event) => {
    event.preventDefault();
    run(async () => {
      if (delivery.value && !currentVersion) throw new Error('请重新选择稿件并加载当前版本');
      const title = share.elements.title.value.trim();
      const body = share.elements.body.value.trim();
      if (!delivery.value && (shareAttempt?.title !== title || shareAttempt.body !== body)) {
        shareAttempt = { id: crypto.randomUUID(), title, body };
      }
      const deliveryId = delivery.value || shareAttempt.id;
      await request(`projects/${project.id}/deliveries/${deliveryId}`, 'PUT', {
        title, body,
        expected_version: currentVersion, confirmed: share.elements.confirmed.checked,
      });
      await loadProject(deliveryId, identity.value);
      status.textContent = '稿件版本已共享。';
    });
  });
})();
