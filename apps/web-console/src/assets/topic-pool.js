/* Human-curated bilingual topic families; source snapshots and rights stay in C01. */
(() => {
  'use strict';
  const $=(selector,root=document)=>root.querySelector(selector);
  const esc=value=>String(value??'').replace(/[&<>"']/g,char=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[char]));
  const can=permission=>!window.__consoleCan||window.__consoleCan(permission);
  const makeKey=()=>crypto.randomUUID?.()||Array.from(crypto.getRandomValues(new Uint8Array(16)),byte=>byte.toString(16).padStart(2,'0')).join('');
  const directionLabels={zh_to_en:'中文 → 英文',en_to_zh:'英文 → 中文'};
  const sourceStates={captured:'待核对',quarantined:'核对中',usable:'材料可用'};
  const rightsStates={unknown:'用途待核验',pending:'用途待核验',verified:'有核验记录',expired:'用途已过期',revoked:'用途已撤销',complaint_hold:'投诉暂停'};
  let families=[],sourceOptions=[],selectedId='',direction='',query='',familyForm=null,candidateFormOpen=false,archivingId='',requestSequence=0;

  function apiBase(){return String(window.__workflowRuntimeConfig?.apiBase||(typeof state!=='undefined'?state.settings?.apiBase:'')||'').replace(/\/$/,'')}
  async function api(path,options={}){
    const response=await fetch(apiBase()+'/internal/topic-pool'+path,options);
    let body;try{body=await response.json()}catch{throw new Error('选题池返回无效响应')}
    if(!response.ok)throw new Error(body?.detail?.message||body?.detail?.code||'选题池操作失败');
    return body.data;
  }
  const post=(data)=>({method:'POST',headers:{'Content-Type':'application/json','Idempotency-Key':makeKey()},body:JSON.stringify(data)});
  function status(message){const node=$('[data-topic-status]');if(node)node.textContent=message}
  function sourceLabel(item){return `${item.title||'无标题'} · ${item.source_locale} · ${sourceStates[item.snapshot_status]||item.snapshot_status} · ${rightsStates[item.rights_status]||item.rights_status}`}
  function renderFamilyList(){
    const host=$('[data-topic-family-list]');if(!host)return;
    host.innerHTML=families.map(family=>`<button type="button" class="topic-family ${selectedId===family.id?'selected':''}" data-topic-family="${esc(family.id)}" aria-pressed="${selectedId===family.id}">
      <strong>${esc(family.canonical_topic)}</strong><span>${family.bidirectional?'双向已覆盖':'待补齐另一方向'}</span><small>${family.candidate_count} 个候选 · ${family.directions.map(item=>directionLabels[item]).join(' / ')||'尚无候选'}</small>
    </button>`).join('')||'<p class="topic-empty">没有匹配的主题系列。可以先新建一个系列。</p>';
  }
  function familyFormMarkup(){
    if(!familyForm||!can('resource:write'))return '';
    const value=familyForm.value;
    return `<form class="topic-form" data-topic-family-form><h3>${familyForm.mode==='edit'?'编辑主题系列':'新建主题系列'}</h3>
      <label>主题名称<input name="canonical_topic" required maxlength="300" value="${esc(value.canonical_topic||'')}"></label>
      <label>编辑说明<textarea name="notes" rows="2" maxlength="2048">${esc(value.notes||'')}</textarea></label>
      <div class="topic-actions"><button class="primary-btn" type="submit">保存系列</button><button class="ghost-btn" type="button" data-topic-cancel-family>取消</button></div></form>`;
  }
  function candidateFormMarkup(){
    if(!candidateFormOpen||!can('resource:write'))return '';
    const sources=sourceOptions.map(item=>`<option value="${esc(item.snapshot_id)}" data-language="${esc(item.source_language)}" ${item.can_add?'':'disabled'}>${esc(sourceLabel(item))}${item.can_add?'':' · 不可加入'}</option>`).join('');
    return `<form class="topic-form" data-topic-candidate-form><h3>加入当前来源快照</h3>
      <label>来源快照<select name="snapshot_id" required><option value="">选择 C01 当前快照</option>${sources}</select></label>
      <div class="topic-form-grid"><label>来源地区<select name="source_region" required><option value="">请选择来源地区</option><option value="CN">中国 · CN</option><option value="US">美国 · US</option><option value="EU">欧盟 · EU</option><option value="GLOBAL">全球 · GLOBAL</option></select></label>
      <label>目标语言<select name="target_locale" required><option value="">请选择目标语言</option><option value="en-US">英文 · en-US</option><option value="zh-CN">中文 · zh-CN</option></select></label></div>
      <label>原创切入角度<textarea name="editorial_angle" rows="3" maxlength="2000" required placeholder="写明本地化后要独立解释的工程问题、经验或观点"></textarea></label>
      <p class="topic-hint">此处只登记人工选题关系；不会自动翻译、生成、评分或发布。加入候选不代表已获得内容使用许可。</p>
      <div class="topic-actions"><button class="primary-btn" type="submit">加入主题系列</button><button class="ghost-btn" type="button" data-topic-cancel-candidate>取消</button></div></form>`;
  }
  function candidateMarkup(candidate){
    const archived=candidate.status==='archived';
    return `<article class="topic-candidate ${archived?'archived':''}"><header><div><span class="topic-direction">${esc(directionLabels[candidate.direction]||candidate.direction)}</span><h4>${esc(candidate.source.title||'固定来源快照')}</h4></div><span class="topic-state">${archived?'已归档':esc(sourceStates[candidate.source.snapshot_status]||candidate.source.snapshot_status)}</span></header>
      <p class="topic-source-meta">${esc(candidate.source.author||'作者未登记')} · ${esc(candidate.source.source_locale||candidate.source_locale)} · 来源地区 ${esc(candidate.source_region)} · 目标 ${esc(candidate.target_locale)}</p>
      <p class="topic-source-meta">权利状态：${esc(rightsStates[candidate.source.rights_status]||candidate.source.rights_status)} · 快照 <code>${esc(candidate.snapshot_id)}</code></p>
      <p class="topic-angle">${esc(candidate.editorial_angle)}</p>
      <div class="topic-actions"><button type="button" class="ghost-btn" data-source-open="${esc(candidate.snapshot_id)}">打开固定快照</button>${!archived&&can('resource:write')?`<button type="button" class="ghost-btn" data-topic-archive="${esc(candidate.id)}">归档候选</button>`:''}</div>
      ${archivingId===candidate.id?`<form class="topic-archive-form" data-topic-archive-form="${esc(candidate.id)}"><label>归档原因<input name="reason" required maxlength="2048" placeholder="写明调整原因"></label><button class="ghost-btn" type="submit">确认归档</button><button class="ghost-btn" type="button" data-topic-cancel-archive>取消</button></form>`:''}
    </article>`;
  }
  function renderDetail(){
    const host=$('[data-topic-family-detail]');if(!host)return;
    const family=families.find(item=>item.id===selectedId);
    if(!family){host.innerHTML=`${familyFormMarkup()}<p class="topic-empty">选择或新建一个系列，再把人工挑选的 C01 快照放入对应方向。</p>`;return}
    const active=family.candidates.filter(item=>item.status==='active'),archived=family.candidates.filter(item=>item.status==='archived');
    host.innerHTML=`${familyFormMarkup()}<header class="topic-detail-head"><div><p>${family.bidirectional?'双向已有来源':'另一方向待补充'}</p><h3>${esc(family.canonical_topic)}</h3><div class="topic-direction-row"><span class="topic-direction-chip ${family.directions.includes('zh_to_en')?'covered':''}">中文 → 英文</span><span class="topic-direction-chip ${family.directions.includes('en_to_zh')?'covered':''}">英文 → 中文</span></div>${family.notes?`<p>${esc(family.notes)}</p>`:''}</div>${can('resource:write')?'<button class="ghost-btn" type="button" data-topic-edit-family>编辑系列</button>':''}</header>
      <section class="topic-lanes"><div class="topic-lane"><h4>中文 → 英文 <small>${active.filter(item=>item.direction==='zh_to_en').length} 个来源</small></h4>${active.filter(item=>item.direction==='zh_to_en').map(candidateMarkup).join('')||'<p class="topic-empty">这一方向还没有候选。</p>'}</div>
      <div class="topic-lane"><h4>英文 → 中文 <small>${active.filter(item=>item.direction==='en_to_zh').length} 个来源</small></h4>${active.filter(item=>item.direction==='en_to_zh').map(candidateMarkup).join('')||'<p class="topic-empty">这一方向还没有候选。</p>'}</div></section>
      ${archived.length?`<details class="topic-archived"><summary>已归档候选 · ${archived.length}</summary>${archived.map(candidateMarkup).join('')}</details>`:''}
      ${can('resource:write')?`<div class="topic-actions"><button type="button" class="primary-btn" data-topic-new-candidate>${candidateFormOpen?'收起候选表单':'添加来源候选'}</button></div>${candidateFormMarkup()}`:''}`;
  }
  async function refresh(){
    const sequence=++requestSequence;status('正在读取双向选题池…');
    const params=new URLSearchParams({status:'active',limit:'100',q:query});if(direction)params.set('direction',direction);
    try{
      const [familyData,sourceData]=await Promise.all([api('/families?'+params),api('/source-options?limit=100')]);
      if(sequence!==requestSequence)return;
      families=familyData.items||[];sourceOptions=sourceData.items||[];
      if(!families.some(item=>item.id===selectedId))selectedId=families[0]?.id||'';
      renderFamilyList();renderDetail();status(`${familyData.total||0} 个主题系列 · ${sourceData.total||0} 个当前中英文来源快照`);
    }catch(error){if(sequence===requestSequence)status(error.message)}
  }
  async function saveFamily(form){
    const data=new FormData(form),value={canonical_topic:String(data.get('canonical_topic')).trim(),notes:String(data.get('notes')||'').trim()};
    const button=form.querySelector('[type=submit]');button.disabled=true;
    try{
      let result;
      if(familyForm?.mode==='edit')result=await api('/families/'+encodeURIComponent(familyForm.item.id),{method:'PUT',headers:{'Content-Type':'application/json','Idempotency-Key':makeKey()},body:JSON.stringify({...value,status:'active',expected_revision:familyForm.item.revision})});
      else result=await api('/families',post(value));
      selectedId=result.id;familyForm=null;status('主题系列已保存。');await refresh();
    }catch(error){status(error.message);button.disabled=false}
  }
  async function saveCandidate(form){
    const family=families.find(item=>item.id===selectedId);if(!family)return;
    const data=new FormData(form),command={snapshot_id:String(data.get('snapshot_id')),source_region:String(data.get('source_region')),
      target_locale:String(data.get('target_locale')),editorial_angle:String(data.get('editorial_angle')).trim()};
    const button=form.querySelector('[type=submit]');button.disabled=true;
    try{await api(`/families/${encodeURIComponent(family.id)}/candidates`,post(command));candidateFormOpen=false;status('候选已加入；来源和用途状态仍以 C01 当前记录为准。');await refresh()}
    catch(error){status(error.message);button.disabled=false}
  }
  async function archiveCandidate(form){
    const candidateId=form.dataset.topicArchiveForm,family=families.find(item=>item.id===selectedId),candidate=family?.candidates.find(item=>item.id===candidateId);
    if(!candidate)return;
    const button=form.querySelector('[type=submit]');button.disabled=true;
    try{await api(`/candidates/${encodeURIComponent(candidateId)}:archive`,post({reason:String(new FormData(form).get('reason')).trim(),expected_revision:candidate.revision}));archivingId='';status('候选已归档，来源快照仍保留。');await refresh()}
    catch(error){status(error.message);button.disabled=false}
  }
  function mount(){
    const view=$('#view-sources');if(!view||$('#topicPoolPanel'))return;
    const panel=document.createElement('section');panel.id='topicPoolPanel';panel.className='topic-pool-panel';
    panel.innerHTML=`<header class="topic-panel-head"><div><p class="topic-eyebrow">EDITORIAL PLANNING</p><h2>双向选题池</h2><p>把人工挑选的中文与英文技术来源放进同一主题系列，查看两边的选题覆盖。</p></div><button type="button" class="primary-btn" data-topic-new-family>新建主题系列</button></header>
      <p class="topic-security-note">候选固定引用 C01 当前快照。加入选题池不代表获准转载或改编；用途状态会随来源库更新。此处不自动翻译、生成、评分或发布。</p>
      <p class="topic-status" data-topic-status role="status" aria-live="polite"></p>
      <div class="topic-toolbar"><input type="search" data-topic-search aria-label="搜索主题系列" placeholder="搜索主题或编辑说明"><select data-topic-direction aria-label="按内容方向筛选"><option value="">全部方向</option><option value="zh_to_en">中文 → 英文</option><option value="en_to_zh">英文 → 中文</option></select><button type="button" class="ghost-btn" data-topic-refresh>刷新</button></div>
      <div class="topic-layout"><aside class="topic-family-list" data-topic-family-list aria-label="主题系列"></aside><section class="topic-family-detail" data-topic-family-detail aria-label="选题系列详情"></section></div>`;
    view.append(panel);
    panel.addEventListener('submit',event=>{
      if(event.target.matches('[data-topic-family-form]')){event.preventDefault();saveFamily(event.target)}
      else if(event.target.matches('[data-topic-candidate-form]')){event.preventDefault();saveCandidate(event.target)}
      else if(event.target.matches('[data-topic-archive-form]')){event.preventDefault();archiveCandidate(event.target)}
    });
    panel.addEventListener('input',event=>{
      if(event.target.matches('[data-topic-search]')){query=event.target.value.trim();clearTimeout(panel._topicSearchTimer);panel._topicSearchTimer=setTimeout(refresh,220)}
    });
    panel.addEventListener('change',event=>{if(event.target.matches('[data-topic-direction]')){direction=event.target.value;refresh()}});
    panel.addEventListener('click',event=>{
      const family=event.target.closest('[data-topic-family]');if(family){selectedId=family.dataset.topicFamily;familyForm=null;candidateFormOpen=false;archivingId='';renderFamilyList();renderDetail();return}
      if(event.target.closest('[data-topic-new-family]')){familyForm={mode:'create',value:{}};candidateFormOpen=false;renderDetail();panel.querySelector('[name=canonical_topic]')?.focus();return}
      if(event.target.closest('[data-topic-edit-family]')){const item=families.find(row=>row.id===selectedId);if(item){familyForm={mode:'edit',item,value:item};renderDetail();panel.querySelector('[name=canonical_topic]')?.focus()}return}
      if(event.target.closest('[data-topic-cancel-family]')){familyForm=null;renderDetail();return}
      if(event.target.closest('[data-topic-new-candidate]')){candidateFormOpen=!candidateFormOpen;renderDetail();return}
      if(event.target.closest('[data-topic-cancel-candidate]')){candidateFormOpen=false;renderDetail();return}
      const archive=event.target.closest('[data-topic-archive]');if(archive){archivingId=archive.dataset.topicArchive;renderDetail();panel.querySelector(`[data-topic-archive-form="${CSS.escape(archivingId)}"] input[name=reason]`)?.focus();return}
      if(event.target.closest('[data-topic-cancel-archive]')){archivingId='';renderDetail();return}
      if(event.target.closest('[data-topic-refresh]'))refresh();
    });
    document.addEventListener('workspace:navigate',event=>{if(event.detail.view==='sources')refresh()});
    if($('#view-sources').classList.contains('active'))refresh();
  }
  if(document.readyState==='loading')document.addEventListener('DOMContentLoaded',mount);else mount();
})();
