(() => {
  let snapshot={targets:[],observations:[]};
  const base=()=>String(window.__workflowRuntimeConfig?.apiBase||state.settings.apiBase||'http://127.0.0.1:8000').replace(/\/$/,'');
  const canRecord=()=>!window.__consoleCan||window.__consoleCan('operation:run');
  const fields={views:'播放',likes:'点赞',comments:'评论',shares:'分享',saves:'收藏',followers_gained:'吸粉量',completion_pct:'完播率 %',bounce_2s_pct:'2 秒跳出率 %'};
  const csvHeaders=['content_id','platform','account_id','post_id','observed_at',...Object.keys(fields)];
  const sources={official_visible_ui:'官方页面可见数据',manual_platform_record:'人工登记平台数据',operator_csv_import:'CSV 导入',operator_douyin_xlsx:'抖音 XLSX 导入'};
  const publicationSource=row=>row.publication_evidence?.source==='browser_receipt'?'浏览器核实回执':'已有核实记录';
  const reportWindow=row=>{
    switch(row.report_window?.kind){
      case 'lifetime':return '累计数据';
      case 'date_range':return `${row.report_window.start} 至 ${row.report_window.end}`;
      case 'platform_export_snapshot':return '平台导出快照';
      default:return '';
    }
  };
  async function refresh(){
    try{
      const response=await fetch(base()+'/internal/content/performance');if(!response.ok)throw new Error('效果记录读取失败');snapshot=(await response.json()).data;
      const rows=[...new Map(snapshot.observations.map(row=>[JSON.stringify([row.platform,row.account_id,row.post_id,reportWindow(row)]),row]).reverse()).values()].sort((a,b)=>b.observed_at.localeCompare(a.observed_at));
      const value=(row,key)=>row.metrics[key]===undefined?'—':row.metrics[key]+(key.endsWith('_pct')?'%':'');
      document.querySelector('#contentPerformanceRows').innerHTML=rows.length?rows.map(row=>`<tr><td><b>${esc(row.title)}</b><small>${esc([row.audience,row.form].filter(v=>v&&v!=='未标注').join(' · ')||'受众与形式未标注')}</small></td><td>${esc(row.platform)}<small>${esc(row.account_name)}</small>${row.publication_evidence?`<small>${publicationSource(row)}</small>`:''}</td><td><b>${value(row,'views')}</b></td><td>${value(row,'likes')} / ${value(row,'comments')} / ${value(row,'saves')} / ${value(row,'shares')}</td><td>${value(row,'completion_pct')} / ${value(row,'bounce_2s_pct')}</td><td>${esc(new Date(row.observed_at).toLocaleString())}<small>${esc(sources[row.source]||'来源待核对')}</small>${reportWindow(row)?`<small>${esc(reportWindow(row))}</small>`:''}${row.import_evidence?`<small>${esc(row.evidence_note)} · ${esc(row.import_evidence.sha256.slice(0,12))}</small>`:''}</td></tr>`).join(''):'<tr><td colspan="6">暂无发布效果记录。未发布或未采集的数据不显示为零。</td></tr>';
    }catch(error){document.querySelector('#contentPerformanceNote').textContent=error.message}
  }
  function renderExportFields(panel, columns){
    const accounts=[...new Map(snapshot.targets.map(t=>[JSON.stringify([t.platform,t.account_id]),t])).values()];
    const options=columns.map(column=>`<option value="${esc(column)}">${esc(column)}</option>`).join('');
    panel.innerHTML=`<p class="studio-note">选择导出时登录的账号。文件须按作品汇总，每个作品一行。移除合计行，并按原报表口径对应指标。曝光量、平均观看百分比和完播率含义不同。</p>
      <div class="field"><label for="performanceExportAccount">导出账号</label><select id="performanceExportAccount"><option value="">请选择</option>${accounts.map(t=>`<option data-platform="${esc(t.platform)}" value="${esc(t.account_id)}">${esc(t.platform+' · '+t.account_name)}</option>`).join('')}</select></div>
      <div class="field"><label for="performanceExportObserved">采集时间（本机时区）</label><input id="performanceExportObserved" type="datetime-local"></div>
      <div class="field"><label for="performanceExportWindow">报表范围</label><select id="performanceExportWindow"><option value="">请选择</option><option value="lifetime">累计数据</option><option value="date_range">指定日期范围</option></select></div>
      <div id="performanceExportDates" hidden><div class="field"><label for="performanceExportStart">报表起始日期</label><input id="performanceExportStart" type="date"></div><div class="field"><label for="performanceExportEnd">报表结束日期</label><input id="performanceExportEnd" type="date"></div></div>
      <div class="field-row" style="flex-wrap:wrap">${Object.entries({post_id:'作品 ID',...fields}).map(([key,label])=>`<div class="field"><label for="performance-column-${key}">${esc(label)}</label><select id="performance-column-${key}" data-export-column="${key}"><option value="">${key==='post_id'?'请选择作品 ID 列':'不导入此指标'}</option>${options}</select></div>`).join('')}</div>`;
    panel.querySelector('#performanceExportWindow').addEventListener('change',event=>{
      panel.querySelector('#performanceExportDates').hidden=event.target.value!=='date_range';
    });
  }
  function renderDouyinRows(panel, rows){
    const targets=snapshot.targets.filter(t=>t.platform==='抖音');
    panel.innerHTML=`<p class="studio-note">抖音报表没有作品 ID。请在原账号核对作品名称和发布时间，再选择同一作品。每次导入一条作品记录。</p>
      <div class="field"><label for="performanceDouyinRow">报表作品行</label><select id="performanceDouyinRow"><option value="">请选择</option>${rows.map(row=>`<option value="${row.line}">${esc(`${row.published_at} · ${row.title}`)}</option>`).join('')}</select></div>
      <div class="field"><label for="performanceDouyinTarget">已核实抖音作品</label><select id="performanceDouyinTarget"><option value="">请选择</option>${targets.map(t=>`<option value="${esc(t.post_id)}" data-account-id="${esc(t.account_id)}" data-content-id="${esc(t.content_id)}">${esc([t.account_name,t.title,t.post_id].join(' · '))}</option>`).join('')}</select></div>
      <div class="field"><label for="performanceDouyinObserved">采集时间（本机时区）</label><input id="performanceDouyinObserved" type="datetime-local"></div>`;
  }
  function mount(){
    const grid=document.querySelector('#contentGrid');if(!grid||document.querySelector('#contentPerformancePanel'))return;
    const panel=document.createElement('details');panel.id='contentPerformancePanel';panel.className='panel';panel.open=true;panel.style.marginBottom='20px';
    panel.innerHTML='<summary class="panel-head" style="cursor:pointer"><h2>发布效果 · 实际数据</h2><span class="small-code">按账号与作品记录</span></summary><div class="panel-body"><p id="contentPerformanceNote" class="studio-note">显示最近 500 条数据中各作品的最新记录。对比时关注账号、发布时间和采集时点；未采集指标显示 —。</p><div class="row-actions" style="justify-content:flex-start;margin:12px 0"><button class="ghost-btn" id="recordContentPerformance">记录平台数据</button><button class="ghost-btn" id="importContentPerformance">导入 CSV</button><button class="tiny-btn" id="refreshContentPerformance">刷新记录</button></div><div style="overflow:auto"><table style="min-width:760px;width:100%"><thead><tr><th>内容 / 受众</th><th>平台 / 账号</th><th>播放</th><th>赞 / 评 / 藏 / 转</th><th>完播 / 2 秒跳出</th><th>采集时间 / 来源</th></tr></thead><tbody id="contentPerformanceRows"></tbody></table></div></div>';
    panel.querySelector('#importContentPerformance').textContent='导入 CSV / XLSX';
    grid.parentElement.insertBefore(panel,grid);
    panel.querySelector('#refreshContentPerformance').addEventListener('click',refresh);
    panel.querySelector('#recordContentPerformance').addEventListener('click',()=>{
      if(!canRecord())return toast('当前身份只能查看效果数据');
      if(!snapshot.targets.length)return toast('先核实平台发布结果，再登记对应作品的数据');
      modalMode='content-performance';document.querySelector('#modalTitle').textContent='记录平台实际数据';
      document.querySelector('#modalBody').innerHTML=`<p class="studio-note">从对应账号的平台工作台读取。只填看到的指标，未提供的留空；这里不估算播放量或留存。</p><div class="field"><label>已核实作品</label><select id="performanceTarget">${snapshot.targets.map((t,i)=>`<option value="${i}">${esc([t.platform,t.account_name,t.title,publicationSource(t)].join(' · '))}</option>`).join('')}</select></div><div class="field"><label>采集时间</label><input id="performanceObserved" type="datetime-local"></div><div class="field-row" style="flex-wrap:wrap">${Object.entries(fields).map(([key,label])=>`<div class="field"><label>${label}</label><input data-performance-field="${key}" type="number" min="0" ${key.endsWith('_pct')?'max="100" step="0.01"':'step="1"'} placeholder="未提供"></div>`).join('')}</div><div class="field"><label>来源说明</label><input id="performanceEvidence" maxlength="500" placeholder="例如：创作者工作台 · 内容管理"></div>`;
      const now=new Date();document.querySelector('#performanceObserved').value=new Date(now-now.getTimezoneOffset()*60000).toISOString().slice(0,16);
      document.querySelector('#confirmModal').textContent='追加效果记录';document.querySelector('#modalBackdrop').classList.add('open');
    });
    panel.querySelector('#importContentPerformance').addEventListener('click',()=>{
      if(!canRecord())return toast('当前身份只能查看效果数据');
      if(!snapshot.targets.length)return toast('先核实平台发布结果，再导入对应作品的数据');
      modalMode='performance-import';document.querySelector('#modalTitle').textContent='导入平台效果报表';
      const template='data:text/csv;charset=utf-8,'+encodeURIComponent(csvHeaders.join(',')+'\n');
      const body=document.querySelector('#modalBody');
      body.innerHTML=`<div class="field"><label for="performanceImportFormat">文件格式</label><select id="performanceImportFormat"><option value="template">工作台模板</option><option value="export">平台导出 CSV（按列对应）</option></select></div><div id="performanceTemplateHelp"><p class="studio-note">模板采集时间须包含时区，例如 2026-11-10T09:00:00+08:00。未提供的指标留空。</p><a class="ghost-btn" href="${esc(template)}" download="performance-template.csv">下载 CSV 模板</a><details><summary>查看已核实作品的四项标识</summary><ul>${snapshot.targets.map(target=>`<li>${esc(target.title||target.content_id)} <code>${esc([target.content_id,target.platform,target.account_id,target.post_id].join(', '))}</code> <small>${publicationSource(target)}</small></li>`).join('')}</ul></details></div><div class="field"><label for="performanceImportFile">CSV 文件</label><input id="performanceImportFile" type="file" accept=".csv,text/csv"></div><div class="field"><label for="performanceImportEvidence">导出来源说明</label><input id="performanceImportEvidence" maxlength="500" placeholder="例如：创作者工作台导出，按作品记录"></div><div id="performanceExportFields"></div><p data-performance-import-error role="alert"></p>`;
      const formatPicker=body.querySelector('#performanceImportFormat');
      if(snapshot.targets.some(t=>t.platform==='抖音'))formatPicker.add(new Option('抖音创作者中心 XLSX','douyin'));
      const resetColumns=()=>{
        const format=formatPicker.value;
        body.querySelector('#performanceTemplateHelp').hidden=format!=='template';
        body.querySelector('#performanceImportFile').accept=format==='douyin'?'.xlsx':'.csv,text/csv';
        body.querySelector('label[for="performanceImportFile"]').textContent=format==='douyin'?'XLSX 文件':'CSV 文件';
        body.querySelector('#performanceExportFields').replaceChildren();
        body.querySelector('[data-performance-import-error]').textContent='';
        document.querySelector('#confirmModal').textContent={export:'读取报表表头',douyin:'读取报表作品'}[format]||'导入效果记录';
      };
      formatPicker.addEventListener('change',()=>{
        body.querySelector('#performanceImportFile').value='';
        resetColumns();
      });
      body.querySelector('#performanceImportFile').addEventListener('change',resetColumns);
      document.querySelector('#confirmModal').textContent='导入效果记录';document.querySelector('#modalBackdrop').classList.add('open');
    });
    refresh();document.querySelector('[data-view="content"]')?.addEventListener('click',refresh);
  }
  document.addEventListener('click',async event=>{
    if(event.target.id!=='confirmModal'||!['content-performance','performance-import'].includes(modalMode))return;
    event.preventDefault();event.stopImmediatePropagation();const button=event.target;button.disabled=true;
    const importing=modalMode==='performance-import';
    try{
      if(importing){
        const error=document.querySelector('[data-performance-import-error]');error.textContent='';
        const picker=document.querySelector('#performanceImportFile');
        const file=picker.files[0];
        const format=document.querySelector('#performanceImportFormat');
        const exportFields=document.querySelector('#performanceExportFields');
        const evidence_note=document.querySelector('#performanceImportEvidence').value.trim();
        if(!file||!file.size||file.size>512*1024)throw new Error('请选择不超过 512 KB 的报表文件');
        const bytes=await file.arrayBuffer();
        if(!picker.isConnected||picker.files[0]!==file)return;
        const mode=format.value;
        const preview=mode!=='template'&&!exportFields.childElementCount;
        const command=preview?{preview:true}:{evidence_note};
        if(mode==='douyin'){
          let binary='';
          for(const byte of new Uint8Array(bytes))binary+=String.fromCharCode(byte);
          command.xlsx_base64=btoa(binary);
        }else{
          try{command.csv_text=new TextDecoder('utf-8',{fatal:true,ignoreBOM:true}).decode(bytes)}catch{throw new Error('请将文件保存为 UTF-8 CSV')}
        }
        if(!preview&&!evidence_note)throw new Error('请填写导出来源说明');
        if(mode==='douyin'&&!preview){
          const line=Number(exportFields.querySelector('#performanceDouyinRow').value);
          const target=exportFields.querySelector('#performanceDouyinTarget').selectedOptions[0];
          const captured=exportFields.querySelector('#performanceDouyinObserved').value;
          if(!line||!target.value||!captured)throw new Error('请选择报表行、已核实作品及采集时间');
          Object.assign(command,{line,post_id:target.value,account_id:target.dataset.accountId,content_id:target.dataset.contentId,observed_at:new Date(captured).toISOString()});
        }
        if(mode==='export'&&!preview){
          const account=exportFields.querySelector('#performanceExportAccount').selectedOptions[0];
          const captured=exportFields.querySelector('#performanceExportObserved').value;
          const kind=exportFields.querySelector('#performanceExportWindow').value;
          const columns=Object.fromEntries([...exportFields.querySelectorAll('[data-export-column]')].filter(select=>select.value).map(select=>[select.dataset.exportColumn,select.value]));
          if(!account.value||!captured||!kind||!columns.post_id||Object.keys(columns).length<2)throw new Error('请选择账号、采集时间、报表范围、作品 ID 列及至少一个指标列');
          const report_window=kind==='lifetime'?{kind}:{kind,start:exportFields.querySelector('#performanceExportStart').value,end:exportFields.querySelector('#performanceExportEnd').value};
          command.export={platform:account.dataset.platform,account_id:account.value,observed_at:new Date(captured).toISOString(),columns,report_window};
        }
        const response=await fetch(base()+'/internal/content/performance:import',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(command)});
        const payload=await response.json();if(!response.ok)throw new Error(payload.detail?.message||'导入失败');
        if(preview){
          if(exportFields.isConnected&&format.value===mode&&picker.files[0]===file){
            if(mode==='douyin')renderDouyinRows(exportFields,payload.data.rows);
            else renderExportFields(exportFields,payload.data.columns);
            button.textContent='导入效果记录';
          }
          return;
        }
        closeModal();await refresh();toast(`已新增 ${payload.data.inserted} 条效果记录，${payload.data.replayed} 条已有记录`);
        return;
      }
      const target=snapshot.targets[Number(document.querySelector('#performanceTarget').value)],metrics=Object.fromEntries([...document.querySelectorAll('[data-performance-field]')].filter(input=>input.value!=='').map(input=>[input.dataset.performanceField,Number(input.value)]));
      const observed_at=new Date(document.querySelector('#performanceObserved').value).toISOString();
      const response=await fetch(base()+'/internal/content/performance',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({...target,metrics,observed_at,evidence_note:document.querySelector('#performanceEvidence').value.trim()})});
      const payload=await response.json();if(!response.ok)throw new Error(payload.detail?.message||'记录失败');closeModal();await refresh();toast('效果记录已追加，历史记录保留');
    }catch(error){const output=importing&&document.querySelector('[data-performance-import-error]');if(output)output.textContent=error.message;else toast(error.message||'请检查指标和时间')}finally{button.disabled=false}
  },true);
  mount();document.addEventListener('DOMContentLoaded',mount);
})();
