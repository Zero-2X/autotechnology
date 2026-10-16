(() => {
  const host=document.createElement('details');host.className='workspace-fold';host.id='productionBacklog';
  host.innerHTML=`<summary><span>批量创作</span><small>提供选题与资料，后台持续生成并保存草稿</small></summary><div class="panel-body"><p class="studio-note">每个选题独立成稿。可关闭页面，后台继续处理；完成后自动保存到内容库。视频先生成深度拍摄方案，导入真实录屏并导出后再发布。</p><div class="field"><label>创作账号</label><select data-backlog-account></select></div><div class="field"><label>选题（一行一个，最多 20 个）</label><textarea data-backlog-topics placeholder="例如：从输入到输出演示一次检索失败，再解释原因"></textarea></div><div class="field"><label>来源链接</label><input data-backlog-url type="url" placeholder="https://…"></div><div class="field"><label>本批选题的参考摘录、实测记录或原创提纲</label><textarea data-backlog-source rows="6"></textarea></div><div class="field"><label>资料使用依据</label><select data-backlog-rights><option value="own">自有资料与记录</option><option value="authorized">已获授权</option><option value="quotation">合理引用，保留来源</option></select></div><div class="row-actions"><button class="primary-btn" data-backlog-create>加入创作队列</button><button class="ghost-btn" data-backlog-reload>刷新查看后台草稿</button></div><p data-backlog-message></p></div>`;
  document.querySelector('#view-content .toolbar').after(host);
  function accounts(){const select=host.querySelector('select'),value=select.value;select.innerHTML=state.accounts.filter(a=>a.status!=='demo').map(a=>`<option value="${esc(a.id)}">${esc(a.platform+' · '+a.name)}</option>`).join('');if([...select.options].some(o=>o.value===value))select.value=value}
  host.addEventListener('toggle',()=>{if(host.open)accounts()});
  host.querySelector('[data-backlog-create]').onclick=async event=>{
    event.target.disabled=true;const message=host.querySelector('[data-backlog-message]');
    try{
      if(!save())throw new Error('请先完成后台数据加载');clearTimeout(window.__syncTimer);if(!await syncState())throw new Error('请先保存当前草稿');
      const base=String(state.settings.apiBase||'http://127.0.0.1:8000').replace(/\/$/,'');
      const response=await fetch(base+'/internal/content/production-backlog',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({topics:host.querySelector('[data-backlog-topics]').value.split('\n').map(t=>t.trim()).filter(Boolean),account_id:host.querySelector('[data-backlog-account]').value,command:{source_url:host.querySelector('[data-backlog-url]').value,source_text:host.querySelector('[data-backlog-source]').value,rights_basis:host.querySelector('[data-backlog-rights]').value,video_style:'screen_recording',content_form:'deep_demo',video_duration:180,narration_mode:'none',language:'zh-CN',audience_type:'general'}})});
      const data=await response.json();if(!response.ok)throw new Error(data.detail?.message||'无法创建任务');message.textContent=`已加入 ${data.data.jobs.length} 个选题，后台将持续处理；完成后刷新查看草稿。`;window.refreshStudioGenerationJobs?.();
    }catch(e){message.textContent=e.message}finally{event.target.disabled=false}
  };
  host.querySelector('[data-backlog-reload]').onclick=()=>location.reload();
})();
