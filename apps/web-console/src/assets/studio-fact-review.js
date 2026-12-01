/* Optional C05-backed, model-assisted fact consistency review. */
(() => {
  'use strict';
  const esc=value=>String(value??'').replace(/[&<>"']/g,char=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[char]));
  const base=()=>String(window.__workflowRuntimeConfig?.apiBase||(typeof state!=='undefined'?state.settings?.apiBase:'http://127.0.0.1:8000')).replace(/\/$/,'');
  async function request(path,options={}){
    const response=await fetch(base()+path,{...options,headers:{...(options.body?{'Content-Type':'application/json'}:{}),...(options.headers||{})}});
    let payload={};try{payload=await response.json()}catch{throw new Error('事实复核服务返回无效响应')}
    if(!response.ok)throw new Error(payload?.detail?.message||payload?.detail?.code||'事实复核失败');
    return payload.data;
  }
  window.mountStudioFactReview=host=>{
    if(!host||host.querySelector('[data-studio-fact-review]'))return;
    const section=document.createElement('section');section.className='studio-section';section.dataset.studioFactReview='true';
    section.innerHTML=`<div class="studio-section-head"><div><strong>已批准事实底稿（可选）</strong><small>逐平台对照 C05 Claim/Evidence；模型只提供审阅线索，不能证明事实为真</small></div><span class="studio-badge muted">人工复核</span></div><div class="studio-source-row"><select id="studioFactBrief" data-studio-fact-brief aria-label="选择已批准事实底稿"><option value="">不运行事实复核</option></select><button class="ghost-btn" type="button" data-studio-fact-refresh>刷新底稿</button></div><p class="studio-note" data-studio-fact-status role="status" aria-live="polite">未选择底稿；普通内容生成不受影响。</p>`;
    host.prepend(section);
    const select=section.querySelector('[data-studio-fact-brief]'),status=section.querySelector('[data-studio-fact-status]');
    const setStatus=(message,tone='')=>{status.textContent=message;status.className=`studio-note ${tone}`.trim()};
    window.loadStudioFactBriefs=async selectedId=>{
      select.disabled=true;setStatus('正在读取已批准事实底稿…');
      try{
        const data=await request('/internal/topic-briefs?status=approved&limit=100');
        const briefs=(data?.items||[]).filter(item=>item?.status==='approved'&&item?.grounding_content_hash&&item?.grounding_snapshot);
        select.innerHTML='<option value="">不运行事实复核</option>'+briefs.map(item=>{
          const first=item.claim_specs?.[0]?.statement||item.original_angle||item.id;
          return `<option value="${esc(item.id)}">${esc(first.slice(0,100))} · ${esc(item.locales?.join(' / '))}</option>`;
        }).join('');
        if(selectedId&&briefs.some(item=>item.id===selectedId))select.value=selectedId;
        setStatus(briefs.length?`${briefs.length} 份已批准底稿；复核时会重新检查当前引用和权利范围。`:'没有可用的已批准事实底稿。');
      }catch(error){select.innerHTML='<option value="">不运行事实复核</option>';setStatus(`${error.message} 普通内容生成仍可继续。`,'error')}
      finally{select.disabled=false}
    };
    window.studioFactBriefsReady=window.loadStudioFactBriefs();
    section.addEventListener('click',event=>{if(event.target.closest('[data-studio-fact-refresh]'))window.studioFactBriefsReady=window.loadStudioFactBriefs(select.value)});
  };
  window.reviewStudioFacts=async({topic_brief_id,language,variants,onStatus})=>{
    if(!topic_brief_id)return null;
    if(window.__consoleCan&&!window.__consoleCan('resource:write'))throw new Error('当前身份没有运行事实复核的权限');
    onStatus?.('生成稿已完成，正在核对已批准 Claim 与当前来源权利…');
    const rows=(variants||[]).map(item=>({platform:item.platform,locale:item.locale,title:item.title||'',body:item.body||'',hashtags:Array.isArray(item.hashtags)?item.hashtags:[],cta:item.cta||''}));
    return request('/internal/content/studio:fact-review',{method:'POST',body:JSON.stringify({topic_brief_id,language,variants:rows})});
  };
})();
