/* Persistent source material UI. Owner: team/content-studio + team/web-console. */
(() => {
  'use strict';
  const $=s=>document.querySelector(s),esc=v=>String(v??'').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
  const can=p=>!window.__consoleCan||window.__consoleCan(p);
  const states={captured:'已保存 · 待核对',quarantined:'隔离核对中',usable:'材料可用',expired:'已过期',revoked:'已撤销',blocked:'已停止使用'};
  const rights={pending:'用途依据待核验',verified:'有已核验用途记录',expired:'用途依据已过期',revoked:'用途依据已撤销',complaint_hold:'投诉暂停'};
  const bases={unknown:'依据待确认',owned:'自有材料声明',permission:'许可采集声明',open_license:'开放许可声明',public_reference:'公开参考声明'};
  let selected=null,formMode=false,offset=0,sequence=0,detailSequence=0;
  async function api(path='',options={}){
    const controller=new AbortController(),timer=setTimeout(()=>controller.abort(),12000);
    try{
      const base=String(window.__workflowRuntimeConfig?.apiBase||state.settings.apiBase).replace(/\/$/,'');
      const response=await fetch(base+'/internal/content/sources'+path,{...options,signal:controller.signal});
      const payload=await response.json();if(!response.ok)throw new Error(payload?.detail?.message||'来源库请求失败');return payload.data;
    }catch(error){if(error.name==='AbortError')throw new Error('请求结果尚未确认；表单已保留，可按原内容重试');throw error}
    finally{clearTimeout(timer)}
  }
  const key=()=>crypto.randomUUID?.()||Array.from(crypto.getRandomValues(new Uint8Array(16)),v=>v.toString(16).padStart(2,'0')).join('');
  const post=(value,keyValue=key())=>({method:'POST',headers:{'Content-Type':'application/json','Idempotency-Key':keyValue},body:JSON.stringify(value)});
  const message=value=>{$('#sourceLibraryStatus').textContent=value};
  const csv=value=>String(value||'').split(/[,，\n]/).map(v=>v.trim()).filter(Boolean);
  function input(name,label,value='',extra=''){return `<label>${esc(label)}<input name="${name}" value="${esc(value)}" ${extra}></label>`}
  async function refresh(){
    const seq=++sequence,query=new URLSearchParams({limit:'20',offset:String(offset),q:$('#sourceLibrarySearch').value,language:$('#sourceLibraryLanguage').value,status:$('#sourceLibraryFilter').value});
    message('正在读取来源…');
    try{
      const data=await api('?'+query);if(seq!==sequence)return;
      $('#sourceLibraryNew').disabled=!can('resource:write');
      $('#sourceLibraryList').innerHTML=(data.items||[]).map(entry=>`<button type="button" data-source-open="${esc(entry.snapshot.id)}" aria-pressed="${selected?.snapshot.id===entry.snapshot.id}"><strong>${esc(entry.material?.title||entry.source.canonical_url||'待补录来源')}</strong><span>${esc(entry.material?.author||'未登记作者')} · ${esc(entry.material?.language||'未登记语言')}</span><small>${esc(states[entry.snapshot.status])}${entry.material_available?'':' · 缺少实际材料'}</small></button>`).join('')||'<p class="source-empty">没有匹配的来源。可登记实际摘录和采集依据。</p>';
      $('#sourceLibraryPrevious').disabled=offset===0;$('#sourceLibraryNext').disabled=offset+20>=(data.total||0);
      message(`${data.total||0} 个来源 · 当前 ${data.items?.length||0} 个`);
      if(!selected&&!formMode&&data.items?.length)showEntry(data.items[0]);
    }catch(error){if(seq===sequence)message(error.message)}
  }
  async function openEntry(id){
    if(formMode){message('请先保存或取消当前登记，填写内容仍保留。');return}
    const seq=++detailSequence;
    try{const entry=await api('/snapshots/'+encodeURIComponent(id));if(seq===detailSequence&&!formMode)showEntry(entry)}catch(error){if(seq===detailSequence)message(error.message)}
  }
  function showEntry(entry){
    selected=entry;formMode=false;const m=entry.material,s=entry.snapshot,record=entry.rights_record,latest=entry.rights_versions?.at(-1);
    for(const row of document.querySelectorAll('[data-source-open]'))row.setAttribute('aria-pressed',String(row.dataset.sourceOpen===s.id));
    const actions=[];
    if(s.status==='captured'&&can('resource:write'))actions.push(['quarantine','送入核对']);
    if(can('approval:review')){
      if(s.status==='quarantined')actions.push(['mark_usable','确认材料可用']);
      if(['captured','quarantined','usable'].includes(s.status))actions.push(['block','停止使用'],['expire','标记过期'],['revoke','撤销材料']);
    }
    $('#sourceLibraryDetail').innerHTML=`<header class="source-detail-head"><div><p>${esc(states[s.status])}</p><h2>${esc(m?.title||'缺少实际材料')}</h2><p>${esc(m?.author||'未登记作者')} · ${esc(m?.language||'未登记语言')}</p></div><div class="source-detail-actions"><button type="button" class="ghost-btn" data-source-track-impact="${esc(s.id)}" ${can('approval:review')?'':'disabled'}>追踪影响</button><button type="button" class="ghost-btn" data-source-use ${!m||s.status!=='usable'||!can('resource:write')?'disabled':''}>用于创作</button></div></header>
      <p class="source-note">${esc(record?rights[record.status]:'尚无用途核验记录')}。材料可用与用途授权分别记录；生成时按目标范围重新检查。</p>
      <p class="source-url">${esc(entry.source.canonical_url||'手工来源，无外部链接')}</p>
      <h3>实际来源摘录</h3><pre class="source-excerpt">${esc(m?.excerpt||'只有旧来源元数据，需新增实际材料快照。')}</pre>
      <details class="source-disclosure"><summary>快照与采集依据</summary><p>${esc(m?bases[m.collection_basis]:'依据未登记')} · ${esc(m?.collection_note||'')}</p><p>${esc(m?.terms_url||'无条款链接')}</p><pre>${esc(m?.terms_excerpt||'未登记条款摘录，不能据此完成用途核验。')}</pre><p>快照 ${esc(s.id)} · revision ${entry.revision}<br>材料 SHA-256 ${esc(s.content_hash)}<br>摘录 SHA-256 ${esc(entry.excerpt_hash||'未保存')}</p></details>
      <div class="source-row"><button type="button" class="ghost-btn" data-source-history>查看快照历史</button><button type="button" class="ghost-btn" data-source-new-snapshot ${!can('resource:write')||['blocked','revoked'].includes(entry.source.status)?'disabled':''}>新增材料快照</button></div><div data-source-history-list></div>
      ${actions.length?`<form data-source-state><h3>处理材料状态</h3><label>处理动作<select name="action">${actions.map(([a,t])=>`<option value="${a}">${t}</option>`).join('')}</select></label>${input('reason','处理依据','','required maxlength="2048"')}<button class="ghost-btn">保存状态</button></form>`:''}
      <section class="source-rights"><h3>用途记录</h3>${(entry.rights_versions||[]).map(v=>`<details class="source-disclosure"><summary>v${v.version_no} · ${esc(rights[v.status])}</summary><p>${esc(v.rights_holder)} · ${esc(v.permitted_use)}<br>地区：${esc(v.permitted_regions.join(', '))}<br>语言：${esc(v.permitted_locales.join(', '))}<br>媒介：${esc(v.permitted_media.join(', '))}</p><p>证据：${esc(v.license_ref||v.contract_ref||v.evidence_object_refs.join(', '))}<br>条款哈希：${esc(v.terms_snapshot_hash||'缺失')}<br>绑定快照：${esc(v.source_snapshot_ids.join(', '))}<br>核验人：${esc(v.verified_by||'尚未核验')}</p></details>`).join('')||'<p>尚未登记用途记录。填写采集声明不会自动变成已核验授权。</p>'}
      ${can('resource:write')&&m?`<details class="source-disclosure"><summary>登记新的用途依据</summary><form data-source-rights>${input('rights_holder','权利人',m.author,'required maxlength="512"')}${input('license_ref','许可引用（可填公开许可链接）','','maxlength="2048"')}${input('contract_ref','合同引用','','maxlength="2048"')}<label>其他证据引用<textarea name="evidence_object_refs" rows="2" placeholder="每行一项，不填密码或临时认证链接"></textarea></label>${input('permitted_regions','许可地区（逗号分隔）','GLOBAL','required')}${input('permitted_locales','许可语言（逗号分隔）',m.language,'required')}${input('permitted_media','许可媒介（text、video 等，逗号分隔）','text','required')}<label>许可用途<select name="permitted_use"><option value="research">仅研究</option><option value="derivative">衍生与改写</option><option value="commercial">商业用途</option></select></label>${input('valid_from','起始时间（UTC，可选）','','placeholder="2026-11-02T00:00:00Z"')}${input('valid_to','到期时间（UTC，可选）','','placeholder="2027-11-02T00:00:00Z"')}<p>记录先进入待核验。${m.terms_excerpt?'已有条款摘录。':'当前缺少条款摘录，请先新增快照补齐。'}</p><button class="primary-btn">保存待核验版本</button></form></details>`:''}
      ${can('approval:review')&&(latest?.status==='pending'||entry.effective_rights?.status==='verified')?`<form data-source-rights-action><h3>核验或暂停用途</h3><label>动作<select name="action">${latest?.status==='pending'?'<option value="verify">核验最新待核版本</option>':''}${entry.effective_rights?.status==='verified'?'<option value="revoke">撤销当前依据</option><option value="hold_complaint">投诉暂停</option><option value="expire">标记当前依据过期</option>':''}</select></label>${input('reason','核验或暂停说明','','required maxlength="2048"')}<button class="ghost-btn">保存用途处理</button></form>`:''}</section>`;
  }
  function captureForm(previous=null){
    if(formMode||!can('resource:write'))return;formMode=true;++detailSequence;const m=previous?.material||{};
    $('#sourceLibraryDetail').innerHTML=`<form data-source-capture><h2>${previous?'新增不可变快照':'登记来源材料'}</h2><p class="source-note">采集依据是操作者声明，另行核验用途范围后才能显示已核验记录。</p>${input('title','标题',m.title||'','required maxlength="300"')}${input('author','作者',m.author||'','maxlength="200"')}${input('language','来源语言',m.language||'zh-CN','required maxlength="32"')}${input('topics','主题（逗号分隔）',(m.topics||[]).join(', '))}${input('source_url','来源链接',previous?.source.canonical_url||'','maxlength="4096" '+(previous?'readonly':''))}${input('published_at','来源发布时间（原文标注，可选）',m.published_at||'','maxlength="64"')}<label>采集方式<select name="method"><option value="manual">手工粘贴实际摘录</option><option value="public_preview">显式读取一次公开摘要</option></select></label><label>采集依据<select name="collection_basis">${Object.entries(bases).map(([v,t])=>`<option value="${v}" ${m.collection_basis===v?'selected':''}>${t}</option>`).join('')}</select></label><label>采集依据说明<textarea name="collection_note" required maxlength="2048" rows="3">${esc(m.collection_note||'')}</textarea></label><label>实际摘录<textarea name="excerpt" required maxlength="16000" rows="6">${esc(m.excerpt||'')}</textarea></label>${input('terms_url','条款或使用依据链接',m.terms_url||'','maxlength="4096"')}<label>条款摘录（用途核验需要）<textarea name="terms_excerpt" maxlength="16000" rows="3">${esc(m.terms_excerpt||'')}</textarea></label><div class="source-row"><button class="primary-btn" data-source-save>保存实际快照</button><button type="button" class="ghost-btn" data-source-cancel>取消</button></div></form>`;
    const form=$('[data-source-capture]');form.dataset.sourceId=previous?.source.id||'';
    form.elements.method.addEventListener('change',()=>{const fetching=form.elements.method.value==='public_preview';form.elements.excerpt.required=!fetching;form.elements.excerpt.disabled=fetching;form.querySelector('[data-source-save]').textContent=fetching?'读取并保存快照':'保存实际快照'});
  }
  async function submit(form){
    const button=form.querySelector('button');button.disabled=true;
    try{
      let path='',value=Object.fromEntries(new FormData(form));
      if(form.matches('[data-source-capture]')){
        value.topics=csv(value.topics);if(value.method==='public_preview')value.excerpt='';
        path=form.dataset.sourceId?'/'+encodeURIComponent(form.dataset.sourceId)+'/snapshots':'';
      }else if(form.matches('[data-source-state]')){path='/snapshots/'+selected.snapshot.id+':'+value.action;value={reason:value.reason,expected_revision:selected.revision}}
      else if(form.matches('[data-source-rights]')){
        for(const key of ['evidence_object_refs','permitted_regions','permitted_locales','permitted_media'])value[key]=csv(value[key]);
        for(const key of ['license_ref','contract_ref','valid_from','valid_to'])if(!value[key])delete value[key];
        value.expected_version=selected.rights_versions?.at(-1)?.version_no||0;path='/snapshots/'+selected.snapshot.id+'/rights';
      }else{
        const version=value.action==='verify'?selected.rights_versions.at(-1):selected.effective_rights;
        path='/snapshots/'+selected.snapshot.id+'/rights/'+version.id+':'+value.action;value={reason:value.reason,expected_version:version.version_no};
      }
      const encoded=JSON.stringify(value);if(form.dataset.requestBody!==encoded){form.dataset.requestBody=encoded;form.dataset.requestKey=key()}
      const entry=await api(path,post(value,form.dataset.requestKey));showEntry(entry);await refresh();message('记录已保存；未执行发布或回复。');
    }catch(error){message(error.message)}finally{if(button.isConnected)button.disabled=false}
  }
  function mountView(){
    const view=document.createElement('section');view.id='view-sources';view.className='view';
    view.innerHTML='<div class="page-head"><div><h1>来源库</h1><p>保存实际摘录、采集依据与用途记录，供内容创作反复引用。</p></div><button class="primary-btn" id="sourceLibraryNew" disabled>登记来源</button></div><div class="toolbar"><input class="search" id="sourceLibrarySearch" aria-label="搜索来源" placeholder="搜索标题、作者、链接或主题"><select class="select" id="sourceLibraryLanguage" aria-label="来源语言"><option value="">全部语言</option><option>zh-CN</option><option>en-US</option></select><select class="select" id="sourceLibraryFilter" aria-label="材料状态"><option value="">全部状态</option>'+Object.entries(states).map(([v,t])=>`<option value="${v}">${t}</option>`).join('')+'</select><button class="ghost-btn" id="sourceLibraryRefresh">刷新</button></div><p id="sourceLibraryStatus" role="status" aria-live="polite"></p><div class="source-library-layout"><aside aria-label="来源列表"><div id="sourceLibraryList"></div><div class="source-row"><button class="ghost-btn" id="sourceLibraryPrevious" disabled>上一页</button><button class="ghost-btn" id="sourceLibraryNext" disabled>下一页</button></div></aside><section id="sourceLibraryDetail" aria-label="来源详情"><p class="source-empty">选择一个来源，或登记实际材料。</p></section></div>';
    $('.content').append(view);$('#sourceLibraryNew').addEventListener('click',()=>captureForm());$('#sourceLibraryRefresh').addEventListener('click',refresh);
    let timer;$('#sourceLibrarySearch').addEventListener('input',()=>{clearTimeout(timer);offset=0;timer=setTimeout(refresh,250)});
    for(const id of ['sourceLibraryLanguage','sourceLibraryFilter'])$('#'+id).addEventListener('change',()=>{offset=0;refresh()});
    $('#sourceLibraryPrevious').onclick=()=>{offset=Math.max(0,offset-20);refresh()};$('#sourceLibraryNext').onclick=()=>{offset+=20;refresh()};
    view.addEventListener('submit',event=>{
      if(!event.target.matches('[data-source-capture], [data-source-state], [data-source-rights], [data-source-rights-action]'))return;
      event.preventDefault();submit(event.target);
    });
    view.addEventListener('click',async event=>{
      const open=event.target.closest('[data-source-open]');if(open)return openEntry(open.dataset.sourceOpen);
      const track=event.target.closest('[data-source-track-impact]');if(track){showView('content');setTimeout(()=>document.dispatchEvent(new CustomEvent('impact:prefill',{detail:{snapshotId:track.dataset.sourceTrackImpact}})),0);return}
      if(event.target.closest('[data-source-new-snapshot]'))return captureForm(selected);
      if(event.target.closest('[data-source-cancel]')){formMode=false;if(selected)showEntry(selected);else $('#sourceLibraryDetail').innerHTML='<p class="source-empty">登记已取消。</p>';return}
      if(event.target.closest('[data-source-history]'))try{const data=await api('/'+selected.source.id+'/snapshots');view.querySelector('[data-source-history-list]').innerHTML=data.items.map(e=>`<button class="ghost-btn" data-source-open="${esc(e.snapshot.id)}">${esc(e.snapshot.captured_at)} · ${esc(states[e.snapshot.status])}</button>`).join('')}catch(error){message(error.message)}
      if(event.target.closest('[data-source-use]')){showView('content');$('#newContentBtn').click();$('#modalBody').dataset.librarySnapshotId=selected.snapshot.id;$('#modalContentTitle').value=(selected.material.title||'').slice(0,160)}
    });
    document.addEventListener('workspace:navigate',event=>{if(event.detail.view==='sources')refresh()});
  }
  function mountPicker(){
    const studio=$('#studioOptions'),body=$('#modalBody');if(!studio||$('#sourceLibraryPicker'))return;
    const picker=document.createElement('section');picker.id='sourceLibraryPicker';picker.className='source-picker';
    picker.innerHTML='<label>引用固定来源快照<select id="studioLibrarySnapshot"><option value="">手工填写或原创起稿</option></select></label><div class="source-row"><input aria-label="查找可用来源" placeholder="按标题、作者或主题查找"><button type="button" class="ghost-btn" data-picker-refresh>查找来源</button></div><div class="source-picker-scope"><label>声明目标地区<input id="studioSourceRegion" value="GLOBAL"></label><label>内容用途<select id="studioSourceUse"><option value="derivative">衍生与改写</option><option value="commercial">商业用途</option></select></label></div><p role="status">选择后按服务端材料生成；用途范围会再次核对。</p>';
    studio.before(picker);const select=$('#studioLibrarySnapshot'),status=picker.querySelector('[role=status]');let manual=null,chosen='',requestId=0;
    $('#studioSourceRegion').value=body.dataset.sourceRegion||'GLOBAL';$('#studioSourceUse').value=body.dataset.sourceUse||'derivative';
    const sync=()=>$('#studioSourceText').dispatchEvent(new Event('input',{bubbles:true}));
    async function choose(id){
      const version=++requestId;
      if(!id){if(manual){$('#studioSourceUrl').value=manual.url;$('#studioSourceText').value=manual.text;$('#studioRightsBasis').value=manual.basis}chosen='';body.dataset.librarySnapshotId='';$('#studioSourceUrl').readOnly=false;$('#studioSourceText').readOnly=false;$('#studioRightsBasis').disabled=false;$('#studioImportSource').disabled=false;sync();return}
      try{
        const entry=await api('/snapshots/'+encodeURIComponent(id));if(version!==requestId||!picker.isConnected)return;
        if(!entry.material_available)throw new Error('该记录缺少实际材料，不能引用');
        if(!chosen)manual={url:$('#studioSourceUrl').value,text:$('#studioSourceText').value,basis:$('#studioRightsBasis').value};
        if(![...select.options].some(o=>o.value===id))select.add(new Option(entry.material.title+' · 固定快照',id));
        select.value=id;chosen=id;body.dataset.librarySnapshotId=id;
        $('#studioSourceUrl').value=entry.material.source_url||'';$('#studioSourceText').value=entry.material.excerpt;$('#studioRightsBasis').value='';
        $('#studioSourceUrl').readOnly=true;$('#studioSourceText').readOnly=true;$('#studioRightsBasis').disabled=true;$('#studioImportSource').disabled=true;
        status.textContent=`${states[entry.snapshot.status]} · ${entry.rights_record?rights[entry.rights_record.status]:'用途待核验'}；生成时复查。`;sync();
      }catch(error){if(version===requestId&&picker.isConnected){status.textContent=error.message;select.value=chosen}}
    }
    async function choices(){
      try{const q=picker.querySelector('input[aria-label]').value;const data=await api('?limit=200&status=usable&q='+encodeURIComponent(q));const previous=chosen||body.dataset.librarySnapshotId||'';
        select.innerHTML='<option value="">手工填写或原创起稿</option>'+(data.items||[]).map(e=>`<option value="${esc(e.snapshot.id)}">${esc(e.material?.title||'待补录')} · ${esc(e.material?.language||'')}</option>`).join('');if(previous)await choose(previous);
      }catch(error){status.textContent=error.message}
    }
    select.addEventListener('change',()=>choose(select.value));picker.querySelector('[data-picker-refresh]').onclick=choices;
    picker.addEventListener('input',sync);picker.addEventListener('change',sync);choices();
  }
  function mount(){mountView();window.__workspaceRender.subscribe('modal','source-picker',mountPicker)}
  if(document.readyState==='loading')document.addEventListener('DOMContentLoaded',mount);else mount();
})();
