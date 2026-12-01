/* Presentation only. Action markup is supplied by the existing controller. */
(() => {
  'use strict';
  const esc=value=>String(value??'').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
  const score=value=>['number','string'].includes(typeof value)&&String(value).trim()!==''&&Number.isFinite(Number(value))?Math.max(0,Math.min(100,Number(value))):null;
  function render({item,image,platforms,revisionNo,statusLabel,primaryAction,toolButtons,toolsOpen}){
    const video=item.variants?.some(v=>v.video?.assembly?.preview_url);
    const asset=(item.mediaAssets||[]).find(a=>a.data_uri===image);
    const placeholder=String(image||'').startsWith('data:image/svg+xml');
    const badge=placeholder?'待导入真实配图 · Codex ImageGen':asset?.source==='codex_builtin_imagegen'?'CODEX IMAGEGEN · 已导入':'已绑定视觉素材';
    const media=image?`<img src="${esc(image)}" alt="${esc(item.mediaName||'内容配图')}" loading="lazy"><span class="content-card-media-badge">${badge}</span>`:`<div class="calm-type-cover"><b>${video?'▶':'Aa'}</b><span>${video?'字幕视频':'文字草稿'}</span></div>`;
    return `<article class="content-card" data-content-id="${esc(item.id)}"><div class="content-card-media${image?'':' calm-no-image'}">${media}<button type="button" class="content-media-open" data-work-preview="${esc(item.id)}" aria-label="阅读：${esc(item.title)}"></button></div><div class="content-card-body"><div class="content-meta"><span class="status ${item.status==='published'?'green':item.status==='review'?'amber':item.status==='ready'?'blue':'gray'}">${esc(statusLabel)}</span><small class="small-code">${revisionNo?`v${esc(revisionNo)}`:esc(item.version||'v1')}</small>${item.variants?.length?`<div class="studio-variant-strip">${item.variants.map(v=>`<span>${esc(v.platform)}</span>`).join('')}</div>`:''}</div><h3><button type="button" class="content-title-open" data-work-preview="${esc(item.id)}">${esc(item.title)}</button></h3><p>${esc(item.body)}</p><div class="content-foot"><small>${esc(item.account||'未指定账号')} · ${esc(item.updated||'')}</small></div><div class="content-card-cta"><button type="button" class="tiny-btn" data-work-preview="${esc(item.id)}">阅读内容 ↗</button>${primaryAction}<span class="content-card-platform-count">${platforms.length} 个平台变体</span></div><details class="content-card-tools" ${toolsOpen?'open':''}><summary>素材、制作与检查</summary><div class="row-actions">${toolButtons}</div></details></div></article>`;
  }
  window.__contentCard={render,score};
})();
