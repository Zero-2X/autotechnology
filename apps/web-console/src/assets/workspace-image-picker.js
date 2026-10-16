document.addEventListener('click',event=>{
  const button=event.target.closest?.('[data-content-workspace-select]');if(!button)return;
  event.preventDefault();event.stopImmediatePropagation();
  const item=state.contents.find(c=>c.id===button.dataset.contentWorkspaceSelect),platform=button.dataset.contentWorkspacePlatform;
  if(!item||['published','submitted'].includes(item.status))return toast('请新建草稿后选择配图，已发布记录保留');
  const tokens=[item.geo?.entity,...(String(item.title||'').match(/[A-Za-z][A-Za-z0-9_-]{2,}/g)||[])].filter(t=>t&&!['ai','api','json','http'].includes(t.toLowerCase())).map(t=>t.toLowerCase());
  const all=(typeof workspaceImageAssets==='undefined'?[]:workspaceImageAssets).filter(a=>a.source==='codex_builtin_imagegen'&&(a.platforms||[]).includes(platform));
  const matching=a=>tokens.some(t=>(a.asset_id+' '+(a.alt||'')).toLowerCase().includes(t));
  all.sort((a,b)=>Number(matching(b))-Number(matching(a))||Number(b.visual_style===item.creativeBrief?.visual_style)-Number(a.visual_style===item.creativeBrief?.visual_style));
  modalMode='workspace-asset-picker';document.querySelector('#modalTitle').textContent=`为 ${platform} 选择已生成图片`;
  document.querySelector('#modalBody').innerHTML='<p class="studio-note">先预览再选择，避免把其他主题的图导入当前草稿。这里只列出已登记的 Codex 内置 ImageGen 图片。</p><div class="workspace-picker-grid">'+all.map(a=>`<article class="studio-section"><img src="assets/${String(a.file).split('/').map(encodeURIComponent).join('/')}" alt="${esc(a.alt||a.asset_id)}" style="display:block;width:100%;height:170px;object-fit:contain;background:#f3f6fb;border-radius:10px"><h3 style="font-size:13px;margin:10px 0 6px">${esc(a.title||a.alt||a.asset_id)}</h3><p style="font-size:11px;color:#7689a4">${matching(a)?'主题词匹配':'其他主题，请核对'} · ${a.model_confirmed===true?'模型已确认':'模型未确认'}</p><button type="button" class="primary-btn" data-content-workspace-asset="${esc(item.id)}" data-content-workspace-platform="${esc(platform)}" data-content-workspace-asset-id="${esc(a.asset_id)}">选择这张图</button></article>`).join('')+'</div>';
  document.querySelector('#confirmModal').textContent='关闭';document.querySelector('#modalBackdrop').classList.add('open');
},true);
document.addEventListener('click',event=>{
  if(event.target.id==='confirmModal'&&modalMode==='workspace-asset-picker'){event.preventDefault();event.stopImmediatePropagation();closeModal()}
},true);
