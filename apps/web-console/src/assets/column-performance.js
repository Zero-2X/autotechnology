/* Read-only comparison of verified posts grouped by editorial column. */
(() => {
  const metrics={views:'播放',likes:'点赞',comments:'评论',shares:'分享',saves:'收藏',followers_gained:'吸粉量',completion_pct:'完播率',bounce_2s_pct:'2 秒跳出率'};
  const sources={operator_csv_import:'平台 CSV',operator_douyin_xlsx:'抖音 XLSX'};
  const reportLabel=group=>{
    const scope=group.kind==='date_range'?`${group.start} 至 ${group.end}`:group.kind==='lifetime'?'累计数据':'平台导出快照';
    return `${sources[group.source]} · ${scope} · ${group.source_column}`;
  };
  const dateTime=stamp=>stamp.slice(0,16).replace('T',' ');

  function mount(){
    const anchor=document.querySelector('#contentCostPanel');
    if(!anchor||document.querySelector('#columnPerformancePanel'))return;
    const panel=document.createElement('details');
    panel.id='columnPerformancePanel';panel.className='panel';panel.style.marginBottom='20px';
    panel.innerHTML=`<summary class="panel-head" style="cursor:pointer"><h2>栏目效果比较</h2><span class="small-code">同账号 · 同口径</span></summary>
      <div class="panel-body"><p class="studio-note">按「加入系列」的栏目归属统计已核实作品。采集日期按 UTC 计算，报表口径在结果中单独显示。</p>
      <form data-column-filters><div class="field-row" style="flex-wrap:wrap">
        <div class="field"><label for="columnPerformanceAccount">比较账号</label><select id="columnPerformanceAccount" name="account_id" required></select></div>
        <div class="field"><label for="columnPerformanceFrom">采集开始日期</label><input type="date" id="columnPerformanceFrom" name="from_date" required></div>
        <div class="field"><label for="columnPerformanceThrough">采集结束日期</label><input type="date" id="columnPerformanceThrough" name="through_date" required></div>
        <div class="field"><label for="columnPerformanceMetric">效果指标</label><select id="columnPerformanceMetric" name="metric">${Object.entries(metrics).map(([key,label])=>`<option value="${key}">${label}</option>`).join('')}</select></div>
      </div><button class="ghost-btn" type="submit">比较栏目</button></form>
      <p data-column-status role="status" class="studio-note"></p><p data-column-coverage class="studio-note" hidden></p>
      <div class="field" data-column-scope-field hidden><label for="columnPerformanceScope">统计口径</label><select id="columnPerformanceScope"></select></div>
      <div data-column-results></div></div>`;
    anchor.after(panel);
    const form=panel.querySelector('[data-column-filters]');
    const account=form.elements.account_id;
    const notice=panel.querySelector('[data-column-status]');
    const coverage=panel.querySelector('[data-column-coverage]');
    const scope=panel.querySelector('#columnPerformanceScope');
    const scopeField=panel.querySelector('[data-column-scope-field]');
    const result=panel.querySelector('[data-column-results]');
    const button=form.querySelector('button');
    let revision=0, comparison=null;
    const now=Date.now();
    form.elements.from_date.value=new Date(now-29*86400000).toISOString().slice(0,10);
    form.elements.through_date.value=new Date(now).toISOString().slice(0,10);

    function renderGroup(){
      const group=comparison?.cohorts[Number(scope.value)];
      if(!group)return;
      const percent=comparison.metric.endsWith('_pct');
      const value=number=>number==null?'—':number.toLocaleString('zh-CN',{maximumFractionDigits:4})+(percent?'%':'');
      const rows=comparison.columns.map(column=>{
        const stats=group.columns[column.id];
        return `<tr><th scope="row">${esc(column.name)}${column.status==='archived'?'<small>已归档</small>':''}</th>
          <td>${column.verified_posts}</td><td>${stats?.observed_posts||0}</td><td>${stats?.metric_posts||0}</td>
          <td>${value(stats?.median)}</td>${percent?'':`<td>${value(stats?.total)}</td>`}</tr>`;
      }).join('');
      const note=group.kind==='date_range'?'各栏目使用相同的报表日期。':'累计及导出快照受作品发布先后和采集时点影响。';
      result.innerHTML=`<p class="studio-note">样本采集于 ${esc(dateTime(group.first_observed_at))} 至 ${esc(dateTime(group.last_observed_at))} UTC。${note}</p>
        <div style="overflow:auto" tabindex="0" role="region" aria-label="栏目效果数据表"><table style="min-width:610px;width:100%">
        <thead><tr><th scope="col">栏目</th><th scope="col">已核实作品（全量）</th><th scope="col">同口径观测</th><th scope="col">指标样本</th>
        <th scope="col">${metrics[comparison.metric]}中位数</th>${percent?'':'<th scope="col">观测合计</th>'}</tr></thead><tbody>${rows}</tbody></table></div>`;
    }

    function clear(){
      revision++;comparison=null;scopeField.hidden=true;coverage.hidden=true;result.replaceChildren();button.disabled=false;
    }
    panel.addEventListener('toggle',()=>{
      if(!panel.open)return;
      const selected=account.value;
      account.replaceChildren(new Option('请选择平台账号',''),...state.accounts.map(row=>new Option(`${row.platform} · ${row.name||row.id}`,row.id)));
      if([...account.options].some(option=>option.value===selected))account.value=selected;
    });
    form.addEventListener('change',()=>{clear();notice.textContent='请选择「比较栏目」更新结果。'});
    scope.addEventListener('change',renderGroup);
    form.addEventListener('submit',async event=>{
      event.preventDefault();clear();
      if(!serverStateLoaded){notice.textContent='请先等待工作区载入。';return}
      const request=revision;
      const query=new URLSearchParams(new FormData(form));
      const base=String(window.__workflowRuntimeConfig?.apiBase||state.settings.apiBase||'http://127.0.0.1:8000').replace(/\/$/,'');
      notice.textContent='正在读取已核实作品的观测…';button.disabled=true;
      try{
        const response=await fetch(`${base}/internal/content/studio/editorial/performance?${query}`);
        const payload=await response.json();
        if(request!==revision)return;
        if(!response.ok)throw new Error(payload.detail?.message||'请检查账号和采集日期');
        comparison=payload.data;
        const gaps=comparison.excluded;
        coverage.textContent=`未归属作品 ${gaps.unassigned_posts} · 跨栏目冲突 ${gaps.ambiguous_posts} · 有记录缺可比口径 ${gaps.missing_scope_posts} · 无法匹配回执的观测 ${gaps.unmatched_observations} 条`;
        coverage.hidden=false;
        notice.textContent=comparison.cohorts.length?'':'所选账号、日期和指标暂无可比观测。';
        if(!comparison.cohorts.length)return;
        scope.replaceChildren(...comparison.cohorts.map((group,index)=>new Option(reportLabel(group),String(index))));
        scopeField.hidden=false;renderGroup();
      }catch(error){if(request===revision)notice.textContent=error.message||'效果记录暂不可用'}
      finally{if(request===revision)button.disabled=false}
    });
  }
  mount();document.addEventListener('DOMContentLoaded',mount);
})();
