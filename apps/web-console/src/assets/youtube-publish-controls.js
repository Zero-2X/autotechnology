window.addYouTubePublishControls = function(variants){
  for(const variant of variants.filter(v=>v.platform==='YouTube')){
    const panel=document.querySelector(`[data-video-variant="${variant.index}"]`);
    if(!panel||panel.querySelector('[data-youtube-visibility]'))continue;
    const options=variant.youtube_options||{};
    const block=document.createElement('div');block.className='field-row';
    block.innerHTML='<div class="field"><label>YouTube 可见范围</label><select data-youtube-visibility><option value="">请选择</option><option value="PRIVATE">私享</option><option value="UNLISTED">不公开（链接可访问）</option><option value="PUBLIC">公开</option></select></div><div class="field"><label>是否专门面向儿童</label><select data-youtube-audience><option value="">请选择</option><option value="false">否</option><option value="true">是</option></select></div>';
    panel.appendChild(block);
    block.querySelector('[data-youtube-visibility]').value=options.visibility||'';
    block.querySelector('[data-youtube-audience]').value=typeof options.made_for_kids==='boolean'?String(options.made_for_kids):'';
    const hint=document.createElement('p');hint.className='studio-note';hint.textContent='发布任务使用这里保存的选项；修改后请重新检查发布预览。上传中的版权警告、额外认证或未知页面会停下并显示原因。';panel.appendChild(hint);
  }
};
window.readYouTubePublishControls = function(panel,variant){
  if(variant.platform!=='YouTube')return {};
  const visibility=panel.querySelector('[data-youtube-visibility]')?.value;
  const audience=panel.querySelector('[data-youtube-audience]')?.value;
  if(!visibility&&!audience)return {youtube_options:{}};
  if(!['PRIVATE','UNLISTED','PUBLIC'].includes(visibility)||!['true','false'].includes(audience))throw new Error('请同时选择 YouTube 可见范围和儿童受众');
  return {youtube_options:{visibility,made_for_kids:audience==='true'}};
};
