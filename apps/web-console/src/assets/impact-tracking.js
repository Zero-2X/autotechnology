/* Operator review of source corrections and withdrawals. This module never sends content. */
(() => {
  'use strict';
  const esc=value=>String(value??'').replace(/[&<>"']/g,char=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[char]));
  const base=()=>String(window.__workflowRuntimeConfig?.apiBase||state.settings.apiBase||'http://127.0.0.1:8000').replace(/\/$/,'');
  const key=()=>crypto.randomUUID?.()||Array.from(crypto.getRandomValues(new Uint8Array(16)),value=>value.toString(16).padStart(2,'0')).join('');
  const labels={open:'待处理',completed:'已完结',needs_mapping:'待人工关联',scan_incomplete:'扫描不完整'};
  const basisLabels={current_source_record:'当前来源快照',topic_brief_evidence:'TopicBrief 证据',studio_contribution:'原创贡献记录',draft_revision_source_record:'历史修订来源',draft_revision_topic_brief:'历史修订 TopicBrief',operator_association:'人工关联'};
  const statusLabels={verified:'已人工核实',publish_submitted:'已提交 · 待核实',submitting_publish:'提交中',submitted_unknown:'结果未知',verification_required:'待回查',outcome_unknown:'结果未知',submitted:'已提交 · 待核实',failed:'失败记录',published:'回执标记已发布'};
  const outcomeLabels={draft_updated:'草稿已更正',draft_cancelled:'草稿已取消',correction_verified:'平台更正确认',withdrawal_verified:'平台撤稿确认',retained_with_reason:'人工决定保留',not_found:'尚未找到',pending_review:'待复核'};
  const can=permission=>!window.__consoleCan||window.__consoleCan(permission);
  let activeCase=null, sourceRows=[], caseRows=[];

  async function request(path,options={}){
    const response=await fetch(base()+'/internal/content/impact-tracking'+path,{cache:'no-store',...options});
    let payload={};try{payload=await response.json()}catch{}
    if(!response.ok)throw new Error(payload?.detail?.message||payload?.detail?.code||'影响追踪请求失败');
    return payload.data;
  }
  async function sourceRequest(){
    const response=await fetch(base()+'/internal/content/sources?limit=200',{cache:'no-store'});
    let payload={};try{payload=await response.json()}catch{}
    if(!response.ok)throw new Error(payload?.detail?.message||'来源快照读取失败');
    sourceRows=payload.data?.items||[];
    const select=document.querySelector('[data-impact-source-select]');if(!select)return;
    const prior=select.value;
    select.innerHTML='<option value="">选择当前来源快照…</option>'+sourceRows.map(row=>`<option value="${esc(row.snapshot?.id)}">${esc(row.material?.title||row.source?.canonical_url||'未命名来源')} · ${esc(row.snapshot?.status||'')}</option>`).join('');
    if(sourceRows.some(row=>row.snapshot?.id===prior))select.value=prior;
  }
  function renderCases(){
    const host=document.querySelector('[data-impact-cases]');if(!host)return;
    host.innerHTML=caseRows.length?caseRows.map(item=>`<button type="button" class="impact-case-row" data-impact-open="${esc(item.id)}"><span class="impact-case-kind">${item.issue_type==='withdrawal'?'撤稿':'更正'}</span><span class="impact-case-copy"><strong>${esc(item.source?.title||item.source_snapshot_id)}</strong><small>${esc(item.reason)} · ${new Date(item.created_at).toLocaleString('zh-CN')}</small></span><span class="impact-case-status ${esc(item.status)}">${esc(labels[item.status]||item.status)}</span></button>`).join(''):'<p class="impact-empty">还没有更正或撤稿事件。选择来源快照并填写原因后，可以开始一次可追溯的影响扫描。</p>';
  }
  async function refresh(){
    const status=document.querySelector('[data-impact-status]');if(status)status.textContent='正在读取事件…';
    try{
      const data=await request('/cases');caseRows=data.items||[];renderCases();
      await sourceRequest();if(status)status.textContent=`${caseRows.length} 个事件 · 仅显示本机已保存的关联与回执`;
    }catch(error){if(status)status.textContent=error.message}
  }
  function resolutionForm(item,issueType){
    const options=item.item_type==='draft'
      ?[['draft_updated','草稿已更正'],['draft_cancelled','草稿已取消'],['retained_with_reason','人工决定保留'],['pending_review','待复核']]
      :[[issueType==='withdrawal'?'withdrawal_verified':'correction_verified',issueType==='withdrawal'?'平台撤稿确认':'平台更正确认'],['retained_with_reason','人工决定保留'],['not_found','尚未找到'],['pending_review','待复核']];
    return `<form class="impact-resolve" data-impact-resolve data-item="${esc(item.item_id)}"><label>处置结果<select name="outcome">${options.map(([value,label])=>`<option value="${value}">${label}</option>`).join('')}</select></label><label>核实说明<textarea name="note" required minlength="5" maxlength="2000" rows="2" placeholder="记录核实过程、原因或作品位置"></textarea></label>${item.item_type==='delivery'?'<label>作品链接（可选）<input name="evidence_url" type="url" maxlength="2000" placeholder="https://…"></label>':''}<button class="tiny-btn" type="submit" ${can('approval:review')?'':'disabled'}>保存人工记录</button></form>`;
  }
  function renderItem(item,issueType){
    const bases=(item.match_basis||[]).map(value=>`<span class="impact-basis">${esc(basisLabels[value]||value)}</span>`).join('');
    const deliveries=(item.deliveries||[]).map(delivery=>`<article class="impact-delivery"><header><div><strong>${esc(delivery.platform)} · ${esc(delivery.account_id)}</strong><small>${delivery.receipt_source==='browser_reservation'?'浏览器发布记录':'历史 API bridge 回执'} · ${esc(statusLabels[delivery.status]||delivery.status)}${delivery.record_presence==='not_in_current_receipts'?' · 仅在先前扫描中发现':''}</small></div><code>${esc(delivery.result?.external_id||delivery.job_id||delivery.approval_revision||'无可用作品 ID')}</code></header>${delivery.result?.confirmation?.confirmed_at?`<p class="impact-confirmation">已有人工作品核实 · ${esc(delivery.result.confirmation.confirmed_at)} · 操作者 ${esc(delivery.result.confirmation.actor_id||'未知')}</p>`:''}${resolutionForm(delivery,issueType)}</article>`).join('');
    return `<article class="impact-item"><header class="impact-item-head"><div><span class="impact-kind">${item.item_type==='draft'?'草稿':'发布目标'}</span><strong>${esc(item.title||item.platform||item.content_id)}</strong><small>${item.item_type==='draft'?`ID ${esc(item.content_id)} · 当前状态 ${esc(item.content_status)}${item.current_revision_no?` · 当前修订 v${esc(item.current_revision_no)}`:''}${item.record_presence==='not_in_current_state'?' · 当前草稿列表中已不存在，保留先前关联':''}`:`${esc(item.platform)} · 账号 ${esc(item.account_id)} · ${esc(statusLabels[item.status]||item.status)}`}</small></div>${item.resolution?`<span class="impact-resolved">${esc(outcomeLabels[item.resolution.outcome]||item.resolution.outcome)}</span>`:'<span class="impact-pending">待处理</span>'}</header>${item.item_type==='draft'?`<div class="impact-bases">${bases||'<span class="impact-basis">人工关联</span>'}</div>${item.operator_association_reason?`<p class="impact-operator-link">人工关联理由：${esc(item.operator_association_reason)}</p>`:''}${resolutionForm(item,issueType)}${deliveries?`<div class="impact-deliveries">${deliveries}</div>`:''}`:`${item.receipt_source==='browser_reservation'?'<p class="impact-evidence-note">这是浏览器任务回执；“已提交”或“结果未知”不能证明内容仍在线。请到平台核实后再记录处置。</p>':'<p class="impact-evidence-note">这是既有本地 API bridge 回执的只读记录；追踪不会查询、发布或删除平台内容。</p>'}${resolutionForm(item,issueType)}`}</article>`;
  }
  function renderCase(item){
    activeCase=item;
    const host=document.querySelector('[data-impact-detail]');if(!host)return;
    const warnings=item.latest_scan?.warnings||[];
    const contentOptions=(state.contents||[]).map(row=>`<option value="${esc(row.id)}">${esc(row.title||row.id)} · ${esc(row.status||'')}</option>`).join('');
    const items=item.items||[];
    const counts=items.reduce((total,draft)=>total+1+(draft.deliveries||[]).length,0);
    host.innerHTML=`<div class="impact-detail-head"><div><p>${item.issue_type==='withdrawal'?'撤稿事件':'更正事件'} · ${esc(labels[item.status]||item.status)}</p><h3>${esc(item.source?.title||item.source_snapshot_id)}</h3><small>来源快照 ${esc(item.source_snapshot_id)} · ${esc(item.source?.snapshot_status||'状态未知')} · hash ${esc(item.source?.snapshot_hash||'未知').slice(0,16)}</small></div><button type="button" class="ghost-btn" data-impact-scan="${esc(item.id)}" ${can('approval:review')?'':'disabled'}>重新扫描</button></div><p class="impact-reason">${esc(item.reason)}</p><div class="impact-scan-meta">扫描 #${esc(item.latest_scan?.sequence||0)} · ${esc(item.latest_scan?.scanned_content_count||0)} 篇本机草稿 · ${counts} 个待核实项目 · hash ${esc(item.latest_scan?.scan_hash||'').slice(0,16)}</div>${warnings.length?`<div class="impact-warning"><strong>扫描不完整，暂不能判定无影响</strong><ul>${warnings.map(value=>`<li>${esc(value)}</li>`).join('')}</ul></div>`:''}${items.length?`<div class="impact-items">${items.map(row=>renderItem(row,item.issue_type)).join('')}</div>`:'<div class="impact-empty impact-empty-large">当前扫描没有找到可确认关联。不能据此推断没有影响；可按草稿 ID/标题人工选择并说明关联理由。</div>'}<form class="impact-link-form" data-impact-link data-case="${esc(item.id)}"><strong>人工关联旧稿</strong><div class="impact-link-fields"><label>本机草稿<select name="content_id" required><option value="">选择草稿…</option>${contentOptions}</select></label><label>关联依据<textarea name="reason" required minlength="5" maxlength="2000" rows="2" placeholder="说明你如何确认这篇草稿引用了该来源"></textarea></label></div><button class="tiny-btn" type="submit" ${can('approval:review')?'':'disabled'}>记录人工关联</button></form><details class="impact-history"><summary>扫描和人工处置历史</summary><div>${(item.scan_history||[]).map(scan=>`<p>扫描 #${scan.sequence} · ${new Date(scan.created_at).toLocaleString('zh-CN')} · ${scan.item_count} 篇草稿 · ${scan.complete?'完整':'不完整'} · ${esc(scan.scan_hash.slice(0,16))}</p>`).join('')}${items.flatMap(row=>[row,...(row.deliveries||[])]).flatMap(row=>row.resolution_history||[]).map(entry=>`<p>${new Date(entry.created_at).toLocaleString('zh-CN')} · ${esc(outcomeLabels[entry.outcome]||entry.outcome)} · ${esc(entry.note)} · ${esc(entry.created_by)}</p>`).join('')||'<p>暂无人工处置记录。</p>'}</div></details>`;
  }
  async function openCase(id){
    const host=document.querySelector('[data-impact-detail]');if(host)host.innerHTML='<p class="impact-empty">正在读取关联证据…</p>';
    try{renderCase(await request('/cases/'+encodeURIComponent(id)))}catch(error){if(host)host.innerHTML=`<p class="impact-error">${esc(error.message)}</p>`}
  }
  async function mutate(path,body,button){
    if(button)button.disabled=true;
    try{
      const data=await request(path,{method:'POST',headers:{'Content-Type':'application/json','Idempotency-Key':key()},body:JSON.stringify(body)});
      await refresh();if(data?.id)renderCase(data);else if(activeCase)await openCase(activeCase.id);
      return true;
    }catch(error){const status=document.querySelector('[data-impact-status]');if(status)status.textContent=error.message;return false}
    finally{if(button)button.disabled=false}
  }
  function mount(){
    const view=document.querySelector('#view-content'),toolbar=view?.querySelector('.toolbar');if(!view||!toolbar||document.querySelector('#contentImpactPanel'))return;
    const panel=document.createElement('section');panel.id='contentImpactPanel';panel.className='impact-panel';panel.setAttribute('aria-labelledby','impactTitle');
    panel.innerHTML=`<header class="impact-panel-head"><div><p>来源责任链 · 人工处置</p><h2 id="impactTitle">更正与撤稿追踪</h2><small>按来源快照、证据记录和历史修订扫描草稿；发布回执只读。不会替你发布或删除平台内容。</small></div><button class="ghost-btn" type="button" data-impact-refresh>刷新</button></header><form class="impact-create" data-impact-create><label>来源快照<select data-impact-source-select><option value="">正在读取来源…</option></select></label><label>或输入历史快照 ID<input name="source_snapshot_id" maxlength="200" placeholder="用于当前来源列表中已归档的快照"></label><div class="impact-create-row"><label>事件类型<select name="issue_type"><option value="correction">需要更正</option><option value="withdrawal">需要撤稿</option></select></label><label class="impact-create-reason">情况说明<textarea name="reason" required minlength="5" maxlength="2000" rows="2" placeholder="记录来源更正、授权撤回或投诉情况"></textarea></label><button class="primary-btn" type="submit" ${can('approval:review')?'':'disabled'}>创建追踪事件</button></div></form><p class="impact-status" data-impact-status role="status" aria-live="polite">准备读取本机来源与事件…</p><div class="impact-case-layout"><section aria-label="更正撤稿事件"><h3>事件记录</h3><div data-impact-cases></div></section><section class="impact-detail" data-impact-detail aria-live="polite"><p class="impact-empty">选择一个事件查看影响草稿、发布回执和人工处置记录。</p></section></div>`;
    toolbar.after(panel);
    panel.addEventListener('submit',async event=>{
      if(event.target.matches('[data-impact-create]')){
        event.preventDefault();if(!can('approval:review'))return;
        const form=event.target,formData=new FormData(form),sourceId=String(formData.get('source_snapshot_id')||'').trim()||panel.querySelector('[data-impact-source-select]').value;
        const button=form.querySelector('[type=submit]');button.disabled=true;
        const ok=await mutate('/cases',{source_snapshot_id:sourceId,issue_type:formData.get('issue_type'),reason:formData.get('reason')},button);
        if(ok)form.reset();
      }
      if(event.target.matches('[data-impact-link]')){
        event.preventDefault();if(!can('approval:review'))return;
        const form=event.target,formData=new FormData(form);await mutate(`/cases/${encodeURIComponent(form.dataset.case)}:link`,{content_id:formData.get('content_id'),reason:formData.get('reason')},form.querySelector('[type=submit]'));
      }
      if(event.target.matches('[data-impact-resolve]')){
        event.preventDefault();if(!can('approval:review'))return;
        const form=event.target,formData=new FormData(form),itemId=form.dataset.item;
        const ok=await mutate(`/cases/${encodeURIComponent(activeCase.id)}/items/${encodeURIComponent(itemId)}:resolve`,{outcome:formData.get('outcome'),note:formData.get('note'),evidence_url:formData.get('evidence_url')||''},form.querySelector('[type=submit]'));
        if(ok)await openCase(activeCase.id);
      }
    });
    panel.addEventListener('click',event=>{
      if(event.target.closest('[data-impact-refresh]'))refresh();
      const open=event.target.closest('[data-impact-open]');if(open)openCase(open.dataset.impactOpen);
      const scan=event.target.closest('[data-impact-scan]');if(scan)mutate(`/cases/${encodeURIComponent(scan.dataset.impactScan)}:scan`,{},scan).then(()=>openCase(scan.dataset.impactScan));
    });
    document.addEventListener('impact:prefill',event=>{
      const id=event.detail?.snapshotId;if(!id)return;
      panel.querySelector('[data-impact-source-select]').value='';panel.querySelector('[name="source_snapshot_id"]').value=id;
      panel.scrollIntoView({behavior:'smooth',block:'start'});
    });
    refresh();
  }
  if(document.readyState==='loading')document.addEventListener('DOMContentLoaded',mount);else mount();
  document.addEventListener('workspace:navigate',event=>{if(event.detail?.view==='content')setTimeout(mount,0)});
})();
