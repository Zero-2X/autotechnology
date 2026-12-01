/* Read-only filters and per-platform delivery details for the existing queue. */
(() => {
  'use strict';
  const $=selector=>document.querySelector(selector);
  const esc=value=>String(value??'').replace(/[&<>"']/g,char=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[char]));
  const labels={
    draft:'草稿',review:'待审批',ready:'可发布',dispatching:'浏览器任务运行中',submitted:'等待平台回执',
    verified:'已核实',published:'已发布',failed:'提交失败',outcome_unknown:'结果未知，需人工核实',
    verification_required:'等待账号本人验证',operator_action_required:'需要人工操作',login_required:'账号需要登录',
    cancelled:'已取消',queued:'等待处理',needs_update:'稿件待核对',connected:'已连接',pending:'待连接',
    restricted:'账号受限',manual_export:'人工发布',
  };
  const attentionStatuses=new Set(['failed','outcome_unknown','verification_required','operator_action_required','login_required']);
  const waitingStatuses=new Set(['dispatching','submitted']);
  const accountAttentionStatuses=new Set(['pending','login_required','restricted','verification_required']);
  const host=$('#publishList');if(!host)return;
  const toolbar=document.createElement('div');toolbar.id='publishQueueTools';toolbar.className='publish-queue-tools';
  toolbar.innerHTML='<label>搜索<input type="search" data-publish-search aria-label="搜索发布队列" placeholder="标题、编号、账号、作品 ID"></label><label>进度<select data-publish-state aria-label="按发布进度筛选"><option value="all">全部进度</option><option value="action">待处理</option><option value="attention">需关注</option><option value="waiting">等待回执</option><option value="completed">已完成</option></select></label><label>平台<select data-publish-platform aria-label="按平台筛选"><option value="all">全部平台</option></select></label><label>账号<select data-publish-account aria-label="按账号筛选"><option value="all">全部账号</option></select></label><span class="publish-queue-count" data-publish-count role="status" aria-live="polite"></span>';
  const empty=document.createElement('section');empty.id='publishQueueEmpty';empty.className='publish-queue-empty';empty.setAttribute('role','status');empty.hidden=true;
  host.before(toolbar);host.after(empty);
  const $in=(selector)=>toolbar.querySelector(selector);
  function itemFor(row){return state.contents.find(item=>String(item.id)===String(row.dataset.publishContent||''))}
  function accountForId(id){return state.accounts.find(account=>account.id===id||account.name===id)||null}
  function accountsFor(item){
    const accounts=new Map();
    const add=value=>{if(!value)return;const account=accountForId(value);accounts.set(account?`account:${account.id}`:`legacy:${value}`,account?`${account.platform||'平台'} · ${account.name}`:String(value))};
    add(item.accountId||item.account);
    for(const delivery of Object.values(item.deliveries||{}))add(delivery.accountId||delivery.requestedAccount||delivery.requested_account);
    return accounts;
  }
  function platformsFor(item){
    const account=accountForId(item.accountId||item.account);
    return new Set([...(item.variants||[]).map(variant=>variant.platform),account?.platform,...Object.keys(item.deliveries||{})].filter(Boolean));
  }
  function accountKeys(item){return [...accountsFor(item).keys()]}
  function refreshOptions(){
    const rows=state.contents||[],platformSelect=$in('[data-publish-platform]'),accountSelect=$in('[data-publish-account]');
    const previousPlatform=platformSelect.value,previousAccount=accountSelect.value,platforms=new Set(),accounts=new Map();
    for(const item of rows){for(const platform of platformsFor(item))platforms.add(platform);for(const [key,label] of accountsFor(item))accounts.set(key,label)}
    platformSelect.innerHTML='<option value="all">全部平台</option>'+[...platforms].sort((a,b)=>a.localeCompare(b,'zh-CN')).map(platform=>`<option value="${esc(platform)}">${esc(platform)}</option>`).join('');
    accountSelect.innerHTML='<option value="all">全部账号</option>'+[...accounts].sort((a,b)=>a[1].localeCompare(b[1],'zh-CN')).map(([key,label])=>`<option value="${esc(key)}">${esc(label)}</option>`).join('');
    platformSelect.value=platforms.has(previousPlatform)?previousPlatform:'all';
    accountSelect.value=accounts.has(previousAccount)?previousAccount:'all';
  }
  function accountStatusText(account){return account?`${labels[account.status]||account.status}${account.health?` · ${account.health}`:''}`:'账号状态未知'}
  function deliveryDetails(item){
    const platforms=[...platformsFor(item)].sort((a,b)=>a.localeCompare(b,'zh-CN'));
    const rows=platforms.map(platform=>[platform,item.deliveries?.[platform]||null]);
    return rows.map(([platform,delivery])=>{
      const accountReference=delivery?.accountId||delivery?.requestedAccount||delivery?.requested_account||item.accountId||item.account;
      const account=accountForId(accountReference);
      const deliveryStatus=delivery?.status||'';
      const statusText=delivery?labels[deliveryStatus]||deliveryStatus:item.status==='published'?'已登记发布':item.status==='submitted'?'等待平台回执':'尚未提交';
      const tone=attentionStatuses.has(deliveryStatus)?'red':waitingStatuses.has(deliveryStatus)||(!delivery&&item.status==='submitted')?'amber':['verified','published'].includes(deliveryStatus)||(!delivery&&item.status==='published')?'green':'gray';
      const fields=[];
      fields.push(['目标账号',account?.name||delivery?.accountName||accountReference||'未指定账号']);
      fields.push(['账号会话',accountStatusText(account)]);
      fields.push(['投递状态',statusText]);
      if(delivery?.platformStatus)fields.push(['平台状态',delivery.platformStatus]);
      if(delivery?.jobId||delivery?.job_id)fields.push(['浏览器任务 ID',delivery.jobId||delivery.job_id]);
      if(delivery?.externalId||delivery?.external_id)fields.push(['平台作品 ID',delivery.externalId||delivery.external_id]);
      if(delivery?.partialExternalIds?.length||delivery?.partial_external_ids?.length)fields.push(['已知作品 ID',(delivery.partialExternalIds||delivery.partial_external_ids).join('、')]);
      if(delivery?.submittedAt||delivery?.submitted_at)fields.push(['提交时间',delivery.submittedAt||delivery.submitted_at]);
      if(delivery?.lastCheckedAt||delivery?.last_checked_at)fields.push(['最近回查',delivery.lastCheckedAt||delivery.last_checked_at]);
      if(delivery?.verifiedAt||delivery?.verified_at)fields.push(['核实时间',delivery.verifiedAt||delivery.verified_at]);
      if(delivery?.privacyStatus||delivery?.privacy_status)fields.push(['可见范围',delivery.privacyStatus||delivery.privacy_status]);
      else if(delivery?.publiclyAvailable===true||delivery?.publicly_available===true)fields.push(['可见范围','公开可见']);
      else fields.push(['可见范围','尚未核实']);
      if(delivery?.failReason||delivery?.fail_reason||delivery?.lastError||delivery?.last_error||delivery?.error)fields.push(['失败/核实说明',delivery.failReason||delivery.fail_reason||delivery.lastError||delivery.last_error||delivery.error]);
      if(!delivery&&item.status==='published'){
        if(item.publishedAt||item.updated)fields.push(['登记时间',item.publishedAt||item.updated]);
        if(item.platformPostId)fields.push(['作品 ID',item.platformPostId]);
        fields.push(['平台回执','未单独记录']);
      }else if(!delivery&&item.status==='submitted')fields.push(['平台回执','内容已登记提交，尚无逐平台回执']);
      else if(!delivery)fields.push(['平台回执','尚无平台回执（尚未提交）']);
      return `<section class="publish-detail-platform"><header><strong>${esc(platform)}</strong><span class="status ${tone}">${esc(statusText)}</span></header><dl>${fields.map(([name,value])=>`<div><dt>${esc(name)}</dt><dd>${esc(value)}</dd></div>`).join('')}</dl></section>`;
    }).join('')||'<p class="publish-detail-empty">尚未设置目标平台，暂时没有平台回执。</p>';
  }
  function decorateRows(){
    for(const row of host.querySelectorAll('[data-publish-content]')){
      if(row.querySelector('[data-publish-status-details]'))continue;
      const item=itemFor(row),main=row.querySelector('.task-main');if(!item||!main)continue;
      const details=document.createElement('details');details.className='publish-status-details';details.dataset.publishStatusDetails='true';
      const platforms=platformsFor(item).size;
      details.innerHTML=`<summary>投递详情 <span>${platforms} 个平台</span></summary><div class="publish-status-details-body">${deliveryDetails(item)}</div>`;
      main.append(details);
    }
  }
  function attention(item){
    const deliveries=Object.values(item.deliveries||{}),targetAccounts=accountKeys(item).map(key=>accountForId(key.replace(/^(account|legacy):/,'')));
    const incompletePublished=item.status==='published'&&deliveries.length>0&&[...platformsFor(item)].some(platform=>!item.deliveries?.[platform]);
    return incompletePublished||deliveries.some(delivery=>attentionStatuses.has(delivery.status))||(['draft','review','ready'].includes(item.status)&&(!targetAccounts.length||targetAccounts.some(account=>!account||accountAttentionStatuses.has(account.status))));
  }
  function matchesState(item,filter){
    if(filter==='all')return true;
    if(filter==='attention')return attention(item);
    if(attention(item))return false;
    const statuses=Object.values(item.deliveries||{}).map(delivery=>delivery.status);
    const complete=statuses.length>0?(platformsFor(item).size>0&&[...platformsFor(item)].every(platform=>['verified','published'].includes(item.deliveries?.[platform]?.status))):item.status==='published';
    if(filter==='completed')return complete;
    if(complete)return false;
    const waiting=item.status==='submitted'||statuses.some(status=>waitingStatuses.has(status));
    if(filter==='waiting')return waiting;
    if(waiting)return false;
    if(filter==='action')return ['draft','review','ready'].includes(item.status);
    return true;
  }
  function apply(){
    const query=$in('[data-publish-search]').value.trim().toLocaleLowerCase('zh-CN'),statusFilter=$in('[data-publish-state]').value,platformFilter=$in('[data-publish-platform]').value,accountFilter=$in('[data-publish-account]').value;
    const rows=[...host.querySelectorAll('[data-publish-content]')];let visible=0;
    for(const row of rows){
      const item=itemFor(row);if(!item){row.hidden=true;continue}
      const searchable=[row.textContent,item.id,item.title,item.account,item.pillar,...platformsFor(item),...Object.values(item.deliveries||{}).flatMap(delivery=>[delivery.externalId,delivery.external_id,delivery.jobId,delivery.job_id,delivery.failReason,delivery.fail_reason,delivery.lastError,delivery.last_error])].filter(Boolean).join(' ').toLocaleLowerCase('zh-CN');
      const matches=(!query||searchable.includes(query))&&(statusFilter==='all'||matchesState(item,statusFilter))&&(platformFilter==='all'||platformsFor(item).has(platformFilter))&&(accountFilter==='all'||accountKeys(item).includes(accountFilter));
      row.hidden=!matches;if(matches)visible++;
    }
    const total=rows.length;host.hidden=visible===0;
    $in('[data-publish-count]').textContent=`显示 ${visible} / ${total} 条`;
    empty.hidden=visible>0;
    const emptyMode=total===0?'empty':'filtered';
    if(empty.dataset.mode!==emptyMode){
      empty.dataset.mode=emptyMode;
      empty.innerHTML=total===0?'<strong>发布队列暂无内容</strong><p>可发布的内容进入队列后会显示在这里。</p>':'<strong>没有符合条件的队列内容</strong><p>调整关键词或筛选条件，再查看队列。</p><button type="button" class="tiny-btn" data-publish-filter-clear>清除筛选</button>';
    }
  }
  function refresh(){refreshOptions();decorateRows();apply()}
  toolbar.addEventListener('input',event=>{if(event.target.matches('[data-publish-search]'))apply()});
  toolbar.addEventListener('change',event=>{if(event.target.matches('select'))apply()});
  document.addEventListener('click',event=>{
    if(!event.target.closest('[data-publish-filter-clear]'))return;
    event.preventDefault();$in('[data-publish-search]').value='';$in('[data-publish-state]').value='all';$in('[data-publish-platform]').value='all';$in('[data-publish-account]').value='all';apply();
  });
  window.__workspaceRender.subscribe('publishing','queue-details',refresh);
  document.addEventListener('workspace:navigate',event=>{if(event.detail.view==='publishing')refresh()});
})();
