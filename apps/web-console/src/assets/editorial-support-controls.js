(() => {
  const mount=()=>{
    const host=document.querySelector('#view-settings .settings-grid');
    if(!host||document.querySelector('#editorialSupportControls'))return;
    const stylesheet=document.createElement('link');stylesheet.rel='stylesheet';stylesheet.href='assets/support-knowledge.css';document.head.append(stylesheet);
    const card=document.createElement('div');card.className='setting-card';card.id='editorialSupportControls';
    card.innerHTML='<h3>写作、GEO 与客服知识</h3><p>写作偏好用于之后的新草稿；已发布记录保留。来源与实体信息随草稿保存。</p><div class="field"><label>写作偏好</label><textarea id="writingPreference" rows="3" placeholder="直白、具体、有观点，开头从读者的问题说起"></textarea></div><div class="field"><label>客服知识所属账号</label><select id="supportKnowledgeAccount"></select></div><div class="field"><label>该账号绑定的已验证知识核</label><select id="supportKnowledgeCore"><option value="">未绑定（只生成需人工复核的草稿）</option></select><small id="supportKnowledgeCoreStatus" role="status" aria-live="polite"></small></div><div class="field"><label>构建客服知识核</label><p>从有效的已核验事实中选择。系统会再次检查证据与权限；仅验证成功后可绑定到当前账号。</p><input id="supportClaimSearch" type="search" placeholder="筛选事实内容"><div id="supportClaimList" class="studio-note" role="group" aria-label="可用于构建知识核的事实">正在载入已核验事实…</div><div style="display:flex;gap:10px;flex-wrap:wrap;margin-top:10px"><button class="ghost-btn" id="refreshSupportClaims">刷新事实</button><button class="primary-btn" id="buildSupportCore">创建并验证知识核</button></div><small id="supportCoreBuildStatus" role="status" aria-live="polite"></small></div><div class="field"><label>回复口吻</label><select id="supportReplyTone"><option value="concise">简短直白</option><option value="friendly">轻松友好</option><option value="professional">清楚稳重</option></select></div><div class="field"><label>人工整理的客服知识（尚未关联核验证据）</label><textarea id="supportKnowledgeText" rows="6" placeholder="问：价格是多少？&#10;答：填写运营人员确认的草稿答案。&#10;此处文字未绑定已核验来源；生成结果必须人工复核。"></textarea></div><p>手填知识用于生成待复核草稿，不会被标成已核实事实；缺少证据、投诉或退款消息会转人工。这里不自动开启平台回复。</p><button class="primary-btn" id="saveEditorialKnowledge">保存写作与客服知识</button>';
    host.appendChild(card);
    const automation=document.createElement('div');automation.className='setting-card';automation.id='automationControlCard';
    automation.innerHTML='<h3>自动发布保护</h3><p>时区使用运营规则中的时区。时段和间隔是本地控制，不代表平台安全额度。</p><div class="field"><label>允许时段（逗号分隔）</label><input id="automationWindows" placeholder="10:00-13:00,18:00-21:00"></div><div class="field"><label>同账号最小间隔（小时）</label><input id="automationInterval" type="number" min="0" max="168"></div><div class="field"><label>最低文案质量分</label><input id="automationScore" type="number" min="0" max="100"></div><label><input id="automationQuality" type="checkbox"> 发布前检查来源、模板句与文案质量</label><p id="manualPlatformsNote"></p><button class="primary-btn" id="saveAutomationControls">保存发布保护</button>';
    host.appendChild(automation);
    const base=()=>String(state.settings.apiBase||'http://127.0.0.1:8000').replace(/\/$/,'');
    fetch(base()+'/internal/operations/policy').then(response=>response.json()).then(payload=>{
      const controls=payload.data?.automation_controls||{};
      document.querySelector('#automationWindows').value=(controls.publish_windows||[]).join(',');
      document.querySelector('#automationInterval').value=(controls.min_publish_interval_seconds||0)/3600;
      document.querySelector('#automationScore').value=controls.minimum_editorial_score||0;
      document.querySelector('#automationQuality').checked=controls.quality_required===true;
      document.querySelector('#manualPlatformsNote').textContent='人工操作平台：'+(payload.data?.manual_only_platforms||[]).join('、');
    }).catch(()=>{});
    document.querySelector('#saveAutomationControls').addEventListener('click',async()=>{
      try{
        const previous=await fetch(base()+'/internal/operations/policy').then(response=>response.json());
        const controls={...(previous.data.automation_controls||{}),publish_windows:document.querySelector('#automationWindows').value.split(/[,，]/).map(x=>x.trim()).filter(Boolean),min_publish_interval_seconds:Math.round(Number(document.querySelector('#automationInterval').value)*3600),minimum_editorial_score:Number(document.querySelector('#automationScore').value),quality_required:document.querySelector('#automationQuality').checked};
        const response=await fetch(base()+'/internal/operations/policy',{method:'PUT',headers:{'Content-Type':'application/json'},body:JSON.stringify({...previous.data,automation_controls:controls})});
        const payload=await response.json();if(!response.ok)throw new Error(payload.detail?.message||'保护规则保存失败');toast('发布保护已保存，下一次任务会重新检查');
      }catch(error){toast(error.message)}
    });
    document.querySelector('#writingPreference').value=state.settings.writingStyle||'直白、具体、有观点，像向朋友解释一件有意思的事';
    const select=document.querySelector('#supportKnowledgeAccount'),knowledgeInput=document.querySelector('#supportKnowledgeText'),toneInput=document.querySelector('#supportReplyTone'),coreSelect=document.querySelector('#supportKnowledgeCore');
    coreSelect.insertAdjacentHTML('afterend','<div class="support-core-tools"><button type="button" class="ghost-btn" id="refreshSupportCores">刷新知识核版本</button></div>');
    coreSelect.nextElementSibling.append(document.querySelector('#supportKnowledgeCoreStatus'));
    document.querySelector('#supportClaimList').tabIndex=0;
    knowledgeInput.maxLength=6000;
    knowledgeInput.insertAdjacentHTML('afterend','<small id="supportKnowledgeStatus" role="status" aria-live="polite"></small>');
    card.insertAdjacentHTML('beforeend','<div class="field" style="margin-top:18px"><label>这个账号的知识历史（最多 10 版）</label><select id="supportKnowledgeHistory"></select><button class="ghost-btn" id="restoreSupportKnowledge" style="margin-top:8px">载入历史版本</button></div><hr style="border:0;border-top:1px solid #e4ebf5;margin:22px 0"><h3>客服试答</h3><p>试答绑定的已验证知识核版本并显示证据引用；无绑定时只生成需人工复核的草稿。</p><div class="field"><label for="supportPreviewSample">选择问题示例</label><select id="supportPreviewSample"><option value="custom">自己填写</option><option value="general">普通读者：还会选错吗</option><option value="developer">开发者：一次请求多个问题</option><option value="buyer">企业客户：怎样开始试</option><option value="praise">简单感谢</option><option value="price">未知报价</option><option value="complaint">售后投诉</option></select></div><div class="field"><label for="supportPreviewMessage">读者 / 客户的问题</label><textarea id="supportPreviewMessage" rows="3" maxlength="2000" placeholder="输入一条评论或客户问题"></textarea></div><button class="primary-btn" id="supportPreviewButton">试答，生成草稿</button><div id="supportPreviewResult" class="studio-note" role="status" aria-live="polite" style="margin-top:14px;white-space:pre-wrap;overflow-wrap:anywhere">尚未试答</div>');
    const drafts=new Map(),previews=new Map(),failedSaves=new Set(),selectedClaims=new Set();let activeId='',selectedByUser=false,saving=false,pendingAccount='',buildingCore=false,coreOptions=[],claimCandidates=[],coreLoadError='',coreLoadSequence=0,loadingCores=false;
    const saved=id=>({knowledge:state.settings.supportKnowledge?.[id]||'',tone:state.settings.supportTone?.[id]||'concise',core:state.settings.supportKnowledgeCore?.[id]||null});
    const coreKey=value=>value?JSON.stringify([value.core_id,value.version_id,value.content_hash]):'';
    const editor=()=>{const previous=(drafts.get(activeId)||saved(activeId)).core;return {knowledge:knowledgeInput.value,tone:toneInput.value,core:coreOptions.find(item=>coreKey(item)===coreSelect.value)||(coreSelect.value&&coreKey(previous)===coreSelect.value?previous:null)}};
    const sameCore=(a,b)=>!a&&!b||Boolean(a&&b&&a.core_id===b.core_id&&a.version_id===b.version_id&&a.content_hash===b.content_hash);
    const dirty=id=>{const draft=drafts.get(id),before=saved(id);return failedSaves.has(id)||Boolean(draft&&(draft.knowledge.trim()!==before.knowledge.trim()||draft.tone!==before.tone||!sameCore(draft.core,before.core)))};
    const history=id=>state.settings.supportKnowledgeHistory?.[id]||[];
    function renderStatus(){
      document.querySelector('#supportKnowledgeStatus').textContent=`${knowledgeInput.value.length}/6000 字符 · ${saving?'正在保存':dirty(activeId)?'未保存到后台':knowledgeInput.value.trim()?'已保存的账号知识':'尚未配置知识'}`;
      document.querySelector('#supportPreviewButton').disabled=saving||Boolean(pendingAccount)||!activeId;
      document.querySelector('#buildSupportCore').disabled=buildingCore||!selectedClaims.size||!activeId||!serverStateLoaded||stateSyncConflict||Boolean(window.__consoleCan&&!window.__consoleCan('approval:review'));
      document.querySelector('#refreshSupportClaims').disabled=buildingCore;
      document.querySelector('#refreshSupportCores').disabled=buildingCore||loadingCores;
      select.disabled=buildingCore;
      document.querySelector('#saveEditorialKnowledge').disabled=saving||buildingCore||!activeId||!serverStateLoaded||stateSyncConflict||Boolean(window.__consoleCan&&!window.__consoleCan('resource:write'));
      const binding=editor().core,current=coreOptions.find(item=>sameCore(item,binding));
      document.querySelector('#supportKnowledgeCoreStatus').textContent=coreLoadError||(binding&&!current?'固定版本目前不可用，原绑定保留；请核对后明确选择新版本或解除绑定。':binding?`固定版本 v${current.version_no} · ${binding.version_id} · 校验 ${binding.content_hash.slice(0,12)}${dirty(activeId)?' · 绑定尚未保存':''}`:coreOptions.length?'仅列出当前有效的候选版本；请选择并显式保存绑定。':'暂无可用知识核，可先选择有效事实创建并验证。');
    }
    function renderPreview(){
      const target=document.querySelector('#supportPreviewResult'),entry=previews.get(activeId);
      if(!entry){target.textContent=pendingAccount===activeId?'正在按账号知识试答…':'尚未试答';return}
      if(entry.question!==document.querySelector('#supportPreviewMessage').value.trim()){target.textContent='问题已修改，请重新试答。';return}
      const result=entry.result,labels={'operator-faq':'人工 FAQ 草稿','ambiguous-faq':'FAQ 答案冲突',model:'文字模型草稿','local-template':'简短接话','local-policy':'转人工规则','unknown-media':'无法理解的媒体',knowledge_required:'缺少知识','evidence-validation':'证据引用校验失败'};
      const current=saved(activeId),unsaved=dirty(activeId),changed=unsaved||entry.knowledge!==current.knowledge||entry.tone!==current.tone||!sameCore(entry.core,current.core),citations=(result.evidence_citations||[]).map(item=>`Evidence ${esc(item.id)} · Claim ${esc(item.claim_id)} · Snapshot ${esc(item.source_snapshot_id)} · ${esc(item.locator||'未登记 locator')} · ${esc(String(item.quote||'').slice(0,220))}`).join('；');
      target.innerHTML=`<b>${changed?'草稿需重新核对':result.requires_human?'需要人工复核':'回复草稿'}</b> · ${esc(labels[result.source]||result.source||'生成结果')}\n${esc(result.reply||'未生成可发送的回复。')}\n<small>${esc(entry.question)} · ${esc(new Date(entry.at).toLocaleString())}${result.context?.knowledge_core_version_id?' · 知识核版本 '+esc(result.context.knowledge_core_version_id):''}${citations?' · 证据：'+citations:''}${unsaved?' · 当前编辑尚未保存，请先保存并重新试答':changed?' · 知识或口吻已更新，请重新试答':''}${result.human_review_reason==='knowledge_evidence_required'?' · 未关联核验证据':''}${result.fallback_reason?' · 模型未完成：'+esc(result.fallback_reason):''}${result.quality_issues?.length?' · 检查信号：'+esc(result.quality_issues.join('、')):''}</small>`;
    }
    function refreshEditor(){
      activeId=select.value;const value=drafts.get(activeId)||saved(activeId);knowledgeInput.value=value.knowledge;toneInput.value=['concise','friendly','professional'].includes(value.tone)?value.tone:'concise';
      const unavailable=value.core&&!coreOptions.some(item=>sameCore(item,value.core));
      coreSelect.innerHTML='<option value="">未绑定（只生成需人工复核的草稿）</option>'+coreOptions.map(item=>`<option value="${esc(coreKey(item))}">v${item.version_no} · ${esc(item.label)} · ${item.claim_count} 条事实 / ${item.evidence_count} 条证据</option>`).join('')+(unavailable?`<option value="${esc(coreKey(value.core))}" disabled>原固定版本暂不可用 · ${esc(value.core.version_id)}</option>`:'');coreSelect.value=coreKey(value.core);
      const versions=history(activeId),historySelect=document.querySelector('#supportKnowledgeHistory');
      historySelect.innerHTML=versions.length?versions.map((v,i)=>`<option value="${i}">${esc(new Date(v.saved_at).toLocaleString())} · ${String(v.knowledge||'').length} 字符</option>`).join(''):'<option value="">尚无历史版本</option>';
      document.querySelector('#restoreSupportKnowledge').disabled=!versions.length;
      renderStatus();renderPreview();
    }
    function refreshAccounts(){
      const accounts=state.accounts.filter(a=>a.status!=='demo'),ids=new Set(accounts.map(a=>a.id));
      const previous=selectedByUser&&ids.has(activeId)?activeId:accounts.find(a=>saved(a.id).knowledge||saved(a.id).core)?.id||(ids.has(activeId)?activeId:accounts[0]?.id)||'';
      select.innerHTML=accounts.map(a=>`<option value="${esc(a.id)}">${esc(a.platform+' · '+a.name+' · '+a.id.slice(-6))}</option>`).join('');select.value=previous;refreshEditor();
    }
    function renderClaimCandidates(){
      const list=document.querySelector('#supportClaimList'),query=document.querySelector('#supportClaimSearch').value.trim().toLocaleLowerCase();
      const matches=claimCandidates.filter(item=>String(item.statement||'').toLocaleLowerCase().includes(query));
      if(!claimCandidates.length){list.textContent='当前没有可用事实。请先在事实底稿中完成 Claim 核验，并确认来源、证据和用途权限仍有效。';return}
      if(!matches.length){list.textContent='没有匹配的事实；清空搜索词可查看全部。';return}
      list.innerHTML=matches.map(item=>{const evidence=item.evidence||[],scope=[...(item.applicable_locales||[]),...(item.applicable_regions||[]),...(item.applicable_versions||[])].join(' · ');return `<label class="support-claim-option"><input type="checkbox" data-claim-id="${esc(item.id)}" ${selectedClaims.has(item.id)?'checked':''}><b>${esc(item.statement)}</b><small>${evidence.length} 条有效证据 · ${evidence.slice(0,2).map(value=>`${esc(value.source_snapshot_id)}${value.locator?' / '+esc(value.locator):''}`).join(' · ')}${scope?' · 适用范围：'+esc(scope):''}</small></label>`}).join('');
    }
    async function loadClaimCandidates(){
      const list=document.querySelector('#supportClaimList');list.textContent='正在载入已核验事实…';
      try{const response=await fetch(base()+'/internal/support/knowledge-claims');const payload=await response.json();if(!response.ok)throw new Error(payload.detail?.message||'事实列表载入失败');claimCandidates=Array.isArray(payload.data)?payload.data:[];const ids=new Set(claimCandidates.map(item=>item.id));for(const id of selectedClaims)if(!ids.has(id))selectedClaims.delete(id);renderClaimCandidates();renderStatus()}
      catch(error){list.textContent=error.message}
    }
    async function loadCoreOptions(){
      const sequence=++coreLoadSequence;loadingCores=true;renderStatus();
      try{const response=await workspaceRequest(base()+'/internal/support/knowledge-cores');const payload=await response.json();if(sequence!==coreLoadSequence)return false;if(!response.ok||!Array.isArray(payload.data)||payload.data.some(item=>!item||!['core_id','version_id','content_hash'].every(key=>typeof item[key]==='string'&&item[key])))throw new Error('知识核列表载入失败');coreOptions=payload.data;coreLoadError='';refreshEditor();return true}
      catch(error){if(sequence===coreLoadSequence){coreLoadError='知识核列表暂不可用；原绑定保留，请恢复连接后重新核对。';renderStatus()}return false}
      finally{if(sequence===coreLoadSequence){loadingCores=false;renderStatus()}}
    }
    select.addEventListener('change',()=>{selectedByUser=true;refreshEditor()});
    for(const input of [knowledgeInput,toneInput])input.addEventListener('input',()=>{selectedByUser=true;drafts.set(activeId,editor());renderStatus();renderPreview()});
    coreSelect.addEventListener('change',()=>{selectedByUser=true;drafts.set(activeId,editor());renderStatus();renderPreview()});
    document.querySelector('#supportClaimSearch').addEventListener('input',renderClaimCandidates);
    document.querySelector('#supportClaimList').addEventListener('change',event=>{const input=event.target.closest('input[data-claim-id]');if(!input)return;if(input.checked)selectedClaims.add(input.dataset.claimId);else selectedClaims.delete(input.dataset.claimId);renderStatus()});
    document.querySelector('#refreshSupportClaims').addEventListener('click',loadClaimCandidates);
    document.querySelector('#refreshSupportCores').addEventListener('click',loadCoreOptions);
    document.querySelector('#buildSupportCore').addEventListener('click',async()=>{
      const claimIds=[...selectedClaims],accountId=activeId;if(!claimIds.length)return toast('请先选择至少一条事实');if(!accountId)return toast('请先登记客服账号');selectedByUser=true;
      buildingCore=true;document.querySelector('#supportCoreBuildStatus').textContent='正在重新检查事实、证据、来源和用途权限…';renderStatus();
      try{
        const token=globalThis.crypto?.randomUUID?.()||`${Date.now()}-${Math.random().toString(16).slice(2)}`;
        const response=await fetch(base()+'/internal/support/knowledge-cores:build',{method:'POST',headers:{'Content-Type':'application/json','Idempotency-Key':'support-core-ui-'+token},body:JSON.stringify({claim_ids:claimIds})});
        const payload=await response.json();if(!response.ok){const detail=payload.detail||{},metadata=detail.details||detail;throw new Error(`${detail.message||'知识核创建或核验失败'}${metadata.core_id?' · 知识核编号 '+metadata.core_id+'，请处理冲突或过期信息后重试':''}`)}
        const built=payload.data;if(built?.status!=='verified'||!await loadCoreOptions())throw new Error('知识核版本尚未确认，请恢复连接后重新核对');const option=coreOptions.find(item=>sameCore(item,built));if(!option)throw new Error('知识核已验证，但当前版本列表已变化；请刷新核对后再绑定');
        if(!state.accounts.some(account=>account.id===accountId))throw new Error('原目标账号已不存在；未预选或保存任何账号绑定');
        drafts.set(accountId,{...(drafts.get(accountId)||saved(accountId)),core:option});if(activeId===accountId)refreshEditor();document.querySelector('#supportCoreBuildStatus').textContent=`已创建并验证 v${built.version_no}（${built.claim_count} 条事实）。目标账号的绑定尚未保存，请点击下方“保存写作与客服知识”。`;toast('已创建并验证知识核');
      }catch(error){document.querySelector('#supportCoreBuildStatus').textContent=error.message}
      finally{buildingCore=false;renderStatus()}
    });
    loadCoreOptions();loadClaimCandidates();
    window.__workspaceRender.subscribe('settings','support-knowledge',refreshAccounts);
    document.addEventListener('workspace:navigate',event=>{if(event.detail.view==='settings')refreshAccounts()});
    document.querySelector('#restoreSupportKnowledge').addEventListener('click',()=>{
      const version=history(activeId)[Number(document.querySelector('#supportKnowledgeHistory').value)];if(!version)return;
      drafts.set(activeId,{knowledge:version.knowledge||'',tone:version.tone||'concise',core:Object.hasOwn(version,'core')?version.core:(drafts.get(activeId)||saved(activeId)).core});refreshEditor();toast('历史版本已载入，保存后生效');
    });
    document.querySelector('#saveEditorialKnowledge').addEventListener('click',async event=>{
      const button=event.currentTarget;
      if(!serverStateLoaded||stateSyncConflict||backupImportInProgress)return toast('请先核对后台状态，当前知识编辑已保留');
      if(window.__consoleCan&&!window.__consoleCan('resource:write'))return toast('当前身份不能保存客服知识');
      const id=activeId,value=editor(),before=saved(id);if(!id)return toast('请先登记账号');if(value.knowledge.length>6000)return toast('客服知识最多 6000 字符，请先精简');
      drafts.set(id,value);saving=true;button.disabled=true;renderStatus();
      const versions=history(id),changed=value.knowledge.trim()!==before.knowledge.trim()||value.tone!==before.tone;
      if(changed)state.settings.supportKnowledgeHistory={...(state.settings.supportKnowledgeHistory||{}),[id]:[{saved_at:new Date().toISOString(),...before},...versions].slice(0,10)};
      state.settings.writingStyle=document.querySelector('#writingPreference').value.trim();
      state.settings.supportKnowledge={...(state.settings.supportKnowledge||{}),[id]:value.knowledge.trim()};
      state.settings.supportTone={...(state.settings.supportTone||{}),[id]:value.tone};
      state.settings.supportKnowledgeCore={...(state.settings.supportKnowledgeCore||{}),[id]:value.core};
      try{
        if(!save())throw new Error('请先完成后台数据加载，再保存知识');clearTimeout(window.__syncTimer);
        if(!await syncState())throw new Error('本机修改尚未同步到后台，请检查连接后重新保存');
        failedSaves.delete(id);drafts.delete(id);toast('写作偏好和账号客服知识绑定已保存');
      }catch(error){failedSaves.add(id);toast(error.message)}finally{saving=false;button.disabled=false;refreshEditor()}
    });
    const questions={general:'Jev 的输出一定正确吗？',developer:'一个请求能问多个独立问题吗？',buyer:'客服团队想试，先从哪一步开始？',praise:'谢谢！',price:'多少钱一个月？',complaint:'我要投诉并退款'};
    document.querySelector('#supportPreviewMessage').addEventListener('input',renderPreview);
    document.querySelector('#supportPreviewSample').addEventListener('change',event=>{if(questions[event.target.value])document.querySelector('#supportPreviewMessage').value=questions[event.target.value];renderPreview()});
    document.querySelector('#supportPreviewButton').addEventListener('click',async()=>{
      const id=activeId,question=document.querySelector('#supportPreviewMessage').value.trim();if(!id||!question)return toast('请选择账号并填写问题');
      if(dirty(id))return toast('请先保存当前账号知识和口吻，试答使用后台已保存的版本');
      const used=saved(id);pendingAccount=id;renderStatus();document.querySelector('#supportPreviewResult').textContent='正在按账号知识核验并试答…';
      try{
        const response=await fetch(base()+'/internal/support/replies:generate',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({account_id:id,message:question})});
        const payload=await response.json();if(!response.ok)throw new Error(payload.detail?.message||'试答失败');const result=payload.data;
        if(result.context?.account_id!==id)throw new Error('账号知识绑定未确认，请刷新后重试');
        if(!result.requires_human&&result.source!=='local-template'&&(!used.core||result.knowledge_provenance!=='verified_knowledge_core'||!sameCore(used.core,{core_id:result.context.knowledge_core_id,version_id:result.context.knowledge_core_version_id,content_hash:result.context.knowledge_core_content_hash})||!Array.isArray(result.evidence_citations)||!result.evidence_citations.length))throw new Error('知识核版本或证据引用未确认，请重新核对后试答');
        previews.set(id,{result,question,knowledge:used.knowledge,tone:used.tone,core:used.core,at:new Date().toISOString()});if(activeId===id)renderPreview();
      }catch(error){if(activeId===id)document.querySelector('#supportPreviewResult').textContent=error.message;else toast(error.message)}finally{pendingAccount='';renderStatus()}
    });
    window.addEventListener('beforeunload',event=>{if([...drafts.keys()].some(dirty)){event.preventDefault();event.returnValue=''}});
  };
  mount();document.addEventListener('DOMContentLoaded',mount);
})();
