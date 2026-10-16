window.decorateEditorialAudit = function(card,item){
  const discovery=item.quality?.discovery||item.geo?.assessment;
  if(discovery){const box=document.createElement('details');box.className='studio-note';box.style.margin='12px 18px';box.innerHTML='<summary>来源与 GEO 可发现性</summary>'+discovery.platforms.map(row=>`<p><b>${esc(row.platform)}</b><br>${row.checks.map(c=>`${c.passed?'✓':'待补'} ${esc(c.label)}`).join('<br>')}</p>`).join('')+`<small>${esc(discovery.note)}</small>`;card.append(box)}
  const issues=item.quality?.editorial_issues||[];
  if(issues.length){
    const section=document.createElement('details');section.className='studio-note';section.style.margin='12px 18px';
    const labels={source_absence_claim:'来源缺失判断需核对',unverified_experience:'亲测经历缺少依据',unsupported_hype:'夸大表达',template_tone:'模板套话',dense_terminology:'普通读者版术语过密',repeated_opening:'跨平台开头重复',missing_storyboard:'视频缺少完整分镜',performance_number_without_source:'性能数字缺少来源',video_duration_mismatch:'分镜总时长与目标不符',repetitive_motion_layout:'动态镜头布局重复'};
    section.innerHTML=`<summary>有 ${issues.length} 处文案需修改</summary>`+issues.map(i=>`<p><b>${esc(i.platform)} · ${esc(labels[i.code]||i.code)}</b><br>${esc(i.excerpt)}</p>`).join('');card.appendChild(section);
  }
  if(['published','submitted'].includes(item.status))return;
  const controls=document.createElement('div');controls.className='row-actions';controls.innerHTML=`<button class="tiny-btn" data-editorial-check="${esc(item.id)}">重新检查当前文案</button>`;card.appendChild(controls);
};
document.addEventListener('click',async event=>{
  const button=event.target.closest?.('[data-editorial-check]');if(!button)return;
  event.preventDefault();const item=state.contents.find(c=>c.id===button.dataset.editorialCheck);if(!item)return;button.disabled=true;
  try{
    if(!save())throw new Error('请先完成后台数据加载');clearTimeout(window.__syncTimer);if(!await syncState())throw new Error('草稿同步失败，请先核对后台数据');
    const base=String(state.settings.apiBase||'http://127.0.0.1:8000').replace(/\/$/,'');
    const response=await fetch(base+'/internal/content/studio:quality-check',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({content_id:item.id})});
    const payload=await response.json();if(!response.ok)throw new Error(payload.detail?.message||'检查失败');
    if(payload.data.revision!==serverStateRevision)throw new Error('后台草稿已更新，请刷新后再检查');
    item.quality=payload.data.quality;save();clearTimeout(window.__syncTimer);if(!await syncState())throw new Error('检查已完成，结果未保存，请核对同步状态');renderContent();
    const count=item.quality.editorial_issues?.length||0;toast(count?`检查完成，有 ${count} 处需修改`:'未发现这些规则覆盖的问题；事实与效果仍需核对');
  }catch(error){toast(error.message)}finally{button.disabled=false}
},true);
