/* Reorganize existing controls; never change account, publication or reply state. */
(() => {
  const $ = selector => document.querySelector(selector);
  const names = {overview:'工作台',content:'内容库',publishing:'发布',inbox:'评论与私信',accounts:'账号',settings:'设置',tasks:'任务',pilot:'排期'};
  const navigate = view => $(`.nav-btn[data-view="${view}"]`)?.click();
  const text = (selector,value) => {const node=$(selector);if(node&&node.textContent!==value)node.textContent=value};
  const fold = (node,title,note='',id='') => {
    if(!node)return null;
    const details=document.createElement('details');details.className='workspace-fold';if(id)details.id=id;
    details.innerHTML=`<summary><span>${esc(title)}</span>${note?`<small>${esc(note)}</small>`:''}</summary>`;
    node.before(details);details.append(node);return details;
  };
  const isVideo = item => item.variants?.some(v=>v.video?.assembly?.preview_url);
  const cover = item => item.mediaAssets?.find(a=>a.source!=='placeholder_svg'&&/^data:image\/(png|jpeg|webp);base64,[A-Za-z0-9+/=]+$/.test(a.data_uri||''))?.data_uri;
  const statusName = status => ({draft:'草稿',review:'待审核',ready:'待发布',submitted:'待回执',published:'已发布'}[status]||status);
  function renderHome(){
    const host=$('#calmHome');if(!host)return;
    if(!serverStateLoaded){host.innerHTML='<p class="work-empty" role="status">正在读取你的内容和账号…</p>';return}
    const items=state.contents||[],drafts=items.filter(c=>['draft','review'].includes(c.status));
    const feature=drafts.find(isVideo)||drafts[0];
    const latest=items.filter(c=>c.id!==feature?.id).slice(0,4);
    const accounts=state.accounts.filter(a=>a.status!=='demo');
    const due=items.filter(c=>['ready','submitted'].includes(c.status)).length;
    const inbox=state.inbox.filter(t=>t.status!=='done').length;
    const art=feature&&cover(feature),video=feature?.variants?.find(v=>v.video?.assembly)?.video.assembly;
    const date=new Intl.DateTimeFormat('zh-CN',{timeZone:'Asia/Shanghai',month:'long',day:'numeric',weekday:'long'}).format(new Date());
    host.innerHTML=`<div class="work-date">${esc(date)} · 你的创作空间</div><div class="work-grid"><section class="work-feature"><div class="work-feature-copy"><span class="work-eyebrow">${feature?'继续制作':'开始创作'}</span><h2>${esc(feature?.title||'下一条内容，从一个好问题开始。')}</h2><p>${esc(feature?`${feature.account} · ${video?`${video.duration_seconds} 秒视频已保存`:'文案草稿'}`:'写下选题，选择账号，开始第一份草稿。')}</p><button class="primary-btn" ${feature?`data-work-preview="${esc(feature.id)}"`:'data-work-create'}>${feature?'打开这份内容':'新建内容'} ↗</button></div><div class="work-art">${art?`<img src="${art}" alt="${esc(feature.title)}的配图">`:'<div class="work-art-blank" aria-hidden="true">Aa</div>'}<span>${video?'视频草稿':art?'已保存配图':'写作 · 配图 · 视频'}</span></div></section><section class="work-queue"><div class="work-section-head"><h2>接下来做什么</h2></div><button class="work-queue-row" data-work-nav="content"><span><strong>继续编辑内容</strong><small>草稿与待审核内容</small></span><b>${drafts.length}</b></button><button class="work-queue-row" data-work-nav="publishing"><span><strong>查看发布进度</strong><small>待发布与等待回执</small></span><b>${due}</b></button><button class="work-queue-row" data-work-nav="inbox"><span><strong>处理评论与私信</strong><small>已导入的待处理会话</small></span><b>${inbox}</b></button><p class="work-note">已登记 ${accounts.length} 个账号 · ${new Set(accounts.map(a=>a.platform)).size} 个平台<br>账号连接与自动操作状态可在「账号」中查看。</p></section></div><section class="work-recent"><div class="work-section-head"><h2>最近的内容</h2><button class="text-link" data-work-nav="content">全部内容 →</button></div><div class="work-recent-list">${latest.length?latest.map((item,i)=>`<button class="work-recent-row" data-work-preview="${esc(item.id)}"><span class="work-index">0${i+1}</span><span class="work-recent-copy"><strong>${esc(item.title)}</strong><small>${esc(item.account)} · ${isVideo(item)?'视频':'图文'} · ${esc(item.updated||'已保存')}</small></span><span class="status ${item.status==='published'?'green':'gray'}">${esc(statusName(item.status))}</span><span class="work-arrow">↗</span></button>`).join(''):'<p class="work-empty">保存的内容会出现在这里。</p>'}</div></section>`;
  }
  function preview(id,index){
    const item=state.contents.find(c=>c.id===id);if(!item)return;
    const switching=modalMode==='workspace-preview'&&$('#modalBody').dataset.previewId===id;
    if(!switching)closeModal();modalMode='workspace-preview';text('#modalTitle',item.title);
    const variants=item.variants?.length?item.variants:[{title:item.title,body:item.body,platform:state.accounts.find(a=>a.id===item.accountId)?.platform||'文案'}];
    const selected=Number.isInteger(index)&&index>=0&&index<variants.length?index:Math.max(0,variants.findIndex(v=>v.video?.assembly?.preview_url));
    const v=variants[selected],base=String(state.settings.apiBase||'http://127.0.0.1:8000').replace(/\/$/,'');
    const url=v.video?.assembly?.preview_url,asset=item.mediaAssets?.find(a=>a.platform===v.platform&&a.source!=='placeholder_svg'&&/^data:image\/(png|jpeg|webp);base64,[A-Za-z0-9+/=]+$/.test(a.data_uri||''));
    const media=url?`<video controls preload="metadata" src="${esc(base+url)}"></video>`:asset?`<img src="${asset.data_uri}" alt="${esc(v.platform)}配图">`:'';
    $('#modalBody').dataset.previewId=id;
    $('#modalBody').innerHTML=`<div class="preview-reader">${variants.length>1?`<nav class="preview-tabs" aria-label="选择平台文案">${variants.map((variant,i)=>`<button class="preview-tab" data-preview-variant="${i}" aria-pressed="${i===selected}">${esc(variant.platform)}</button>`).join('')}</nav>`:''}<section class="preview-platform"><span class="status gray">${esc(v.platform)} · ${esc(statusName(item.status))}</span><h3>${esc(v.title||item.title)}</h3><div class="preview-reading-layout">${media?`<div class="preview-media">${media}</div>`:''}<div class="preview-copy"><div class="preview-body-text">${esc(v.body||'尚未填写正文')}</div>${v.hashtags?.length?`<p class="preview-caption">${esc(v.hashtags.join(' '))}</p>`:''}<p class="preview-caption">${esc(item.account||'未指定账号')} · ${esc(item.updated||'已保存')}</p></div></div></section><div class="preview-actions">${!['published','submitted'].includes(item.status)?`<button class="primary-btn" data-work-edit="${esc(id)}">编辑文案</button>`:''}${item.variants?.some(v=>v.storyboard?.length||v.visual_plan?.length)?`<button class="ghost-btn" data-work-produce="${esc(id)}">配图与视频制作</button>`:''}<button class="ghost-btn" data-content-export="${esc(id)}">导出文案</button></div></div>`;
    $('#confirmModal').hidden=true;text('#cancelModal','关闭');$('#modalBackdrop').classList.add('open');
    if(switching)$('#modalBody').querySelector(`[data-preview-variant="${selected}"]`)?.focus();else $('#closeModal').focus();
  }
  function simplifyCards(){
    document.querySelectorAll('#contentGrid .content-card').forEach(card=>{
      if(!card.querySelector('.content-card-body'))return;
      const item=state.contents.find(c=>c.id===card.dataset.contentId);if(!item)return;
      const body=card.querySelector('.content-card-body'),tools=card.querySelector('.content-card-tools');if(!tools)return;
      textOn(tools.querySelector('summary'),'素材、制作与检查');
      const cta=card.querySelector('.content-card-cta');
      if(cta&&!cta.querySelector('[data-work-preview]')){const button=document.createElement('button');button.className='tiny-btn';button.dataset.workPreview=item.id;button.textContent='阅读内容 ↗';cta.prepend(button)}
      const quality=card.querySelector('.editorial-quality');if(quality&&!tools.contains(quality))tools.append(quality);
      card.querySelectorAll(':scope > .row-actions').forEach(row=>tools.append(row));
      card.querySelectorAll(':scope > .studio-quality').forEach(row=>tools.append(row));
      const strip=card.querySelector('.studio-variant-strip'),meta=body.querySelector('.content-meta');if(strip&&meta&&!meta.contains(strip))meta.append(strip);
      const title=body.querySelector('h3');
      if(title&&!title.querySelector('[data-work-preview]')){const button=document.createElement('button');button.className='content-title-open';button.dataset.workPreview=item.id;button.textContent=title.textContent;title.replaceChildren(button)}
      const media=card.querySelector('.content-card-media');
      if(media&&!cover(item)&&!media.classList.contains('calm-no-image')){media.classList.add('calm-no-image');media.insertAdjacentHTML('beforeend',`<div class="calm-type-cover"><b>${isVideo(item)?'▶':'Aa'}</b><span>${isVideo(item)?'字幕视频':'文字草稿'}</span></div>`)}
      if(media&&!media.querySelector('.content-media-open')){const button=document.createElement('button');button.className='content-media-open';button.dataset.workPreview=item.id;button.setAttribute('aria-label','阅读：'+item.title);media.append(button)}
    });
    text('#workspaceContentCount',`${document.querySelectorAll('#contentGrid .content-card').length} 条内容`);
  }
  function textOn(node,value){if(node&&node.textContent!==value)node.textContent=value}
  function filterPublishing(){
    const mode=$('#workspacePublishFilter')?.value||'pending',account=$('#workspacePublishAccount')?.value||'';
    const query=($('#workspacePublishSearch')?.value||'').trim().toLowerCase();let visible=0,total=0;
    document.querySelectorAll('#publishList [data-publish-content]').forEach(row=>{
      const item=state.contents.find(c=>c.id===row.dataset.publishContent);if(!item)return;total++;
      const active=Object.values(item.deliveries||{}).some(d=>['dispatching','submitted','outcome_unknown','verification_required','failed'].includes(d.status));
      const matches=mode==='all'||(mode==='pending'?(['ready','submitted'].includes(item.status)||active):mode==='drafts'?['draft','review'].includes(item.status):item.status==='published');
      row.hidden=!(matches&&(!account||item.accountId===account)&&(!query||[item.title,item.account,item.id].join(' ').toLowerCase().includes(query)));
      if(!row.hidden)visible++;
    });
    text('#workspacePublishCount',`${visible} / ${total} 条内容`);
    const blank=$('#workspacePublishEmpty');if(blank)blank.hidden=visible>0;
  }
  function publishingTools(){
    const list=$('#publishList');if(!list)return;
    const bar=document.createElement('div');bar.className='toolbar';bar.id='workspacePublishTools';
    bar.innerHTML='<input class="search" id="workspacePublishSearch" aria-label="搜索发布内容" placeholder="搜索发布内容"><select class="select" id="workspacePublishFilter" aria-label="发布状态"><option value="pending">待发布 / 待回查</option><option value="drafts">草稿与待审核</option><option value="published">已发布</option><option value="all">全部内容</option></select><select class="select" id="workspacePublishAccount" aria-label="发布账号"><option value="">全部账号</option></select><small id="workspacePublishCount"></small>';
    list.before(bar);const blank=document.createElement('div');blank.className='empty';blank.id='workspacePublishEmpty';blank.textContent='这里暂时没有内容。可切换状态查看草稿或已发布记录。';list.after(blank);
    bar.addEventListener('input',filterPublishing);bar.addEventListener('change',filterPublishing);
    const update=()=>{
      const select=$('#workspacePublishAccount'),previous=select.value;
      select.innerHTML='<option value="">全部账号</option>'+state.accounts.filter(a=>a.status!=='demo').map(a=>`<option value="${esc(a.id)}">${esc(a.platform+' · '+a.name)}</option>`).join('');select.value=previous;filterPublishing();
    };
    new MutationObserver(update).observe(list,{childList:true});update();
  }
  function simplifySettings(){
    const grid=$('#view-settings .settings-grid');if(!grid||$('#workspaceAdvanced'))return;
    const cards=[...grid.children],common=['editorialSupportControls','automationControlCard'];
    const advanced=document.createElement('details');advanced.className='workspace-fold';advanced.id='workspaceAdvanced';advanced.innerHTML='<summary><span>连接与高级设置</span><small>模型、运行规则、诊断与平台接口</small></summary><div class="workspace-settings-advanced"></div>';
    const utility=document.createElement('div');utility.className='workspace-utility-links';utility.innerHTML='<button class="ghost-btn" data-work-nav="tasks">任务清单 ↗</button><button class="ghost-btn" data-work-nav="pilot">试点与排期 ↗</button><button class="ghost-btn" data-work-policy>运营规则与紧急停止 ↗</button>';
    grid.before(utility);
    for(const card of cards){
      const title=card.querySelector('h3')?.textContent||'设置';
      const section=fold(card,title,card.id==='editorialSupportControls'?'口吻、账号知识与客服试答':card.id==='automationControlCard'?'发布时段、频次与内容检查':'');
      if(!common.includes(card.id)&&title!=='数据备份')advanced.lastElementChild.append(section);
    }
    common.forEach(id=>{const node=$('#'+id)?.parentElement;if(node)grid.append(node)});
    const backup=cards.find(card=>card.querySelector('h3')?.textContent==='数据备份');if(backup)grid.append(backup.parentElement);
    grid.append(advanced);
    const save=$('#saveSettings');textOn(save,'保存基础设置');advanced.lastElementChild.append(save);
  }
  function simplifyReplies(){
    const body=$('#douyinCommentAutomation .panel-body');if(!body||$('#replyAutomationSettings'))return;
    const account=$('#dyReplyAccount').closest('.field');
    const pause=$('#dyPauseReplies');
    const toolbar=document.createElement('div');toolbar.className='reply-toolbar';toolbar.append(account);
    const quick=document.createElement('div');quick.className='head-actions';quick.append($('#dyCheckComments'),$('#dyRefreshReplies'));toolbar.append(quick);
    const detail=document.createElement('details');detail.className='workspace-fold';detail.id='replyAutomationSettings';detail.innerHTML='<summary><span>自动回复设置</span><small>作品、时段与回复频次</small></summary><div class="workspace-settings-advanced"></div>';
    const config=detail.lastElementChild;
    [...body.children].forEach(node=>{if(node.id!=='dyReplyJobStatus'&&!node.querySelector('#dyReplyReceipts'))config.append(node)});
    // Pause remains available outside the disclosure; saving remains next to its settings.
    if(pause)quick.append(pause);
    body.prepend(toolbar,detail);
    const manual=$('#view-inbox .inbox-layout'),manualFold=fold(manual,'手动处理评论与私信','导入消息、生成回复、处理需人工关注的会话','manualInbox');
    const manualTools=document.createElement('div');manualTools.className='toolbar manual-inbox-tools';
    const accountFilter=$('#inboxAccount'),openAccount=$('#openSelectedInboxAccount');
    if(accountFilter)manualTools.append(accountFilter);if(openAccount)manualTools.append(openAccount);manualFold.insertBefore(manualTools,manual);
    const jump=document.createElement('button');jump.className='ghost-btn';jump.textContent='客服知识与试答';jump.dataset.workKnowledge='';$('#view-inbox .page-head .head-actions').prepend(jump);
  }
  function mount(){
    const sidebar=$('.sidebar'),settings=$('.nav-btn[data-view="settings"]');
    ['overview','content','publishing','inbox','accounts'].forEach(view=>{const button=$(`.nav-btn[data-view="${view}"]`);sidebar.insertBefore(button,settings);textOn(button.querySelector('span:last-child'),names[view]);button.title=names[view];button.setAttribute('aria-label',names[view])});
    textOn(settings.querySelector('span:last-child'),'设置');settings.title='设置';settings.setAttribute('aria-label','设置');
    sidebar.querySelectorAll('.nav-label').forEach(label=>label.hidden=true);
    text('.brand strong','AK Studio');text('.brand small','内容与账号工作台');text('.brand-mark','ak');
    $('.crumb').childNodes[0].textContent='工作空间 / ';
    const oldSlash=$('.crumb span');if(oldSlash)oldSlash.hidden=true;
    const descriptions={overview:'创作、发布、回复，让每天的工作更清楚。',content:'写好的文案、配图和视频，都在这里。',accounts:'每个平台、每个账号，独立管理。',publishing:'确认目标账号，查看提交与发布结果。',inbox:'查看真实来评，管理自动回复和客户问题。',settings:'调整工作习惯，管理连接与自动化。'};
    Object.entries(descriptions).forEach(([key,value])=>{text(`#view-${key} .page-head h1`,names[key]);const p=$(`#view-${key} .page-head p`);if(p){p.dataset.simpleDescription=value;p.textContent=value}});
    text('#generateTop','＋ 新建内容');text('#newContentBtn','＋ 新建内容');text('#addAccountBtn','＋ 添加账号');
    const home=document.createElement('div');home.id='calmHome';$('#view-overview .page-head').after(home);
    const library=fold($('#studioAssetShelf'),'素材库','选择已有配图，查看来源与提示词','workspaceLibrary');library.className='workspace-library';$('#contentGrid').after(library);
    const contentBar=$('#contentSearch').closest('.toolbar');const count=document.createElement('span');count.id='workspaceContentCount';count.className='workspace-content-count';contentBar.append(count);const assets=document.createElement('button');assets.className='ghost-btn';assets.textContent='素材库 ↗';assets.dataset.workAssets='';contentBar.append(assets);
    library.after($('#contentPerformancePanel'));$('#contentPerformancePanel').open=false;
    simplifySettings();simplifyReplies();publishingTools();renderHome();simplifyCards();
    const previousRenderAll=window.renderAll;window.renderAll=function(){const result=previousRenderAll.apply(this,arguments);renderHome();return result};
    const previousShowView=window.showView;window.showView=function(view){const result=previousShowView.apply(this,arguments);text('#crumbLabel',names[view]||view);const p=$(`#view-${view} .page-head p[data-simple-description]`);if(p)p.textContent=p.dataset.simpleDescription;document.querySelectorAll('.nav-btn').forEach(b=>{if(b.dataset.view===view)b.setAttribute('aria-current','page');else b.removeAttribute('aria-current')});return result};
    let timer;new MutationObserver(()=>{clearTimeout(timer);timer=setTimeout(simplifyCards,60)}).observe($('#contentGrid'),{childList:true,subtree:true});
    // The status renderer updates the overview wording after connection checks.
    new MutationObserver(()=>{const p=$('#overviewLead');if(p.textContent!==descriptions.overview)p.textContent=descriptions.overview}).observe($('#overviewLead'),{childList:true});
    const modalObserver=new MutationObserver(()=>{
      const body=$('#modalBody');if(!body.querySelector('#modalContentTitle'))return;
      const notice=body.querySelector(':scope>.notice');textOn(notice,'写清楚主题和读者关心的问题。生成后可以继续编辑、配图或制作视频。');
      const creative=body.querySelector('#creativeAudience')?.closest('.studio-section');
      if(creative&&!creative.querySelector('[data-visual-options]')){const fields=[...creative.children].filter(n=>!n.classList.contains('studio-section-head')).slice(1);const detail=document.createElement('details');detail.className='workspace-fold';detail.dataset.visualOptions='';detail.innerHTML='<summary><span>视觉与视频选项</span><small>默认 45 秒 · 无配音</small></summary><div class="workspace-settings-advanced"></div>';fields.forEach(n=>detail.lastElementChild.append(n));creative.append(detail)}
    });
    modalObserver.observe($('#modalBody'),{childList:true,subtree:true});
    text('#crumbLabel','工作台');$('.nav-btn.active')?.setAttribute('aria-current','page');
  }
  document.addEventListener('click',event=>{
    const variant=event.target.closest('[data-preview-variant]');if(variant){preview($('#modalBody').dataset.previewId,Number(variant.dataset.previewVariant));return}
    if(event.target.closest('[data-work-assets]')){const library=$('#workspaceLibrary');library.open=true;library.scrollIntoView({behavior:'smooth',block:'start'});return}
    const nav=event.target.closest('[data-work-nav]');if(nav){navigate(nav.dataset.workNav);return}
    const item=event.target.closest('[data-work-preview]');if(item){preview(item.dataset.workPreview);return}
    if(event.target.closest('[data-work-create]'))return openModal('content');
    const edit=event.target.closest('[data-work-edit]');if(edit){closeModal();openEditor('content-edit',edit.dataset.workEdit);return}
    const produce=event.target.closest('[data-work-produce]');if(produce){const id=produce.dataset.workProduce;closeModal();navigate('content');$('#contentSearch').value='';$('#contentFilter').value='all';renderContent();const card=[...document.querySelectorAll('[data-content-id]')].find(n=>n.dataset.contentId===id);card?.querySelector('[data-creative-plan]')?.click();return}
    if(event.target.closest('[data-work-policy],[data-work-knowledge]')){const knowledge=Boolean(event.target.closest('[data-work-knowledge]'));navigate('settings');const card=$(knowledge?'#editorialSupportControls':'#operationsPolicyCard');let parent=card?.parentElement;while(parent){if(parent.tagName==='DETAILS')parent.open=true;parent=parent.parentElement}card?.scrollIntoView({behavior:'smooth',block:'start'});return}
  });
  document.addEventListener('click',event=>{if(event.target.closest('#simulateMessage'))$('#manualInbox').open=true},true);
  document.addEventListener('keydown',event=>{if(event.key==='Escape'&&$('#modalBackdrop').classList.contains('open'))closeModal()});
  // Append after the legacy theme injectors, so a single stylesheet owns the new presentation.
  const sheet=document.createElement('link');sheet.rel='stylesheet';sheet.href='assets/workspace-design.css';document.head.append(sheet);
  const finish=document.createElement('link');finish.rel='stylesheet';finish.href='assets/product-finish.css';document.head.append(finish);
  document.addEventListener('DOMContentLoaded',()=>{
    text('.brand-mark','ak');
    $('.nav-btn[data-view="content"] .nav-icon').innerHTML='<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M6 3h9l4 4v14H6zM15 3v5h4M9 12h7M9 16h5" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round"/></svg>';
  });
  mount();
})();
