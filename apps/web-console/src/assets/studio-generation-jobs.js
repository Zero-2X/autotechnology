(() => {
  const base=()=>String(state.settings.apiBase||'http://127.0.0.1:8000').replace(/\/$/,'');let waiting=false;
  async function request(path,options={}){
    const response=await fetch(base()+'/internal/content/studio/jobs'+path,options),payload=await response.json();
    if(!response.ok)throw new Error(payload.detail?.message||'无法读取生成任务');return payload.data;
  }
  const post=body=>({method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(body)});
  function sameCommand(a,b){
    const defaults={topic:'',language:'zh-CN',source_url:'',source_text:'',rights_basis:'',library_snapshot_id:'',source_region:'GLOBAL',source_use:'derivative',video_url:'',video_path:'',video_mime_type:'video/mp4',topic_brief_id:'',audience_type:'general',content_form:'scene',visual_style:'editorial',video_style:'motion_graphics',video_duration:45,narration_mode:'none',bilingual_subtitles:false};
    const clean=value=>({...Object.fromEntries(Object.entries(defaults).map(([key,fallback])=>[key,value[key]||fallback])),platforms:[...new Set(value.platforms||[])].sort()});
    return JSON.stringify(clean(a))===JSON.stringify(clean(b));
  }
  window.runStudioGenerationJob=async({command,account_id,pillar,onStatus})=>{
    if(waiting)throw new Error('当前窗口已有生成任务正在等待，请先查看该任务进度');waiting=true;
    try{
      let job;
      if(window.__resumeGenerationJob){
        const previous=await request('/'+encodeURIComponent(window.__resumeGenerationJob));
        if(previous.account_id===account_id&&previous.pillar===pillar&&sameCommand(previous.command,command))job=previous;
      }
      if(!job)job=await request('',post({command,account_id,pillar}));
      window.__resumeGenerationJob=job.id;
      if(['failed','interrupted'].includes(job.status))job=await request('/'+job.id+':resume',post({}));
      const started=Date.now();
      while(true){
        const done=job.batches.filter(b=>b.completed).length;
        onStatus?.(`${job.status==='queued'?'等待生成':job.status==='completed'?'生成完成':'正在生成'} · 已完成 ${done}/${job.batches.length} 批 · 本次等待 ${Math.floor((Date.now()-started)/1000)} 秒；关闭页面后任务保留`);
        if(job.status==='completed'){
          if(job.results?.length!==job.batches.length)throw new Error('生成结果不完整，任务记录已保留');return job;
        }
        if(['failed','interrupted'].includes(job.status))throw new Error(`${job.error?.message||'本批生成中断'} 已完成 ${done}/${job.batches.length} 批已保留，可继续未完成部分。`);
        await new Promise(resolve=>setTimeout(resolve,1800));job=await request('/'+job.id);
      }
    }finally{waiting=false;refresh()}
  };
  window.markStudioGenerationImported=async(jobId,contentId)=>{await request('/'+jobId+':imported',post({content_id:contentId}));refresh()};
  async function refresh(){
    const panel=document.querySelector('#studioGenerationRecovery');if(!panel)return;
    try{
      const data=await request(''),jobs=(data.jobs||[]).filter(j=>!j.imported_content_id);
      document.dispatchEvent(new CustomEvent('studio:jobs',{detail:jobs}));
      panel.hidden=!jobs.length;
      panel.querySelector('[data-generation-jobs]').innerHTML=jobs.map(job=>{
        const account=state.accounts.find(a=>a.id===job.account_id),done=job.batches.filter(b=>b.completed).length;
        const labels={queued:'等待生成',running:'正在生成',failed:'生成中断',interrupted:'进程已停止',completed:'可保存草稿'};
        const error=job.import_error||job.error;
        return `<div class="studio-section" style="margin:12px 0"><strong>${esc(job.command.topic)}</strong><p>${esc(account?account.platform+' · '+account.name:job.account_id)} · ${esc(job.import_error?'来源待处理':labels[job.status]||job.status)} · ${done}/${job.batches.length} 批</p>${error?.message?`<p class="studio-note">${esc(error.message)}</p>`:''}<button class="tiny-btn" data-generation-recover="${esc(job.id)}" ${!account||job.import_error?'disabled':''}>${job.status==='completed'?'保存已完成草稿':['running','queued'].includes(job.status)?'查看进度':'继续未完成部分'}</button></div>`;
      }).join('');
    }catch(error){panel.hidden=false;panel.querySelector('[data-generation-jobs]').textContent=error.message}
  }
  window.refreshStudioGenerationJobs=refresh;
  function mount(){
    const host=document.querySelector('#view-content');if(!host||document.querySelector('#studioGenerationRecovery'))return;
    const panel=document.createElement('section');panel.id='studioGenerationRecovery';panel.className='panel';panel.style.marginBottom='18px';panel.hidden=true;
    panel.innerHTML='<div class="panel-head"><div><h2>继续内容生成</h2><p>后台保留每批结果。恢复沿用原任务的写作偏好；修改选题、账号或制作参数会创建新任务。</p></div><button class="tiny-btn" data-generation-refresh>刷新进度</button></div><div class="panel-body" data-generation-jobs></div>';
    host.querySelector('.toolbar').after(panel);refresh();
    panel.addEventListener('click',async event=>{
      if(event.target.closest('[data-generation-refresh]'))return refresh();
      const button=event.target.closest('[data-generation-recover]');if(!button)return;button.disabled=true;
      try{
        const job=await request('/'+button.dataset.generationRecover);window.prefillStudioGeneration(job);
        document.querySelector('#confirmModal').click();
      }catch(error){toast(error.message)}finally{button.disabled=false}
    });
    document.addEventListener('click',event=>{if(event.target.closest('[data-view="content"],[data-go="content"]'))refresh()});
    setInterval(()=>{if(!document.hidden && document.querySelector('#view-content.active,#view-overview.active'))refresh()},7000);
  }
  mount();document.addEventListener('DOMContentLoaded',mount);
})();
