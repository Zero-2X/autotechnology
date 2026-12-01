(() => {
  const escape=value=>String(value??'').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
  const labels={unknown:'尚未观察',healthy:'会话就绪（观察）',login_required:'需要登录',verification_required:'需要本人验证',restricted:'风险暂停',paused:'人工暂停'};
  const sources={unknown:'无观察记录',browser:'浏览器观察',operator:'人工记录'};
  function mount(){
    const parent=document.querySelector('#view-accounts');if(!parent)return;
    const panel=document.createElement('section');panel.className='account-health';
    panel.innerHTML='<header><h2>账号健康与停止</h2><button type="button" data-health-refresh>刷新状态</button></header><p>这里展示已记录的观察和运营控制。停止会拦截新的自动动作，已提交任务继续回查；恢复账号不会自动启用回复。</p><div class="account-health-state" data-health-global-state></div><div class="account-health-global"><input aria-label="全局操作原因" placeholder="停止或恢复原因" maxlength="512"><button class="health-stop" type="button" data-health-stop disabled>紧急停止</button><button type="button" data-health-resume disabled>恢复全局操作</button></div><div class="account-health-status" role="status" aria-live="polite"></div><div class="account-health-list"></div>';
    parent.appendChild(panel);
    let report=null,busy=false;
    const status=panel.querySelector('[role=status]'),list=panel.querySelector('.account-health-list'),stop=panel.querySelector('[data-health-stop]'),resume=panel.querySelector('[data-health-resume]');
    const base=()=>String(window.__workflowRuntimeConfig?.apiBase||state.settings.apiBase).replace(/\/$/,'');
    const can=permission=>!window.__consoleCan||window.__consoleCan(permission);
    async function request(path,body){
      const response=await fetch(base()+path,body?{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(body)}:{});
      const payload=await response.json();if(!response.ok)throw Error(payload?.detail?.message||'状态读取或保存失败');return payload.data;
    }
    function render(){
      panel.querySelector('[data-health-global-state]').textContent=report.emergency_stop?`全局已停止 · ${report.emergency_stop_reason||'等待人工处理'}`:'全局停止未启用';
      stop.disabled=busy||!can('operation:run')||report.emergency_stop;
      resume.disabled=busy||!can('identity:create')||!report.emergency_stop;
      list.innerHTML=report.records.map(row=>{
        const paused=!row.enabled||['login_required','verification_required','restricted','paused'].includes(row.health.status);
        return `<article class="account-health-row"><strong>${escape(row.name)} · ${escape(row.platform||'未登记平台')}</strong><p>${!row.enabled?'已停用 · ':''}${escape(labels[row.health.status])} · ${row.actions_blocked?'自动动作已停止':'按现有规则检查执行'}</p><small>${escape(sources[row.health.source])} · ${escape(row.health.observed_at||'尚无时间记录')}</small><small>${escape(row.health.reason||'尚无异常原因记录')} · 回复开关：${row.reply_enabled?'已配置':'关闭'}</small>${can('operation:run')?`<form data-health-account="${escape(row.account_id)}" data-health-action="${paused?'resume':'pause'}"><input name="reason" aria-label="账号操作原因" placeholder="${paused?'填写处理依据后恢复账号':'填写暂停账号的原因'}" required minlength="5" maxlength="512"><button type="submit">${paused?'恢复账号':'暂停账号'}</button></form>`:''}</article>`;
      }).join('');
    }
    async function refresh(){
      if(busy)return;
      try{report=await request('/internal/operations/account-health');render();status.textContent=report.records.length?`已读取 ${report.records.length} 个账号的记录。`:'暂无登记账号。'}
      catch(error){list.innerHTML='';stop.disabled=true;resume.disabled=true;status.textContent=error.message}
    }
    async function change(path,body){
      busy=true;stop.disabled=true;resume.disabled=true;
      panel.querySelectorAll('form button').forEach(button=>button.disabled=true);
      try{await request(path,body);await window.__refreshOperationsPolicy?.();busy=false;await refresh();status.textContent='操作已保存；已提交任务继续按原记录回查。'}
      catch(error){busy=false;await refresh();status.textContent=error.message}
    }
    panel.querySelector('[data-health-refresh]').addEventListener('click',refresh);
    stop.addEventListener('click',()=>{if(report)change('/internal/operations/emergency-stop',{paused:true,reason:panel.querySelector('[aria-label="全局操作原因"]').value.trim()||'运营人员启用紧急停止',expected_revision:report.revision})});
    resume.addEventListener('click',()=>{const reason=panel.querySelector('[aria-label="全局操作原因"]').value.trim();if(reason.length<5){status.textContent='请填写至少 5 字的全局恢复原因';return}change('/internal/operations/emergency-stop',{paused:false,reason,expected_revision:report.revision})});
    panel.addEventListener('submit',event=>{const form=event.target.closest('[data-health-account]');if(!form)return;event.preventDefault();change(`/internal/operations/accounts/${encodeURIComponent(form.dataset.healthAccount)}/${form.dataset.healthAction}`,{reason:form.elements.reason.value,expected_revision:report.revision})});
    refresh();
    setInterval(()=>{if(!document.hidden&&parent.classList.contains('active'))refresh()},15000);
  }
  if(document.readyState==='loading')document.addEventListener('DOMContentLoaded',mount);else mount();
})();
