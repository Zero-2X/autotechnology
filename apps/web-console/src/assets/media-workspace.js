/* Private media registration, lifecycle inspection and recovery. */
(() => {
  'use strict';
  const esc=value=>String(value??'').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
  const canWrite=()=>!window.__consoleCan||window.__consoleCan('resource:write');
  const base=()=>String(window.__workflowRuntimeConfig?.apiBase||state.settings.apiBase||'').replace(/\/$/,'');
  const labels={image:'图片',video:'视频',audio:'音频',recording:'实录',retained:'已保留',derived_reference:'派生素材引用',object_reference:'对象引用',content_reference:'内容引用',asset_reference:'素材引用',legacy_path_reference:'原路径引用',history_reference:'历史引用',identifier_reference:'版本引用',reference_check_incomplete:'引用检查未完成',video_version:'视频版本保护',imported_audio:'导入音频保护',imported_recording:'导入实录保护'};
  const lifecycleLabels={active:'可用',quarantined:'已隔离',purging:'清除未完成',purged:'已永久清除'};
  const cleanupLabels={purge_grace_period:'隔离宽限期未满'};
  let panel,sequence=0,previewSequence=0,busy=false,cursors=[null],nextBefore=null;
  const find=selector=>panel.querySelector(selector);
  const message=value=>{find('[data-media-status]').textContent=value};
  const bytes=value=>new Intl.NumberFormat('zh-CN',{maximumFractionDigits:1}).format(value/(value<1024*1024?1024:1024*1024))+(value<1024*1024?' KB':' MB');
  async function api(path,body){
    const response=await fetch(base()+'/internal/media'+path,body===undefined?{cache:'no-store'}:{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(body)});
    let result;try{result=await response.json()}catch{throw new Error('媒体服务响应无效')}
    if(!response.ok)throw new Error(result?.detail?.message||'媒体操作未完成，请重试');
    if(!result?.data)throw new Error('媒体服务响应不完整');
    return result.data;
  }
  function controls(){
    panel.querySelectorAll('button').forEach(button=>button.disabled=busy||(button.dataset.mediaWrite!==undefined&&!canWrite()));
    find('[data-media-draft]').disabled=busy||!canWrite();
    find('[data-media-prev]').disabled=busy||cursors.length===1;
    find('[data-media-next]').disabled=busy||!nextBefore;
  }
  function drafts(){
    const select=find('[data-media-draft]'),previous=select.value;
    select.innerHTML='<option value="">选择已保存稿件</option>'+(state.contents||[]).map(row=>`<option value="${esc(row.id)}">${esc(row.title||row.id)}</option>`).join('');
    select.value=previous;controls();
  }
  function downloadControl(row, ticketAvailable){
    if(row.lifecycle_state==='purged')return '<span>已永久清除 · 保留审计记录</span>';
    if(row.lifecycle_state==='purging')return '<span>清除未完成 · 请核对离线维护记录</span>';
    if(row.lifecycle_state==='quarantined')return '<span>已隔离 · 恢复后可下载</span>';
    const id=row.id;
    if(ticketAvailable)return `<button type="button" class="ghost-btn" data-media-ticket="${esc(id)}">生成短时下载链接</button><a class="ghost-btn" data-media-ticket-link target="_blank" rel="noopener noreferrer" hidden>下载已校验副本</a>`;
    return `<a class="ghost-btn" href="${esc(base()+'/internal/media/assets/'+encodeURIComponent(id)+'/bytes')}" target="_blank" rel="noopener noreferrer">下载已校验副本</a>`;
  }
  function paint(data){
    if(!Array.isArray(data.items)||!Number.isFinite(data.total_bytes)||!Number.isFinite(data.total_assets))throw new Error('媒体清单响应不完整');
    nextBefore=data.next_before||null;
    find('[data-media-summary]').textContent=`${data.total_assets} 个登记对象 · 私有副本 ${bytes(data.total_bytes)} · 第 ${cursors.length} 页，当前 ${data.items.length} 个`;
    find('[data-media-reference]').textContent=data.reference_check==='incomplete'?'引用检查未完成，当前不能据此判断哪些素材可清理。':data.reference_check==='complete'?'已核对稿件、历史和任务引用。':'登记后可查看引用情况。';
    find('[data-media-items]').innerHTML=data.items.length?data.items.map(row=>`<details class="media-entry"><summary><span>${esc(labels[row.kind]||row.kind)} · ${esc(row.id.slice(0,8))}</span><small>${esc(bytes(row.size_bytes))} · ${esc((row.protection_reasons||[]).map(x=>labels[x]||x).join(' / ')||'未发现当前引用')}</small></summary><div class="media-entry-body"><p>SHA-256 <code>${esc(row.content_hash)}</code></p><p>来源：${row.provenance?.origin_verification==='operator_declared'?'操作者声明（未独立核实）':'服务端文件登记'}；模型来源未确认。</p><p>保护：${esc((row.holds||[]).map(h=>labels[h.reason]||h.reason).join(' / ')||'无人工保留')}。派生父对象：${esc((row.parents||[]).join('、')||'无')}</p><div class="row-actions">${downloadControl(row,data.short_download_available===true)}<button type="button" class="ghost-btn" data-media-lifecycle="${esc(row.id)}">核对状态与引用</button></div><div data-media-lifecycle-details hidden></div><form data-media-retain="${esc(row.id)}"><label>保留说明<input name="reason" required maxlength="1000" placeholder="例如：本期发布与旧版回看" /></label><div class="row-actions"><button class="ghost-btn" data-media-write>保留此素材</button><button type="button" class="ghost-btn" data-media-write data-media-release="${esc(row.id)}">解除我的人工保留</button></div></form></div></details>`).join(''):'<p class="media-empty">还没有登记素材。可从已保存稿件开始，原文件会继续保留。</p>';
    controls();
  }
  async function refresh(){
    previewSequence++;find('[data-media-preview-result]').textContent='';
    const token=++sequence;message('正在核对媒体与引用…');
    try{const cursor=cursors[cursors.length-1];const data=await api('/assets'+(cursor?'?before='+encodeURIComponent(cursor):''));if(token!==sequence||!panel.open)return false;paint(data);message('');return true}
    catch(error){if(token===sequence&&panel.open)message(error.message);return false}
  }
  async function preview(){
    if(busy)return;
    const token=++previewSequence;busy=true;controls();
    const output=find('[data-media-preview-result]');output.textContent='正在检查登记素材与引用…';
    try{
      const data=await api('/reference-preview');
      if(token!==previewSequence||!panel.open)return;
      if(data.cleanup_authorized!==false||!Array.isArray(data.items)||!Number.isInteger(data.protected)||!Number.isInteger(data.observed_unmatched))throw new Error('引用预览响应不完整');
      const unmatched=data.items.filter(row=>Array.isArray(row.protection_reasons)&&row.protection_reasons.length===0);
      if(unmatched.length!==data.observed_unmatched||data.protected+unmatched.length!==data.items.length)throw new Error('引用预览结果不一致');
      output.innerHTML=`<p>检查了 ${data.items.length} 个对象：${data.protected} 个存在已知引用或保留，${unmatched.length} 个未观察到引用。</p><p>此结果仅供核对，不能据此删除素材；生成和发布中的引用可能随后变化。</p>`+(unmatched.length?`<p>未观察到引用的对象（最多显示 20 项）：</p><ul>${unmatched.slice(0,20).map(row=>`<li>${esc(labels[row.kind]||row.kind)} · ${esc(row.id)} · ${esc(bytes(row.size_bytes))}</li>`).join('')}</ul>`:'');
    }catch(error){if(token===previewSequence&&panel.open)output.textContent=error.message}
    finally{busy=false;controls();if(token!==previewSequence&&panel.open)refresh()}
  }
  async function mutate(action,success){
    if(busy||!canWrite())return;
    busy=true;sequence++;controls();message('正在处理，原文件会继续保留…');
    try{const data=await action();const refreshed=await refresh();message(success(data)+(refreshed?'':' 清单尚未刷新，请稍后重试。'))}
    catch(error){message(error.message)}
    finally{busy=false;controls()}
  }
  async function prepareDownload(button){
    if(busy)return;
    const assetPath='/assets/'+encodeURIComponent(button.dataset.mediaTicket);
    const prefix='/internal/media'+assetPath+'/ticket-download/';
    const link=button.nextElementSibling;
    link.hidden=true;link.removeAttribute('href');
    busy=true;controls();message('正在申请短时下载链接…');
    try{
      const data=await api(assetPath+':download-ticket',{});
      if(typeof data.path!=='string'||!data.path.startsWith(prefix)||!/^[a-f0-9]{32}$/.test(data.path.slice(prefix.length))||
         !Number.isInteger(data.expires_in)||data.expires_in<1||data.expires_in>60)throw new Error('下载链接响应不完整');
      if(!panel.open||!button.isConnected)return;
      const href=base()+data.path;
      link.setAttribute('href',href);link.hidden=false;
      message(`下载链接已就绪，${data.expires_in} 秒内有效。`);
      setTimeout(()=>{if(link.getAttribute('href')===href){link.hidden=true;link.removeAttribute('href')}},data.expires_in*1000);
    }catch(error){message(error.message)}
    finally{busy=false;controls()}
  }
  async function inspectLifecycle(button){
    if(busy)return;
    const id=button.dataset.mediaLifecycle, token=sequence;
    const details=button.closest('.media-entry').querySelector('[data-media-lifecycle-details]');
    details.hidden=true;details.replaceChildren();
    busy=true;controls();message('正在核对素材状态与引用…');
    try{
      const data=await api('/assets/'+encodeURIComponent(id)+'/lifecycle');
      if(token!==sequence||!panel.open||!button.isConnected)return;
      if(data.id!==id||!Object.hasOwn(lifecycleLabels,data.lifecycle_state)||!Number.isSafeInteger(data.lifecycle_revision)||
         !Array.isArray(data.protection_reasons)||!['complete','incomplete'].includes(data.reference_check))throw new Error('素材状态响应不完整');
      const reasons=data.protection_reasons.map(reason=>labels[reason]||reason).join(' / ');
      const reference=data.reference_check==='incomplete'?'引用检查未完成。':reasons?`当前保护：${reasons}。`:'当前未观察到引用或保留。';
      const cleanup=data.cleanup_preview;
      let preview='';
      if(data.reference_check==='complete'&&cleanup){
        const expected=data.lifecycle_state==='active'?'quarantine':['quarantined','purging'].includes(data.lifecycle_state)?'purge':null;
        if(cleanup.operation!==expected||!expected||typeof cleanup.eligible!=='boolean'||!Array.isArray(cleanup.blocking_reasons)||
           cleanup.eligible!==(cleanup.blocking_reasons.length===0))throw new Error('清理预览响应不完整');
        const label=cleanup.operation==='quarantine'?'隔离预览':'永久清除预览';
        const status=cleanup.eligible?'当前检查通过，停机后须重新预览并核对文件。':
          '当前受阻 · '+cleanup.blocking_reasons.map(reason=>cleanupLabels[reason]||labels[reason]||reason).join(' / ');
        preview=`<p><strong>${label}</strong> · ${esc(status)}</p>`;
      }
      const grace=data.lifecycle_state==='quarantined'&&Number.isFinite(data.purge_available_at)
        ? `<p>清除宽限期截至 ${esc(new Date(data.purge_available_at*1000).toLocaleString('zh-CN'))}，之后仍需离线复核。</p>`:'';
      const restore=data.can_restore===true&&data.lifecycle_state==='quarantined'&&data.lifecycle_revision>0
        ? `<form data-media-restore="${esc(id)}" data-media-revision="${data.lifecycle_revision}"><label>恢复说明<input name="reason" required maxlength="1000" /></label><button class="ghost-btn" data-media-write>恢复私有副本</button></form>`:'';
      details.innerHTML=`<p><strong>${lifecycleLabels[data.lifecycle_state]}</strong>。${esc(reference)}</p>${preview}${grace}${restore}`;
      details.hidden=false;
      message(data.maintenance_busy===true?'媒体写入尚未完成，请稍后重新核对。':'');
    }catch(error){if(token===sequence&&panel.open)message(error.message)}
    finally{busy=false;controls()}
  }
  function mount(){
    if(panel){drafts();return}
    const grid=document.querySelector('#view-settings .settings-grid');if(!grid)return;
    panel=document.createElement('details');panel.id='mediaWorkspace';panel.className='workspace-fold media-workspace';
    panel.innerHTML='<summary><span>媒体与存储</span><small>素材登记、清理预览与恢复</small></summary><div class="media-workspace-body"><p>登记已保存稿件中的图片、视频和音频，保留可校验的私有副本。原文件、旧视频及导入音频继续保留。</p><div class="media-register"><label for="mediaDraftSelect">已保存稿件</label><select id="mediaDraftSelect" data-media-draft></select><button type="button" class="ghost-btn" data-media-write data-media-register>登记稿件素材</button><button type="button" class="ghost-btn" data-media-refresh>刷新清单</button><button type="button" class="ghost-btn" data-media-preview>查看引用概览</button></div><p data-media-status role="status" aria-live="polite"></p><div data-media-preview-result role="status" aria-live="polite"></div><p data-media-summary></p><p data-media-reference></p><div data-media-items></div><div class="row-actions"><button type="button" class="ghost-btn" data-media-prev>上一页</button><button type="button" class="ghost-btn" data-media-next>下一页</button></div></div>';
    grid.append(panel);drafts();
    panel.addEventListener('toggle',()=>{if(panel.open){drafts();if(!busy)refresh()}else{sequence++;previewSequence++}});
    panel.addEventListener('click',event=>{
      const ticket=event.target.closest('[data-media-ticket]');
      if(ticket){prepareDownload(ticket);return}
      const lifecycle=event.target.closest('[data-media-lifecycle]');
      if(lifecycle){inspectLifecycle(lifecycle);return}
      if(event.target.closest('[data-media-refresh]')){cursors=[null];nextBefore=null;controls();refresh();return}
      if(event.target.closest('[data-media-preview]')){preview();return}
      if(event.target.closest('[data-media-next]')&&nextBefore){cursors.push(nextBefore);nextBefore=null;controls();refresh();return}
      if(event.target.closest('[data-media-prev]')&&cursors.length>1){cursors.pop();nextBefore=null;controls();refresh();return}
      if(event.target.closest('[data-media-register]')){
        const id=find('[data-media-draft]').value;
        if(!id){message('请先选择已保存稿件');return}
        mutate(async()=>{
          await syncQueue;
          if(!serverStateLoaded||stateSyncConflict||workspaceStateMeta.pending||!serverStateRevision)throw new Error('请先完成稿件保存并解决同步问题，再登记素材');
          return api('/drafts/'+encodeURIComponent(id)+':register',{expected_revision:serverStateRevision});
        },data=>`已登记 ${data.registered.length} 个素材${data.errors.length?'；'+data.errors.length+' 项未完成：'+data.errors.map(x=>x.message).join('；'):'。原稿件和文件保持不变。'}`);
      }
      const release=event.target.closest('[data-media-release]');
      if(release)mutate(()=>api('/assets/'+encodeURIComponent(release.dataset.mediaRelease)+':release-retention',{}),()=> '已解除本人的人工保留；系统保护及其他人的保留继续生效。');
    });
    panel.addEventListener('submit',event=>{
      const restore=event.target.closest('[data-media-restore]');
      if(restore){
        event.preventDefault();
        mutate(()=>api('/assets/'+encodeURIComponent(restore.dataset.mediaRestore)+':restore',{
          expected_revision:Number(restore.dataset.mediaRevision),reason:restore.elements.reason.value,
        }),()=> '已恢复私有副本，可以重新申请下载链接。');
        return;
      }
      const form=event.target.closest('[data-media-retain]');if(!form)return;event.preventDefault();
      mutate(()=>api('/assets/'+encodeURIComponent(form.dataset.mediaRetain)+':retain',{reason:form.elements.reason.value}),()=> '已保存保留说明。');
    });
  }
  window.__workspaceRender.subscribe('settings','media-workspace',mount);
})();
