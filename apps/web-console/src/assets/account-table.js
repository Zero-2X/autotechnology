/* Scalable account table and metadata-only bulk editor. */
(() => {
  'use strict';
  const $=selector=>document.querySelector(selector);
  const collator=new Intl.Collator('zh-CN',{numeric:true,sensitivity:'base'});
  const statusLabels={connected:'已连接',pending:'待检查',login_required:'待登录',restricted:'账号受限',verification_required:'需验证',manual_export:'人工操作',demo:'演示账号'};
  const statusTones={connected:'green',pending:'amber',login_required:'red',restricted:'red',verification_required:'amber',manual_export:'gray',demo:'gray'};
  const selectedIds=new Set();
  let view='table',sortKey='platform',sortDirection=1;
  const grid=$('#accountGrid'),tools=$('#matrixAccountTools');if(!grid||!tools)return;

  const statusFilter=document.createElement('label');statusFilter.className='account-table-filter';statusFilter.innerHTML='<span>状态</span><select id="matrixStatusFilter" aria-label="按账号状态筛选"><option value="all">全部状态</option><option value="connected">已连接</option><option value="pending">待检查</option><option value="login_required">待登录</option><option value="restricted">账号受限</option><option value="verification_required">需验证</option><option value="manual_export">人工操作</option><option value="demo">演示账号</option></select>';
  const ownerFilter=document.createElement('label');ownerFilter.className='account-table-filter';ownerFilter.innerHTML='<span>负责人</span><select id="matrixOwnerFilter" aria-label="按负责人筛选"><option value="all">全部负责人</option></select>';
  const viewToggle=document.createElement('div');viewToggle.className='account-table-view-toggle';viewToggle.setAttribute('role','group');viewToggle.setAttribute('aria-label','账号列表视图');viewToggle.innerHTML='<button type="button" data-account-view="table" aria-pressed="true">表格</button><button type="button" data-account-view="cards" aria-pressed="false">卡片</button>';
  tools.append(statusFilter,ownerFilter,viewToggle);

  const bulkBar=document.createElement('div');bulkBar.id='accountBulkTools';bulkBar.className='account-bulk-tools';
  bulkBar.innerHTML='<span data-account-selected-count>已选择 0 个账号</span><button type="button" class="ghost-btn" data-account-bulk-edit>批量编辑资料</button><button type="button" class="text-link" data-account-selection-clear>清除选择</button>';
  const viewport=document.createElement('div');viewport.id='accountTableViewport';viewport.className='account-table-viewport';viewport.setAttribute('role','region');viewport.setAttribute('aria-label','账号表格');viewport.tabIndex=0;
  viewport.innerHTML='<table class="account-table"><thead><tr><th><input type="checkbox" data-account-select-visible aria-label="选择当前筛选结果"></th><th><button type="button" data-account-sort="platform">平台 / 账号</button></th><th>账号标识</th><th><button type="button" data-account-sort="owner">负责人</button></th><th>语言 / 栏目</th><th><button type="button" data-account-sort="status">连接状态</button></th><th>健康状态 / 路径</th><th>操作</th></tr></thead><tbody data-account-table-body></tbody></table>';
  grid.after(bulkBar,viewport);
  const tbody=viewport.querySelector('[data-account-table-body]');

  function labelStatus(account){return statusLabels[account.status]||account.status||'待配置'}
  function toneStatus(account){return statusTones[account.status]||'gray'}
  function routeText(account){
    const policy=state.settings?.operationsPolicy||window.__operationsPolicy||{};
    if(policy.emergency_stop||policy.accounts?.[account.id]?.enabled===false)return '自动操作暂停';
    if(policy.manual_only_platforms?.includes(account.platform))return '人工操作';
    if(account.status==='connected')return '独立会话可用';
    if(account.status==='login_required')return '等待账号持有人登录';
    if(account.status==='pending')return '等待连接检查';
    if(account.status==='demo')return '本地演示';
    return '待配置';
  }
  function filteredAccounts(){
    const platform=$('#matrixPlatformFilter')?.value||'',query=($('#matrixAccountSearch')?.value||'').trim().toLocaleLowerCase('zh-CN');
    const status=$('#matrixStatusFilter')?.value||'all',owner=$('#matrixOwnerFilter')?.value||'all';
    return state.accounts.filter(account=>{
      if(account.status==='demo'&&platform!=='演示平台'&&status!=='demo')return false;
      const text=[account.id,account.platform,account.name,account.handle,account.owner,account.locale,account.topics,account.status,account.health,routeText(account)].filter(Boolean).join(' ').toLocaleLowerCase('zh-CN');
      return (!platform||account.platform===platform)&&(status==='all'||account.status===status)&&(owner==='all'||(account.owner||'未分配')===owner)&&(!query||text.includes(query));
    });
  }
  function refreshOwners(){
    const select=$('#matrixOwnerFilter'),previous=select.value,owners=[...new Set(state.accounts.map(account=>account.owner||'未分配'))].sort((a,b)=>collator.compare(a,b));
    select.innerHTML='<option value="all">全部负责人</option>'+owners.map(owner=>`<option value="${esc(owner)}">${esc(owner)}</option>`).join('');select.value=owners.includes(previous)?previous:'all';
  }
  function actionButtons(account){
    return `<div class="account-table-actions"><button type="button" class="tiny-btn" data-account-open="${esc(account.id)}">打开平台</button>${account.platform!=='小红书'&&account.platform!=='演示平台'?`<button type="button" class="tiny-btn" data-platform-browser-open="${esc(account.id)}">登录会话</button>`:''}<button type="button" class="tiny-btn" data-account-inbox="${esc(account.id)}">查看评论</button>${account.platform==='小红书'?`<button type="button" class="tiny-btn" data-xhs-diagnostics="${esc(account.id)}">连接诊断</button>`:''}<button type="button" class="tiny-btn" data-account-action="edit" data-id="${esc(account.id)}">编辑</button></div>`;
  }
  function renderTable(){
    if(!Array.isArray(state.accounts))return;
    for(const id of [...selectedIds])if(!state.accounts.some(account=>account.id===id&&account.status!=='demo'))selectedIds.delete(id);
    const accounts=filteredAccounts().sort((a,b)=>collator.compare(String(a[sortKey]||''),String(b[sortKey]||''))*sortDirection||collator.compare(a.name||'',b.name||''));
    for(const card of grid.querySelectorAll('[data-matrix-account]')){
      const account=state.accounts.find(row=>row.id===card.dataset.matrixAccount);card.hidden=!accounts.some(row=>row.id===account?.id);
    }
    tbody.innerHTML=accounts.map(account=>`<tr data-account-table-row="${esc(account.id)}"><td><input type="checkbox" data-account-select="${esc(account.id)}" aria-label="选择 ${esc(account.platform)} 账号 ${esc(account.name)}" ${account.status==='demo'?'disabled':''} ${selectedIds.has(account.id)?'checked':''}></td><td><strong>${esc(account.platform||'未指定平台')}</strong><span>${esc(account.name||'未命名账号')}</span></td><td><span>${esc(account.handle||'未填写标识')}</span><small>${esc(account.id)}</small></td><td>${esc(account.owner||'未分配')}</td><td><span>${esc(account.locale||'未设置语言')}</span><small>${esc(account.topics||'未设置栏目')}</small></td><td><span class="status ${toneStatus(account)}">${esc(labelStatus(account))}</span></td><td><span>${esc(account.health||'尚无健康记录')}</span><small>${esc(routeText(account))}</small></td><td>${actionButtons(account)}</td></tr>`).join('')||'<tr><td colspan="8" class="account-table-empty">没有符合条件的账号</td></tr>';
    grid.classList.toggle('account-cards-hidden',view==='table');viewport.hidden=view!=='table';
    viewToggle.querySelectorAll('[data-account-view]').forEach(button=>button.setAttribute('aria-pressed',String(button.dataset.accountView===view)));
    viewport.querySelectorAll('[data-account-sort]').forEach(button=>button.closest('th').setAttribute('aria-sort',button.dataset.accountSort===sortKey?(sortDirection===1?'ascending':'descending'):'none'));
    updateSelectionState();
    window.__workspaceStateView?.accountsEmpty(accounts.length);
  }
  function updateSelectionState(){
    const accounts=filteredAccounts();
    const count=$('#matrixAccountCount');if(count)count.textContent=`${accounts.length} / ${state.accounts.length} 个账号 · 已选择 ${selectedIds.size}`;
    bulkBar.hidden=selectedIds.size===0;
    const selectable=accounts.filter(account=>account.status!=='demo'),selectedVisible=selectable.filter(account=>selectedIds.has(account.id)).length,selectAll=viewport.querySelector('[data-account-select-visible]');
    selectAll.checked=selectable.length>0&&selectedVisible===selectable.length;selectAll.indeterminate=selectedVisible>0&&selectedVisible<selectable.length;
    bulkBar.querySelector('[data-account-selected-count]').textContent=`已选择 ${selectedIds.size} 个账号`;
  }
  function selectVisible(checked){
    for(const account of filteredAccounts())if(account.status!=='demo'){if(checked)selectedIds.add(account.id);else selectedIds.delete(account.id)}
    viewport.querySelectorAll('[data-account-select]').forEach(box=>{box.checked=selectedIds.has(box.dataset.accountSelect)});updateSelectionState();
  }
  function openBulkEditor(){
    const accounts=state.accounts.filter(account=>selectedIds.has(account.id)&&account.status!=='demo');if(!accounts.length)return toast('请先选择可编辑账号');
    modalMode='account-matrix-bulk-edit';$('#modalTitle').textContent=`批量编辑 ${accounts.length} 个账号`;
    $('#modalBody').innerHTML=`<div class="notice">只修改负责人、语言和内容栏目；留空字段会保持原值。平台账号标识、登录会话、健康状态和发布规则不会变化。</div><div class="account-bulk-preview" aria-label="本次选中的账号">${accounts.map(account=>`<span>${esc(account.platform)} · ${esc(account.name)}</span>`).join('')}</div><div class="field"><label for="bulkAccountOwner">统一负责人</label><input id="bulkAccountOwner" maxlength="120" placeholder="留空保持每个账号现有负责人" autocomplete="off"></div><div class="field"><label for="bulkAccountLocale">语言</label><input id="bulkAccountLocale" maxlength="40" placeholder="留空保持每个账号现有语言" autocomplete="off"></div><div class="field"><label for="bulkAccountTopics">内容栏目</label><input id="bulkAccountTopics" maxlength="500" placeholder="留空保持每个账号现有栏目" autocomplete="off"></div>`;
    $('#confirmModal').textContent='更新账号资料';$('#modalBackdrop').classList.add('open');
  }
  function saveBulkEdit(event){
    if(event.target.id!=='confirmModal'||modalMode!=='account-matrix-bulk-edit')return;
    event.preventDefault();event.stopImmediatePropagation();
    if(!serverStateLoaded)return toast('后台账号数据尚未加载，未修改账号');
    if(stateSyncConflict)return toast('账号数据存在同步冲突，先处理冲突后再批量修改');
    if(window.__consoleCan&&!window.__consoleCan('resource:write'))return toast('当前身份没有编辑账号资料的权限');
    const patch={owner:$('#bulkAccountOwner').value.trim(),locale:$('#bulkAccountLocale').value.trim(),topics:$('#bulkAccountTopics').value.trim()};
    const changes=Object.fromEntries(Object.entries(patch).filter(([,value])=>value));if(!Object.keys(changes).length)return toast('请至少填写一个要更新的字段');
    const accounts=state.accounts.filter(account=>selectedIds.has(account.id)&&account.status!=='demo'),before=accounts.map(account=>({...account}));
    accounts.forEach(account=>Object.assign(account,changes));
    if(!save()){accounts.forEach((account,index)=>Object.assign(account,before[index]));return toast('账号资料未保存')}
    closeModal();renderAll();toast(`已更新 ${accounts.length} 个账号的资料`);
  }

  tools.addEventListener('input',renderTable);tools.addEventListener('change',event=>{if(event.target.id==='matrixOwnerFilter'||event.target.id==='matrixStatusFilter'||event.target.id==='matrixPlatformFilter')renderTable()});
  tools.addEventListener('click',event=>{
    const button=event.target.closest('[data-account-view]');if(button){view=button.dataset.accountView==='cards'?'cards':'table';renderTable()}
  });
  viewport.addEventListener('change',event=>{
    const box=event.target.closest('[data-account-select]');
    if(box){if(box.checked)selectedIds.add(box.dataset.accountSelect);else selectedIds.delete(box.dataset.accountSelect);updateSelectionState();return}
    const all=event.target.closest('[data-account-select-visible]');if(all)selectVisible(all.checked);
  });
  viewport.addEventListener('click',event=>{
    const sort=event.target.closest('[data-account-sort]');if(sort){if(sortKey===sort.dataset.accountSort)sortDirection*=-1;else{sortKey=sort.dataset.accountSort;sortDirection=1}renderTable()}
  });
  bulkBar.addEventListener('click',event=>{if(event.target.closest('[data-account-bulk-edit]'))openBulkEditor();if(event.target.closest('[data-account-selection-clear]')){selectedIds.clear();renderTable()}});
  document.addEventListener('click',saveBulkEdit,true);
  document.addEventListener('workspace:navigate',event=>{if(event.detail.view==='accounts'){refreshOwners();renderTable()}});
  const original=window.renderAccounts;
  if(typeof original==='function')window.renderAccounts=function(){const result=original.apply(this,arguments);refreshOwners();renderTable();return result};
  refreshOwners();renderTable();
})();
