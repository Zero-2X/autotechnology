/* Author-declared contribution records tied to a grounded studio draft variant. */
(() => {
  'use strict';
  const labels={
    analysis:'分析与推导',experiment:'实验或测量',implementation:'实现与代码',synthesis:'技术综合',
    critique:'对比与批评',explanation:'解释与教学',translation_adaptation:'翻译与本地化改写',
  };
  const modes={
    human_authored:'人工创作',human_ai_assisted:'人工主导，AI 辅助',ai_generated:'AI 生成，人工整理',
    human_translation_adaptation:'人工翻译或本地化',
  };
  const esc=value=>String(value??'').replace(/[&<>"']/g,char=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[char]));
  const base=()=>String(window.__workflowRuntimeConfig?.apiBase||(typeof state!=='undefined'?state.settings?.apiBase:'http://127.0.0.1:8000')).replace(/\/$/,'');
  const post=body=>({method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(body)});
  const request=async(path,options={})=>{
    const response=await fetch(base()+path,{...options,headers:{...(options.body?{'Content-Type':'application/json'}:{}),...(options.headers||{})}});
    let payload={};try{payload=await response.json()}catch{throw new Error('贡献记录服务返回无效响应')}
    if(!response.ok)throw new Error(payload?.detail?.message||payload?.detail?.code||'贡献记录请求失败');
    return payload.data;
  };
  const modal=()=>{
    let layer=document.querySelector('#studioContributionLayer');
    if(layer)return layer;
    layer=document.createElement('div');layer.id='studioContributionLayer';layer.className='modal-backdrop';
    layer.innerHTML='<section class="modal" role="dialog" aria-modal="true" aria-labelledby="studioContributionTitle" style="max-height:92vh;display:flex;flex-direction:column"><header class="modal-head"><h2 id="studioContributionTitle">原创贡献记录</h2><button type="button" class="close" data-contribution-close aria-label="关闭">×</button></header><div class="modal-body" data-contribution-body style="overflow:auto;max-height:72vh"></div><footer class="modal-foot"><button type="button" class="ghost-btn" data-contribution-close>关闭</button><button type="button" class="primary-btn" data-contribution-save>保存贡献声明</button></footer></section>';
    document.body.appendChild(layer);
    layer.addEventListener('click',event=>{if(event.target===layer||event.target.closest('[data-contribution-close]'))layer.classList.remove('open')});
    return layer;
  };
  const renderRecords=records=>{
    if(!records.length)return '<p class="studio-note">还没有贡献记录。</p>';
    return `<div class="studio-contribution-history"><strong>历史记录</strong>${records.map(record=>`<article style="margin-top:8px;padding:10px;border:1px solid #e5eaf1;border-radius:10px"><div style="display:flex;justify-content:space-between;gap:8px"><b>${esc(labels[record.contribution_kind]||record.contribution_kind)}</b><small>${record.stale?'对应旧版本':'版本 '+esc(record.variant_hash?.slice(0,10)||'')}</small></div><p style="margin:7px 0 0">${esc(record.description)}</p><small>${esc(modes[record.authoring_mode]||record.authoring_mode)} · ${esc(record.recorded_at||'')}</small><p style="margin:6px 0 0;font-size:11px;color:#667085">本人/编辑声明，未经独立核验。关联 Claim：${esc((record.claim_keys||[]).join('、')||'未指定')}。</p></article>`).join('')}</div>`;
  };
  async function open(draftId){
    const item=state.contents.find(row=>row.id===draftId);
    if(!item)return;
    const briefId=item.generation?.topic_brief_id;
    if(!briefId)return toast('该草稿没有绑定已批准事实底稿，暂不能保存来源关联贡献声明');
    if(window.__consoleCan&&!window.__consoleCan('resource:read'))return toast('当前身份没有查看贡献记录的权限');
    const layer=modal();
    layer.classList.add('open');layer.querySelector('[data-contribution-body]').innerHTML='<p class="studio-note">正在检查已批准底稿和贡献历史…</p>';
    layer.dataset.draftId=draftId;
    try{
      const [briefResult,history]=await Promise.all([
        request(`/internal/topic-briefs/${encodeURIComponent(briefId)}`),
        request(`/internal/content/studio/contributions?draft_id=${encodeURIComponent(draftId)}`),
      ]);
      const brief=briefResult?.brief||briefResult;
      if(brief.status!=='approved'||!brief.grounding_content_hash)throw new Error('底稿未批准或没有 C05 grounding，不能记录贡献');
      const variants=item.variants?.length?item.variants:[{platform:state.accounts.find(account=>account.id===item.accountId||account.name===item.account)?.platform||'小红书',title:item.title||'',body:item.body||'',hashtags:item.hashtags||[],cta:''}];
      const claims=(brief.claim_specs||[]).filter(claim=>claim&&typeof claim.claim_key==='string');
      const rows=(history?.records||[]).map(record=>{
        const local=(item.contributionRecords||[]).find(candidate=>candidate.id===record.id);
        return local?.stale?{...record,stale:true,stale_reason:local.stale_reason}:record;
      });
      const mode=typeof window.__consoleCan==='function'&&window.__consoleCan('resource:write');
      const bodyNode=layer.querySelector('[data-contribution-body]');
      bodyNode.innerHTML=`<div class="studio-note">记录本版新增的分析、实验、实现或表达，以及 AI 参与方式。记录由作者/编辑声明，未经独立核验；不代表原创认证、版权结论或原创度分数。</div>
        <div class="field"><label for="contributionVariant">稿件变体</label><select id="contributionVariant">${variants.map((variant,index)=>`<option value="${index}">${esc(variant.platform||'平台')} · ${esc(variant.title||item.title||'无标题')}</option>`).join('')}</select></div>
        <div class="field-row"><div class="field"><label for="contributionKind">贡献类别</label><select id="contributionKind">${Object.entries(labels).map(([value,label])=>`<option value="${value}">${esc(label)}</option>`).join('')}</select></div><div class="field"><label for="contributionMode">AI 参与方式（作者声明）</label><select id="contributionMode">${Object.entries(modes).map(([value,label])=>`<option value="${value}">${esc(label)}</option>`).join('')}</select></div></div>
        <div class="field"><label for="contributionDescription">本版具体增加了什么</label><textarea id="contributionDescription" maxlength="1500" rows="3" placeholder="写清新增的推导、实验、代码、比较或解释"></textarea></div>
        <div class="field"><label for="contributionMethod">方法或验证过程（可选）</label><textarea id="contributionMethod" maxlength="2000" rows="3" placeholder="例如：运行了哪些实验、比较了哪些方案，如何确认结果"></textarea></div>
        <fieldset class="field" style="border:0;padding:0;margin:0"><legend style="font-size:12px;font-weight:700;margin-bottom:7px">关联已批准 Claim（可选）</legend><div class="studio-contribution-claims" style="display:grid;gap:7px">${claims.length?claims.map(claim=>`<label style="display:flex;gap:8px;align-items:flex-start;font-size:12px;font-weight:400"><input type="checkbox" data-contribution-claim="${esc(claim.claim_key)}"><span><b>${esc(claim.claim_key)}</b> · ${esc(claim.statement||'')}</span></label>`).join(''):'<small>底稿没有 Claim；不能提交 Claim 关联。</small>'}</div><small style="display:block;margin-top:7px;color:#667085">不选 Claim 表示跨 Claim 贡献，系统不会附加来源引用。</small></fieldset>
        ${!mode?'<p class="studio-note">当前身份只有查看权限，不能新增贡献声明。</p>':''}
        <section style="margin-top:18px;padding-top:14px;border-top:1px solid #e5eaf1">${renderRecords(rows)}</section>`;
      layer.dataset.briefId=briefId;
      layer.dataset.language=item.generation?.language||'zh-CN';
      layer.dataset.canWrite=mode?'true':'false';
      layer.__variants=variants;
      layer.__brief=brief;
      layer.__item=item;
      const saveButton=layer.querySelector('[data-contribution-save]');
      saveButton.hidden=!mode;
      saveButton.disabled=!mode;
    }catch(error){
      layer.querySelector('[data-contribution-body]').innerHTML=`<div class="studio-note error">${esc(error.message||'无法读取贡献记录')}</div>`;
      layer.querySelector('[data-contribution-save]').hidden=true;
    }
  }
  document.addEventListener('click',event=>{
    const button=event.target.closest?.('[data-content-contribution]');
    if(!button)return;
    event.preventDefault();event.stopPropagation();open(button.dataset.contentContribution);
  });
  document.addEventListener('click',async event=>{
    const button=event.target.closest?.('[data-contribution-save]');
    if(!button)return;
    const layer=button.closest('#studioContributionLayer'),item=layer?.__item;
    if(!item||layer.dataset.canWrite!=='true')return;
    const variant=layer.__variants[Number(layer.querySelector('#contributionVariant').value)];
    const claimKeys=[...layer.querySelectorAll('[data-contribution-claim]:checked')].map(input=>input.dataset.contributionClaim);
    const body={
      draft_id:item.id,topic_brief_id:layer.dataset.briefId,language:layer.dataset.language,
      variant:{platform:variant.platform,title:variant.title||'',body:variant.body||'',hashtags:Array.isArray(variant.hashtags)?variant.hashtags:[],cta:variant.cta||''},
      contribution_kind:layer.querySelector('#contributionKind').value,authoring_mode:layer.querySelector('#contributionMode').value,
      description:layer.querySelector('#contributionDescription').value,method_summary:layer.querySelector('#contributionMethod').value,
      claim_keys:claimKeys,
    };
    if(!body.description.trim())return toast('请描述这版内容的具体贡献');
    button.disabled=true;button.textContent='正在保存…';
    try{
      const idem=`c08-${crypto.randomUUID?.()||`${Date.now()}-${Math.random().toString(16).slice(2)}`}`;
      const command=post(body);
      command.headers={...command.headers,'Idempotency-Key':idem};
      const record=await request('/internal/content/studio:contributions',command);
      item.contributionRecords=[...(item.contributionRecords||[]).filter(row=>row.id!==record.id),record];
      save();renderAll();toast('贡献声明已保存；该记录尚未独立核验');
      await open(item.id);
    }catch(error){
      const notice=layer.querySelector('[data-contribution-body] .studio-note');
      if(notice){notice.textContent=error.message||'保存失败';notice.classList.add('error')}
      else toast(error.message||'贡献记录保存失败');
    }finally{button.disabled=false;button.textContent='保存贡献声明'}
  });
})();
