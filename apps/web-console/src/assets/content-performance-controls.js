(() => {
  let snapshot={targets:[],observations:[]};
  const base=()=>String(state.settings.apiBase||'http://127.0.0.1:8000').replace(/\/$/,'');
  const fields={views:'播放',likes:'点赞',comments:'评论',shares:'分享',saves:'收藏',followers_gained:'吸粉量',completion_pct:'完播率 %',bounce_2s_pct:'2 秒跳出率 %'};
  async function refresh(){
    try{
      const response=await fetch(base()+'/internal/content/performance');if(!response.ok)throw new Error('效果记录读取失败');snapshot=(await response.json()).data;
      const rows=[...new Map(snapshot.observations.map(row=>[[row.platform,row.account_id,row.post_id].join('|'),row]).reverse()).values()].sort((a,b)=>b.observed_at.localeCompare(a.observed_at));
      const value=(row,key)=>row.metrics[key]===undefined?'—':row.metrics[key]+(key.endsWith('_pct')?'%':'');
      document.querySelector('#contentPerformanceRows').innerHTML=rows.length?rows.map(row=>`<tr><td><b>${esc(row.title)}</b><small>${esc([row.audience,row.form].filter(v=>v&&v!=='未标注').join(' · ')||'受众与形式未标注')}</small></td><td>${esc(row.platform)}<small>${esc(row.account_name)}</small></td><td><b>${value(row,'views')}</b></td><td>${value(row,'likes')} / ${value(row,'comments')} / ${value(row,'saves')} / ${value(row,'shares')}</td><td>${value(row,'completion_pct')} / ${value(row,'bounce_2s_pct')}</td><td>${esc(new Date(row.observed_at).toLocaleString())}<small>${row.source==='official_visible_ui'?'官方页面可见数据':'人工登记平台数据'}</small></td></tr>`).join(''):'<tr><td colspan="6">暂无发布效果记录。未发布或未采集的数据不显示为零。</td></tr>';
    }catch(error){document.querySelector('#contentPerformanceNote').textContent=error.message}
  }
  function mount(){
    const grid=document.querySelector('#contentGrid');if(!grid||document.querySelector('#contentPerformancePanel'))return;
    const panel=document.createElement('details');panel.id='contentPerformancePanel';panel.className='panel';panel.open=true;panel.style.marginBottom='20px';
    panel.innerHTML='<summary class="panel-head" style="cursor:pointer"><h2>发布效果 · 实际数据</h2><span class="small-code">按账号与作品记录</span></summary><div class="panel-body"><p id="contentPerformanceNote" class="studio-note">显示最近 500 条数据中各作品的最新记录。对比时关注账号、发布时间和采集时点；未采集指标显示 —。</p><div class="row-actions" style="justify-content:flex-start;margin:12px 0"><button class="ghost-btn" id="recordContentPerformance">记录平台数据</button><button class="tiny-btn" id="refreshContentPerformance">刷新记录</button></div><div style="overflow:auto"><table style="min-width:760px;width:100%"><thead><tr><th>内容 / 受众</th><th>平台 / 账号</th><th>播放</th><th>赞 / 评 / 藏 / 转</th><th>完播 / 2 秒跳出</th><th>采集时间 / 来源</th></tr></thead><tbody id="contentPerformanceRows"></tbody></table></div></div>';
    grid.parentElement.insertBefore(panel,grid);
    panel.querySelector('#refreshContentPerformance').addEventListener('click',refresh);
    panel.querySelector('#recordContentPerformance').addEventListener('click',()=>{
      if(!snapshot.targets.length)return toast('先核实平台发布结果，再登记对应作品的数据');
      modalMode='content-performance';document.querySelector('#modalTitle').textContent='记录平台实际数据';
      document.querySelector('#modalBody').innerHTML=`<p class="studio-note">从对应账号的平台工作台读取。只填看到的指标，未提供的留空；这里不估算播放量或留存。</p><div class="field"><label>已核实作品</label><select id="performanceTarget">${snapshot.targets.map((t,i)=>`<option value="${i}">${esc(t.platform+' · '+t.account_name+' · '+t.title)}</option>`).join('')}</select></div><div class="field"><label>采集时间</label><input id="performanceObserved" type="datetime-local"></div><div class="field-row" style="flex-wrap:wrap">${Object.entries(fields).map(([key,label])=>`<div class="field"><label>${label}</label><input data-performance-field="${key}" type="number" min="0" ${key.endsWith('_pct')?'max="100" step="0.01"':'step="1"'} placeholder="未提供"></div>`).join('')}</div><div class="field"><label>来源说明</label><input id="performanceEvidence" maxlength="500" placeholder="例如：创作者工作台 · 内容管理"></div>`;
      const now=new Date();document.querySelector('#performanceObserved').value=new Date(now-now.getTimezoneOffset()*60000).toISOString().slice(0,16);
      document.querySelector('#confirmModal').textContent='追加效果记录';document.querySelector('#modalBackdrop').classList.add('open');
    });
    refresh();document.querySelector('[data-view="content"]')?.addEventListener('click',refresh);
  }
  document.addEventListener('click',async event=>{
    if(event.target.id!=='confirmModal'||modalMode!=='content-performance')return;
    event.preventDefault();event.stopImmediatePropagation();const button=event.target;button.disabled=true;
    try{
      const target=snapshot.targets[Number(document.querySelector('#performanceTarget').value)],metrics=Object.fromEntries([...document.querySelectorAll('[data-performance-field]')].filter(input=>input.value!=='').map(input=>[input.dataset.performanceField,Number(input.value)]));
      const observed_at=new Date(document.querySelector('#performanceObserved').value).toISOString();
      const response=await fetch(base()+'/internal/content/performance',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({...target,metrics,observed_at,evidence_note:document.querySelector('#performanceEvidence').value.trim()})});
      const payload=await response.json();if(!response.ok)throw new Error(payload.detail?.message||'记录失败');closeModal();await refresh();toast('效果记录已追加，历史记录保留');
    }catch(error){toast(error.message||'请检查指标和时间')}finally{button.disabled=false}
  },true);
  mount();document.addEventListener('DOMContentLoaded',mount);
})();
