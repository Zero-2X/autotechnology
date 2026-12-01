/* Reviewed public-source subscriptions. Collection never starts generation or publishing. */
(() => {
  'use strict';
  const $=(selector,root=document)=>root.querySelector(selector);
  const esc=value=>String(value??'').replace(/[&<>"']/g,char=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[char]));
  const can=permission=>!window.__consoleCan||window.__consoleCan(permission);
  const key=()=>crypto.randomUUID?.()||Array.from(crypto.getRandomValues(new Uint8Array(16)),byte=>byte.toString(16).padStart(2,'0')).join('');
  const labels={draft:'待审核',enabled:'已启用',paused:'已暂停',rss_atom:'RSS / Atom',page_watch:'单页观察',completed:'完成',partial:'部分完成',failed:'失败',interrupted:'中断',running:'运行中',new:'新增',updated:'更新',exact_duplicate:'重复',near_duplicate:'近似重复',changed_near_duplicate:'内容更新且近似',rejected:'已拒绝'};
  const basisLabels={owned:'自有来源声明',permission:'许可来源声明',open_license:'开放许可声明',public_reference:'公开参考声明'};
  let subscriptions=[],selectedId='',runs=[],currentRun=null,editing=null,requestSequence=0;

  function apiBase(){return String(window.__workflowRuntimeConfig?.apiBase||window.state?.settings?.apiBase||'').replace(/\/$/,'')}
  async function api(path,options={}){
    const response=await fetch(apiBase()+'/internal/content/source-collections'+path,options);
    let body;try{body=await response.json()}catch{throw new Error('订阅服务返回无效响应')}
    if(!response.ok)throw new Error(body?.detail?.message||body?.detail?.code||'订阅操作失败');
    return body.data;
  }
  function post(body){return {method:'POST',headers:{'Content-Type':'application/json','Idempotency-Key':key()},body:JSON.stringify(body)}}
  function status(message){const node=$('[data-collection-status]');if(node)node.textContent=message}
  function fmtDate(value){if(!value)return '尚未运行';const date=new Date(value);return Number.isNaN(date.getTime())?value:date.toLocaleString()}
  function runSummary(run){
    if(!run)return '尚无运行记录';
    return `${labels[run.status]||run.status} · 新增 ${run.new||0} · 更新 ${run.updated||0} · 重复 ${run.exact_duplicate||0} · 近似 ${run.near_duplicate||0} · 拒绝 ${run.rejected||0}`;
  }
  function runMarkup(run){
    if(!run)return '<p class="collection-empty">显式检查后，这里会显示运行状态与逐项结果。</p>';
    const decisions=run.decisions||[];
    return `<div class="collection-run-summary"><strong>${esc(labels[run.status]||run.status)}</strong><span>${esc(fmtDate(run.finished_at||run.started_at))}</span><p>${esc(runSummary(run))}</p>${run.error_code?`<small>错误分类：${esc(run.error_code)}</small>`:''}</div>
      ${decisions.length?`<ul class="collection-decisions">${decisions.map(decision=>`<li><div><strong>${esc(labels[decision.status]||decision.status)} · ${esc(decision.title||'未命名项目')}</strong><small>${esc(decision.reason_code||decision.source_url||'已保存为待核对材料')}</small></div>${decision.snapshot_id?`<button type="button" class="ghost-btn" data-source-open="${esc(decision.snapshot_id)}">打开固定快照</button>`:''}</li>`).join('')}</ul>`:'<p class="collection-empty">本次未产生逐项材料记录。</p>'}`;
  }
  function renderList(){
    const host=$('[data-subscription-list]');if(!host)return;
    if(!subscriptions.length){host.innerHTML='<p class="collection-empty">尚未登记公开来源。新增后默认进入待审核状态。</p>';return}
    host.innerHTML=subscriptions.map(item=>`<article class="collection-subscription ${selectedId===item.subscription_id?'selected':''}">
      <button type="button" class="collection-subscription-select" data-subscription-select="${esc(item.subscription_id)}" aria-pressed="${selectedId===item.subscription_id}">
        <strong>${esc(item.url)}</strong><span>${esc(labels[item.type]||item.type)} · ${esc(item.language)} · ${esc(labels[item.status]||item.status)}</span><small>下一次检查 ${esc(fmtDate(item.next_poll_at))}</small>
      </button><p class="collection-small-summary">${esc(runSummary(item.latest_run))}</p></article>`).join('');
  }
  function formMarkup(item=null){
    const value=editing||item||{};const hours=value.interval_seconds?Math.round(value.interval_seconds/3600):24;
    return `<form class="collection-form" data-subscription-form>
      <h3>${editing?'编辑来源订阅':'登记公开来源'}</h3>
      <label>公开 Feed 或网页 URL<input name="url" type="url" maxlength="4096" required value="${esc(value.url||'')}" placeholder="https://example.org/feed.xml"></label>
      <div class="collection-fields"><label>采集类型<select name="type"><option value="rss_atom" ${value.type!=='page_watch'?'selected':''}>RSS / Atom Feed</option><option value="page_watch" ${value.type==='page_watch'?'selected':''}>指定网页观察</option></select></label>
      <label>来源语言<input name="language" maxlength="32" required value="${esc(value.language||'en-US')}" placeholder="en-US"></label>
      <label>采集依据<select name="collection_basis" required><option value="">请选择声明依据</option>${Object.entries(basisLabels).map(([basis,label])=>`<option value="${basis}" ${value.collection_basis===basis?'selected':''}>${label}</option>`).join('')}</select></label>
      <label>间隔（小时）<input name="interval_hours" type="number" min="1" max="168" step="1" required value="${hours}"></label></div>
      <label>采集依据说明<textarea name="collection_note" rows="2" maxlength="2048" required placeholder="记录来源与采集依据。公开可读不代表获得转载或商业使用授权。">${esc(value.collection_note||'')}</textarea></label>
      <label>条款链接（可选）<input name="terms_url" type="url" maxlength="4096" value="${esc(value.terms_url||'')}"></label>
      <label>条款摘录（可选）<textarea name="terms_excerpt" rows="3" maxlength="16000">${esc(value.terms_excerpt||'')}</textarea></label>
      <p class="collection-note">新登记保持待审核；采集结果进入 C01 固定快照并保持待核对，不会自动生成、发布或回复。</p>
      <div class="collection-actions"><button class="primary-btn" type="submit">${editing?'保存修改':'登记待审核订阅'}</button>${editing?'<button class="ghost-btn" type="button" data-edit-cancel>取消编辑</button>':''}</div>
    </form>`;
  }
  function detailMarkup(){
    const host=$('[data-subscription-detail]');if(!host)return;
    const item=subscriptions.find(row=>row.subscription_id===selectedId);
    if(!item){host.innerHTML='<p class="collection-empty">选择一项订阅查看审核、检查记录和固定材料。</p>';return}
    const reasonControl='<label class="collection-reason">处理说明<input maxlength="2048" data-review-reason placeholder="写明审核或暂停依据"></label>';
    host.innerHTML=`<header class="collection-detail-head"><div><p>${esc(labels[item.status]||item.status)} · revision ${item.revision}</p><h3>${esc(item.url)}</h3><p>${esc(labels[item.type]||item.type)} · ${esc(item.language)} · ${esc(basisLabels[item.collection_basis]||item.collection_basis)}</p></div></header>
      <p class="collection-small-summary">最近运行：${esc(runSummary(item.latest_run))}</p>
      <div class="collection-actions collection-control-actions">${can('approval:review')&&item.status==='draft'?'<button type="button" class="primary-btn" data-subscription-action="enable">审核并启用</button>':''}${can('resource:write')&&item.status==='enabled'?'<button type="button" class="ghost-btn" data-subscription-action="pause">暂停订阅</button>':''}${can('resource:write')&&item.status!=='enabled'?'<button type="button" class="ghost-btn" data-subscription-edit>编辑</button>':''}${can('operation:run')&&item.status==='enabled'?'<button type="button" class="ghost-btn" data-subscription-action="run">现在检查</button>':''}${can('resource:read')?'<button type="button" class="ghost-btn" data-runs-refresh>刷新运行记录</button>':''}</div>
      ${(can('approval:review')&&item.status==='draft'||can('resource:write')&&item.status==='enabled')?reasonControl:''}
      <div data-subscription-form-host>${editing?formMarkup(item):''}</div>
      <section class="collection-runs"><h4>运行历史</h4><div class="collection-run-list">${runs.length?runs.map(run=>`<button type="button" class="collection-run-row" data-run-select="${esc(run.run_id)}"><strong>${esc(labels[run.status]||run.status)}</strong><span>${esc(fmtDate(run.finished_at||run.started_at))}</span><small>${esc(runSummary(run))}</small></button>`).join(''):'<p class="collection-empty">暂无检查记录。</p>'}</div>
      <div class="collection-run-detail" data-run-detail>${runMarkup(currentRun||item.latest_run)}</div></section>`;
  }
  async function refresh(){
    const sequence=++requestSequence;status('正在读取订阅…');
    try{
      const data=await api('/subscriptions');if(sequence!==requestSequence)return;
      subscriptions=data.items||[];
      if(!subscriptions.some(item=>item.subscription_id===selectedId))selectedId=subscriptions[0]?.subscription_id||'';
      renderList();
      if(selectedId){const result=await api(`/subscriptions/${encodeURIComponent(selectedId)}/runs?limit=30`);if(sequence!==requestSequence)return;runs=result.items||[];currentRun=runs[0]||null;
        if(currentRun)currentRun=await api(`/runs/${encodeURIComponent(currentRun.run_id)}`)}
      else{runs=[];currentRun=null}
      detailMarkup();status(`${data.total||0} 个来源订阅 · 新登记默认待审核`);
    }catch(error){if(sequence===requestSequence)status(error.message)}
  }
  function serialize(form){
    const data=new FormData(form);return {url:String(data.get('url')).trim(),type:String(data.get('type')),language:String(data.get('language')).trim(),
      collection_basis:String(data.get('collection_basis')),collection_note:String(data.get('collection_note')).trim(),terms_url:String(data.get('terms_url')).trim()||null,
      terms_excerpt:String(data.get('terms_excerpt')).trim(),interval_seconds:Number(data.get('interval_hours'))*3600};
  }
  async function saveForm(form){
    const command=serialize(form),button=form.querySelector('[type=submit]');button.disabled=true;status('正在保存订阅…');
    try{
      if(editing){await api(`/subscriptions/${encodeURIComponent(editing.subscription_id)}`,{method:'PUT',headers:{'Content-Type':'application/json','Idempotency-Key':key()},body:JSON.stringify({...command,expected_revision:editing.revision})});editing=null}
      else await api('/subscriptions',post(command));
      status('订阅已保存。新订阅仍待审核。');await refresh();
    }catch(error){status(error.message);button.disabled=false}
  }
  async function perform(action){
    const item=subscriptions.find(row=>row.subscription_id===selectedId);if(!item)return;
    const reason=$('[data-review-reason]')?.value.trim()||'';
    if(action!=='run'&&!reason){status('请先填写审核或暂停说明。');$('[data-review-reason]')?.focus();return}
    const suffix=action==='run'?'run':action;
    const body=action==='run'?{}:{expected_revision:item.revision,reason};
    status(action==='run'?'正在检查公开来源…':'正在更新订阅状态…');
    try{
      const result=await api(`/subscriptions/${encodeURIComponent(item.subscription_id)}:${suffix}`,post(body));
      if(action==='run'){currentRun=result;status('检查完成；新材料仍处于待核对状态。')}
      else status(action==='enable'?'订阅已审核启用。':'订阅已暂停。');
      await refresh();
    }catch(error){status(error.message)}
  }
  function mount(){
    const view=$('#view-sources');if(!view||$('#sourceCollectionPanel'))return;
    const panel=document.createElement('section');panel.id='sourceCollectionPanel';panel.className='source-collection-panel';
    panel.innerHTML='<header class="collection-panel-head"><div><h2>订阅与采集</h2><p>登记需审核的公开 RSS / Atom 或单页来源，查看每次采集的固定材料与去重结果。</p></div><button type="button" class="primary-btn" data-subscription-new>添加订阅</button></header><p class="collection-security-note">抓取不会自动访问文章链接、调用模型、发布内容或回复消息；公开可读不代表获得改编、转载或商业许可。</p><p class="collection-status" data-collection-status role="status" aria-live="polite"></p><div class="collection-layout"><aside class="collection-subscriptions" aria-label="来源订阅列表" data-subscription-list></aside><section class="collection-detail" aria-label="订阅详情与采集记录" data-subscription-detail></section></div>';
    view.append(panel);
    panel.addEventListener('submit',event=>{if(event.target.matches('[data-subscription-form]')){event.preventDefault();saveForm(event.target)}});
    panel.addEventListener('click',async event=>{
      const select=event.target.closest('[data-subscription-select]');if(select){selectedId=select.dataset.subscriptionSelect;editing=null;currentRun=null;await refresh();return}
      if(event.target.closest('[data-subscription-new]')){editing=null;selectedId='';runs=[];currentRun=null;renderList();const host=$('[data-subscription-detail]');host.innerHTML=`${formMarkup()}<p class="collection-empty">登记后需要审核者启用，运营者才能手动检查。</p>`;return}
      if(event.target.closest('[data-edit-cancel]')){editing=null;detailMarkup();return}
      if(event.target.closest('[data-subscription-edit]')){editing=subscriptions.find(row=>row.subscription_id===selectedId);detailMarkup();return}
      const action=event.target.closest('[data-subscription-action]');if(action){await perform(action.dataset.subscriptionAction);return}
      if(event.target.closest('[data-runs-refresh]')){await refresh();return}
      const runButton=event.target.closest('[data-run-select]');if(runButton){try{currentRun=await api(`/runs/${encodeURIComponent(runButton.dataset.runSelect)}`);const detail=$('[data-run-detail]');if(detail)detail.innerHTML=runMarkup(currentRun)}catch(error){status(error.message)}}
    });
    document.addEventListener('workspace:navigate',event=>{if(event.detail.view==='sources')refresh()});
  }
  if(document.readyState==='loading')document.addEventListener('DOMContentLoaded',mount);else mount();
})();
