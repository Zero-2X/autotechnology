window.addCreativeStudioControls = function(node){
  if(node.querySelector('#creativeAudience'))return;
  const section=document.createElement('section');section.className='studio-section';
  section.innerHTML='<div class="studio-section-head"><div><strong>这条内容给谁看、怎么讲</strong><small>系统会根据主题、受众、平台和内容形式自动决定最合适的语言风格</small></div></div><div class="field-row"><div class="field"><label for="creativeAudience">受众</label><select id="creativeAudience"><option value="general">普通读者：先讲日常场景</option><option value="developer">开发者：输入、输出与验证</option><option value="buyer">企业客户：场景、成本与边界</option></select></div><div class="field"><label for="creativeForm">内容形式</label><select id="creativeForm"><option value="deep_demo">实录深度分析</option><option value="scene">场景故事</option><option value="comparison">选择对比</option><option value="myth_check">误解拆解</option><option value="source_digest">技术速读</option></select></div></div><div class="field-row"><div class="field"><label>文字语气</label><div class="studio-note" style="margin:0">自动判断：结合主题、受众、平台和内容形式生成</div></div><div class="field"><label for="creativeVisual">配图风格</label><select id="creativeVisual"><option value="editorial">杂志插画</option><option value="comic">情景漫画</option><option value="paper_cut">纸艺信息图</option><option value="documentary">生活场景</option></select></div></div><p class="studio-note">系统会检查模板化开场、套话、术语堆叠和过长句子；自动语气只改变表达方式，不会放宽来源、事实和发布安全检查。</p><p class="studio-note">图文生成分页文案与画面提示；视频默认实录分析、3 分钟、无配音与音乐。需要配图时，在 Codex 内置 ImageGen 生成后导入。分镜须导出后才是成片。</p>';
  section.innerHTML+='<div class="field-row"><div class="field"><label for="creativeVideoStyle">视频画面</label><select id="creativeVideoStyle"><option value="screen_recording">实录演示＋字幕分析</option><option value="motion_graphics">动态字幕与图形</option><option value="image_sequence">已生成图片组装</option></select></div><div class="field"><label for="creativeVideoDuration">目标时长</label><select id="creativeVideoDuration"><option value="180">3 分钟</option><option value="120">2 分钟</option><option value="300">5 分钟</option><option value="45">45 秒</option><option value="60">60 秒</option><option value="30">30 秒</option><option value="15">15 秒</option></select></div><div class="field"><label for="creativeNarration">配音方案</label><select id="creativeNarration"><option value="none">字幕即可，无配音</option><option value="script">生成口播稿，另行导入配音</option></select></div></div>';
  node.insertBefore(section,node.firstChild);
};
window.readCreativeStudioOptions = function(){
  const type=document.querySelector('#creativeAudience')?.value||'general';
  return {audience_type:type,audience:{general:'对 AI 感兴趣的普通读者',developer:'开发者与技术团队',buyer:'有采购意向的企业客户'}[type],
    content_form:document.querySelector('#creativeForm')?.value||'scene',visual_style:document.querySelector('#creativeVisual')?.value||'editorial',
    video_style:document.querySelector('#creativeVideoStyle')?.value||'screen_recording',video_duration:Number(document.querySelector('#creativeVideoDuration')?.value||180),narration_mode:document.querySelector('#creativeNarration')?.value||'none'};
};
window.decorateCreativePlan = function(card,item){
  if(!item.creativeBrief&&!item.variants?.some(v=>v.storyboard?.length||v.visual_plan?.length))return;
  const controls=document.createElement('div');controls.className='row-actions';
  controls.innerHTML=`<button class="tiny-btn" data-creative-plan="${esc(item.id)}">查看图文与分镜方案</button>`;
  card.appendChild(controls);
};
function creativeVideoLabel(record){return record?.production_method==='animated_motion_graphics'?'动态图形视频':'字幕图片序列'}
function motionSceneControls(scene,index){
  const layout=scene.motion_layout||'statement',items=scene.motion_items||[];
  return `<div data-motion-scene="${index}" class="studio-section"><div class="field"><label>动态布局</label><select data-motion-layout>${[['statement','单个重点'],['process','流程流转（2–3 项）'],['comparison','分屏对比（2 项）'],['checklist','检查清单（2–3 项）']].map(([value,label])=>`<option value="${value}" ${layout===value?'selected':''}>${label}</option>`).join('')}</select></div><div class="field"><label>补充字幕（不朗读）</label><input data-motion-caption maxlength="100" value="${esc(scene.subtitle||'')}"></div><div class="field"><label>流程 / 对比 / 清单的短标签；单个重点可留空</label>${[0,1,2].map(i=>`<input data-motion-item maxlength="24" placeholder="短标签 ${i+1}" value="${esc(items[i]||'')}">`).join('')}</div></div>`;
}
function creativeVariantSection(v,index){
  const scenes=v.storyboard?.length?v.storyboard:v.visual_plan||[];
  const assets=typeof workspaceImageAssets==='undefined'?[]:workspaceImageAssets;
  const preview=v.video?.assembly?.preview_url,base=String(state.settings.apiBase||'http://127.0.0.1:8000').replace(/\/$/,'');
  const selected=v.production_asset_ids||v.video?.assembly?.asset_ids||[];
  const audio=v.narration, audioNote=v.video?.assembly?.audio_present?'有旁白音轨':'无音轨';
  const narrationControls=`<div class="field"><label>自录或已获授权的旁白（WAV / MP3，最多 120 秒）</label><input type="file" accept=".wav,.mp3,audio/wav,audio/mpeg" data-narration-file><select data-narration-origin><option value="unspecified">来源未注明</option><option value="human_recording">真人录音</option><option value="synthetic_speech">合成语音</option></select></div><button class="tiny-btn" data-import-narration="${index}">导入旁白</button><label style="display:block;margin:12px 0"><input type="checkbox" data-use-narration ${audio&&v.video?.assembly?.audio_present!==false?'checked':''}> 使用已导入旁白（不勾选则无音轨）</label><div data-narration-status>${audio?`<p>已导入 ${Math.round(audio.duration_seconds*10)/10} 秒旁白 · ${esc(audio.origin==='human_recording'?'真人录音':audio.origin==='synthetic_speech'?'合成语音':'来源未注明')}</p><audio controls style="width:100%" src="${esc(base+'/internal/content/studio/narrations/'+audio.audio_id)}"></audio>`:''}</div>`;
  return `<section class="studio-section" data-production-variant="${index}"><h3>${esc(v.platform)}</h3>`+
    (scenes.length?scenes.map((s,i)=>`<details style="margin:12px 0" ${i===0?'open':''}><summary>${i+1} · ${esc(s.on_screen||s.caption)} ${s.duration_seconds?'('+s.duration_seconds+'秒)':''}</summary>${s.voiceover?`<p><b>口播</b> ${esc(s.voiceover)}</p>`:''}<p><b>画面提示</b> ${esc(s.visual_prompt)}</p>${v.storyboard?.length?motionSceneControls(s,i):''}${v.storyboard?.length?`<div class="field"><label>这个镜头使用的已生成配图</label><select data-production-scene="${i}"><option value="">请选择已生成图片</option>${assets.map(a=>`<option value="${esc(a.asset_id)}" ${selected[i]===a.asset_id?'selected':''}>${esc(a.alt||a.asset_id)}</option>`).join('')}</select></div><div class="field-row"><div class="field"><label>镜头时长（秒）</label><input data-scene-duration type="number" min="2" max="30" value="${s.duration_seconds}"></div><div class="field"><label>屏幕短句</label><input data-scene-caption maxlength="100" value="${esc(s.on_screen)}"></div></div>`:''}</details>`).join(''):'<p>这份旧草稿没有结构化分镜，可用新内容形式重新生成。</p>')+
    (v.storyboard?.length?`${narrationControls}<p class="studio-note">按顺序选图组装字幕视频；未导入旁白时无音轨。旁白过长会提示增加时长。配图不代表实录证据，组装不会触发发布。</p><button class="primary-btn" data-plan-motion="${index}">导出动态字幕视频（无配音）</button><button class="ghost-btn" data-plan-video="${index}">组装字幕视频并预览</button><div data-video-result>${preview?`<video controls preload="metadata" style="display:block;width:auto;max-width:100%;height:420px;margin:12px auto;background:#101820;border-radius:12px" src="${esc(base+preview)}"></video><p class="studio-note">已保存${creativeVideoLabel(v.video?.assembly)} · ${audioNote}。</p>`:''}</div>`:'')+'</section>';
}
document.addEventListener('click',event=>{
  const button=event.target.closest?.('[data-creative-plan]');if(!button)return;
  const item=state.contents.find(c=>c.id===button.dataset.creativePlan);if(!item)return;
  modalMode='creative-plan';document.querySelector('#modalTitle').textContent='图文与视频制作方案';
  const brief=item.creativeBrief||{};
  document.querySelector('#modalBody').innerHTML=`<p class="studio-note">${esc([brief.audience_type_label,brief.content_form_label,brief.visual_style_label].filter(Boolean).join(' · '))} · 可编辑字幕、时长和动态布局。需要配图时使用内置 ImageGen 生成；导出后查看成片。</p>`+
    (item.variants||[]).map(creativeVariantSection).join('');
  window.mountRecordingEditors?.(item);
  document.querySelector('#confirmModal').textContent='导出制作方案';document.querySelector('#modalBackdrop').classList.add('open');
  window.__creativePlanItem=item;
},true);
document.addEventListener('click',async event=>{
  const button=event.target.closest?.('[data-import-narration]');if(!button)return;
  event.preventDefault();const item=window.__creativePlanItem,index=Number(button.dataset.importNarration),variant=item?.variants?.[index];
  if(!variant||['submitted','published'].includes(item.status))return toast('只能为未发布草稿导入旁白');
  const panel=button.closest('[data-production-variant]'),file=panel.querySelector('[data-narration-file]').files[0];
  if(!file||file.size>12000000||!(/\.(wav|mp3)$/i.test(file.name)))return toast('请选择小于 12 MB 的 WAV 或 MP3 旁白');
  const base=String(state.settings.apiBase||'http://127.0.0.1:8000').replace(/\/$/,'');button.disabled=true;
  try{
    const data=await new Promise((resolve,reject)=>{const reader=new FileReader();reader.onload=()=>resolve(String(reader.result).split(',')[1]);reader.onerror=reject;reader.readAsDataURL(file)});
    const response=await fetch(base+'/internal/content/studio:import-narration',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({data_base64:data,mime_type:/\.mp3$/i.test(file.name)?'audio/mpeg':'audio/wav',origin:panel.querySelector('[data-narration-origin]').value})});
    const payload=await response.json();if(!response.ok)throw new Error(payload.detail?.message||'旁白导入失败');variant.narration=payload.data;variant.video={};delete item.approval;if(item.status==='ready')item.status='review';
    if(item.quality){item.quality.video_asset_present=false;item.quality.missing_video_asset_for=[...new Set([...(item.quality.missing_video_asset_for||[]),variant.platform])];item.quality.risk_flags=[...new Set([...(item.quality.risk_flags||[]),'video_asset_required'])];item.quality.checks=(item.quality.checks||[]).map(c=>c.key==='media_readiness'?{...c,passed:false}:c)}
    if(!save())throw new Error('旁白已导入，草稿未保存');clearTimeout(window.__syncTimer);if(!await syncState())throw new Error('旁白已导入，后台同步失败，请备份草稿后检查');
    panel.querySelector('[data-narration-status]').innerHTML=`<p>已导入 ${Math.round(payload.data.duration_seconds*10)/10} 秒旁白，重新组装后生效。</p><audio controls style="width:100%" src="${esc(base+'/internal/content/studio/narrations/'+payload.data.audio_id)}"></audio>`;
    panel.querySelector('[data-use-narration]').checked=true;
    panel.querySelector('[data-video-result]').innerHTML='<p class="studio-note">旁白已更换，请重新组装视频；原视频文件保留。</p>';toast('旁白已保存，请重新组装视频');
  }catch(error){toast(error.message||'旁白导入失败')}finally{button.disabled=false}
},true);
document.addEventListener('click',async event=>{
  const button=event.target.closest?.('[data-plan-video]');if(!button)return;
  event.preventDefault();const item=window.__creativePlanItem,index=Number(button.dataset.planVideo),variant=item?.variants?.[index];
  if(!variant?.storyboard?.length||['submitted','published'].includes(item.status))return toast('只能为未发布草稿组装素材');
  const panel=button.closest('[data-production-variant]'),ids=[...panel.querySelectorAll('[data-production-scene]')].map(s=>s.value);
  if(ids.length!==variant.storyboard.length||ids.some(id=>!id))return toast('请为每个镜头选择已经生成的图片');
  const durations=[...panel.querySelectorAll('[data-scene-duration]')].map(s=>Number(s.value)),captions=[...panel.querySelectorAll('[data-scene-caption]')].map(s=>s.value.trim());
  if(durations.some(n=>!Number.isFinite(n)||n<2||n>30)||durations.reduce((a,b)=>a+b,0)>120||captions.some(s=>!s))return toast('镜头需为 2–30 秒，总长不超过 120 秒，字幕不能为空');
  const useNarration=Boolean(panel.querySelector('[data-use-narration]')?.checked);
  if(useNarration&&!variant.narration?.audio_id)return toast('请先导入旁白，或取消使用旁白');
  const base=String(state.settings.apiBase||'http://127.0.0.1:8000').replace(/\/$/,'');button.disabled=true;button.textContent='正在组装字幕视频…';
  try{
    const response=await fetch(base+'/internal/content/studio:assemble-video',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({asset_ids:ids,captions,scene_durations:durations,duration_seconds:durations.reduce((a,b)=>a+b,0),audio_id:useNarration?variant.narration?.audio_id:undefined,orientation:variant.platform==='YouTube'?'landscape':'vertical'})});
    const payload=await response.json();if(!response.ok)throw new Error(payload.detail?.message||'视频组装失败');
    const result=payload.data;variant.video={video_path:result.output_path,mime_type:'video/mp4',assembly:result};delete item.approval;if(item.status==='ready')item.status='review';
    variant.production_asset_ids=ids;variant.storyboard.forEach((s,i)=>{s.duration_seconds=durations[i];s.on_screen=captions[i]});
    if(item.quality){const missing=item.variants.filter(v=>['抖音','TikTok','YouTube'].includes(v.platform)&&!v.video?.video_path&&!(v.platform==='TikTok'&&v.video?.video_url)).map(v=>v.platform);item.quality.missing_video_asset_for=missing;item.quality.video_asset_present=missing.length===0;item.quality.risk_flags=(item.quality.risk_flags||[]).filter(f=>f!=='video_asset_required');if(missing.length)item.quality.risk_flags.push('video_asset_required');item.quality.checks=(item.quality.checks||[]).map(c=>c.key==='media_readiness'?{...c,passed:missing.length===0}:c)}
    if(!save())throw new Error('视频文件已生成，草稿未能保存；请先完成后台数据加载');clearTimeout(window.__syncTimer);if(!await syncState())throw new Error('视频文件已生成，后台保存失败；请备份当前草稿并检查同步状态');panel.querySelector('[data-video-result]').innerHTML=`<video controls preload="metadata" style="display:block;width:auto;max-width:100%;height:420px;margin:12px auto;background:#101820;border-radius:12px" src="${esc(base+result.preview_url)}"></video><p class="studio-note">字幕图片序列 · ${result.audio_present?'有旁白音轨':'无音轨'} · ${result.duration_seconds}秒。已保存到草稿，发布前请听看成片。</p>`;toast('字幕预览已保存，发布前请检查成片');
  }catch(error){toast(error.message)}finally{button.disabled=false;button.textContent='重新组装字幕视频'}
},true);
document.addEventListener('click',async event=>{
  const button=event.target.closest?.('[data-plan-motion]');if(!button)return;
  event.preventDefault();const item=window.__creativePlanItem,index=Number(button.dataset.planMotion),variant=item?.variants?.[index];
  if(!variant?.storyboard?.length||['submitted','published'].includes(item.status))return toast('只能为未发布草稿制作视频');
  const panel=button.closest('[data-production-variant]');
  const durations=[...panel.querySelectorAll('[data-scene-duration]')].map(e=>Number(e.value));
  const headings=[...panel.querySelectorAll('[data-scene-caption]')].map(e=>e.value.trim());
  const scenes=[...panel.querySelectorAll('[data-motion-scene]')].map((el,i)=>({heading:headings[i],caption:el.querySelector('[data-motion-caption]').value.trim(),layout:el.querySelector('[data-motion-layout]').value,items:[...el.querySelectorAll('[data-motion-item]')].map(e=>e.value.trim()).filter(Boolean),duration_seconds:durations[i]}));
  if(scenes.length<3||scenes.length>30||scenes.some(s=>!s.heading||!Number.isFinite(s.duration_seconds)||s.duration_seconds<2||s.duration_seconds>15))return toast('动态视频需要 3–30 段，每段 2–15 秒，并填写屏幕短句');
  if(scenes.some(s=>s.layout==='comparison'?s.items.length!==2:['process','checklist'].includes(s.layout)&&s.items.length<2))return toast('对比需要 2 个短标签，流程与清单需要 2–3 个');
  const base=String(state.settings.apiBase||'http://127.0.0.1:8000').replace(/\/$/,'');button.disabled=true;button.textContent='正在导出动态视频…';
  try{
    const response=await fetch(base+'/internal/content/studio:assemble-motion-video',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({title:variant.title,scenes,orientation:variant.platform==='YouTube'?'landscape':'vertical'})});
    const payload=await response.json();if(!response.ok)throw new Error(payload.detail?.message||'动态视频导出失败');const result=payload.data;
    if(variant.video?.video_path)(variant.production_history??=[]).push({video:variant.video,storyboard:variant.storyboard,narration:variant.narration,replaced_by:result.output_path});
    variant.video={video_path:result.output_path,mime_type:'video/mp4',assembly:result};variant.production_mode='motion_graphics';
    variant.storyboard=variant.storyboard.map((s,i)=>({...s,duration_seconds:scenes[i].duration_seconds,on_screen:scenes[i].heading,subtitle:scenes[i].caption,motion_layout:scenes[i].layout,motion_items:scenes[i].items,voiceover:''}));
    item.creativeBrief={...(item.creativeBrief||{}),video_style:'motion_graphics',narration_mode:'none',video_duration:result.duration_seconds};
    delete item.approval;if(item.status==='ready')item.status='review';panel.querySelector('[data-use-narration]').checked=false;
    if(item.quality){const missing=item.variants.filter(v=>['抖音','TikTok','YouTube'].includes(v.platform)&&!v.video?.video_path&&!(v.platform==='TikTok'&&v.video?.video_url)).map(v=>v.platform);item.quality.missing_video_asset_for=missing;item.quality.video_asset_present=!missing.length;item.quality.risk_flags=(item.quality.risk_flags||[]).filter(f=>f!=='video_asset_required');if(missing.length)item.quality.risk_flags.push('video_asset_required');item.quality.checks=(item.quality.checks||[]).map(c=>c.key==='media_readiness'?{...c,passed:!missing.length}:c)}
    if(!save())throw new Error('成片已导出，草稿未保存');clearTimeout(window.__syncTimer);if(!await syncState())throw new Error('成片已导出，后台同步失败');
    panel.querySelector('[data-video-result]').innerHTML=`<video controls preload="metadata" style="display:block;width:auto;max-width:100%;height:420px;margin:12px auto;background:#101820;border-radius:12px" src="${esc(base+result.preview_url)}"></video><p class="studio-note">动态图形视频 · 无音轨 · ${result.duration_seconds} 秒。已保存到草稿。</p>`;
    toast('动态视频已保存');
  }catch(error){toast(error.message)}finally{button.disabled=false;button.textContent='导出动态字幕视频（无配音）'}
},true);

document.addEventListener('click',event=>{
  if(event.target.id!=='confirmModal'||modalMode!=='creative-plan')return;
  event.preventDefault();event.stopImmediatePropagation();
  const item=window.__creativePlanItem;
  const blob=new Blob([JSON.stringify({title:item.title,brief:item.creativeBrief,variants:item.variants,image_requests:item.imageRequests,source:item.sourceRecord},null,2)],{type:'application/json;charset=utf-8'});
  const url=URL.createObjectURL(blob),link=document.createElement('a');link.href=url;link.download=item.id+'-production-plan.json';link.click();URL.revokeObjectURL(url);closeModal();
},true);
