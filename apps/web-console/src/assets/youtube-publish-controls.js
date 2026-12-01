window.browserVisibilitySummary = function(variant){
  const fields=['visibility','privacy_status','privacy_level','privacyStatus','browser_options'];
  if(fields.some(key=>Object.hasOwn(variant,key)))return '浏览器可见范围选项不受支持，请先修改草稿。';
  if(variant.platform!=='YouTube')return Object.hasOwn(variant,'youtube_options')?'该平台不支持 YouTube 可见范围选项，请先修改草稿。':'浏览器可见范围：沿用官方页面设置，尚未核实；提交不代表公开可见。';
  const options=variant.youtube_options, labels={PRIVATE:'私享',UNLISTED:'不公开（链接可访问）',PUBLIC:'公开'};
  if(!options||Array.isArray(options)||typeof options!=='object'||Object.keys(options).sort().join(',')!=='made_for_kids,visibility'||typeof options.visibility!=='string'||!Object.hasOwn(labels,options.visibility)||typeof options.made_for_kids!=='boolean')return 'YouTube 可见范围或儿童受众未正确填写，请在视频素材中保存后再发布。';
  return `浏览器目标范围：${labels[options.visibility]}；${options.made_for_kids?'专门面向儿童':'非专门面向儿童'}。提交前会再次回读，发布后仍需核实。`;
};
window.addYouTubePublishControls = function(variants){
  for(const variant of variants.filter(v=>v.platform!=='YouTube')){
    const panel=document.querySelector(`[data-video-variant="${variant.index}"]`);
    if(!panel||panel.querySelector('[data-browser-visibility-note]'))continue;
    const hint=document.createElement('p');hint.className='studio-note';hint.dataset.browserVisibilityNote='';
    hint.textContent='可见范围沿用官方页面设置，后台尚不能选择或核实；请在该账号的官方编辑器核对。不能把提交成功理解为公开可见。';panel.appendChild(hint);
  }
  for(const variant of variants.filter(v=>v.platform==='YouTube')){
    const panel=document.querySelector(`[data-video-variant="${variant.index}"]`);
    if(!panel||panel.querySelector('[data-youtube-visibility]'))continue;
    const options=variant.youtube_options||{};
    const block=document.createElement('div');block.className='field-row';
    block.innerHTML='<div class="field"><label>YouTube 可见范围<select data-youtube-visibility><option value="">请选择</option><option value="PRIVATE">私享</option><option value="UNLISTED">不公开（链接可访问）</option><option value="PUBLIC">公开</option></select></label></div><div class="field"><label>是否专门面向儿童<select data-youtube-audience><option value="">请选择</option><option value="false">否</option><option value="true">是</option></select></label></div>';
    panel.appendChild(block);
    block.querySelector('[data-youtube-visibility]').value=options.visibility||'';
    block.querySelector('[data-youtube-audience]').value=typeof options.made_for_kids==='boolean'?String(options.made_for_kids):'';
    const hint=document.createElement('p');hint.className='studio-note';hint.textContent='修改并保存会撤销旧审批。浏览器提交前会再次核对所选范围；页面不一致、版权警告或未知步骤会停止提交。编辑器检查不代表发布后已公开可见。';panel.appendChild(hint);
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
