(() => {
  const host=document.querySelector('#continuousPublishing .panel-body');
  if(!host)return;
  const panel=document.createElement('details');panel.className='browser-scheduling';panel.hidden=true;
  panel.innerHTML=`<summary>浏览器任务容量</summary><p data-scheduling-count role="status"></p><p class="studio-note">同时运行的发布任务受总容量、平台和 Worker 容量限制；同一账号只处理一个发布任务。等待验证或结果未知的任务需要先核对原窗口。</p><form data-scheduling-config><div class="field-row"><div class="field"><label for="browserCapacityTotal">同时运行上限</label><input id="browserCapacityTotal" name="total" type="number" min="1" max="20" required></div><div class="field"><label for="browserCapacityPlatform">默认每平台上限</label><input id="browserCapacityPlatform" name="platform" type="number" min="1" max="20" required></div><div class="field"><label for="browserCapacityWorker">当前 Worker 上限</label><input id="browserCapacityWorker" name="worker" type="number" min="1" max="20" required></div></div><div data-scheduling-platforms class="field-row"></div><button type="submit" class="ghost-btn">保存任务容量</button></form><p data-scheduling-message role="status"></p><button type="button" data-scheduling-refresh class="tiny-btn">刷新任务容量</button><div data-scheduling-active></div><div data-scheduling-events></div>`;
  host.append(panel);
  const configForm=panel.querySelector('[data-scheduling-config]'),list=panel.querySelector('[data-scheduling-active]');
  let snapshot=null,loadedRevision=null,dirty=false,pending=false;
  const can=permission=>!window.__consoleCan||window.__consoleCan(permission);
  const message=value=>panel.querySelector('[data-scheduling-message]').textContent=value;
  const api=async(path,options={})=>{
    const base=String(state.settings.apiBase||'http://127.0.0.1:8000').replace(/\/$/,'');
    const response=await fetch(`${base}/internal/${path}`,options),payload=await response.json();
    if(!response.ok)throw new Error(payload.detail?.message||'任务容量读取或保存失败');
    return payload.data;
  };
  const post=body=>({method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(body)});
  const statusLabels={browser_starting:'正在启动',browser_running:'任务运行中',command_queued:'等待原窗口处理',preparing:'正在准备内容',retrying_publish_surface:'正在打开发布页',visibility_prepared:'正在核对发布范围',draft_prepared:'原窗口等待人工处理',submitting_publish:'正在提交',publish_submitted:'提交后待回查',submitted_unknown:'发布结果待核实',verification_required:'原窗口等待验证',login_required:'等待登录',operator_action_required:'等待人工处理',failed:'任务已中断',verified:'发布结果已核实'};
  function render(data,{reset=false}={}){
    if(!data?.config||!Array.isArray(data.active))return;
    snapshot=data;panel.hidden=false;
    panel.querySelector('[data-scheduling-count]').textContent=`进行中 ${data.counts.total} / ${data.config.total_active} · 当前 Worker ${data.worker_id}：${data.counts.worker} / ${data.config.workers[data.worker_id]||data.config.worker_active}`;
    if(reset||loadedRevision===null||(!dirty&&!configForm.contains(document.activeElement)&&!pending)){
      loadedRevision=data.policy_revision;dirty=false;
      configForm.elements.total.value=data.config.total_active;
      configForm.elements.platform.value=data.config.platform_active;
      configForm.elements.worker.value=data.config.workers[data.worker_id]||data.config.worker_active;
      const platforms=[...new Set([...state.accounts.map(a=>a.platform),...Object.keys(data.config.platforms)])].filter(Boolean).sort();
      panel.querySelector('[data-scheduling-platforms]').innerHTML=platforms.map((p,index)=>`<div class="field"><label for="browserPlatformCapacity${index}">${esc(p)} 单独上限（留空沿用默认）</label><input id="browserPlatformCapacity${index}" data-platform-capacity="${esc(p)}" type="number" min="1" max="20" value="${esc(String(data.config.platforms[p]||''))}" placeholder="默认 ${esc(String(data.config.platform_active))}"></div>`).join('');
    }
    for(const control of configForm.querySelectorAll('input,button'))control.disabled=pending||!can('identity:create');
    // Keep an in-progress closure confirmation intact during queue polling.
    if(!list.querySelector('form')&&!pending){
      list.innerHTML=data.active.map(row=>`<article class="task-row"><div class="task-main"><strong>${esc(row.platform)} · ${esc(state.accounts.find(a=>a.id===row.account_id)?.name||row.account_id)}</strong><small>${esc(row.state==='reserved'?'正在准备任务':row.handoff_abandoned?'启动交接已中断，请核对原窗口':!row.handoff_complete?'正在交接任务':statusLabels[row.result?.status]||'等待原任务状态')} · ${esc(row.worker_id)}</small><small>${esc(row.job_id||(row.legacy_unbound?'原记录未绑定任务 · 内容 '+row.request_key.slice('legacy-unbound:'.length):'尚未交给浏览器'))}</small></div>${(row.job_id||row.legacy_unbound)&&(row.handoff_complete||row.handoff_abandoned)&&can('publish:execute')?`<button type="button" class="tiny-btn" data-release-resource="${esc(row.id)}">登记窗口已关闭</button>`:''}</article>`).join('')||'<p class="studio-note">当前没有浏览器发布任务占用。</p>';
    }
    panel.querySelector('[data-scheduling-events]').innerHTML=data.events.slice(0,5).map(event=>`<p class="studio-note">${esc(event.actor_id)} · ${esc(event.details.reason)} · ${esc(new Date(event.occurred_at*1000).toLocaleString())}</p>`).join('');
  }
  async function refresh(reset=false){try{render(await api('operations/browser-scheduling'),{reset})}catch(error){message(error.message)}}
  configForm.addEventListener('input',()=>{dirty=true});
  configForm.addEventListener('submit',async event=>{
    event.preventDefault();if(pending||!can('identity:create'))return;
    if(!configForm.reportValidity())return;
    pending=true;
    try{
      const policyData=await api('operations/policy'),policy=policyData.policy||policyData;
      if(policy.revision!==loadedRevision)throw new Error('运营规则已变化，请刷新任务容量后再保存');
      const platforms={...snapshot.config.platforms};
      for(const input of configForm.querySelectorAll('[data-platform-capacity]')){
        if(input.value.trim())platforms[input.dataset.platformCapacity]=Number(input.value);
        else delete platforms[input.dataset.platformCapacity];
      }
      const scheduling={...snapshot.config,total_active:Number(configForm.elements.total.value),platform_active:Number(configForm.elements.platform.value),platforms,
        workers:{...snapshot.config.workers,[snapshot.worker_id]:Number(configForm.elements.worker.value)}};
      await api('operations/policy',{...post({...policy,browser_scheduling:scheduling}),method:'PUT'});
      dirty=false;loadedRevision=null;message('任务容量已保存；已有任务继续运行，后续领取使用新容量。');
    }catch(error){message(error.message)}finally{pending=false;await refresh()}
  });
  panel.querySelector('[data-scheduling-refresh]').addEventListener('click',()=>{if(!pending)refresh(true)});
  list.addEventListener('click',event=>{
    const button=event.target.closest('[data-release-resource]');
    if(button&&can('publish:execute')&&!pending){
      const row=snapshot.active.find(r=>r.id===button.dataset.releaseResource);if(!row)return;
      button.parentElement.insertAdjacentHTML('afterend',`<form data-resource-close="${esc(row.id)}" data-job="${esc(row.job_id||'')}"><p class="studio-note">请先关闭这个任务的原浏览器窗口。此登记只释放容量，发布结果仍需单独回查。</p><label><input name="closed" type="checkbox" required>我已关闭原任务窗口</label><div class="field"><label>窗口核对说明<textarea name="reason" minlength="5" maxlength="1000" required></textarea></label></div><button type="submit" class="ghost-btn">确认释放容量</button><button type="button" class="tiny-btn" data-resource-cancel>取消</button></form>`);
      button.disabled=true;
    }
    const cancel=event.target.closest('[data-resource-cancel]');if(cancel&&!pending){cancel.closest('form').remove();render(snapshot)}
  });
  list.addEventListener('submit',async event=>{
    const form=event.target.closest('[data-resource-close]');if(!form)return;
    event.preventDefault();if(pending||!can('publish:execute')||!form.reportValidity())return;
    pending=true;for(const button of form.querySelectorAll('button'))button.disabled=true;
    try{
      const data=await api(`operations/browser-scheduling/${encodeURIComponent(form.dataset.resourceClose)}:release`,post({job_id:form.dataset.job||null,window_closed:form.elements.closed.checked,reason:form.elements.reason.value}));
      form.remove();pending=false;render(data);message('容量已释放；原发布任务和回查记录继续保留。');
    }catch(error){message(error.message)}finally{pending=false;for(const button of form.querySelectorAll('button'))button.disabled=false}
  });
  document.addEventListener('browser-scheduling:update',event=>render(event.detail));
  document.addEventListener('workspace:navigate',event=>{if(event.detail.view==='publishing')refresh()});
})();
