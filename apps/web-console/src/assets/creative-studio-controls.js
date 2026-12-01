window.addCreativeStudioControls = function(node){
  if(node.querySelector('#creativeAudience'))return;
  const section=document.createElement('section');section.className='studio-section';
  section.innerHTML='<div class="studio-section-head"><div><strong>这条内容给谁看、怎么讲</strong><small>系统会根据主题、受众、平台和内容形式自动决定最合适的语言风格</small></div></div><div class="field-row"><div class="field"><label for="creativeAudience">受众</label><select id="creativeAudience"><option value="general">普通读者：先讲日常场景</option><option value="developer">开发者：输入、输出与验证</option><option value="buyer">企业客户：场景、成本与边界</option></select></div><div class="field"><label for="creativeForm">内容形式</label><select id="creativeForm"><option value="deep_demo">实录深度分析</option><option value="scene">场景故事</option><option value="comparison">选择对比</option><option value="myth_check">误解拆解</option><option value="source_digest">技术速读</option></select></div></div><div class="field-row"><div class="field"><label>文字语气</label><div class="studio-note" style="margin:0">自动判断：结合主题、受众、平台和内容形式生成</div></div><div class="field"><label for="creativeVisual">配图风格</label><select id="creativeVisual"><option value="editorial">杂志插画</option><option value="comic">情景漫画</option><option value="paper_cut">纸艺信息图</option><option value="documentary">生活场景</option></select></div></div><p class="studio-note">系统会检查模板化开场、套话、术语堆叠和过长句子；自动语气只改变表达方式，不会放宽来源、事实和发布安全检查。</p><p class="studio-note">视频默认字幕驱动动态图形、45 秒、无配音和音乐；实录用于真实操作演示，图片序列使用已生成配图。需要配图时，在 Codex 内置 ImageGen 生成后导入。分镜导出后才是成片。</p>';
  section.innerHTML+='<div class="field-row"><div class="field"><label for="creativeVideoStyle">视频画面</label><select id="creativeVideoStyle"><option value="motion_graphics">动态字幕与图形</option><option value="screen_recording">实录演示＋字幕分析</option><option value="image_sequence">已生成图片组装</option></select></div><div class="field"><label for="creativeVideoDuration">目标时长</label><select id="creativeVideoDuration"><option value="45">45 秒</option><option value="30">30 秒</option><option value="60">60 秒</option><option value="15">15 秒</option><option value="120">2 分钟</option><option value="180">3 分钟</option><option value="300">5 分钟</option></select></div><div class="field"><label for="creativeNarration">配音方案</label><select id="creativeNarration"><option value="none">字幕即可，无配音</option><option value="script">生成口播稿，另行导入配音</option></select></div></div><div class="field"><label><input type="checkbox" id="creativeBilingualSubtitles"> 生成中英双语字幕</label><small>默认关闭以保持画面简洁；仅用于动态字幕视频。主语言跟随平台，另一语言逐镜对照。</small></div>';
  const videoStyle=section.querySelector('#creativeVideoStyle'),bilingual=section.querySelector('#creativeBilingualSubtitles');
  videoStyle.addEventListener('change',()=>{bilingual.disabled=videoStyle.value!=='motion_graphics';if(bilingual.disabled)bilingual.checked=false});
  node.insertBefore(section,node.firstChild);
};
window.readCreativeStudioOptions = function(){
  const type=document.querySelector('#creativeAudience')?.value||'general';
  return {audience_type:type,audience:{general:'对 AI 感兴趣的普通读者',developer:'开发者与技术团队',buyer:'有采购意向的企业客户'}[type],
    content_form:document.querySelector('#creativeForm')?.value||'scene',visual_style:document.querySelector('#creativeVisual')?.value||'editorial',
    video_style:document.querySelector('#creativeVideoStyle')?.value||'motion_graphics',video_duration:Number(document.querySelector('#creativeVideoDuration')?.value||45),narration_mode:document.querySelector('#creativeNarration')?.value||'none',bilingual_subtitles:Boolean(document.querySelector('#creativeBilingualSubtitles')?.checked)};
};
window.decorateCreativePlan = function(card,item){
  if(!item.creativeBrief&&!item.variants?.some(v=>v.storyboard?.length||v.visual_plan?.length))return;
  const controls=document.createElement('div');controls.className='row-actions';
  controls.innerHTML=`<button class="tiny-btn" data-creative-plan="${esc(item.id)}">查看图文与分镜方案</button>`;
  card.appendChild(controls);
};
function creativeVideoLabel(record){return record?.production_method==='animated_motion_graphics'?'动态图形视频':'字幕图片序列'}
function creativeTechnicalQaSummary(qa){
  const status=qa?.status==='passed'?'通过':qa?.status==='failed'?'失败':'待人工复核',facts=qa?.observed||{};
  const fields=[];if(facts.width&&facts.height)fields.push(`${facts.width}×${facts.height}`);if(Number.isFinite(Number(facts.frame_rate))&&facts.frame_rate!==null)fields.push(`${Math.round(Number(facts.frame_rate)*100)/100} fps`);if(Number.isFinite(Number(facts.duration_seconds))&&facts.duration_seconds!==null)fields.push(`${Math.round(Number(facts.duration_seconds)*10)/10} 秒`);if(facts.video_codec)fields.push(String(facts.video_codec).toUpperCase());if(facts.audio_stream_count!==null&&facts.audio_stream_count!==undefined)fields.push(facts.audio_stream_count===0?'无音轨':`${facts.audio_stream_count} 条音轨`);
  const codes=Array.isArray(qa?.findings)?qa.findings.map(row=>row?.code).filter(code=>typeof code==='string'&&/^[A-Z0-9_]{1,64}$/.test(code)):[];
  return `技术质检${status}${fields.length?` · ${fields.join(' · ')}`:''}${codes.length?` · ${[...new Set(codes)].join(', ')}`:qa?'':' · 未收到质检报告'}`;
}
function creativeVideoVersionId(video){
  const recorded=String(video?.assembly?.version_id||'');if(/^[A-Za-z0-9._:-]{1,128}$/.test(recorded))return recorded;
  const basename=String(video?.video_path||'').split(/[\\/]/).pop().replace(/[^A-Za-z0-9._-]/g,'_').slice(0,110);return basename?`legacy-${basename}`:'';
}
function creativeSceneId(scene,index){return typeof scene?.scene_id==='string'&&/^[A-Za-z0-9._:-]{1,128}$/.test(scene.scene_id)?scene.scene_id:`scene-${String(index+1).padStart(2,'0')}`}
function creativeVideoVersionRows(variant){
  const rows=[],seen=new Set(),add=row=>{
    const video=row?.video||row?.variant_video,id=String(row?.version_id||creativeVideoVersionId(video));
    if(!id||!video?.video_path||seen.has(id))return;
    seen.add(id);rows.push({...row,version_id:id,video});
  };
  (Array.isArray(variant.video_versions)?variant.video_versions:[]).forEach(add);
  (Array.isArray(variant.production_history)?variant.production_history:[]).forEach(row=>add({...row,version_id:creativeVideoVersionId(row.video)}));
  if(variant.video?.video_path)add({version_id:variant.current_video_version_id||creativeVideoVersionId(variant.video),video:variant.video,
    storyboard:variant.storyboard,narration:variant.narration,production_mode:variant.production_mode,created_at:variant.video.assembly?.created_at});
  return rows;
}
function appendCreativeVideoVersion(variant,result,productionMode,{storyboard,assetIds}={}){
  const rows=creativeVideoVersionRows(variant),versionId=String(result.version_id||creativeVideoVersionId({video_path:result.output_path}));
  if(!/^[A-Za-z0-9._:-]{1,128}$/.test(versionId))throw new Error('渲染器返回了无效的视频版本编号');
  if(rows.some(row=>row.version_id===versionId))throw new Error('渲染器返回了重复的视频版本编号');
  const video={video_path:result.output_path,mime_type:'video/mp4',assembly:result};
  rows.push({version_id:versionId,parent_version_id:result.parent_version_id||variant.current_video_version_id||creativeVideoVersionId(variant.video)||null,
    video,storyboard:JSON.parse(JSON.stringify(storyboard||variant.storyboard||[])),asset_ids:assetIds?JSON.parse(JSON.stringify(assetIds)):undefined,narration:variant.narration?JSON.parse(JSON.stringify(variant.narration)):null,
    production_mode:productionMode,created_at:result.created_at||new Date().toISOString()});
  variant.video_versions=rows;variant.current_video_version_id=versionId;variant.video=video;variant.production_mode=productionMode;
  return versionId;
}
function creativeVideoHistoryMarkup(variant,index,base){
  const rows=creativeVideoVersionRows(variant).slice().reverse();if(!rows.length)return '';
  const currentId=variant.current_video_version_id||creativeVideoVersionId(variant.video);
  return `<details data-video-history style="margin-top:14px"><summary>成片版本 · ${rows.length} 个 · 仅切换投递素材，不会自动发布</summary>${rows.map(row=>{
    const record=row.video?.assembly||{},isCurrent=row.version_id===currentId;
    const preview=typeof record.preview_url==='string'&&/^\/internal\/content\/studio\/videos\/studio-[a-f0-9]{12}-(?:vertical|landscape)\.mp4$/.test(record.preview_url)?base+record.preview_url:'';
    const dimensions=record.width&&record.height?`${record.width}×${record.height}`:(record.orientation==='landscape'?'16:9 横版':record.orientation==='vertical'?'9:16 竖版':'画幅未记录');
    const duration=Number.isFinite(Number(record.duration_seconds))?`${Math.round(Number(record.duration_seconds)*10)/10} 秒`:'时长未记录';
    const created=record.created_at?new Date(record.created_at).toLocaleString():'生成时间未记录';
    const mode=record.production_method==='animated_motion_graphics'?'动态图形':record.production_method==='captioned_image_sequence'?'字幕图片序列':'本地视频素材';
    const lang=record.bilingual_subtitles?`${record.primary_locale||'主语言'} + ${record.secondary_locale||'次语言'}`:`${record.primary_locale||'单语字幕'}`;
    const digest=String(record.output_sha256||'').slice(0,12)||'hash 未记录';
    const cache=record.rendered_scene_count!==undefined?` · 本次重渲 ${record.rendered_scene_count} 镜 / 复用 ${record.reused_scene_count||0} 镜`:'';
    return `<article class="studio-section" data-video-version="${esc(row.version_id)}" style="margin:10px 0;padding:12px"><div class="studio-section-head"><strong>${esc(row.version_id)}</strong><small data-version-current>${isCurrent?'当前投递素材':''}</small></div><p class="studio-note">${esc(created)} · ${mode} · ${dimensions} · ${duration} · ${esc(lang)} · SHA ${esc(digest)} · ${esc(creativeTechnicalQaSummary(record.technical_qa))}${cache}</p>${preview?`<video controls preload="metadata" style="display:block;width:auto;max-width:100%;height:260px;margin:8px auto;background:#101820;border-radius:10px" src="${esc(preview)}"></video>`:'<p class="studio-note">此历史版本没有本机预览链接。</p>'}<button class="tiny-btn" data-select-video-version="${esc(row.version_id)}" data-video-variant="${index}" ${isCurrent?'disabled':''}>${isCurrent?'当前版本':'设为当前投递视频'}</button></article>`;
  }).join('')}</details>`;
}
function refreshCreativeVideoHistory(panel,variant,index,base){
  panel.querySelector('[data-video-history]')?.remove();
  const markup=creativeVideoHistoryMarkup(variant,index,base),result=panel.querySelector('[data-video-result]');
  if(markup&&result)result.insertAdjacentHTML('afterend',markup);
}
const MOTION_SHOTS={
  hook:{label:'具体问题',layout:'statement',min:0,max:0,range:'3–6 秒',description:'用具体疑问、异常或结果开场。',motion:'主体平滑进入并轻推近。'},
  explain:{label:'解释一个判断',layout:'statement',min:0,max:0,range:'5–10 秒',description:'解释一个核心事实，保留必要条件。',motion:'主体轻微漂移，字幕保持稳定。'},
  process:{label:'过程流转',layout:'process',min:2,max:3,range:'6–12 秒',description:'按真实先后顺序展示步骤。',motion:'主体沿路径移动，步骤逐个点亮。'},
  compare:{label:'选择对比',layout:'comparison',min:2,max:2,range:'6–12 秒',description:'比较同一层面的两种做法及其代价。',motion:'两侧依次展开，主体停在比较焦点。'},
  evidence:{label:'核验证据',layout:'checklist',min:2,max:3,range:'6–12 秒',description:'展示核验事实需要的输入、证据或检查动作。',motion:'检查项逐条显现，主体扫过当前项。'},
  boundary:{label:'限制与边界',layout:'comparison',min:2,max:2,range:'5–10 秒',description:'并列展示可确认与尚不能确认的范围。',motion:'主体在两侧间移动，停在待确认侧。'},
  close:{label:'收束',layout:'statement',min:0,max:0,range:'3–7 秒',description:'用可执行判断或验证问题收尾。',motion:'主体缓慢回到中心并收小。'}
};
function inferMotionShot(layout,index,count){if(layout==='statement'&&index===0)return 'hook';if(layout==='statement'&&count>1&&index===count-1)return 'close';return {statement:'explain',process:'process',comparison:'compare',checklist:'evidence'}[layout]||'explain'}
function motionShotSummary(role){return `${role.description} 建议 ${role.range}。${role.motion}`}
function motionSceneControls(scene,index,count,bilingual=false,primaryLocale='zh-CN'){
  const layout=scene.motion_layout||'statement',suggested=inferMotionShot(layout,index,count),shotType=MOTION_SHOTS[scene.shot_type]?.layout===layout?scene.shot_type:suggested,items=scene.motion_items||[],role=MOTION_SHOTS[shotType];
  const secondaryLocale=primaryLocale==='en-US'?'zh-CN':'en-US',localeName=value=>value==='en-US'?'English':'简体中文';
  const bilingualFields=bilingual?`<div class="field-row"><div class="field"><label>${localeName(secondaryLocale)} 主屏短句</label><input data-secondary-heading maxlength="60" value="${esc(scene.on_screen_secondary||'')}"></div><div class="field"><label>${localeName(secondaryLocale)} 补充字幕</label><input data-secondary-caption maxlength="60" value="${esc(scene.subtitle_secondary||'')}"></div></div><small>主语言：${localeName(primaryLocale)} · 次语言：${localeName(secondaryLocale)} · 每条字幕最多 60 字</small>`:'';
  return `<div data-motion-scene="${index}" class="studio-section"><div class="field"><label>技术镜头角色</label><select data-shot-type>${Object.entries(MOTION_SHOTS).map(([value,entry])=>`<option value="${value}" ${shotType===value?'selected':''}>${entry.label}</option>`).join('')}</select><input type="hidden" data-motion-layout value="${role.layout}"><p class="studio-note" data-shot-summary>${motionShotSummary(role)}</p><small>绑定布局：<span data-shot-layout>${role.layout}</span></small></div><div class="field"><label>主屏短句</label><input data-scene-caption maxlength="60" value="${esc(scene.on_screen||'')}"></div><div class="field"><label>补充字幕（不朗读）</label><input data-motion-caption maxlength="${bilingual?60:80}" value="${esc(scene.subtitle||'')}"></div>${bilingualFields}<div class="field" data-shot-items ${role.max===0?'hidden':''}><label>短标签（每项最多 24 字）</label>${[0,1,2].map(i=>`<input data-motion-item maxlength="24" placeholder="短标签 ${i+1}" value="${esc(items[i]||'')}" ${i>=role.max?'disabled':''}>`).join('')}<small data-shot-item-hint>${role.min===role.max?`需要 ${role.min} 项`:`需要 ${role.min}–${role.max} 项`}</small></div></div>`;
}
function syncMotionShotEditor(section,clearIncompatible=true){
  const select=section.querySelector('[data-shot-type]'),role=MOTION_SHOTS[select?.value];if(!role)return;
  const layout=section.querySelector('[data-motion-layout]'),oldLayout=layout.value;layout.value=role.layout;
  const inputs=[...section.querySelectorAll('[data-motion-item]')];
  if(clearIncompatible&&(role.max===0||oldLayout!==role.layout))inputs.forEach(input=>input.value='');
  inputs.forEach((input,index)=>{input.disabled=index>=role.max;if(input.disabled)input.value=''});
  section.querySelector('[data-shot-items]').hidden=role.max===0;
  section.querySelector('[data-shot-summary]').textContent=motionShotSummary(role);
  section.querySelector('[data-shot-layout]').textContent=role.layout;
  section.querySelector('[data-shot-item-hint]').textContent=role.min===role.max?`需要 ${role.min} 项`:`需要 ${role.min}–${role.max} 项`;
}
document.addEventListener('change',event=>{const select=event.target.closest?.('[data-shot-type]');if(select)syncMotionShotEditor(select.closest('[data-motion-scene]'))});
function creativeVariantSection(v,index,brief={}){
  const scenes=v.storyboard?.length?v.storyboard:v.visual_plan||[];
  const assets=typeof workspaceImageAssets==='undefined'?[]:workspaceImageAssets;
  const preview=v.video?.assembly?.preview_url,base=String(state.settings.apiBase||'http://127.0.0.1:8000').replace(/\/$/,'');
  const selected=v.production_asset_ids||v.video?.assembly?.asset_ids||[];
  const audio=v.narration, audioNote=v.video?.assembly?.audio_present?'有旁白音轨':'无音轨';
  const primaryLocale=v.locale||'zh-CN',videoOrientation=v.video?.assembly?.orientation||(['YouTube'].includes(v.platform)?'landscape':'vertical');
  const narrationControls=`<div class="field"><label>自录或已获授权的旁白（WAV / MP3，最多 120 秒）</label><input type="file" accept=".wav,.mp3,audio/wav,audio/mpeg" data-narration-file><select data-narration-origin><option value="unspecified">来源未注明</option><option value="human_recording">真人录音</option><option value="synthetic_speech">合成语音</option></select></div><button class="tiny-btn" data-import-narration="${index}">导入旁白</button><label style="display:block;margin:12px 0"><input type="checkbox" data-use-narration ${audio&&v.video?.assembly?.audio_present!==false?'checked':''}> 使用已导入旁白（不勾选则无音轨）</label><div data-narration-status>${audio?`<p>已导入 ${Math.round(audio.duration_seconds*10)/10} 秒旁白 · ${esc(audio.origin==='human_recording'?'真人录音':audio.origin==='synthetic_speech'?'合成语音':'来源未注明')}</p><audio controls style="width:100%" src="${esc(base+'/internal/content/studio/narrations/'+audio.audio_id)}"></audio>`:''}</div>`;
  return `<section class="studio-section" data-production-variant="${index}"><h3>${esc(v.platform)}</h3>`+
    (scenes.length?scenes.map((s,i)=>`<details style="margin:12px 0" ${i===0?'open':''}><summary>${i+1} · ${esc(s.on_screen||s.caption)} ${s.duration_seconds?'('+s.duration_seconds+'秒)':''}</summary>${s.voiceover?`<p><b>口播</b> ${esc(s.voiceover)}</p>`:''}<p><b>画面提示</b> ${esc(s.visual_prompt)}</p>${v.storyboard?.length?motionSceneControls(s,i,v.storyboard.length,Boolean(brief.bilingual_subtitles),primaryLocale):''}${v.storyboard?.length?`<div class="field"><label>这个镜头使用的已生成配图</label><select data-production-scene="${i}"><option value="">请选择已生成图片</option>${assets.map(a=>`<option value="${esc(a.asset_id)}" ${selected[i]===a.asset_id?'selected':''}>${esc(a.alt||a.asset_id)}</option>`).join('')}</select></div><div class="field"><label>镜头时长（秒）</label><input data-scene-duration type="number" min="2" max="15" value="${s.duration_seconds}"></div>`:''}</details>`).join(''):'<p>这份旧草稿没有结构化分镜，可用新内容形式重新生成。</p>')+
    (v.storyboard?.length?`<div class="field"><label>导出画幅</label><select data-video-orientation><option value="vertical" ${videoOrientation==='vertical'?'selected':''}>竖版 9:16</option><option value="landscape" ${videoOrientation==='landscape'?'selected':''}>横版 16:9</option></select><small>${v.platform==='YouTube'?'YouTube 默认横版':'短视频平台默认竖版'}；可按内容覆写。</small></div>${narrationControls}<p class="studio-note">按镜头顺序组装；未导入旁白时无音轨。旁白过长会提示增加时长。配图不代表实录证据，组装不会触发发布。</p><button class="primary-btn" data-plan-motion="${index}">导出动态字幕视频（无配音）</button><button class="ghost-btn" data-plan-video="${index}">组装字幕视频并预览</button><div data-video-result>${preview?`<video controls preload="metadata" style="display:block;width:auto;max-width:100%;height:420px;margin:12px auto;background:#101820;border-radius:12px" src="${esc(base+preview)}"></video><p class="studio-note">已保存${creativeVideoLabel(v.video?.assembly)} · ${audioNote}。</p>`:''}</div>${creativeVideoHistoryMarkup(v,index,base)}`:'')+'</section>';
}
document.addEventListener('click',event=>{
  const button=event.target.closest?.('[data-creative-plan]');if(!button)return;
  const item=state.contents.find(c=>c.id===button.dataset.creativePlan);if(!item)return;
  (item.variants||[]).forEach(variant=>(variant.storyboard||[]).forEach((scene,index)=>{scene.scene_id=creativeSceneId(scene,index)}));
  modalMode='creative-plan';document.querySelector('#modalTitle').textContent='图文与视频制作方案';
  const brief=item.creativeBrief||{};
  document.querySelector('#modalBody').innerHTML=`<p class="studio-note">${esc([brief.audience_type_label,brief.content_form_label,brief.visual_style_label].filter(Boolean).join(' · '))} · 可编辑字幕、时长和动态布局。需要配图时使用内置 ImageGen 生成；导出后查看成片。</p>`+
    (item.variants||[]).map((variant,index)=>creativeVariantSection(variant,index,item.creativeBrief||{})).join('');
  window.mountRecordingEditors?.(item);
  document.querySelector('#confirmModal').textContent='导出制作方案';document.querySelector('#modalBackdrop').classList.add('open');
  window.__creativePlanItem=item;
},true);
document.addEventListener('click',async event=>{
  const button=event.target.closest?.('[data-select-video-version]');if(!button)return;
  event.preventDefault();const item=window.__creativePlanItem,index=Number(button.dataset.videoVariant),variant=item?.variants?.[index];
  if(!item||!variant||['submitted','published'].includes(item.status))return toast('只能为未发布草稿切换当前视频版本');
  const version=creativeVideoVersionRows(variant).find(row=>row.version_id===button.dataset.selectVideoVersion);if(!version)return toast('找不到这个成片版本');
  const old={video:variant.video,current:variant.current_video_version_id,versions:variant.video_versions,productionMode:variant.production_mode,approval:item.approval,status:item.status};
  variant.video_versions=creativeVideoVersionRows(variant);variant.video=JSON.parse(JSON.stringify(version.video));variant.current_video_version_id=version.version_id;
  variant.production_mode=version.production_mode||(variant.video.assembly?.production_method==='animated_motion_graphics'?'motion_graphics':'image_sequence');
  delete item.approval;if(item.status==='ready')item.status='review';
  const rollback=()=>{variant.video=old.video;variant.current_video_version_id=old.current;variant.video_versions=old.versions;variant.production_mode=old.productionMode;if(old.approval===undefined)delete item.approval;else item.approval=old.approval;item.status=old.status;save()};
  if(!save()){rollback();return toast('切换未保存：请检查草稿同步状态')}
  clearTimeout(window.__syncTimer);
  if(!await syncState()){rollback();return toast('后台同步失败，已恢复切换前的视频指针和审批状态')}
  const panel=button.closest('[data-production-variant]'),base=String(state.settings.apiBase||'http://127.0.0.1:8000').replace(/\/$/,''),record=version.video.assembly||{};
  if(panel.querySelector('[data-video-orientation]')&&['vertical','landscape'].includes(record.orientation))panel.querySelector('[data-video-orientation]').value=record.orientation;
  const preview=typeof record.preview_url==='string'&&/^\/internal\/content\/studio\/videos\/studio-[a-f0-9]{12}-(?:vertical|landscape)\.mp4$/.test(record.preview_url)?base+record.preview_url:'';
  panel.querySelector('[data-video-result]').innerHTML=`${preview?`<video controls preload="metadata" style="display:block;width:auto;max-width:100%;height:420px;margin:12px auto;background:#101820;border-radius:12px" src="${esc(preview)}"></video>`:''}<p class="studio-note">当前投递素材已切换到 ${esc(version.version_id)}；分镜与配图的编辑状态保留不变。审批已清除，请人工核对视频与文案后重新审核。</p>`;
  panel.querySelectorAll('[data-video-version]').forEach(card=>{const active=card.dataset.videoVersion===version.version_id,mark=card.querySelector('[data-version-current]'),select=card.querySelector('[data-select-video-version]');if(mark)mark.textContent=active?'当前投递素材':'';if(select){select.disabled=active;select.textContent=active?'当前版本':'设为当前投递视频'}});
  toast('当前视频已切换，审批已回退到人工审核');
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
  const primaryLocale=variant.locale||'zh-CN',secondaryLocale=primaryLocale==='en-US'?'zh-CN':'en-US';
  const base=String(state.settings.apiBase||'http://127.0.0.1:8000').replace(/\/$/,'');button.disabled=true;button.textContent='正在组装字幕视频…';
  let generatedResult=null;
  try{
  const secondaryCaptions=[...panel.querySelectorAll('[data-motion-scene]')].map(el=>el.querySelector('[data-secondary-heading]')?.value.trim()||'');
  const sceneIds=variant.storyboard.map(creativeSceneId),parentVersionId=variant.current_video_version_id||creativeVideoVersionId(variant.video)||null;
  const response=await fetch(base+'/internal/content/studio:assemble-video',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({asset_ids:ids,captions,secondary_captions:item.creativeBrief?.bilingual_subtitles?secondaryCaptions:undefined,primary_locale:primaryLocale,secondary_locale:item.creativeBrief?.bilingual_subtitles?secondaryLocale:undefined,scene_durations:durations,scene_ids:sceneIds,parent_version_id:parentVersionId,duration_seconds:durations.reduce((a,b)=>a+b,0),audio_id:useNarration?variant.narration?.audio_id:undefined,orientation:panel.querySelector('[data-video-orientation]').value})});
    const payload=await response.json();if(!response.ok)throw new Error(payload.detail?.message||'视频组装失败');
    const result=generatedResult=payload.data;if(result.technical_qa?.status==='failed'){const message=creativeTechnicalQaSummary(result.technical_qa);panel.querySelector('[data-video-result]').textContent=`${message}。本次成片未挂到草稿素材；本机文件已保留：${result.output_path||'路径未返回'}`;throw new Error(`${message}，视频未挂到草稿素材`)}const qaSummary=creativeTechnicalQaSummary(result.technical_qa),storyboardSnapshot=variant.storyboard.map((s,i)=>({...s,scene_id:sceneIds[i],duration_seconds:durations[i],on_screen:captions[i],on_screen_secondary:secondaryCaptions[i]||''}));
    appendCreativeVideoVersion(variant,result,'image_sequence',{storyboard:storyboardSnapshot,assetIds:ids});variant.storyboard=storyboardSnapshot;delete item.approval;if(item.status==='ready')item.status='review';
    variant.production_asset_ids=ids;
    if(item.quality){const missing=item.variants.filter(v=>['抖音','TikTok','YouTube'].includes(v.platform)&&!v.video?.video_path&&!(v.platform==='TikTok'&&v.video?.video_url)).map(v=>v.platform);item.quality.missing_video_asset_for=missing;item.quality.video_asset_present=missing.length===0;item.quality.risk_flags=(item.quality.risk_flags||[]).filter(f=>f!=='video_asset_required');if(missing.length)item.quality.risk_flags.push('video_asset_required');item.quality.checks=(item.quality.checks||[]).map(c=>c.key==='media_readiness'?{...c,passed:missing.length===0}:c)}
    if(!save())throw new Error('视频文件已生成，草稿未能保存；本机文件与版本编号为 '+result.version_id+' · '+result.output_path);clearTimeout(window.__syncTimer);if(!await syncState())throw new Error('视频文件已生成，后台同步失败；本机文件与版本编号为 '+result.version_id+' · '+result.output_path+'，请恢复草稿同步后检查');panel.querySelector('[data-video-result]').innerHTML=`<video controls preload="metadata" style="display:block;width:auto;max-width:100%;height:420px;margin:12px auto;background:#101820;border-radius:12px" src="${esc(base+result.preview_url)}"></video><p class="studio-note">字幕图片序列 · ${result.bilingual_subtitles?'中英双语字幕':'单语字幕'} · ${result.orientation==='landscape'?'16:9 横版':'9:16 竖版'} · ${result.audio_present?'有旁白音轨':'无音轨'} · ${result.duration_seconds}秒 · ${esc(qaSummary)}。发布前请人工核对字幕翻译、画幅和成片。</p>`;refreshCreativeVideoHistory(panel,variant,index,base);toast(qaSummary.includes('待人工复核')?'字幕预览已保存，媒体技术参数仍需人工复核':'字幕预览已保存，发布前请检查成片');
  }catch(error){toast(generatedResult?`${error.message} · 输出路径：${generatedResult.output_path||'未知'} · 版本：${generatedResult.version_id||'未知'}`:error.message)}finally{button.disabled=false;button.textContent='重新组装字幕视频'}
},true);
document.addEventListener('click',async event=>{
  const button=event.target.closest?.('[data-plan-motion]');if(!button)return;
  event.preventDefault();const item=window.__creativePlanItem,index=Number(button.dataset.planMotion),variant=item?.variants?.[index];
  if(!variant?.storyboard?.length||['submitted','published'].includes(item.status))return toast('只能为未发布草稿制作视频');
  const panel=button.closest('[data-production-variant]');
  const durations=[...panel.querySelectorAll('[data-scene-duration]')].map(e=>Number(e.value));
  const headings=[...panel.querySelectorAll('[data-scene-caption]')].map(e=>e.value.trim());
  const scenes=[...panel.querySelectorAll('[data-motion-scene]')].map((el,i)=>{const scene={scene_id:creativeSceneId(variant.storyboard?.[i],i),heading:headings[i],caption:el.querySelector('[data-motion-caption]').value.trim(),layout:el.querySelector('[data-motion-layout]').value,shot_type:el.querySelector('[data-shot-type]').value,items:[...el.querySelectorAll('[data-motion-item]')].filter(e=>!e.disabled).map(e=>e.value.trim()).filter(Boolean),duration_seconds:durations[i]};if(item.creativeBrief?.bilingual_subtitles){scene.heading_secondary=el.querySelector('[data-secondary-heading]')?.value.trim()||'';scene.caption_secondary=el.querySelector('[data-secondary-caption]')?.value.trim()||''}return scene});
  if(scenes.length<3||scenes.length>30||scenes.some(s=>!s.heading||!Number.isFinite(s.duration_seconds)||s.duration_seconds<2||s.duration_seconds>15))return toast('动态视频需要 3–30 段，每段 2–15 秒，并填写屏幕短句');
  if(scenes.some(s=>s.layout==='comparison'?s.items.length!==2:['process','checklist'].includes(s.layout)&&s.items.length<2))return toast('对比需要 2 个短标签，流程与清单需要 2–3 个');
  const base=String(state.settings.apiBase||'http://127.0.0.1:8000').replace(/\/$/,'');button.disabled=true;button.textContent='正在导出动态视频…';
  let generatedResult=null;
  try{
  const primaryLocale=variant.locale||'zh-CN',secondaryLocale=primaryLocale==='en-US'?'zh-CN':'en-US';
  const parentVersionId=variant.current_video_version_id||creativeVideoVersionId(variant.video)||null;
  const response=await fetch(base+'/internal/content/studio:assemble-motion-video',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({title:variant.title,scenes,parent_version_id:parentVersionId,primary_locale:primaryLocale,secondary_locale:item.creativeBrief?.bilingual_subtitles?secondaryLocale:null,orientation:panel.querySelector('[data-video-orientation]').value})});
    const payload=await response.json();if(!response.ok)throw new Error(payload.detail?.message||'动态视频导出失败');const result=generatedResult=payload.data;if(result.technical_qa?.status==='failed'){const message=creativeTechnicalQaSummary(result.technical_qa);panel.querySelector('[data-video-result]').textContent=`${message}。本次成片未挂到草稿素材；本机文件已保留：${result.output_path||'路径未返回'}`;throw new Error(`${message}，视频未挂到草稿素材`)}const qaSummary=creativeTechnicalQaSummary(result.technical_qa);
    const storyboardSnapshot=variant.storyboard.map((s,i)=>({...s,scene_id:scenes[i].scene_id,duration_seconds:scenes[i].duration_seconds,on_screen:scenes[i].heading,subtitle:scenes[i].caption,on_screen_secondary:scenes[i].heading_secondary||'',subtitle_secondary:scenes[i].caption_secondary||'',motion_layout:scenes[i].layout,motion_items:scenes[i].items,shot_type:scenes[i].shot_type,voiceover:''}));
    appendCreativeVideoVersion(variant,result,'motion_graphics',{storyboard:storyboardSnapshot});variant.storyboard=storyboardSnapshot;
    item.creativeBrief={...(item.creativeBrief||{}),video_style:'motion_graphics',narration_mode:'none',video_duration:result.duration_seconds};
    delete item.approval;if(item.status==='ready')item.status='review';panel.querySelector('[data-use-narration]').checked=false;
    if(item.quality){const missing=item.variants.filter(v=>['抖音','TikTok','YouTube'].includes(v.platform)&&!v.video?.video_path&&!(v.platform==='TikTok'&&v.video?.video_url)).map(v=>v.platform);item.quality.missing_video_asset_for=missing;item.quality.video_asset_present=!missing.length;item.quality.risk_flags=(item.quality.risk_flags||[]).filter(f=>f!=='video_asset_required');if(missing.length)item.quality.risk_flags.push('video_asset_required');item.quality.checks=(item.quality.checks||[]).map(c=>c.key==='media_readiness'?{...c,passed:!missing.length}:c)}
    if(!save())throw new Error('成片已导出，草稿未保存；本机文件与版本编号为 '+result.version_id+' · '+result.output_path);clearTimeout(window.__syncTimer);if(!await syncState())throw new Error('成片已导出，后台同步失败；本机文件与版本编号为 '+result.version_id+' · '+result.output_path);
    panel.querySelector('[data-video-result]').innerHTML=`<video controls preload="metadata" style="display:block;width:auto;max-width:100%;height:420px;margin:12px auto;background:#101820;border-radius:12px" src="${esc(base+result.preview_url)}"></video><p class="studio-note">动态图形视频 · ${result.bilingual_subtitles?'中英双语字幕':'单语字幕'} · ${result.orientation==='landscape'?'16:9 横版':'9:16 竖版'} · 无音轨 · ${result.duration_seconds} 秒 · ${esc(qaSummary)}。发布前请人工核对字幕和成片。</p>`;refreshCreativeVideoHistory(panel,variant,index,base);
    toast(qaSummary.includes('待人工复核')?'动态视频已保存，媒体技术参数仍需人工复核':'动态视频已保存');
  }catch(error){toast(generatedResult?`${error.message} · 输出路径：${generatedResult.output_path||'未知'} · 版本：${generatedResult.version_id||'未知'}`:error.message)}finally{button.disabled=false;button.textContent='导出动态字幕视频（无配音）'}
},true);

document.addEventListener('click',event=>{
  if(event.target.id!=='confirmModal'||modalMode!=='creative-plan')return;
  event.preventDefault();event.stopImmediatePropagation();
  const item=window.__creativePlanItem;
  const blob=new Blob([JSON.stringify({title:item.title,brief:item.creativeBrief,variants:item.variants,image_requests:item.imageRequests,source:item.sourceRecord},null,2)],{type:'application/json;charset=utf-8'});
  const url=URL.createObjectURL(blob),link=document.createElement('a');link.href=url;link.download=item.id+'-production-plan.json';link.click();URL.revokeObjectURL(url);closeModal();
},true);
