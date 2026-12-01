/* Read-only repository evidence. Opening this panel never probes a platform. */
(() => {
  const settings = document.querySelector('#view-settings');
  if (!settings) return;
  const host = document.createElement('details');
  host.className = 'workspace-fold capability-panel';
  host.id = 'browserCapabilities';
  host.innerHTML = `<summary><span>平台能力与验证记录</span><small>浏览器运营 · 实现与验收分开查看</small></summary>
    <div class="panel-body"><p class="studio-note">这里展示当前浏览器实现、内容格式和全局操作限制。未检查具体账号、登录、审批及剩余限额；实际操作仍会重新检查。历史验证不代表当前账号可用。</p>
    <div class="capability-toolbar"><label>平台 <select data-capability-filter aria-label="筛选能力清单平台"><option value="">全部平台</option></select></label><button class="ghost-btn" data-capability-refresh>刷新记录</button></div>
    <p data-capability-status role="status" aria-live="polite"></p><div data-capability-rows></div></div>`;
  settings.appendChild(host);
  const status = host.querySelector('[data-capability-status]');
  const rows = host.querySelector('[data-capability-rows]');
  const select = host.querySelector('[data-capability-filter]');
  const refresh = host.querySelector('[data-capability-refresh]');
  const escape = value => String(value ?? '').replace(/[&<>"']/g, ch => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[ch]));
  let report = null, busy = false;
  function render() {
    rows.innerHTML = report.platforms.filter(p => !select.value || p.platform === select.value).map(p => `<section class="capability-platform"><h3>${escape(p.platform)}</h3><p>${escape(p.notes)}</p><div class="capability-guidance"><p><strong>当前内容格式</strong> ${escape((p.formats || []).join(' · ') || '待记录')}</p><ul>${(p.limitations || []).map(item=>`<li>${escape(item)}</li>`).join('')}</ul><p><strong>人工处理</strong> ${escape(p.manual_fallback || '请在官方页面核对后处理并登记结果。')}</p></div><div class="capability-table-wrap"><table class="data-table"><caption class="capability-caption">${escape(p.platform)} · 能力、操作限制与验证记录</caption><thead><tr><th>能力</th><th>当前操作限制</th><th>实现</th><th>本地验证</th><th>平台验证</th><th>依据</th></tr></thead><tbody>${p.capabilities.map(c => {
      const implementation = {present:'代码已实现',missing:'实现文件缺失',not_implemented:'未实现'}[c.implementation];
      const local = c.local_verification === 'recorded' ? '有验证记录' : c.test_sources === 'present' ? '有测试，待记录验收' : c.test_sources === 'missing' ? '测试文件缺失' : '未记录';
      const references = [...c.implementation_refs.map(r=>({...r,kind:'代码'})),...c.test_refs.map(r=>({...r,kind:'测试'}))];
      const operation = c.operation || {mode:'not_evaluated', reasons:[], requirements:[]};
      const mode = {not_implemented:'未实现',evidence_missing:'实现文件缺失',interactive_login:'操作者登录',not_evaluated:'未读取操作限制',policy_blocked:'当前规则阻止自动操作',conditional:'仍需账号与任务检查',manual_confirmation:'准备后人工确认'}[operation.mode] || '未读取操作限制';
      return `<tr><th scope="row">${escape(c.label)}</th><td class="capability-operation"><strong>${escape(mode)}</strong><ul>${[...operation.reasons,...operation.requirements].map(r=>`<li>${escape(r)}</li>`).join('')}</ul></td><td>${escape(implementation)}</td><td>${escape(local)}</td><td>${c.platform_verification==='historical_record'?'有历史记录 · 未重验':'未记录'}</td><td><details><summary>查看依据</summary><ul>${references.map(r=>`<li>${r.kind}：<code>${escape(r.path)}</code>${r.exists?'':'（缺失）'}</li>`).join('')}${c.evidence.map(e=>`<li>${e.kind==='local_test'?'本地验证':'历史平台记录'} · ${escape(e.date)}<br>${escape(e.scope)}<br><code>${escape(e.reference.path)}</code>${e.reference.exists?'':'（记录文件缺失）'}</li>`).join('')}${!references.length&&!c.evidence.length?'<li>尚无依据</li>':''}</ul></details></td></tr>`;
    }).join('')}</tbody></table></div></section>`).join('');
  }
  async function load() {
    if (busy) return;
    busy = true; refresh.disabled = true; status.textContent = '正在读取仓库记录…';
    const controller = new AbortController();
    const timeout = setTimeout(() => controller.abort(), 15000);
    try {
      const base = String(state.settings.apiBase || 'http://127.0.0.1:8000').replace(/\/$/, '');
      const response = await fetch(base + '/internal/operations/capabilities', {signal:controller.signal, cache:'no-store'});
      const body = await response.json();
      if (!response.ok) throw new Error(body.detail?.message || '无法读取能力清单');
      if (!Array.isArray(body.data?.platforms)) throw new Error('能力清单格式不正确');
      report = body.data;
      const selected = select.value;
      select.innerHTML = '<option value="">全部平台</option>' + report.platforms.map(p=>`<option value="${escape(p.platform)}">${escape(p.platform)}</option>`).join('');
      select.value = report.platforms.some(p=>p.platform===selected) ? selected : '';
      render(); status.textContent = `清单复核日期：${report.reviewed_on} · 操作限制为本次读取快照，变更规则后请刷新 · 未执行平台检查`;
    } catch (error) {
      report = null; rows.innerHTML = '';
      status.textContent = error.name === 'AbortError' ? '读取超时，请确认本地后台运行后重试。' : `读取失败：${error.message}`;
    } finally { clearTimeout(timeout); busy = false; refresh.disabled = false; }
  }
  host.addEventListener('toggle', () => { if (host.open && !report) load(); });
  refresh.addEventListener('click', load);
  select.addEventListener('change', () => { if (report) render(); });
})();
