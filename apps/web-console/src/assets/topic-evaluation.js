/* Human-entered topic scoring; the server owns weights and current-rights checks. */
(() => {
  'use strict';
  const $=(selector,root=document)=>root.querySelector(selector);
  const esc=value=>String(value??'').replace(/[&<>"']/g,char=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[char]));
  const can=permission=>!window.__consoleCan||window.__consoleCan(permission);
  const key=()=>crypto.randomUUID?.()||Array.from(crypto.getRandomValues(new Uint8Array(16)),byte=>byte.toString(16).padStart(2,'0')).join('');
  const labels={demand:'需求强度',relevance:'受众相关性',evidence_availability:'证据可用性',differentiation:'差异化',timeliness:'时效性',cost:'制作成本',risk:'内容风险'};
  const statusLabels={proposed:'待评估',shortlisted:'已入围',deferred:'已暂缓',rejected:'已淘汰',expired:'已过期',briefed:'已建立底稿',captured:'已采集',scored:'已评分',approved:'已审核',in_production:'制作中',monitoring:'观察中',refresh:'待更新',retired:'已归档'};
  let families=[],config=null,opportunities=[],filter='all',query='',selectedFamily='',busy=false;

  function apiBase(){return String(window.__workflowRuntimeConfig?.apiBase||(typeof state!=='undefined'?state.settings?.apiBase:'')||'').replace(/\/$/,'')}
  async function request(path,options={}){
    const response=await fetch(apiBase()+path,{...options,headers:{...(options.body?{'Content-Type':'application/json'}:{}),...(options.headers||{})}});
    let payload={};try{payload=await response.json()}catch{throw new Error('选题评估服务返回无效响应')}
    if(!response.ok)throw new Error(payload?.detail?.message||payload?.detail?.code||'选题评估操作失败');
    return payload.data;
  }
  const command=(body,extra={})=>({method:'POST',headers:{'Idempotency-Key':key(),...extra},body:JSON.stringify(body)});
  function setStatus(message){const node=$('[data-evaluation-status]');if(node)node.textContent=message}
  function localDateTime(date){const local=new Date(date.getTime()-date.getTimezoneOffset()*60000);return local.toISOString().slice(0,16)}
  function familyOptions(){return families.map(item=>`<option value="${esc(item.id)}" ${item.id===selectedFamily?'selected':''}>${esc(item.canonical_topic)} · ${item.candidate_count} 个候选</option>`).join('')}
  function candidateChoices(){
    const family=families.find(item=>item.id===selectedFamily),candidates=(family?.candidates||[]).filter(item=>item.status==='active');
    if(!family)return '<p class="evaluation-hint">先选择一个 C03 主题系列。</p>';
    if(!candidates.length)return '<p class="evaluation-hint">当前系列没有活动候选。</p>';
    return `<div class="evaluation-candidates">${candidates.map(item=>`<label class="evaluation-candidate"><input type="checkbox" name="candidate_ids" value="${esc(item.id)}" checked><span><strong>${esc(item.source?.title||'未命名来源')}</strong><small>${esc(item.source_locale)} → ${esc(item.target_locale)} · ${esc(item.source_region)} · ${esc(item.editorial_angle)}</small><small>当前记录：${esc(item.source?.rights_status||'未知')} · 快照 ${esc(item.snapshot_id)}</small></span></label>`).join('')}</div>`;
  }
  function scoreForm(){
    if(!can('resource:write'))return '<p class="evaluation-hint">当前身份可查看评估记录，不能提交评分。</p>';
    const fields=Object.entries(labels).map(([name,label])=>`<label class="evaluation-score"><span>${label}<small>0–100</small></span><input type="number" name="${name}" min="0" max="100" step="1" value="60" required></label>`).join('');
    const weights=config?.weights||{};
    return `<form data-evaluation-form><div class="evaluation-form-grid"><label class="evaluation-field evaluation-family">主题系列<select name="family_id" required><option value="">选择活动系列</option>${familyOptions()}</select></label><label class="evaluation-field"><span>评估有效期（本地时间）</span><input type="datetime-local" name="expires_at" value="${localDateTime(new Date(Date.now()+30*86400000))}" required></label></div><div class="evaluation-subhead"><div><h3>选择活动候选</h3><p>评分输入由编辑填写；候选来源、地区与当前权利状态由服务端读取。</p></div></div><div data-evaluation-candidates>${candidateChoices()}</div><div class="evaluation-subhead"><div><h3>七项人工评分</h3><p>使用 ${esc(config?.scoring_version||'topic-score-v1')} 固定权重。分数可在提交前手动调整。</p></div></div><div class="evaluation-weights">${Object.entries(weights).map(([name,value])=>`<span>${esc(labels[name]||name)} <b>${esc(value)}</b></span>`).join('')}</div><div class="evaluation-scores">${fields}</div><button class="primary-btn" type="submit" ${busy?'disabled':''}>${busy?'提交中…':'保存评估快照'}</button></form>`;
  }
  function scoreDetails(item){
    const snapshot=item.score_snapshot||{},components=snapshot.score_components||{},deductions=snapshot.deductions||{},signals=snapshot.signal_inputs?.signals||[];
    const rows=Object.entries(labels).map(([name,label])=>`<span>${label}<b>${esc(components[name]??'—')}</b></span>`).join('');
    const sources=(item.candidate_refs||[]).map(ref=>`<li><strong>${esc(ref.title||'C03 候选')}</strong><small>${esc(ref.status||'不可用')} · 当前权利 ${esc(ref.rights_status||'未知')} · r${esc(ref.candidate_revision)}</small></li>`).join('');
    const rights=deductions.rights_blocked?'<span class="evaluation-alert">评分快照记录：来源权利或证据阻止入围</span>':signals.length?'<span class="evaluation-good">评分快照时来源权利满足入围条件；入围时还会重新核验</span>':'';
    const actions=[];
    if(item.status==='proposed'&&can('approval:review'))actions.push(`<button class="tiny-btn" data-evaluation-action="shortlist" data-id="${esc(item.id)}" data-version="${item.version}">人工入围</button>`);
    if(['proposed','shortlisted'].includes(item.status)&&can('resource:write')){
      actions.push(`<button class="tiny-btn" data-evaluation-action="defer" data-id="${esc(item.id)}" data-version="${item.version}">暂缓</button>`);
      actions.push(`<button class="tiny-btn danger" data-evaluation-action="reject" data-id="${esc(item.id)}" data-version="${item.version}">淘汰</button>`);
    }
    if(item.status==='deferred'&&can('resource:write'))actions.push(`<button class="tiny-btn" data-evaluation-action="resume" data-id="${esc(item.id)}" data-version="${item.version}">恢复评估</button>`);
    return `<article class="evaluation-card"><header><div><p class="evaluation-eyebrow">${esc(item.scoring_version)} · v${esc(item.version)}</p><h3>${esc(item.title||item.canonical_topic)}</h3><small>${esc(item.family_id||'未关联系列')} · ${esc(new Date(item.created_at||snapshot.created_at).toLocaleString('zh-CN',{hour12:false}))}</small></div><div class="evaluation-total"><b>${esc(item.score_total)}</b><span>${esc(statusLabels[item.status]||item.status)}</span></div></header><div class="evaluation-breakdown">${rows}</div><p class="evaluation-reason">${esc(snapshot.reasoning||'未提供评分说明')} · 成本扣分 ${esc(deductions.cost??'—')} · 风险扣分 ${esc(deductions.risk??'—')}</p>${rights}${sources?`<ul class="evaluation-source-list">${sources}</ul>`:''}<details class="evaluation-snapshot"><summary>查看不可变评分快照</summary><p>快照 SHA-256：<code>${esc(snapshot.content_hash||item.score_snapshot_hash||'')}</code></p><p>输入 SHA-256：<code>${esc(snapshot.input_snapshot_hash||'')}</code></p><p>有效期至 ${esc(item.expires_at||'')}</p></details>${can('resource:write')||can('approval:review')?`<div class="evaluation-actions">${actions.join('')||'<small>当前状态没有可执行操作</small>'}</div>`:''}</article>`;
  }
  function render(){
    const host=$('#topicEvaluationPanel');if(!host)return;
    const form=host.querySelector('[data-evaluation-form]');
    const history=opportunities.length?opportunities.map(scoreDetails).join(''):'<div class="evaluation-empty">还没有评估记录。选择活动系列和候选，手工填写评分后即可创建第一条快照。</div>';
    host.innerHTML=`<header class="evaluation-head"><div><p class="evaluation-eyebrow">EDITORIAL DECISIONS</p><h2>选题评估</h2><p>复用已有确定性评分器，保存可复算快照；只有具备审核权限的人员可以人工入围。</p></div><button type="button" class="ghost-btn" data-evaluation-refresh>刷新</button></header><p class="evaluation-note">模型不会填写分数、调整分值或代替人工决策。评分只引用 C03 候选；提交 shortlist 前会重新核验 C01 当前快照、用途和权利证据。</p><p class="evaluation-status" data-evaluation-status role="status" aria-live="polite">${esc(busy?'正在保存评分…':'')}</p><section class="evaluation-editor"><div class="evaluation-section-heading"><div><h3>新建人工评估</h3><p>每次重评创建独立快照；旧记录保留并可暂缓、淘汰或恢复。</p></div></div>${scoreForm()}</section><section class="evaluation-history"><div class="evaluation-history-head"><div><h3>历史评估</h3><p>当前组织内的历史评分及当时保存的权利证据状态。</p></div><div class="evaluation-filters"><select aria-label="按状态筛选" data-evaluation-filter><option value="all">全部状态</option>${Object.entries(statusLabels).map(([value,label])=>`<option value="${value}" ${filter===value?'selected':''}>${label}</option>`).join('')}</select><input type="search" aria-label="搜索主题" placeholder="搜索主题" data-evaluation-query value="${esc(query)}"></div></div><div class="evaluation-list">${history}</div></section>`;
    if(form){const input=form.querySelector('[name=family_id]');if(input)input.value=selectedFamily}
  }
  async function refresh(){
    setStatus('正在读取评分配置、活动候选和历史评估…');
    try{
      const params=new URLSearchParams({status:filter,q:query,limit:'100',offset:'0'});
      const [familyData,scoring,history]=await Promise.all([
        request('/internal/topic-pool/families?status=active&limit=100'),
        request('/internal/topic-opportunities/scoring-config'),
        request('/internal/topic-opportunities?'+params),
      ]);
      families=familyData.items||[];config=scoring;opportunities=history.items||[];
      if(!families.some(item=>item.id===selectedFamily))selectedFamily=families[0]?.id||'';
      render();setStatus(`${opportunities.length} 条评估记录 · ${families.length} 个活动主题系列 · 权重版本 ${config.scoring_version}`);
    }catch(error){setStatus(error.message);render()}
  }
  async function submit(form){
    const data=new FormData(form),candidateIds=Array.from(form.querySelectorAll('[name=candidate_ids]:checked'),item=>item.value);
    if(!candidateIds.length){setStatus('至少选择一个活动候选。');return}
    const scores=Object.fromEntries(Object.keys(labels).map(name=>[name,Number(data.get(name))]));
    busy=true;render();setStatus('正在保存人工评分与不可变快照…');
    try{
      const expiresAt=new Date(String(data.get('expires_at'))).toISOString();
      const result=await request('/internal/topic-opportunities:score-family',command({family_id:String(data.get('family_id')),candidate_ids:candidateIds,scores,expires_at:expiresAt}));
      setStatus(`已保存评估快照：总分 ${result.opportunity.score_total}。`);await refresh();
    }catch(error){setStatus(error.message)}finally{busy=false;render()}
  }
  async function act(button){
    const action=button.dataset.evaluationAction,item=opportunities.find(row=>row.id===button.dataset.id);if(!item)return;
    const labelsForAction={shortlist:'人工入围理由',defer:'暂缓理由',reject:'淘汰理由'};
    const needsReason=action!=='resume',reason=needsReason?window.prompt(`请填写${labelsForAction[action]}：`):'';
    if(needsReason&&(!reason||!reason.trim()))return;
    button.disabled=true;setStatus('正在保存人工状态决定…');
    try{
      const isShortlist=action==='shortlist';
      await request(`/internal/topic-opportunities/${encodeURIComponent(item.id)}:${action}`,command(isShortlist?{expected_version:item.version,decision_reason:reason.trim()}:{expected_version:item.version,...(reason?{reason:reason.trim()}:{})},isShortlist?{'X-Actor-Type':'user'}:{}));
      setStatus('人工决定已保存，并记录了版本与事件。');await refresh();
    }catch(error){setStatus(error.message);button.disabled=false}
  }
  function mount(){
    const view=$('#view-sources');if(!view||$('#topicEvaluationPanel'))return;
    const panel=document.createElement('section');panel.id='topicEvaluationPanel';panel.className='topic-evaluation-panel';
    panel.innerHTML='<p class="evaluation-status" data-evaluation-status role="status" aria-live="polite">正在初始化选题评估…</p>';view.append(panel);
    panel.addEventListener('submit',event=>{if(event.target.matches('[data-evaluation-form]')){event.preventDefault();submit(event.target)}});
    panel.addEventListener('change',event=>{
      if(event.target.matches('[name=family_id]')){selectedFamily=event.target.value;render()}
      if(event.target.matches('[data-evaluation-filter]')){filter=event.target.value;refresh()}
    });
    panel.addEventListener('input',event=>{if(event.target.matches('[data-evaluation-query]')){query=event.target.value.trim();clearTimeout(panel._evaluationQueryTimer);panel._evaluationQueryTimer=setTimeout(refresh,240)}});
    panel.addEventListener('click',event=>{const button=event.target.closest('[data-evaluation-action]');if(button)act(button);else if(event.target.closest('[data-evaluation-refresh]'))refresh()});
    document.addEventListener('workspace:navigate',event=>{if(event.detail.view==='sources')refresh()});
    if($('#view-sources').classList.contains('active'))refresh();else render();
  }
  if(document.readyState==='loading')document.addEventListener('DOMContentLoaded',mount);else mount();
})();
