(() => {
  const mount=()=>{
    const host=document.querySelector('#view-settings .settings-grid');
    if(!host||document.querySelector('#editorialSupportControls'))return;
    const card=document.createElement('div');card.className='setting-card';card.id='editorialSupportControls';
    card.innerHTML='<h3>写作、GEO 与客服知识</h3><p>写作偏好用于之后的新草稿；已发布记录保留。来源与实体信息随草稿保存。</p><div class="field"><label>写作偏好</label><textarea id="writingPreference" rows="3" placeholder="直白、具体、有观点，开头从读者的问题说起"></textarea></div><div class="field"><label>客服知识所属账号</label><select id="supportKnowledgeAccount"></select></div><div class="field"><label>回复口吻</label><select id="supportReplyTone"><option value="concise">简短直白</option><option value="friendly">轻松友好</option><option value="professional">清楚稳重</option></select></div><div class="field"><label>已核实 FAQ / 内容知识</label><textarea id="supportKnowledgeText" rows="6" placeholder="问：价格是多少？&#10;答：填写已确认的真实价格。&#10;也可填写技术事实、适用边界和来源链接。"></textarea></div><p>没有知识依据、投诉或退款消息会转人工。这里保存知识和生成草稿，不会自动开启平台回复。</p><button class="primary-btn" id="saveEditorialKnowledge">保存写作与客服知识</button>';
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
    const select=document.querySelector('#supportKnowledgeAccount'),knowledgeInput=document.querySelector('#supportKnowledgeText'),toneInput=document.querySelector('#supportReplyTone');
    knowledgeInput.maxLength=6000;
    knowledgeInput.insertAdjacentHTML('afterend','<small id="supportKnowledgeStatus" role="status" aria-live="polite"></small>');
    card.insertAdjacentHTML('beforeend','<div class="field" style="margin-top:18px"><label>这个账号的知识历史（最多 10 版）</label><select id="supportKnowledgeHistory"></select><button class="ghost-btn" id="restoreSupportKnowledge" style="margin-top:8px">载入历史版本</button></div><hr style="border:0;border-top:1px solid #e4ebf5;margin:22px 0"><h3>客服试答</h3><p>使用这个账号在后台已保存的知识和口吻，只预览回复。</p><div class="field"><label for="supportPreviewSample">选择问题示例</label><select id="supportPreviewSample"><option value="custom">自己填写</option><option value="general">普通读者：还会选错吗</option><option value="developer">开发者：一次请求多个问题</option><option value="buyer">企业客户：怎样开始试</option><option value="praise">简单感谢</option><option value="price">未知报价</option><option value="complaint">售后投诉</option></select></div><div class="field"><label for="supportPreviewMessage">读者 / 客户的问题</label><textarea id="supportPreviewMessage" rows="3" maxlength="2000" placeholder="输入一条评论或客户问题"></textarea></div><button class="primary-btn" id="supportPreviewButton">试答，生成草稿</button><div id="supportPreviewResult" class="studio-note" role="status" aria-live="polite" style="margin-top:14px;white-space:pre-wrap;overflow-wrap:anywhere">尚未试答</div>');
    const drafts=new Map(),previews=new Map(),failedSaves=new Set();let activeId='',selectedByUser=false,saving=false,pendingAccount='';
    const saved=id=>({knowledge:state.settings.supportKnowledge?.[id]||'',tone:state.settings.supportTone?.[id]||'concise'});
    const editor=()=>({knowledge:knowledgeInput.value,tone:toneInput.value});
    const dirty=id=>{const draft=drafts.get(id),before=saved(id);return failedSaves.has(id)||Boolean(draft&&(draft.knowledge.trim()!==before.knowledge.trim()||draft.tone!==before.tone))};
    const history=id=>state.settings.supportKnowledgeHistory?.[id]||[];
    function renderStatus(){
      document.querySelector('#supportKnowledgeStatus').textContent=`${knowledgeInput.value.length}/6000 字符 · ${saving?'正在保存':dirty(activeId)?'未保存到后台':knowledgeInput.value.trim()?'已保存的账号知识':'尚未配置知识'}`;
      document.querySelector('#supportPreviewButton').disabled=saving||Boolean(pendingAccount)||!activeId;
    }
    function renderPreview(){
      const target=document.querySelector('#supportPreviewResult'),entry=previews.get(activeId);
      if(!entry){target.textContent=pendingAccount===activeId?'正在按账号知识试答…':'尚未试答';return}
      if(entry.question!==document.querySelector('#supportPreviewMessage').value.trim()){target.textContent='问题已修改，请重新试答。';return}
      const result=entry.result,labels={'verified-faq':'已核实 FAQ','ambiguous-faq':'FAQ 答案冲突',model:'文字模型','local-template':'简短接话','local-policy':'转人工规则','unknown-media':'无法理解的媒体',knowledge_required:'缺少知识'};
      const changed=entry.knowledge!==saved(activeId).knowledge||entry.tone!==saved(activeId).tone;
      target.innerHTML=`<b>${result.requires_human?'需要人工处理':'回复草稿'}</b> · ${esc(labels[result.source]||result.source||'生成结果')}\n${esc(result.reply||'未生成可发送的回复。')}\n<small>${esc(entry.question)} · ${esc(new Date(entry.at).toLocaleString())}${changed?' · 知识或口吻已更新，请重新试答':''}${result.fallback_reason?' · 模型未完成：'+esc(result.fallback_reason):''}${result.quality_issues?.length?' · 检查信号：'+esc(result.quality_issues.join('、')):''}</small>`;
    }
    function refreshEditor(){
      activeId=select.value;const value=drafts.get(activeId)||saved(activeId);knowledgeInput.value=value.knowledge;toneInput.value=['concise','friendly','professional'].includes(value.tone)?value.tone:'concise';
      const versions=history(activeId),historySelect=document.querySelector('#supportKnowledgeHistory');
      historySelect.innerHTML=versions.length?versions.map((v,i)=>`<option value="${i}">${esc(new Date(v.saved_at).toLocaleString())} · ${String(v.knowledge||'').length} 字符</option>`).join(''):'<option value="">尚无历史版本</option>';
      document.querySelector('#restoreSupportKnowledge').disabled=!versions.length;
      renderStatus();renderPreview();
    }
    function refreshAccounts(){
      const accounts=state.accounts.filter(a=>a.status!=='demo'),ids=new Set(accounts.map(a=>a.id));
      const previous=selectedByUser&&ids.has(activeId)?activeId:accounts.find(a=>saved(a.id).knowledge)?.id||(ids.has(activeId)?activeId:accounts[0]?.id)||'';
      select.innerHTML=accounts.map(a=>`<option value="${esc(a.id)}">${esc(a.platform+' · '+a.name+' · '+a.id.slice(-6))}</option>`).join('');select.value=previous;refreshEditor();
    }
    select.addEventListener('change',()=>{selectedByUser=true;refreshEditor()});
    for(const input of [knowledgeInput,toneInput])input.addEventListener('input',()=>{selectedByUser=true;drafts.set(activeId,editor());renderStatus()});
    document.addEventListener('click',event=>{if(event.target.closest('[data-view="settings"],[data-go="settings"]'))refreshAccounts()});
    refreshAccounts();setTimeout(refreshAccounts,2500);
    document.querySelector('#restoreSupportKnowledge').addEventListener('click',()=>{
      const version=history(activeId)[Number(document.querySelector('#supportKnowledgeHistory').value)];if(!version)return;
      drafts.set(activeId,{knowledge:version.knowledge||'',tone:version.tone||'concise'});refreshEditor();toast('历史版本已载入，保存后生效');
    });
    document.querySelector('#saveEditorialKnowledge').addEventListener('click',async event=>{
      const button=event.currentTarget;
      const id=activeId,value=editor(),before=saved(id);if(!id)return toast('请先登记账号');if(value.knowledge.length>6000)return toast('客服知识最多 6000 字符，请先精简');
      drafts.set(id,value);saving=true;button.disabled=true;renderStatus();
      const versions=history(id),changed=value.knowledge.trim()!==before.knowledge.trim()||value.tone!==before.tone;
      if(changed)state.settings.supportKnowledgeHistory={...(state.settings.supportKnowledgeHistory||{}),[id]:[{saved_at:new Date().toISOString(),...before},...versions].slice(0,10)};
      state.settings.writingStyle=document.querySelector('#writingPreference').value.trim();
      state.settings.supportKnowledge={...(state.settings.supportKnowledge||{}),[id]:value.knowledge.trim()};
      state.settings.supportTone={...(state.settings.supportTone||{}),[id]:value.tone};
      try{
        if(!save())throw new Error('请先完成后台数据加载，再保存知识');clearTimeout(window.__syncTimer);
        if(!await syncState())throw new Error('本机修改尚未同步到后台，请检查连接后重新保存');
        failedSaves.delete(id);drafts.delete(id);toast('写作偏好和账号知识已保存');
      }catch(error){failedSaves.add(id);toast(error.message)}finally{saving=false;button.disabled=false;refreshEditor()}
    });
    const questions={general:'Jev 的输出一定正确吗？',developer:'一个请求能问多个独立问题吗？',buyer:'客服团队想试，先从哪一步开始？',praise:'谢谢！',price:'多少钱一个月？',complaint:'我要投诉并退款'};
    document.querySelector('#supportPreviewMessage').addEventListener('input',renderPreview);
    document.querySelector('#supportPreviewSample').addEventListener('change',event=>{if(questions[event.target.value])document.querySelector('#supportPreviewMessage').value=questions[event.target.value];renderPreview()});
    document.querySelector('#supportPreviewButton').addEventListener('click',async()=>{
      const id=activeId,question=document.querySelector('#supportPreviewMessage').value.trim();if(!id||!question)return toast('请选择账号并填写问题');
      if(dirty(id))return toast('请先保存当前账号知识和口吻，试答使用后台已保存的版本');
      const used=saved(id);pendingAccount=id;renderStatus();document.querySelector('#supportPreviewResult').textContent='正在按账号知识试答…';
      try{
        const response=await fetch(base()+'/internal/support/replies:generate',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({account_id:id,message:question})});
        const payload=await response.json();if(!response.ok)throw new Error(payload.detail?.message||'试答失败');const result=payload.data;
        if(result.context?.account_id!==id)throw new Error('账号知识绑定未确认，请刷新后重试');
        previews.set(id,{result,question,knowledge:used.knowledge,tone:used.tone,at:new Date().toISOString()});if(activeId===id)renderPreview();
      }catch(error){if(activeId===id)document.querySelector('#supportPreviewResult').textContent=error.message;else toast(error.message)}finally{pendingAccount='';renderStatus()}
    });
  };
  mount();document.addEventListener('DOMContentLoaded',mount);
})();
