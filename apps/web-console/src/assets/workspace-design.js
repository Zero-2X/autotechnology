/* Reorganize existing controls; never change account, publication or reply state. */
(() => {
  const $ = selector => document.querySelector(selector);
  const names = {overview:'工作台',content:'内容库',publishing:'发布队列',inbox:'评论与私信',accounts:'账号',settings:'设置',tasks:'运营任务',pilot:'试点与排期'};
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
    if(!serverStateLoaded){host.innerHTML='<p class="work-empty" role="status">正在读取工作区状态…</p>';return}
    const items=Array.isArray(state.contents)?state.contents:[];
    const accounts=(Array.isArray(state.accounts)?state.accounts:[]).filter(account=>account.status!=='demo');
    const threads=Array.isArray(state.inbox)?state.inbox:[];
    const tasks=Array.isArray(state.tasks)?state.tasks:[];
    const drafts=items.filter(item=>['draft','review'].includes(item.status));
    const feature=drafts.find(isVideo)||drafts[0];
    const latest=items.filter(item=>item.id!==feature?.id).slice(0,4);
    const art=feature&&cover(feature),video=feature?.variants?.find(variant=>variant.video?.assembly)?.video.assembly;
    const attention=[];
    const addAttention=(priority,count,title,detail,target,tone='normal')=>{if(count>0)attention.push({priority,count,title,detail,target,tone})};
    const policy=state.settings?.operationsPolicy||{};
    if(policy.emergency_stop===true)attention.push({priority:0,count:1,title:'全局自动操作已停止',detail:policy.emergency_stop_reason||'新的自动动作已被拦截，检查原因后再决定是否恢复。',target:'settings/operations',tone:'critical'});

    const deliveries=items.flatMap(item=>Object.entries(item.deliveries||{}).map(([platform,result])=>({item,platform,result})).filter(row=>row.result&&typeof row.result==='object'));
    const failed=deliveries.filter(row=>row.result.status==='failed');
    const uncertain=deliveries.filter(row=>['outcome_unknown','verification_required'].includes(row.result.status));
    const waiting=deliveries.filter(row=>row.result.status==='submitted');
    const waitingWithoutReceipt=items.filter(item=>item.status==='submitted'&&!Object.keys(item.deliveries||{}).length).length;
    const resultCount=failed.length+uncertain.length+waiting.length+waitingWithoutReceipt;
    addAttention(1,resultCount,'发布结果需要跟进',`${failed.length} 项失败 · ${uncertain.length} 项结果未知/需核实 · ${waiting.length+waitingWithoutReceipt} 项等待平台回执。请打开队列查看详情。`,'publishing/recovery',failed.length||uncertain.length?'urgent':'warning');

    const accountChecks=accounts.filter(account=>['login_required','pending','restricted','verification_required'].includes(account.status));
    addAttention(2,accountChecks.length,'账号连接待处理',accountChecks.slice(0,3).map(account=>`${account.name}：${account.status==='login_required'?'需要重新登录':account.status==='verification_required'?'需要本人验证':account.status==='restricted'?'风险暂停':'等待连接检查'}`).join(' · '),'accounts/health','warning');

    const activeThreads=threads.filter(thread=>!['done','verified'].includes(thread.status));
    const verifyThreads=activeThreads.filter(thread=>['sent_unverified','reply_submitted'].includes(thread.status));
    const humanThreads=activeThreads.filter(thread=>!verifyThreads.includes(thread)&&(['escalated','human_owned'].includes(thread.status)||thread.risk==='high'));
    const newThreads=activeThreads.filter(thread=>!verifyThreads.includes(thread)&&!humanThreads.includes(thread));
    addAttention(3,activeThreads.length,'评论与私信待处理',`${verifyThreads.length} 项发送结果待核实 · ${humanThreads.length} 项转人工 · ${newThreads.length} 项普通待处理。`,'inbox/manual',verifyThreads.length?'urgent':humanThreads.length?'warning':'normal');

    const reviewCount=items.filter(item=>item.status==='review').length;
    addAttention(4,reviewCount,'内容等待审核',`${reviewCount} 份内容需要核对来源、事实、表达和素材后再进入发布队列。`,'content/review','normal');
    const readyCount=items.filter(item=>item.status==='ready').length;
    addAttention(5,readyCount,'内容已就绪',`${readyCount} 份已审核内容可在发布队列中按现有浏览器或人工流程继续。`,'publishing','normal');
    const openTasks=tasks.filter(task=>['todo','doing'].includes(task.status));
    const urgentTasks=openTasks.filter(task=>task.priority==='high'||/今天|逾期|overdue/i.test(String(task.due||''))).length;
    addAttention(6,openTasks.length,'运营任务未完成',`${urgentTasks} 项高优先级或今天到期 · ${openTasks.length-urgentTasks} 项其他任务。`,'tasks','normal');
    attention.sort((a,b)=>a.priority-b.priority);

    const date=new Intl.DateTimeFormat('zh-CN',{timeZone:'Asia/Shanghai',month:'long',day:'numeric',weekday:'long'}).format(new Date());
    const attentionRows=attention.length?attention.map(row=>`<button class="work-attention-row ${row.tone}" data-work-nav="${esc(row.target)}"><span class="work-attention-mark" aria-hidden="true"></span><span class="work-attention-copy"><strong>${esc(row.title)}</strong><small>${esc(row.detail)}</small></span><b>${row.count}</b><span class="work-attention-open">打开 →</span></button>`).join(''):'<div class="work-clear"><span aria-hidden="true">✓</span><div><strong>目前没有需要优先处理的事项</strong><p>工作区记录中没有待回查异常、待接手会话或待审核内容。</p></div></div>';
    host.innerHTML=`<div class="work-date">${esc(date)} · 你的创作空间</div><section class="work-attention" aria-labelledby="workAttentionTitle"><div class="work-attention-head"><div><span class="work-eyebrow">优先队列</span><h2 id="workAttentionTitle">现在需要处理</h2><p>按工作区记录展示异常与下一步；进入队列只打开页面，不会自动操作平台。</p></div><span class="work-attention-count">${attention.reduce((total,row)=>total+row.count,0)} 项</span></div><div class="work-attention-list">${attentionRows}</div></section><div class="work-grid"><section class="work-feature"><div class="work-feature-copy"><span class="work-eyebrow">${feature?'继续制作':'开始创作'}</span><h2>${esc(feature?.title||'下一条内容，从一个好问题开始。')}</h2><p>${esc(feature?`${feature.account||'未指定账号'} · ${video?`${video.duration_seconds} 秒视频已保存`:'文案草稿'}`:'写下选题，选择账号，开始第一份草稿。')}</p><button class="primary-btn" ${feature?`data-work-preview="${esc(feature.id)}"`:'data-work-create'}>${feature?'打开这份内容':'新建内容'} ↗</button></div><div class="work-art">${art?`<img src="${art}" alt="${esc(feature.title)}的配图">`:'<div class="work-art-blank" aria-hidden="true">Aa</div>'}<span>${video?'视频草稿':art?'已保存配图':'写作 · 配图 · 视频'}</span></div></section><section class="work-queue"><div class="work-section-head"><h2>内容概况</h2></div><button class="work-queue-row" data-work-nav="content/review"><span><strong>等待审核</strong><small>核对内容后再进入发布</small></span><b>${reviewCount}</b></button><button class="work-queue-row" data-work-nav="publishing"><span><strong>发布就绪</strong><small>使用已启用的浏览器或人工流程</small></span><b>${readyCount}</b></button><p class="work-note">${accounts.length} 个有效账号 · ${new Set(accounts.map(account=>account.platform)).size} 个平台</p></section></div><section class="work-recent"><div class="work-section-head"><h2>最近的内容</h2><button class="text-link" data-work-nav="content">全部内容 →</button></div><div class="work-recent-list">${latest.length?latest.map((item,index)=>`<button class="work-recent-row" data-work-preview="${esc(item.id)}"><span class="work-index">0${index+1}</span><span class="work-recent-copy"><strong>${esc(item.title)}</strong><small>${esc(item.account)} · ${isVideo(item)?'视频':'图文'} · ${esc(item.updated||'已保存')}</small></span><span class="status ${item.status==='published'?'green':'gray'}">${esc(statusName(item.status))}</span><span class="work-arrow">↗</span></button>`).join(''):'<p class="work-empty">保存的内容会出现在这里。</p>'}</div></section>`;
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
    for(const card of document.querySelectorAll('#contentGrid .content-card')){
      const tools=card.querySelector('.content-card-tools');if(!tools)continue;
      const quality=card.querySelector('.editorial-quality');if(quality&&!tools.contains(quality))tools.append(quality);
      for(const node of [...card.children])if(!node.matches('.content-card-media,.content-card-body'))tools.append(node);
    }
  }
  let contentLayout='gallery';
  const contentTitleCollator=new Intl.Collator('zh-CN',{numeric:true,sensitivity:'base'});
  function contentAccount(item){return state.accounts.find(account=>account.id===item.accountId||account.name===item.account||account.id===item.account)||null}
  function contentAccountKey(item){const account=contentAccount(item);return account?`account:${account.id}`:item.accountId?`account:${item.accountId}`:item.account?`legacy:${item.account}`:'unassigned'}
  function contentHasVideo(item){return isVideo(item)||(item.variants||[]).some(variant=>Boolean(variant.video?.assembly||variant.video?.video_path||variant.video?.video_url||variant.storyboard?.length||variant.visual_plan?.length))||(item.mediaAssets||[]).some(asset=>String(asset.mime_type||'').startsWith('video/'))}
  function refreshContentAccounts(){
    const select=$('#workspaceContentAccount');if(!select)return;
    const entries=new Map();
    for(const item of state.contents||[]){
      const account=contentAccount(item),key=contentAccountKey(item);
      entries.set(key,account?`${account.platform||'平台'} · ${account.name}`:item.account||item.accountId||'未绑定账号');
    }
    const previous=select.value;
    select.innerHTML='<option value="all">全部账号</option>'+[...entries].map(([key,label])=>`<option value="${esc(key)}">${esc(label)}</option>`).join('');
    select.value=entries.has(previous)?previous:'all';
  }
  function setContentLayout(layout){
    contentLayout=layout==='list'?'list':'gallery';
    $('#contentGrid')?.classList.toggle('workspace-content-grid-list',contentLayout==='list');
    document.querySelectorAll('[data-content-layout]').forEach(button=>button.setAttribute('aria-pressed',String(button.dataset.contentLayout===contentLayout)));
  }
  function applyContentLibrary(){
    const grid=$('#contentGrid');if(!grid)return;
    const all=Array.isArray(state.contents)?state.contents:[],byId=new Map(all.map(item=>[String(item.id),item]));
    const accountFilter=$('#workspaceContentAccount')?.value||'all',typeFilter=$('#workspaceContentType')?.value||'all',sort=$('#workspaceContentSort')?.value||'default';
    const cards=[...grid.querySelectorAll('.content-card[data-content-id]')];
    const visible=[];
    for(const card of cards){
      const item=byId.get(String(card.dataset.contentId));
      const matches=Boolean(item)&&(accountFilter==='all'||contentAccountKey(item)===accountFilter)&&(typeFilter==='all'||(typeFilter==='video')===contentHasVideo(item));
      card.hidden=!matches;if(matches)visible.push(card);
    }
    const order=new Map(all.map((item,index)=>[String(item.id),index]));
    const sorted=[...cards].sort((left,right)=>{
      const a=byId.get(String(left.dataset.contentId)),b=byId.get(String(right.dataset.contentId));
      if(sort==='title-asc')return contentTitleCollator.compare(a?.title||'',b?.title||'');
      if(sort==='title-desc')return contentTitleCollator.compare(b?.title||'',a?.title||'');
      return (order.get(String(left.dataset.contentId))??0)-(order.get(String(right.dataset.contentId))??0);
    });
    if(sorted.some((card,index)=>card!==cards[index]))sorted.forEach(card=>grid.append(card));
    setContentLayout(contentLayout);
    const total=all.length;
    text('#workspaceContentCount',`显示 ${visible.length} / ${total} 条`);
    const noMatches=visible.length===0;grid.classList.toggle('workspace-content-no-results',noMatches);
    const empty=$('#workspaceContentEmpty');if(empty){empty.hidden=!noMatches;empty.innerHTML=total===0?'<strong>内容库还没有内容</strong><p>从页面右上角新建一份草稿，保存后会出现在这里。</p>':'<strong>没有符合条件的内容</strong><p>调整搜索词或筛选条件，再继续浏览内容库。</p><button class="tiny-btn" type="button" data-content-library-clear>清除筛选</button>'}
  }
  function setupContentLibrary(contentBar){
    if(!contentBar||$('#workspaceContentTools'))return;
    const tools=document.createElement('div');tools.id='workspaceContentTools';tools.className='workspace-content-tools';
    tools.innerHTML='<label>账号<select class="select" id="workspaceContentAccount" aria-label="按账号筛选"><option value="all">全部账号</option></select></label><label>类型<select class="select" id="workspaceContentType" aria-label="按内容类型筛选"><option value="all">全部类型</option><option value="article">图文</option><option value="video">视频</option></select></label><label>排序<select class="select" id="workspaceContentSort" aria-label="内容排序"><option value="default">默认顺序</option><option value="title-asc">标题升序</option><option value="title-desc">标题降序</option></select></label><div class="workspace-content-layout" role="group" aria-label="内容视图"><button type="button" data-content-layout="gallery" aria-pressed="true">画廊</button><button type="button" data-content-layout="list" aria-pressed="false">列表</button></div>';
    contentBar.after(tools);
    const empty=document.createElement('section');empty.id='workspaceContentEmpty';empty.className='workspace-content-empty';empty.setAttribute('role','status');empty.hidden=true;$('#contentGrid').after(empty);
    refreshContentAccounts();setContentLayout(contentLayout);
    tools.addEventListener('change',applyContentLibrary);
    tools.addEventListener('click',event=>{const button=event.target.closest('[data-content-layout]');if(!button)return;setContentLayout(button.dataset.contentLayout);applyContentLibrary()});
    applyContentLibrary();
  }
  function textOn(node,value){if(node&&node.textContent!==value)node.textContent=value}
  function simplifySettings(){
    const grid=$('#view-settings .settings-grid');if(!grid||$('#workspaceAdvanced'))return;
    const cards=[...grid.children],common=['editorialSupportControls','automationControlCard'];
    const advanced=document.createElement('details');advanced.className='workspace-fold';advanced.id='workspaceAdvanced';advanced.innerHTML='<summary><span>连接与高级设置</span><small>模型、浏览器规则与诊断</small></summary><div class="workspace-settings-advanced"></div>';
    const utility=document.createElement('div');utility.className='workspace-utility-links';utility.innerHTML='<button class="ghost-btn" data-work-policy>运营规则与紧急停止 ↗</button>';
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
    text('.brand strong','AK Studio');text('.brand small','内容与账号工作台');text('.brand-mark','ak');
    $('.crumb').childNodes[0].textContent='工作空间 / ';
    const oldSlash=$('.crumb span');if(oldSlash)oldSlash.hidden=true;
    const descriptions={overview:'创作、发布、回复，让每天的工作更清楚。',content:'写好的文案、配图和视频，都在这里。',accounts:'每个平台、每个账号，独立管理。',publishing:'确认目标账号，查看提交与发布结果。',inbox:'查看真实来评，管理自动回复和客户问题。',settings:'调整工作习惯，管理连接与自动化。'};
    Object.entries(descriptions).forEach(([key,value])=>{text(`#view-${key} .page-head h1`,names[key]);const p=$(`#view-${key} .page-head p`);if(p){p.dataset.simpleDescription=value;p.textContent=value}});
    text('#generateTop','＋ 新建内容');text('#newContentBtn','＋ 新建内容');text('#addAccountBtn','＋ 添加账号');
    const home=document.createElement('div');home.id='calmHome';$('#view-overview .page-head').after(home);
    const library=fold($('#studioAssetShelf'),'素材库','选择已有配图，查看来源与提示词','workspaceLibrary');library.className='workspace-library';$('#contentGrid').after(library);
    const contentBar=$('#contentSearch').closest('.toolbar');const count=document.createElement('span');count.id='workspaceContentCount';count.className='workspace-content-count';contentBar.append(count);const assets=document.createElement('button');assets.className='ghost-btn';assets.textContent='素材库 ↗';assets.dataset.workAssets='';contentBar.append(assets);setupContentLibrary(contentBar);
    library.after($('#contentPerformancePanel'));$('#contentPerformancePanel').open=false;
    simplifySettings();simplifyReplies();renderHome();
    const previousRenderAll=window.renderAll;window.renderAll=function(){const result=previousRenderAll.apply(this,arguments);renderHome();return result};
    window.__workspaceRender.subscribe('content','content-library',()=>{simplifyCards();refreshContentAccounts();applyContentLibrary()});
    window.__workspaceRender.subscribe('modal','generator-layout',()=>{
      const body=$('#modalBody');if(!body.querySelector('#modalContentTitle'))return;
      const notice=body.querySelector(':scope>.notice');textOn(notice,'写清楚主题和读者关心的问题。生成后可以继续编辑、配图或制作视频。');
      const creative=body.querySelector('#creativeAudience')?.closest('.studio-section');
      if(creative&&!creative.querySelector('[data-visual-options]')){const fields=[...creative.children].filter(n=>!n.classList.contains('studio-section-head')).slice(1);const detail=document.createElement('details');detail.className='workspace-fold';detail.dataset.visualOptions='';detail.innerHTML='<summary><span>视觉与视频选项</span><small>默认 45 秒 · 无配音</small></summary><div class="workspace-settings-advanced"></div>';fields.forEach(n=>detail.lastElementChild.append(n));creative.append(detail)}
    });
    text('#crumbLabel','工作台');$('.nav-btn.active')?.setAttribute('aria-current','page');
  }
  document.addEventListener('click',event=>{
    if(event.target.closest('[data-content-library-clear]')){event.preventDefault();$('#contentSearch').value='';$('#workspaceContentAccount').value='all';$('#workspaceContentType').value='all';$('#workspaceContentSort').value='default';setContentLayout('gallery');if(window.__workspaceNavigation?.go)window.__workspaceNavigation.go('content');else{$('#contentFilter').value='all';window.renderContent?.()}applyContentLibrary();return}
    const variant=event.target.closest('[data-preview-variant]');if(variant){preview($('#modalBody').dataset.previewId,Number(variant.dataset.previewVariant));return}
    if(event.target.closest('[data-work-assets]')){const library=$('#workspaceLibrary');library.open=true;library.scrollIntoView({behavior:'smooth',block:'start'});return}
    const nav=event.target.closest('[data-work-nav]');if(nav){showView(nav.dataset.workNav);return}
    const item=event.target.closest('[data-work-preview]');if(item){preview(item.dataset.workPreview);return}
    if(event.target.closest('[data-work-create]'))return openModal('content');
    const edit=event.target.closest('[data-work-edit]');if(edit){window.__contentEditorPage?.open(edit.dataset.workEdit,edit);return}
    const produce=event.target.closest('[data-work-produce]');if(produce){const id=produce.dataset.workProduce;closeModal();navigate('content');$('#contentSearch').value='';$('#contentFilter').value='all';renderContent();const card=[...document.querySelectorAll('[data-content-id]')].find(n=>n.dataset.contentId===id);card?.querySelector('[data-creative-plan]')?.click();return}
    if(event.target.closest('[data-work-policy],[data-work-knowledge]')){showView(event.target.closest('[data-work-knowledge]')?'settings/knowledge':'settings/operations');return}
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
