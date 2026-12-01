(() => {
  const escape = value => String(value ?? '').replace(/[&<>"']/g, c => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
  const labels = {wait_existing_job:'原任务仍在运行，继续等待',retry_pre_submit:'已有提交前失败证据，可处理后重试',check_previous_submission:'请到对应账号的平台页面核实',confirmed:'已由运营人员核实'};
  function mount() {
    const parent = document.querySelector('#view-publishing');
    if (!parent) return;
    const panel = document.createElement('section');
    panel.className = 'browser-recovery';
    panel.innerHTML = '<header><h2>发布恢复</h2><button type="button" data-recovery-refresh>查询原任务</button></header><p>查询不会重新发布。确认时请先在对应账号的平台页面查看作品，再填写作品 ID 和核实说明。</p><div class="browser-recovery-status" role="status" aria-live="polite"></div><div class="browser-recovery-list"></div>';
    parent.appendChild(panel);
    const status = panel.querySelector('[role=status]'), list = panel.querySelector('.browser-recovery-list'), button = panel.querySelector('[data-recovery-refresh]');
    const base = () => String(window.__workflowRuntimeConfig?.apiBase || state.settings.apiBase).replace(/\/$/,'');
    async function refresh() {
      button.disabled = true;
      status.textContent = '正在读取原任务…';
      try {
        const response = await fetch(`${base()}/internal/operations/browser-recovery`);
        if (!response.ok) throw new Error('读取失败，请检查登录和后台连接。');
        const records = (await response.json()).data.records;
        const canConfirm = !window.__consoleCan || window.__consoleCan('publish:execute');
        list.innerHTML = records.map(row => `<article class="browser-recovery-row"><strong>${escape(row.platform)} · ${escape(row.account_id)}</strong><small>内容 ${escape(row.content_id)} · 任务 ${escape(row.job_id || '尚未绑定')}</small><p>${escape(labels[row.recovery_action] || '等待核实')}${row.external_id ? ' · 作品 ID：'+escape(row.external_id) : ''}</p>${row.verification_source==='operator_confirmation'?`<small>人工核实 · ${escape(row.confirmation?.confirmed_at)} · 操作者 ${escape(row.confirmation?.actor_id)}</small>`:''}${canConfirm&&row.job_id&&row.status!=='verified'?`<form data-recovery-confirm="${escape(row.job_id)}"><input name="external_id" aria-label="作品 ID" placeholder="平台作品 ID" required maxlength="200"><input name="note" aria-label="核实说明" placeholder="在哪个账号页面核实了这条作品" required minlength="5" maxlength="1000"><button type="submit">确认已发布</button></form>`:''}</article>`).join('');
        status.textContent = records.length ? `已读取 ${records.length} 条任务；未创建新的发布任务。` : '暂无浏览器发布任务。';
      } catch (error) {
        list.innerHTML = '';
        status.textContent = error.message;
      } finally { button.disabled = false; }
    }
    button.addEventListener('click', refresh);
    panel.addEventListener('submit', async event => {
      const form = event.target.closest('[data-recovery-confirm]');
      if (!form) return;
      event.preventDefault();
      const submit = form.querySelector('button');
      submit.disabled = true;
      try {
        const response = await fetch(`${base()}/internal/operations/browser-recovery/${encodeURIComponent(form.dataset.recoveryConfirm)}:confirm`, {method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({external_id:form.elements.external_id.value,note:form.elements.note.value})});
        const payload = await response.json();
        if (!response.ok) throw new Error(payload?.detail?.message || '保存核实记录失败');
        await refresh();
        await window.__recoverBrowserDeliveries?.();
      } catch (error) { status.textContent = error.message; submit.disabled = false; }
    });
    refresh();
  }
  if (document.readyState==='loading') document.addEventListener('DOMContentLoaded',mount); else mount();
})();
