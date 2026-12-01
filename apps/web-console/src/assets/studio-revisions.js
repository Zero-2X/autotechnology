/* Read-only diff timeline for local editorial draft revisions. */
(() => {
  'use strict';
  const esc=value=>String(value??'').replace(/[&<>"']/g,char=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[char]));
  const base=()=>String(window.__workflowRuntimeConfig?.apiBase||(typeof state!=='undefined'?state.settings?.apiBase:'http://127.0.0.1:8000')).replace(/\/$/,'');
  const can=permission=>typeof window.__consoleCan!=='function'||window.__consoleCan(permission);
  const labels={created:'首次保存',baseline:'既有草稿初始记录',edited:'内容编辑',reconciled:'状态校准'};
  let layer;

  function ensureLayer(){
    if(layer?.isConnected)return layer;
    layer=document.createElement('div');layer.className='studio-revision-layer';layer.id='studioRevisionLayer';layer.hidden=true;
    layer.innerHTML='<section class="studio-revision-dialog" role="dialog" aria-modal="true" aria-labelledby="studioRevisionTitle"><header class="studio-revision-head"><div><h2 id="studioRevisionTitle">版本历史</h2><p data-revision-summary>草稿的本地修订与字段差异</p></div><button type="button" class="tiny-btn" data-revision-close aria-label="关闭版本历史">关闭</button></header><div class="studio-revision-body" data-revision-body role="status" aria-live="polite"></div><footer class="studio-revision-foot"><button type="button" class="ghost-btn" data-revision-close>关闭</button></footer></section>';
    layer.addEventListener('click',event=>{if(event.target===layer||event.target.closest('[data-revision-close]'))layer.hidden=true});
    document.addEventListener('keydown',event=>{if(event.key==='Escape'&&layer&&!layer.hidden)layer.hidden=true});
    document.body.appendChild(layer);return layer;
  }

  function valueText(value,exists){
    if(!exists)return '（此前不存在）';
    if(typeof value==='string')return value;
    try{return JSON.stringify(value,null,2)}catch{return String(value)}
  }

  function renderChange(change){
    return `<article class="studio-revision-change"><strong class="studio-revision-path">${esc(change.path)}</strong><div class="studio-revision-values"><div class="studio-revision-value"><label>修改前</label><pre>${esc(valueText(change.before,change.before_exists))}</pre></div><div class="studio-revision-value"><label>修改后</label><pre>${esc(valueText(change.after,change.after_exists))}</pre></div></div></article>`;
  }

  function render(revisions){
    const node=ensureLayer().querySelector('[data-revision-body]');
    if(!revisions.length){node.innerHTML='<div class="studio-revision-empty">该草稿还没有修订记录。</div>';return}
    node.innerHTML=revisions.map((revision,index)=>{
      const date=revision.createdAt?new Date(revision.createdAt).toLocaleString('zh-CN'):'时间未知';
      const changes=revision.changes?.length?`<div class="studio-revision-changes">${revision.changes.map(renderChange).join('')}</div>`:'<div class="studio-revision-empty">本次保存没有内容字段变化。</div>';
      return `<details class="studio-revision-entry" ${index===0?'open':''}><summary><span class="studio-revision-title"><span class="studio-revision-badge">v${esc(revision.revisionNo)}</span>${esc(labels[revision.event]||revision.event||'内容修订')}<small class="studio-revision-meta">${esc(date)} · 操作者 ${esc(revision.actorId||'未知')} · ${esc(revision.snapshotHash?.slice(0,12)||'')}</small></span><span class="studio-revision-meta">${revision.changes?.length||0} 项变化</span></summary>${changes}</details>`;
    }).join('');
  }

  async function open(draftId){
    if(!can('resource:read'))return toast('当前身份没有查看版本历史的权限');
    const modal=ensureLayer(),body=modal.querySelector('[data-revision-body]'),summary=modal.querySelector('[data-revision-summary]');
    modal.hidden=false;body.innerHTML='<div class="studio-revision-empty">正在读取本地修订历史…</div>';summary.textContent=`草稿 ${draftId} · 服务端记录的本地修订`;
    try{
      const response=await fetch(`${base()}/internal/content/drafts/${encodeURIComponent(draftId)}/revisions`);
      let payload={};try{payload=await response.json()}catch{}
      if(response.status===404){body.innerHTML='<div class="studio-revision-empty">该草稿目前没有可查看的历史版本。</div>';return}
      if(!response.ok)throw new Error(payload?.detail?.message||payload?.detail?.code||'版本历史读取失败');
      const data=payload.data||{};render(Array.isArray(data.revisions)?data.revisions:[]);
    }catch(error){body.innerHTML=`<div class="studio-revision-empty">${esc(error.message||'版本历史服务暂不可用')}</div>`}
  }

  document.addEventListener('click',event=>{
    const button=event.target.closest?.('[data-content-revisions]');if(!button)return;
    event.preventDefault();event.stopPropagation();open(button.dataset.contentRevisions);
  });
})();
