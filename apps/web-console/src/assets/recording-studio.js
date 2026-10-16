(() => {
  const base=()=>String(state.settings.apiBase||'http://127.0.0.1:8000').replace(/\/$/,'');
  async function request(path,options={}){const r=await fetch(base()+'/internal/content/studio/'+path,options),p=await r.json();if(!r.ok)throw new Error(p.detail?.message||'实录制作失败');return p.data}
  const post=data=>({method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(data)});
  async function persist(){if(!save())throw new Error('草稿未保存');clearTimeout(window.__syncTimer);if(!await syncState())throw new Error('后台同步失败，请先保存草稿')}
  function drawScenes(host,scenes){
    host.querySelector('[data-cut-scenes]').innerHTML=scenes.map((s,i)=>`<section class="recording-scene"><b>镜头 ${i+1}</b><div class="field-row">${[['start','开始（秒）',0],['end','结束（秒）',10],['zoom','放大倍率',1],['focus_x','横向焦点（0–1）',.5],['focus_y','纵向焦点（0–1）',.5]].map(([k,label,fallback])=>`<div class="field"><label>${label}</label><input type="number" step="0.1" data-cut="${k}" value="${esc(s[k]??fallback)}"></div>`).join('')}</div><div class="field"><label>章节标题</label><input data-cut="chapter" maxlength="30" value="${esc(s.chapter||'')}"></div><div class="field"><label>观察与分析字幕</label><textarea data-cut="caption" maxlength="80">${esc(s.caption||'')}</textarea></div><button class="tiny-btn" data-cut-remove="${i}">移除镜头</button></section>`).join('');
  }
  function readScenes(host){return [...host.querySelectorAll('.recording-scene')].map(row=>Object.fromEntries([...row.querySelectorAll('[data-cut]')].map(input=>[input.dataset.cut,input.type==='number'?Number(input.value):input.value])))}
  window.mountRecordingEditors=item=>{
    document.querySelectorAll('[data-production-variant]').forEach(panel=>{
      const index=Number(panel.dataset.productionVariant),variant=item.variants[index];
      if(!['抖音','YouTube','TikTok'].includes(variant.platform))return;
      const host=document.createElement('section');host.className='studio-section';
      const plan=variant.recordingPlan||[];
      host.innerHTML=`<h3>实录演示 · 无声精剪</h3><p class="studio-note">建议用 1080p 或 4K 录制，放大应用字体、隐藏通知。成片保留真实操作，采用深色留白、章节标识与独立字幕区；特写由焦点与倍率控制，不自动伪造操作。最长 5 分钟。</p><div class="recording-upload"><label class="ghost-btn">选择录屏文件<input data-recording-file type="file" accept="video/mp4,video/quicktime,.mp4,.mov" hidden></label><span data-recording-filename>尚未选择文件</span></div><button class="tiny-btn" data-recording-upload>导入实录（最多 500 MB）</button><p data-recording-meta>${variant.recording?esc(variant.recording.width+'×'+variant.recording.height+' · '+Math.round(variant.recording.duration_seconds)+' 秒'): '待导入真实录屏'}</p><div class="field"><label>成片画幅</label><select data-cut-orientation><option value="landscape">横屏 16:9 · 适合完整界面演示</option><option value="vertical">竖屏 9:16 · 适合手机录屏与局部特写</option></select></div><div data-cut-scenes></div><button class="ghost-btn" data-cut-add>＋ 添加镜头</button><div class="row-actions"><button class="primary-btn" data-recording-render>导出实录 MP4</button><button class="ghost-btn" data-recording-recover ${variant.recordingJob?'':'disabled'}>恢复导出结果</button></div><p data-recording-status></p>`;
      drawScenes(host,plan);panel.prepend(host);
      host.querySelector('[data-cut-add]').onclick=()=>{const rows=readScenes(host),start=rows.at(-1)?.end||0;drawScenes(host,[...rows,{start,end:start+10,caption:'',chapter:'',zoom:1,focus_x:.5,focus_y:.5}])};
      host.addEventListener('click',event=>{const remove=event.target.closest('[data-cut-remove]');if(remove){const rows=readScenes(host);rows.splice(Number(remove.dataset.cutRemove),1);drawScenes(host,rows)}});
      const status=host.querySelector('[data-recording-status]');
      host.querySelector('[data-recording-file]').onchange=event=>host.querySelector('[data-recording-filename]').textContent=event.target.files[0]?.name||'尚未选择文件';
      if(variant.production_mode==='screen_recording'){
        panel.querySelectorAll('[data-plan-motion],[data-plan-video],[data-import-narration],[data-narration-status]').forEach(el=>el.hidden=true);
        panel.querySelector('[data-narration-file]')?.closest('.field')?.setAttribute('hidden','');
        panel.querySelector('[data-use-narration]')?.closest('label')?.setAttribute('hidden','');
      }
      host.querySelector('[data-recording-upload]').onclick=async event=>{
        if(['submitted','published'].includes(item.status))return toast('请新建草稿再导入新素材');
        const file=host.querySelector('input').files[0];if(!file||file.size>500000000)return toast('请选择小于 500 MB 的 MP4/MOV');
        event.target.disabled=true;status.textContent='正在上传实录…';
        try{
          variant.recording=await request('recordings',{method:'POST',headers:{'Content-Type':'application/octet-stream'},body:file});
          host.querySelector('[data-recording-meta]').textContent=`${variant.recording.width}×${variant.recording.height} · ${Math.round(variant.recording.duration_seconds)} 秒`;
          if(!readScenes(host).length){let cursor=0;const shots=variant.storyboard||[];variant.recordingPlan=shots.map((s,i)=>{const start=cursor;cursor+=s.duration_seconds||10;return {start,end:cursor,chapter:i===0?'问题与输入':'',caption:s.subtitle||s.on_screen||'请填写观察和分析',zoom:1,focus_x:.5,focus_y:.5}});drawScenes(host,variant.recordingPlan)}
          await persist();status.textContent='素材已保存。请逐段核对源时间与字幕，勿将待拍计划当作已发生的观察。';
        }catch(e){status.textContent=e.message}finally{event.target.disabled=false}
      };
      async function follow(job){
        while(['queued','running'].includes(job.status)){status.textContent='后台导出中，关闭页面后可恢复结果…';await new Promise(r=>setTimeout(r,2500));job=await request('recording-renders/'+job.id)}
        if(job.status!=='completed')throw new Error('导出中断，原素材和任务已保留；点击恢复导出结果重试。');
        const result=job.results[0].variants[0].video;
        if(variant.video?.video_path!==result.output_path){
          if(variant.video?.video_path)(variant.production_history??=[]).push({video:structuredClone(variant.video),narration:variant.narration});
          variant.video={video_path:result.output_path,mime_type:'video/mp4',assembly:result};
          variant.production_mode='screen_recording';delete item.approval;if(item.status==='ready')item.status='review';await persist();
        }
        panel.querySelector('[data-video-result]').innerHTML=`<video controls preload="metadata" style="width:100%;max-height:600px" src="${esc(base()+result.preview_url)}"></video><p>实录剪辑 · ${Math.round(result.duration_seconds)} 秒 · 无音轨</p><a href="${esc(base()+result.preview_url)}" download>下载 MP4</a>`;
        status.textContent='MP4 已保存，请检查文字清晰度、裁切区域和字幕事实。';
      }
      host.querySelector('[data-recording-render]').onclick=async event=>{
        if(['submitted','published'].includes(item.status))return toast('请新建草稿再制作新版本');
        event.target.disabled=true;
        try{const scenes=readScenes(host);variant.recordingPlan=scenes;await persist();
          const job=await request('recording-renders',post({recording_id:variant.recording?.recording_id,scenes,orientation:host.querySelector('[data-cut-orientation]').value}));
          variant.recordingJob=job.id;await persist();host.querySelector('[data-recording-recover]').disabled=false;await follow(job);
        }catch(e){status.textContent=e.message}finally{event.target.disabled=false}
      };
      host.querySelector('[data-recording-recover]').onclick=async event=>{event.target.disabled=true;try{let job=await request('recording-renders/'+variant.recordingJob);if(['failed','interrupted'].includes(job.status))job=await request('recording-renders/'+job.id+':resume',post({}));await follow(job)}catch(e){status.textContent=e.message}finally{event.target.disabled=false}};
    });
  };
})();
