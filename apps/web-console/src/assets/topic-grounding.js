/* Manual TopicBrief facts, quotes and evidence links. */
(() => {
  'use strict';
  const $=(selector,root=document)=>root.querySelector(selector);
  const $$=(selector,root=document)=>Array.from(root.querySelectorAll(selector));
  const esc=value=>String(value??'').replace(/[&<>"']/g,char=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[char]));
  const can=permission=>!window.__consoleCan||window.__consoleCan(permission);
  const key=()=>crypto.randomUUID?.()||Array.from(crypto.getRandomValues(new Uint8Array(16)),byte=>byte.toString(16).padStart(2,'0')).join('');
  const labels={draft:'待补证据',locked:'已锁定',approved:'已批准',superseded:'已替代',cancelled:'已取消'};
  let opportunities=[],briefs=[],sources=[],selectedBriefId='',busy=false,lastGroundBody='',lastGroundKey='';
  const evidenceDrafts=new Map();

  function apiBase(){return String(window.__workflowRuntimeConfig?.apiBase||(typeof state!=='undefined'?state.settings?.apiBase:'')||'').replace(/\/$/,'')}
  async function request(path,options={}){
    const response=await fetch(apiBase()+path,{...options,headers:{...(options.body?{'Content-Type':'application/json'}:{}),...(options.headers||{})}});
    let payload={};try{payload=await response.json()}catch{throw new Error('事实底稿服务返回无效响应')}
    if(!response.ok)throw new Error(payload?.detail?.message||payload?.detail?.code||'事实底稿操作失败');
    return payload.data;
  }
  function post(body,idempotencyKey=key(),extra={}){return {method:'POST',headers:{'Idempotency-Key':idempotencyKey,...extra},body:JSON.stringify(body)}}
  function status(message){const node=$('[data-grounding-status]');if(node)node.textContent=message}
  function split(value){return String(value||'').split(',').map(item=>item.trim()).filter(Boolean)}
  function activeBrief(){return briefs.find(item=>item.id===selectedBriefId)||null}
  function showBriefs(){
    const host=$('[data-grounding-briefs]');if(!host)return;
    if(!briefs.length){host.innerHTML='<div class="grounding-empty">还没有事实底稿。先从已入围选题建立一份草稿。</div>';return}
    host.innerHTML=briefs.map(item=>`<button type="button" class="grounding-brief-row ${item.id===selectedBriefId?'selected':''}" data-grounding-open="${esc(item.id)}"><span><strong>${esc(item.canonical_topic||item.problem_statement||item.problem)}</strong><small>${esc(item.version_no)} 版 · ${esc(item.locales?.join('、')||'')} · ${esc(item.grounding_revision?'证据已关联':'待核证')}</small></span><b>${esc(labels[item.status]||item.status)}</b></button>`).join('');
  }
  function createForm(){
    if(!can('resource:write'))return '<p class="grounding-hint">当前身份可查看事实底稿，不能创建草稿。</p>';
    const choices=opportunities.map(item=>`<option value="${esc(item.id)}">${esc(item.canonical_topic||item.title||item.id)} · ${esc(item.score_total??'—')} 分</option>`).join('');
    if(!choices)return '<p class="grounding-hint">当前没有已入围选题。先在“选题评估”中完成审核。</p>';
    return `<form class="grounding-form" data-grounding-create><h3>建立事实底稿</h3><p>先记录受众、问题和原创角度；证据由审核者从 C01 实际快照中逐条定位。</p>
      <label class="grounding-field">已入围选题<select name="opportunity_id" required><option value="">选择选题</option>${choices}</select></label>
      <div class="grounding-grid"><label class="grounding-field">目标角色<input name="audience_role" required maxlength="256" placeholder="例如：后端工程师"></label><label class="grounding-field">经验水平<input name="experience_level" required maxlength="256" placeholder="例如：有生产经验"></label></div>
      <label class="grounding-field">受众要完成的工作<input name="job_to_be_done" required maxlength="256" placeholder="例如：判断该方案是否适合现有系统"></label>
      <label class="grounding-field">要解决的问题<textarea name="problem_statement" required rows="3" maxlength="8192"></textarea></label>
      <label class="grounding-field">原创切入角度<textarea name="original_angle" required rows="3" maxlength="2048"></textarea></label>
      <div class="grounding-grid"><label class="grounding-field">目标语言（逗号分隔）<input name="locales" required value="zh-CN,en-US"></label><label class="grounding-field">目标市场（逗号分隔）<input name="markets" required value="CN,US"></label></div>
      <label class="grounding-field">预期内容渠道（逗号分隔）<input name="expected_channels" required value="技术博客"></label>
      <div class="grounding-claims" data-grounding-claims><article class="grounding-claim-edit" data-claim-row><div class="grounding-claim-head"><strong>核心 Claim 1</strong><button type="button" class="grounding-link" data-claim-remove hidden>移除</button></div><label class="grounding-field">Claim key<input name="claim_key" value="claim-1" required maxlength="128"></label><label class="grounding-field">可核实的技术主张<textarea name="statement" required rows="3" maxlength="8192" placeholder="写成可由来源证据支持或反驳的具体陈述"></textarea></label></article></div>
      <div class="grounding-form-actions"><button class="ghost-btn" type="button" data-claim-add>增加核心 Claim</button><button class="primary-btn" type="submit" ${busy?'disabled':''}>${busy?'保存中…':'保存底稿草稿'}</button></div>
    </form>`;
  }
  function citationRow(brief,claim,planKey){
    const id=claim.claim_key+'|'+planKey, saved=evidenceDrafts.get(id)||{};
    const options=sources.map(item=>`<option value="${esc(item.snapshot.id)}" ${saved.source_snapshot_id===item.snapshot.id?'selected':''}>${esc(item.material?.title||'未命名来源')} · ${esc(item.material?.language||'')} · ${esc(item.snapshot.id.slice(0,8))}</option>`).join('');
    const entry=sources.find(item=>item.snapshot.id===saved.source_snapshot_id);
    const excerpt=entry?.material?.excerpt||'';
    return `<article class="grounding-citation" data-citation="${esc(id)}" data-claim-key="${esc(claim.claim_key)}" data-plan-key="${esc(planKey)}"><header><div><small>证据计划 ${esc(planKey)}</small><strong>${esc(claim.statement)}</strong></div><span>必需</span></header>
      <label class="grounding-field">C01 可用来源快照<select data-citation-source required><option value="">选择当前有核验用途依据的快照</option>${options}</select></label>
      ${entry?`<div class="grounding-source-meta"><strong>${esc(entry.material.title||'来源摘录')}</strong><small>快照 ${esc(entry.snapshot.id)} · rights ${esc(entry.effective_rights?.id||'')}</small><p>在下方摘录中选中一段原文，再点“使用选中文本”。系统会按字符位置生成 locator，并核对 quote 与当前快照完全一致。</p><textarea class="grounding-excerpt" data-citation-excerpt readonly rows="8" aria-label="来源实际摘录">${esc(excerpt)}</textarea></div>`:'<p class="grounding-hint">选择来源后会显示经 hash 校验的实际摘录。</p>'}
      <label class="grounding-field">逐字 quote<textarea data-citation-quote rows="3" maxlength="16384" required>${esc(saved.quote||'')}</textarea></label><div class="grounding-quote-tools"><button type="button" class="ghost-btn" data-use-selection ${entry?'':'disabled'}>使用选中文本</button><label class="grounding-field">同一 quote 出现序号<input data-citation-occurrence type="number" min="0" step="1" value="${esc(saved.occurrence??0)}" required></label></div>
      <small class="grounding-locator" data-citation-locator>${saved.locator?`服务端 locator：${esc(saved.locator)}`:'locator 将由服务端按快照摘录生成'}</small></article>`;
  }
  function groundingForm(brief){
    if(brief.status!=='draft')return '';
    if(!can('approval:review'))return '<p class="grounding-hint">事实录入完成后，需要具备审核权限的人员逐字核证并保存。</p>';
    const claims=(brief.core_claims||[]).map(claim=>(claim.evidence_plan_keys||[]).map(planKey=>citationRow(brief,claim,planKey)).join('')).join('');
    return `<form class="grounding-form" data-grounding-submit><h3>核对 Claim 与原文证据</h3><p>每条核心 Claim 都需要至少一条来源证据。引用范围只用于本次底稿；目标地区和语言将与 C01 当前用途授权逐项核对。</p><div class="grounding-citation-list">${claims||'<p class="grounding-hint">简报没有可关联的 Claim/证据计划。</p>'}</div><div class="grounding-form-actions"><button class="primary-btn" type="submit" ${busy||!claims?'disabled':''}>${busy?'核证中…':'核证并保存事实底稿'}</button></div></form>`;
  }
  function detail(){
    const host=$('[data-grounding-detail]'),brief=activeBrief();if(!host)return;
    if(!brief){host.innerHTML='<div class="grounding-empty">选择一份底稿查看 Claim、证据计划和来源定位。</div>';return}
    const claimRows=(brief.core_claims||[]).map(item=>`<article class="grounding-fact"><small>${esc(item.claim_key)} · ${esc(item.knowledge_claim_id||'待关联 Knowledge Claim')}</small><p>${esc(item.statement)}</p></article>`).join('');
    const evidenceRows=(brief.grounding_snapshot?.evidence||[]).map(item=>`<article class="grounding-evidence-row"><div><strong>${esc(item.claim_key)} → ${esc(item.plan_key)}</strong><small>Evidence ${esc(item.evidence_id)}</small></div><div><span>SourceSnapshot ${esc(item.source_snapshot_id)}</span><span>Rights ${esc(item.rights_record_version_id)}</span><code>${esc(item.locator)}</code></div></article>`).join('');
    const approve=brief.status==='draft'&&brief.grounding_snapshot&&can('approval:review')?`<div class="grounding-form-actions"><button class="primary-btn" type="button" data-grounding-approve="${esc(brief.id)}" data-version="${esc(brief.version_no)}">批准并锁定</button></div>`:'';
    host.innerHTML=`<header class="grounding-detail-head"><div><small>TOPIC BRIEF · v${esc(brief.version_no)}</small><h3>${esc(brief.problem_statement||brief.problem)}</h3><p>${esc(brief.locales?.join('、'))} · ${esc(brief.markets?.join('、'))} · ${esc(labels[brief.status]||brief.status)}</p></div><button class="ghost-btn" type="button" data-grounding-reload>刷新</button></header><section class="grounding-facts"><h4>核心 Claim</h4>${claimRows||'<p class="grounding-hint">暂无 Claim。</p>'}</section><section class="grounding-facts"><h4>Evidence 定位</h4>${evidenceRows||'<p class="grounding-hint">还没有核证过的来源定位。</p>'}${brief.grounding_content_hash?`<details class="grounding-hash"><summary>查看 grounding 快照</summary><code>${esc(brief.grounding_content_hash)}</code><p>package ${esc(brief.grounding_package_id)} · revision ${esc(brief.grounding_revision)}</p></details>`:''}</section>${groundingForm(brief)}${approve}`;
  }
  function render(){
    const host=$('#topicGroundingPanel');if(!host)return;
    host.innerHTML=`<header class="grounding-head"><div><p class="grounding-eyebrow">FACTS & SOURCES</p><h2>事实底稿</h2><p>把入围选题拆成可核验的 Claim，并将每条主张定位到 C01 实际来源快照。内容与引用由人填写；服务端复查 quote、locator 和授权。</p></div><button class="ghost-btn" type="button" data-grounding-refresh>刷新</button></header><p class="grounding-note">Grounding 只保存 Claim/Evidence ID、来源快照/hash、rights version、quote hash 与 locator；来源正文仍留在 C01。目标范围只核验 derivative text，视频用途需在媒体阶段另行核验。</p><p class="grounding-status" data-grounding-status role="status" aria-live="polite"></p><section class="grounding-layout"><div class="grounding-left"><section class="grounding-create">${createForm()}</section><section class="grounding-brief-list"><div class="grounding-section-head"><h3>简报列表</h3><span>${briefs.length} 条</span></div><div data-grounding-briefs></div></section></div><section class="grounding-detail" data-grounding-detail></section></section>`;
    showBriefs();detail();
  }
  async function refresh(){
    status('正在读取入围选题、简报和可用来源快照…');
    try{
      const [opportunityData,briefData,sourceData]=await Promise.all([
        request('/internal/topic-opportunities?status=shortlisted&limit=100&offset=0'),
        request('/internal/topic-briefs?status=all&limit=100&offset=0'),
        request('/internal/content/sources?limit=200&status=usable'),
      ]);
      opportunities=opportunityData.items||[];briefs=briefData.items||[];
      sources=(sourceData.items||[]).filter(item=>item.material_available&&item.effective_rights?.status==='verified');
      if(!briefs.some(item=>item.id===selectedBriefId))selectedBriefId=briefs[0]?.id||'';
      render();status(`${opportunities.length} 个已入围选题 · ${briefs.length} 份简报 · ${sources.length} 个当前有核验用途的来源快照`);
    }catch(error){render();status(error.message)}
  }
  function createBody(form){
    const values=new FormData(form),rows=$$('[data-claim-row]',form),claims=rows.map((row,index)=>{
      const claim_key=String(row.querySelector('[name="claim_key"]')?.value||'').trim(),statement=String(row.querySelector('[name="statement"]')?.value||'').trim();
      return {claim_key,statement,evidence_plan_keys:[`plan-${index+1}`]};
    });
    const evidence_plan=claims.map((claim,index)=>({key:`plan-${index+1}`,required:true,evidence_refs:[]}));
    return {opportunity_id:String(values.get('opportunity_id')),content:{
      audience:{role:String(values.get('audience_role')).trim(),experience_level:String(values.get('experience_level')).trim(),job_to_be_done:String(values.get('job_to_be_done')).trim()},
      problem_statement:String(values.get('problem_statement')).trim(),core_claims:claims,evidence_plan,
      original_angle:String(values.get('original_angle')).trim(),locales:split(values.get('locales')),
      markets:split(values.get('markets')),expected_channels:split(values.get('expected_channels')),
    }};
  }
  async function createBrief(form){
    const body=createBody(form);
    if(!body.content.core_claims.length||body.content.core_claims.some(item=>!item.statement||!item.claim_key)){status('每条核心 Claim 都需要唯一 key 和具体主张。');return}
    if(new Set(body.content.core_claims.map(item=>item.claim_key)).size!==body.content.core_claims.length){status('Claim key 不能重复。');return}
    busy=true;render();status('正在保存 TopicBrief 草稿…');
    try{
      const result=await request('/internal/topic-briefs',post(body));
      selectedBriefId=result.brief.id;form.reset();evidenceDrafts.clear();await refresh();status('底稿草稿已保存。下一步由审核者关联并核证 C01 原文。');
    }catch(error){status(error.message)}finally{busy=false;render()}
  }
  function countOccurrences(text,quote,before){
    let count=0,at=0;
    while((at=text.indexOf(quote,at))>=0&&at<before){count++;at+=1}
    return count;
  }
  function syncDraftFromForm(form){
    $$('.grounding-citation',form).forEach(card=>{
      const id=card.dataset.citation;
      evidenceDrafts.set(id,{source_snapshot_id:card.querySelector('[data-citation-source]')?.value||'',
        quote:card.querySelector('[data-citation-quote]')?.value||'',
        occurrence:Number(card.querySelector('[data-citation-occurrence]')?.value||0)});
    });
  }
  async function ground(form){
    const brief=activeBrief();if(!brief)return;
    syncDraftFromForm(form);const evidence=[];
    for(const card of $$('.grounding-citation',form)){
      const draft=evidenceDrafts.get(card.dataset.citation);
      if(!draft?.source_snapshot_id||!draft.quote){status('每个 Claim/plan 都需要选择可用来源，并从原文摘录逐字 quote。');return}
      evidence.push({claim_key:card.dataset.claimKey,plan_key:card.dataset.planKey,
        source_snapshot_id:draft.source_snapshot_id,quote:draft.quote,occurrence:draft.occurrence});
    }
    const body={expected_version_no:brief.version_no,evidence};
    const encoded=JSON.stringify(body);
    if(lastGroundBody!==brief.id+':'+encoded){lastGroundBody=brief.id+':'+encoded;lastGroundKey=key()}
    busy=true;render();status('正在核对原文位置、当前来源状态和用途授权…');
    try{
      const result=await request(`/internal/topic-briefs/${encodeURIComponent(brief.id)}:ground`,post(body,lastGroundKey,{'X-Actor-Type':'user'}));
      selectedBriefId=result.brief.id;lastGroundBody='';lastGroundKey='';await refresh();status('Claim/Evidence 已核证并绑定到事实底稿。');
    }catch(error){status(error.message)}finally{busy=false;render()}
  }
  async function approve(button){
    const brief=activeBrief();if(!brief)return;
    busy=true;render();status('正在重新核验来源、证据与当前授权并批准…');
    try{
      await request(`/v1/topic-briefs/${encodeURIComponent(brief.id)}/approve`,{method:'POST',headers:{'Idempotency-Key':key(),'If-Match':`"${brief.version_no}"`,'X-Actor-Type':'user'}});
      await refresh();status('简报已批准并锁定；后续修改需建立新版本。');
    }catch(error){status(error.message)}finally{busy=false;render()}
  }
  function addClaim(form){
    const host=form.querySelector('[data-grounding-claims]'),count=$$('[data-claim-row]',host).length+1;
    const article=document.createElement('article');article.className='grounding-claim-edit';article.dataset.claimRow='';
    article.innerHTML=`<div class="grounding-claim-head"><strong>核心 Claim ${count}</strong><button type="button" class="grounding-link" data-claim-remove>移除</button></div><label class="grounding-field">Claim key<input name="claim_key" value="claim-${count}" required maxlength="128"></label><label class="grounding-field">可核实的技术主张<textarea name="statement" required rows="3" maxlength="8192"></textarea></label>`;
    host.append(article);
  }
  function mount(){
    const view=$('#view-sources');if(!view||$('#topicGroundingPanel'))return;
    const panel=document.createElement('section');panel.id='topicGroundingPanel';panel.className='topic-grounding-panel';view.append(panel);
    panel.addEventListener('submit',event=>{
      if(event.target.matches('[data-grounding-create]')){event.preventDefault();createBrief(event.target)}
      else if(event.target.matches('[data-grounding-submit]')){event.preventDefault();ground(event.target)}
    });
    panel.addEventListener('input',event=>{const card=event.target.closest?.('.grounding-citation');if(card){syncDraftFromForm(event.target.form);lastGroundBody=''}});
    panel.addEventListener('change',event=>{
      const card=event.target.closest?.('.grounding-citation');
      if(card&&event.target.matches('[data-citation-source]')){
        syncDraftFromForm(event.target.form);render();
      }
    });
    const useSelection=event=>{
      const button=event.target.closest?.('[data-use-selection]');if(!button)return;
      const card=button.closest('.grounding-citation'),excerpt=card?.querySelector('[data-citation-excerpt]'),quoteInput=card?.querySelector('[data-citation-quote]');
      if(!excerpt||!quoteInput||excerpt.selectionEnd<=excerpt.selectionStart){status('先在来源摘录中选中一段原文。');return}
      const quote=excerpt.value.slice(excerpt.selectionStart,excerpt.selectionEnd),occurrence=countOccurrences(excerpt.value,quote,excerpt.selectionStart);
      quoteInput.value=quote;card.querySelector('[data-citation-occurrence]').value=String(occurrence);
      syncDraftFromForm(card.closest('form'));status('已填入所选原文；locator 将由服务端生成。');
    };
    panel.addEventListener('click',async event=>{
      const open=event.target.closest?.('[data-grounding-open]');if(open){selectedBriefId=open.dataset.groundingOpen;render();return}
      const add=event.target.closest?.('[data-claim-add]');if(add){addClaim(add.closest('form'));return}
      const remove=event.target.closest?.('[data-claim-remove]');if(remove){remove.closest('[data-claim-row]')?.remove();return}
      const selection=event.target.closest?.('[data-use-selection]');if(selection){useSelection(event);return}
      if(event.target.closest?.('[data-grounding-refresh]')||event.target.closest?.('[data-grounding-reload]')){await refresh();return}
      const approveButton=event.target.closest?.('[data-grounding-approve]');if(approveButton)await approve(approveButton);
    });
    document.addEventListener('workspace:navigate',event=>{if(event.detail.view==='sources')refresh()});
    refresh();
  }
  if(document.readyState==='loading')document.addEventListener('DOMContentLoaded',mount,{once:true});else mount();
})();
