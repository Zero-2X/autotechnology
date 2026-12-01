/* Workspace persistence feedback and explicit recovery. No platform actions. */
(() => {
  'use strict';
  const $=s=>document.querySelector(s),esc=value=>String(value??'').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
  const sheet=document.createElement('link');sheet.rel='stylesheet';sheet.href='assets/workspace-state.css';document.head.append(sheet);
  const banner=document.createElement('section');banner.id='workspaceStateBanner';banner.className='workspace-state-banner';banner.setAttribute('role','status');banner.setAttribute('aria-live','polite');
  banner.innerHTML='<div><strong data-state-title></strong><p data-state-message></p></div><div class="workspace-state-actions"><button type="button" class="tiny-btn" data-state-retry>重试连接</button><button type="button" class="tiny-btn" data-state-compare>核对后台版本</button><button type="button" class="tiny-btn" data-state-export>导出本地恢复副本</button></div>';
  $('.content').prepend(banner);
  const dataViews=['overview','content','publishing','accounts','inbox','tasks'];
  for(const view of dataViews){
    const panel=document.createElement('section');panel.className='workspace-view-state';panel.setAttribute('role','status');panel.hidden=true;
    panel.innerHTML='<h2 data-view-state-title></h2><p data-view-state-message></p><button type="button" class="ghost-btn" data-state-retry>重试连接</button>';
    $('#view-'+view).append(panel);
  }
  const settingsKeys=new Set(['runMode','toggles','xhsInboxAccountId','inboxAccountId','writingStyle','supportKnowledge','supportKnowledgeHistory','supportKnowledgeCore','supportTone','supportStrategy']);
  const sensitive=key=>{const n=key.toLowerCase().replace(/[^a-z0-9]/g,'');return ['token','key','auth','jwt','session','headers','browserprofile','storagestate'].includes(n)||/tokens?$/.test(n)||/^(oauth|bearer)/.test(n)||/password|passwd|secret|cookie|authorization|credential|privatekey|apikey|accesstoken|refreshtoken|csrftoken|sessiontoken|sessionid|signature/.test(n)};
  function redact(value,depth=0){
    if(depth>50)throw new Error('内容层级过深，暂时无法导出恢复副本');
    if(Array.isArray(value))return value.map(item=>redact(item,depth+1));
    if(value&&typeof value==='object')return Object.fromEntries(Object.entries(value).filter(([key])=>!sensitive(key)).map(([key,item])=>[key,redact(item,depth+1)]));
    if(typeof value==='string')return value.replace(/https?:\/\/[^\s<>"']+/g,text=>{try{const url=new URL(text);return url.username||url.password||[...url.searchParams.keys(),...new URLSearchParams(url.hash.slice(1)).keys()].some(key=>sensitive(key)||['code','sig','signed'].includes(key.toLowerCase()))?'[认证链接已省略]':text}catch{return '[无效链接已省略]'}});
    return value;
  }
  function modalRecovery(){
    if(!$('#modalBackdrop').classList.contains('open')||!['task','content','account','account-edit','content-edit','inbox-import'].includes(modalMode))return null;
    return {mode:modalMode,fields:[...$('#modalBody').querySelectorAll('input,select,textarea')].filter(node=>!['password','file','hidden'].includes(node.type)&&!sensitive(node.id||node.name||node.dataset.editField||'')).map(node=>({field:node.dataset.editField||node.id||node.name,label:node.labels?.[0]?.textContent||node.id||node.name,value:node.type==='checkbox'?node.checked:node.value}))};
  }
  function recovery(){return redact({kind:'workflow-local-recovery',format_version:1,created_at:new Date().toISOString(),workspace:{...Object.fromEntries(['tasks','accounts','contents','inbox'].map(key=>[key,state[key]||[]])),settings:Object.fromEntries(Object.entries(state.settings||{}).filter(([key])=>settingsKeys.has(key)))},editor:window.__contentEditorPage?.recovery()||null,form:modalRecovery(),excluded:['browser_sessions','console_identities','service_configuration','media_files']})}
  function exportRecovery(){
    try{
      const blob=new Blob([JSON.stringify(recovery(),null,2)],{type:'application/json;charset=utf-8'});if(blob.size>128*1024*1024)throw new Error('恢复副本超过 128 MB，请先保留当前文案');
      const link=document.createElement('a');link.href=URL.createObjectURL(blob);link.download='workflow-local-recovery-'+new Date().toISOString().slice(0,10)+'.json';link.click();setTimeout(()=>URL.revokeObjectURL(link.href),1000);
      toast('已导出本窗口恢复副本，供核对未同步内容；正式导入仍使用业务备份');
    }catch(error){toast(error.message||'恢复副本导出失败，本窗口内容仍保留')}
  }
  function render(){
    const meta=workspaceStateMeta,conflict=stateSyncConflict,unavailable=!serverStateLoaded;
    document.documentElement.classList.toggle('workspace-data-unavailable',unavailable);
    const phase=conflict?'conflict':meta.phase;
    const titles={loading:'正在读取工作区',load_error:'工作区暂时无法读取',pending:'修改等待同步',saving:'正在同步修改',saved:'修改已同步',ready:'工作区已加载',save_error:'修改尚未同步',conflict:'工作区版本需要核对'};
    let message=conflict?'本窗口内容已保留。请先导出恢复副本，再核对后台版本。':meta.error||(['pending','saving'].includes(phase)?'当前修改保留在本窗口，后台确认后才算同步完成。':meta.lastSavedAt?'最近同步 '+new Date(meta.lastSavedAt).toLocaleTimeString():'');
    if(meta.connection==='offline'&&serverStateLoaded&&!conflict){message=(message?message+' · ':'')+'后台连接已中断，当前显示最后读取的数据'}
    if(meta.cacheFailed)message+=(message?' · ':'')+'浏览器缓存不可用，请导出未同步内容';
    if(window.__contentEditorPage?.dirty)message+=(message?' · ':'')+'编辑页还有未保存修改';
    if(backupImportInProgress)message='正在处理业务导入，请等待完成后再操作工作区';
    const title=titles[phase]||'工作区状态';
    if(banner.querySelector('[data-state-title]').textContent!==title)banner.querySelector('[data-state-title]').textContent=title;
    if(banner.querySelector('[data-state-message]').textContent!==message)banner.querySelector('[data-state-message]').textContent=message;
    banner.dataset.phase=phase;
    const retry=banner.querySelector('[data-state-retry]');retry.hidden=!['load_error','save_error'].includes(phase)&&meta.connection!=='offline';retry.disabled=conflict||backupImportInProgress||['loading','saving'].includes(phase);retry.textContent=serverStateLoaded&&meta.pending?'重试同步':'重试连接';
    banner.querySelector('[data-state-compare]').hidden=!conflict;
    banner.querySelector('[data-state-export]').hidden=!conflict&&!meta.pending&&!meta.cacheFailed&&!window.__contentEditorPage?.dirty&&phase!=='load_error';
    for(const view of dataViews){
      const panel=$('#view-'+view+' .workspace-view-state');panel.hidden=!unavailable||(view==='content'&&window.__contentEditorPage?.active);
      panel.querySelector('[data-view-state-title]').textContent=title;
      panel.querySelector('[data-view-state-message]').textContent=conflict?'读取期间有本地变化，请使用上方入口核对后台版本。':phase==='load_error'?'连接恢复后可重试，当前缓存尚未作为后台数据展示。':'正在读取账号、内容和处理记录，请稍候。';
      panel.querySelector('[data-state-retry]').hidden=phase==='loading'||conflict;
    }
  }
  let review=null,reviewSequence=0,preview=null;
  function editorSnapshot(){return JSON.stringify({editor:window.__contentEditorPage?.recovery()||null,form:modalRecovery()})}
  function reviewDialog(){
    if(review)return review;
    review=document.createElement('dialog');review.id='workspaceStateReview';review.className='workspace-state-review';review.setAttribute('aria-labelledby','workspaceStateReviewTitle');
    review.innerHTML='<header><h2 id="workspaceStateReviewTitle">核对后台版本</h2><button type="button" class="ghost-btn" data-review-close aria-label="关闭">关闭</button></header><div data-review-body></div><p data-review-message role="status"></p><footer><button type="button" class="ghost-btn" data-state-export>导出本地恢复副本</button><button type="button" class="ghost-btn" data-review-refresh>重新核对</button><button type="button" class="primary-btn" data-review-apply disabled>放弃本地修改并载入后台</button></footer>';
    review.addEventListener('close',()=>{reviewSequence++;preview=null});document.body.append(review);return review;
  }
  async function remoteState(){
    const base=state.settings.apiBase.replace(/\/$/,''),response=await workspaceRequest(base+'/internal/console/state');
    if(!response.ok)throw new Error('暂时无法读取后台版本，本窗口内容已保留');
    const data=(await response.json()).data;
    if(data?.state==null)throw new Error('后台暂时没有可核对的数据，请先导出恢复副本并检查后台数据');
    if(!data||!validWorkspaceState(data.state)||!data.revision)throw new Error('后台版本响应无效，未替换本地内容');
    return {state:data.state,revision:data.revision,base};
  }
  function differences(local,remote){
    const items=[];
    for(const [key,label] of Object.entries({contents:'内容',accounts:'账号',tasks:'任务',inbox:'会话'})){
      const left=new Map((local[key]||[]).map(row=>[row.id,row])),right=new Map((remote[key]||[]).map(row=>[row.id,row]));
      for(const id of new Set([...left.keys(),...right.keys()])){
        const a=left.get(id),b=right.get(id);if(JSON.stringify(a)===JSON.stringify(b))continue;
        const summary=row=>row?redact(JSON.stringify(Object.fromEntries(['id','title','name','status','owner','locale','topics','body','message','reply'].filter(field=>row[field]!==undefined).map(field=>[field,row[field]])),null,2)):'此版本没有这条记录';
        const excerpt=value=>value.length>4000?value.slice(0,4000)+'\n（仅展示前 4000 字符，完整本地内容可导出）':value;
        items.push(`<details><summary>${esc(label)} · ${esc(a?.title||b?.title||a?.name||b?.name||id)}</summary><div class="workspace-state-diff"><section><h3>本地</h3><pre>${esc(excerpt(summary(a)))}</pre></section><section><h3>后台</h3><pre>${esc(excerpt(summary(b)))}</pre></section></div></details>`);
      }
    }
    const preferences=value=>Object.fromEntries(Object.entries(value.settings||{}).filter(([key])=>settingsKeys.has(key)));
    if(JSON.stringify(preferences(local))!==JSON.stringify(preferences(remote)))items.push('<p>工作区偏好存在差异；恢复副本会保留允许导出的本地偏好。</p>');
    return items.join('')||'<p>未发现业务记录差异；当前版本信息仍需重新读取后确认。</p>';
  }
  function reviewFields(){
    const snapshots=[window.__contentEditorPage?.recovery(),modalRecovery()].filter(Boolean);
    if(!snapshots.length)return '';
    const rows=snapshots.flatMap(snapshot=>snapshot.fields).map(field=>{
      const value=redact(String(field.value??'')),excerpt=value.length>4000?value.slice(0,4000)+'\n（仅展示前 4000 字符，完整内容可导出）':value;
      return `<section><h3>${esc([field.group,field.label||field.field].filter(Boolean).join(' · '))}</h3><pre>${esc(excerpt)}</pre></section>`;
    }).join('');
    return `<details data-review-editor><summary>当前未保存的编辑与表单</summary><div class="workspace-state-diff">${rows}</div></details>`;
  }
  async function openReview(){
    if(backupImportInProgress)return toast('请等待业务导入完成');
    const dialog=reviewDialog(),sequence=++reviewSequence,local=JSON.stringify(state),editor=editorSnapshot();preview=null;
    dialog.querySelector('[data-review-body]').textContent='正在读取后台版本…';dialog.querySelector('[data-review-message]').textContent='取消核对会保留本窗口全部内容。';dialog.querySelector('[data-review-apply]').disabled=true;
    if(!dialog.open)dialog.showModal();
    try{
      const remote=await remoteState();if(!dialog.open||sequence!==reviewSequence)return;
      if(local!==JSON.stringify(state)||editor!==editorSnapshot())throw new Error('核对期间本窗口内容已变化，请重新核对');
      preview={remote,local,editor};dialog.querySelector('[data-review-body]').innerHTML=`<p>后台版本：${esc(remote.revision)}</p>${reviewFields()}${differences(state,remote.state)}`;
      dialog.querySelector('[data-review-message]').textContent='载入后台版本会放弃本窗口未同步的数据和未保存编辑；建议先导出恢复副本。';dialog.querySelector('[data-review-apply]').disabled=false;
    }catch(error){if(dialog.open&&sequence===reviewSequence)dialog.querySelector('[data-review-message]').textContent=error.message||'核对失败，本地内容未变'}
  }
  async function applyReview(){
    const record=preview;if(!record)return;
    const unchanged=()=>record.local===JSON.stringify(state)&&record.editor===editorSnapshot();
    if(!unchanged()){preview=null;review.querySelector('[data-review-apply]').disabled=true;review.querySelector('[data-review-message]').textContent='本地内容已变化，请重新核对';return}
    if(!window.confirm('确定放弃本窗口未同步的修改和未保存编辑，载入已核对的后台版本吗？'))return;
    const sequence=reviewSequence;review.querySelector('[data-review-apply]').disabled=true;
    try{
      await syncQueue;if(backupImportInProgress)throw new Error('业务导入正在进行，请完成后重新核对');
      const latest=await remoteState();if(!review.open||sequence!==reviewSequence)return;
      if(!unchanged()||latest.revision!==record.remote.revision)throw new Error('本地或后台版本已变化，请重新核对');
      window.__contentEditorPage?.discardForReload();window.closeModal?.();
      state=migrate({...emptyWorkspace(),...latest.state});state.settings.apiBase=latest.base;serverStateRevision=latest.revision;stateSyncConflict=false;serverStateLoaded=true;currentThread=state.inbox[0]?.id||null;
      clearTimeout(window.__syncTimer);cacheState();setWorkspaceState({phase:'ready',pending:false,error:'',lastSavedAt:''});renderAll();loadSettings();review.close();toast('已载入核对后的后台版本');
    }catch(error){if(review.open&&sequence===reviewSequence){preview=null;review.querySelector('[data-review-message]').textContent=error.message||'载入失败，本窗口内容已保留'}}
  }
  document.addEventListener('click',async event=>{
    if(event.target.closest('[data-state-task-clear]')){$('#taskSearch').value='';$('#taskFilter').value='all';renderTasks();return}
    if(event.target.closest('[data-state-task-create]'))return $('#newTaskBtn').click();
    if(event.target.closest('[data-state-account-create]'))return $('#addAccountBtn').click();
    if(event.target.closest('[data-state-account-clear]')){for(const [selector,value] of [['#matrixAccountSearch',''],['#matrixPlatformFilter',''],['#matrixStatusFilter','all'],['#matrixOwnerFilter','all']])$(selector).value=value;$('#matrixAccountSearch').dispatchEvent(new Event('input',{bubbles:true}));return}
    if(event.target.closest('[data-state-inbox-clear]')){state.settings.inboxAccountId='all';renderInbox();return}
    if(event.target.closest('[data-state-export]'))return exportRecovery();
    if(event.target.closest('[data-state-compare],[data-review-refresh]'))return openReview();
    if(event.target.closest('[data-review-close]'))return review.close();
    if(event.target.closest('[data-review-apply]'))return applyReview();
    if(event.target.closest('[data-state-retry]')){
      if(stateSyncConflict||backupImportInProgress)return;
      clearTimeout(window.__syncTimer);if(serverStateLoaded){if(workspaceStateMeta.pending)await syncState();else await health()}else await hydrateServerState();render();
    }
  });
  document.addEventListener('click',event=>{
    if(serverStateLoaded)return;
    if(event.target.closest('#newContentBtn,#generateTop,#newTaskBtn,#newTaskTop,#openAccountTop,#addAccountBtn,#simulateMessage,[data-work-create]')){event.preventDefault();event.stopImmediatePropagation();toast('后台数据尚未加载，请先重试连接')}
  },true);
  window.addEventListener('beforeunload',event=>{if(workspaceStateMeta.pending||stateSyncConflict){event.preventDefault();event.returnValue=''}});
  window.__workspaceStateView={render,recovery,
    tasksEmpty(count){if(!serverStateLoaded||count)return;$('#taskTable').innerHTML=state.tasks.length?'<tr><td colspan="7"><p>没有符合条件的任务</p><button type="button" class="ghost-btn" data-state-task-clear>清除筛选</button></td></tr>':'<tr><td colspan="7"><p>还没有运营任务</p><button type="button" class="ghost-btn" data-state-task-create>新建任务</button></td></tr>'},
    accountsEmpty(count){if(!serverStateLoaded||count)return;const body=$('[data-account-table-body]');if(!body)return;body.innerHTML=state.accounts.some(a=>a.status!=='demo')?'<tr><td colspan="8" class="account-table-empty"><p>没有符合条件的账号</p><button type="button" class="ghost-btn" data-state-account-clear>清除筛选</button></td></tr>':'<tr><td colspan="8" class="account-table-empty"><p>还没有登记账号</p><button type="button" class="ghost-btn" data-state-account-create>添加账号</button></td></tr>'},
    acknowledgeImport(){setWorkspaceState({phase:'saved',pending:false,error:'',lastSavedAt:new Date().toISOString()})}};
  document.addEventListener('workspace:navigate',render);render();
})();
