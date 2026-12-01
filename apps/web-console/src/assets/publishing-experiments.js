/* Paired editorial tests with pre-registered scope and verified outcomes. */
(() => {
  const metrics={views:'播放',likes:'点赞',comments:'评论',shares:'分享',saves:'收藏',followers_gained:'吸粉量',completion_pct:'完播率',bounce_2s_pct:'2 秒跳出率'};
  const phases={planned:'已登记',concluded:'已归档',stopped:'已停止'};
  const states={draft_changed:'稿件修订已变化',receipt_missing:'等待符合计划的已核实回执',observation_missing:'等待同口径观测',metric_missing:'所选指标缺失'};
  const canRun=()=>!window.__consoleCan||window.__consoleCan('operation:run');
  const newKey=()=>crypto.randomUUID?.()||Array.from(crypto.getRandomValues(new Uint8Array(16)),b=>b.toString(16).padStart(2,'0')).join('');
  async function request(path='',body,key){
    const base=String(window.__workflowRuntimeConfig?.apiBase||state.settings.apiBase||'http://127.0.0.1:8000').replace(/\/$/,'');
    const options=body?{method:'POST',headers:{'Content-Type':'application/json','Idempotency-Key':key},body:JSON.stringify(body)}:{};
    const response=await fetch(`${base}/internal/content/publishing-experiments${path}`,options);
    const payload=await response.json();
    if(!response.ok)throw new Error(payload.detail?.message||'内容实验请求失败');
    return payload.data;
  }

  function mount(){
    const anchor=document.querySelector('#columnPerformancePanel');
    if(!anchor||document.querySelector('#publishingExperimentPanel'))return;
    const panel=document.createElement('details');
    panel.id='publishingExperimentPanel';panel.className='panel';panel.style.marginBottom='20px';
    panel.innerHTML=`<summary class="panel-head" style="cursor:pointer"><h2>内容效果实验</h2><span class="small-code">预登记 · 配对观察</span></summary>
      <div class="panel-body"><p class="studio-note">先登记只改变一个字段的成对稿件。各稿件按现有审批流程安排投递，报表使用同一账号和固定日期。</p>
        <div class="field"><label for="publishingExperimentPicker">已登记实验</label><select id="publishingExperimentPicker"></select></div>
        <button type="button" class="tiny-btn" data-pe-refresh>刷新实验</button><div data-pe-detail></div><p role="status" data-pe-status class="studio-note"></p>
        <details data-pe-editor hidden><summary>登记新实验</summary><form data-pe-create>
          <div class="field"><label for="peTitle">实验名称</label><input id="peTitle" name="title" maxlength="120" required></div>
          <div class="field"><label for="peHypothesis">假设</label><textarea id="peHypothesis" name="hypothesis" maxlength="1000" rows="2" required></textarea></div>
          <div class="field-row" style="flex-wrap:wrap">
            <div class="field"><label for="peAccount">实验账号</label><select id="peAccount" name="account_id" required></select></div>
            <div class="field"><label for="peFactor">唯一变化项</label><select id="peFactor" name="factor"><option value="opening">正文首段</option><option value="title">标题</option></select></div>
            <div class="field"><label for="peMetric">主要指标</label><select id="peMetric" name="metric">${Object.entries(metrics).map(([key,label])=>`<option value="${key}">${label}</option>`).join('')}</select></div>
          </div>
          <div class="field"><label for="peColumn">平台报表原指标列</label><input id="peColumn" name="source_column" maxlength="120" placeholder="按平台报表原样填写，例如 Views" required></div>
          <div class="field-row" style="flex-wrap:wrap">
            <div class="field"><label for="peStart">报表开始日期（UTC）</label><input id="peStart" name="report_start" type="date" required></div>
            <div class="field"><label for="peEnd">报表结束日期（UTC）</label><input id="peEnd" name="report_through" type="date" required></div>
          </div><div data-pe-pairs></div>
          <div class="row-actions" style="justify-content:flex-start"><button type="button" class="tiny-btn" data-pe-add>再加一对</button><button class="primary-btn" type="submit">登记实验</button></div>
        </form></details>
      </div>`;
    anchor.after(panel);
    const picker=panel.querySelector('#publishingExperimentPicker');
    const editor=panel.querySelector('[data-pe-editor]');
    const form=panel.querySelector('[data-pe-create]');
    const pairs=panel.querySelector('[data-pe-pairs]');
    const detail=panel.querySelector('[data-pe-detail]');
    const notice=panel.querySelector('[data-pe-status]');
    let plan, reads=0, lastCommand;

    function keyFor(path,body){
      const signature=JSON.stringify([path,body]);
      if(lastCommand?.signature!==signature)lastCommand={signature,key:newKey()};
      return lastCommand.key;
    }
    function draftOptions(){
      const candidates=state.contents.filter(row=>(row.matrixAccountId||row.accountId)===form.elements.account_id.value&&['draft','review','ready'].includes(row.status));
      for(const select of pairs.querySelectorAll('select')){
        const previous=select.value;
        select.replaceChildren(new Option('请选择稿件',''),...candidates.map(row=>new Option(`${row.title||row.id} · ${row.id}`,row.id)));
        if([...select.options].some(option=>option.value===previous))select.value=previous;
      }
    }
    function addPair(){
      if(pairs.childElementCount>=10)return;
      const row=document.createElement('fieldset');row.className='studio-section';row.style.minWidth='0';
      row.innerHTML='<legend>对照稿件</legend><div class="field-row" style="flex-wrap:wrap"><label class="field">A 组稿件<select data-pe-a required></select></label><label class="field">B 组稿件<select data-pe-b required></select></label></div><details><summary>从 A 稿准备 B 稿</summary><label class="field">替换后的标题或首段<textarea data-pe-replacement rows="2" maxlength="1000"></textarea></label><button type="button" class="tiny-btn" data-pe-copy>保存为 B 稿</button></details><button type="button" class="tiny-btn" data-pe-remove>移除此对</button>';
      pairs.append(row);draftOptions();
    }
    async function copyDraft(row){
      if(!canRun()||!serverStateLoaded||stateSyncConflict||backupImportInProgress)throw new Error('请先恢复工作区连接并确认保存状态');
      const source=state.contents.find(draft=>draft.id===row.querySelector('[data-pe-a]').value);
      const target=row.querySelector('[data-pe-b]');
      if(target.value)throw new Error('请先清空已有 B 稿选择');
      if(!source||source.platformPostId||Object.keys(source.deliveries||{}).length)throw new Error('请选择一份尚未投递的 A 稿');
      const platform=state.accounts.find(account=>account.id===form.elements.account_id.value)?.platform;
      const factor=form.elements.factor.value;
      const replacement=row.querySelector('[data-pe-replacement]').value.trim().replace(/\r\n/g,'\n');
      if(!replacement||replacement.includes('\n\n'))throw new Error('请填写新的标题或一段开头');
      const draft=structuredClone(source);
      const variant=draft.variants?.find(item=>item.platform===platform);
      if(!variant)throw new Error('A 稿缺少对应平台的文案');
      if(factor==='title'){
        if(!['抖音','小红书','YouTube'].includes(platform)||replacement.includes('\n')||replacement===variant.title?.trim())throw new Error('请选择有独立标题的平台并输入不同标题');
        variant.title=replacement;draft.title=replacement;
      }else{
        const body=String(variant.body||'').trim().replace(/\r\n/g,'\n'), split=body.indexOf('\n\n');
        const first=body.slice(0,split);
        if(split<=0||first===replacement)throw new Error('A 稿需有首段和后续正文，且新首段须不同');
        if(variant.thread?.length){
          if(!variant.thread[0].startsWith(first))throw new Error('A 稿首条 Thread 须与正文首段一致');
          variant.thread[0]=replacement+variant.thread[0].slice(first.length);
        }
        variant.body=replacement+body.slice(split);draft.body=variant.body;
      }
      for(const field of ['approval','editorialRevision','editorialHistory','deliveries','platformPostId','publishedAt','submittedAt','externalId','publishedUrl','publishNote','quality','factConsistencyReview','terminologyReview','contributionRecords','imageRequests'])delete draft[field];
      if(draft.generation)delete draft.generation.job_id;
      for(const item of draft.variants)delete item.terminology_review;
      draft.id='experiment-'+newKey();draft.status='review';draft.version='v1';draft.updated=new Date().toISOString();
      state.contents.unshift(draft);draftOptions();target.value=draft.id;
      if(!await syncState())throw new Error('B 稿已留在本窗口，后台尚未确认保存');
      row.querySelector('details').open=false;
      notice.textContent='B 稿已保存为待审核。';
    }
    function render(record){
      const result=record.result;
      const percent=record.metric.endsWith('_pct');
      const number=n=>n.toLocaleString('zh-CN',{maximumFractionDigits:4});
      const arm=item=>item?.status==='observed'?`${number(item.value)}${percent?'%':''} · 作品 ${item.post_id}`:states[item?.status]||'待观察';
      const summary=result?.median_difference==null?'配对结果待补齐':`配对差值中位数 ${number(result.median_difference)}${percent?' 个百分点':''}（B − A）`;
      detail.innerHTML=`<section class="studio-section" style="margin-top:12px"><h3>${esc(record.title)} · ${phases[record.status]}</h3><p>${esc(record.hypothesis)}</p>
        <p class="studio-note">${esc(record.platform)} · ${esc(metrics[record.metric])} · ${esc(record.source_column)} · ${esc(record.report_start)} 至 ${esc(record.report_through)}</p>
        <ol>${record.pairs.map((pair,index)=>`<li><strong>A · ${esc(pair.a.title)}</strong> ${esc(arm(result?.pairs[index]?.a))}<br><strong>B · ${esc(pair.b.title)}</strong> ${esc(arm(result?.pairs[index]?.b))}</li>`).join('')}</ol>
        ${record.status==='stopped'?'':`<p>已齐全 ${result?.complete_pairs||0} / ${record.pairs.length} 对。${esc(summary)}。</p><p class="studio-note">平台曝光和发布时间可能不同，差值用于描述性观察。</p>`}
        ${record.note?`<p>${esc(record.note)}</p>`:''}
        ${record.status==='planned'&&canRun()?`<form data-pe-finish><div class="field"><label for="peFinishNote">结束说明</label><input id="peFinishNote" name="note" required maxlength="1000"></div>
          <div class="row-actions" style="justify-content:flex-start"><button class="ghost-btn" type="submit" data-action="conclude" ${result?.ready?'':'disabled'}>保存观察结果</button><button class="ghost-btn" type="submit" data-action="stop">停止实验</button></div></form>`:''}</section>`;
    }
    async function show(){
      const read=++reads, id=picker.value;
      plan=null;detail.replaceChildren();
      if(!id){notice.textContent='请选择实验查看观察进度。';return}
      try{
        const record=await request('/'+encodeURIComponent(id));
        if(read!==reads)return;
        plan=record;render(record);notice.textContent='';
      }catch(error){if(read===reads)notice.textContent=error.message}
    }
    async function refresh(preferred=picker.value){
      const read=++reads;
      try{
        const data=await request();if(read!==reads)return;
        picker.replaceChildren(new Option('请选择实验',''),...data.experiments.map(row=>new Option(`${row.title} · ${phases[row.status]}`,row.id)));
        picker.value=data.experiments.some(row=>row.id===preferred)?preferred:data.experiments[0]?.id||'';
        await show();
      }catch(error){if(read===reads)notice.textContent=error.message}
    }
    panel.addEventListener('toggle',()=>{
      if(!panel.open)return;
      editor.hidden=!canRun();
      const account=form.elements.account_id, selected=account.value;
      account.replaceChildren(new Option('请选择账号',''),...state.accounts.map(row=>new Option(`${row.platform} · ${row.name||row.id}`,row.id)));
      if([...account.options].some(option=>option.value===selected))account.value=selected;
      draftOptions();refresh();
    });
    picker.addEventListener('change',show);
    panel.querySelector('[data-pe-refresh]').addEventListener('click',()=>refresh());
    form.elements.account_id.addEventListener('change',draftOptions);
    form.querySelector('[data-pe-add]').addEventListener('click',addPair);
    pairs.addEventListener('click',async event=>{
      if(event.target.closest('[data-pe-remove]')&&pairs.childElementCount>1)event.target.closest('fieldset').remove();
      const button=event.target.closest('[data-pe-copy]');
      if(!button)return;
      button.disabled=true;
      try{await copyDraft(button.closest('fieldset'))}catch(error){notice.textContent=error.message}finally{button.disabled=false}
    });
    form.addEventListener('submit',async event=>{
      event.preventDefault();if(!canRun()||!serverStateLoaded||stateSyncConflict||backupImportInProgress)return;
      const button=event.submitter;button.disabled=true;
      const body=Object.fromEntries(new FormData(form));
      body.pairs=[...pairs.children].map(row=>({a:row.querySelector('[data-pe-a]').value,b:row.querySelector('[data-pe-b]').value}));
      try{
        const record=await request('',body,keyFor('',body));lastCommand=null;editor.open=false;await refresh(record.id);
      }catch(error){notice.textContent=error.message}finally{button.disabled=false}
    });
    detail.addEventListener('submit',async event=>{
      event.preventDefault();if(!plan||!canRun())return;
      const button=event.submitter, id=plan.id;
      const path=`/${encodeURIComponent(id)}/${button.dataset.action}`;
      const body={note:event.target.elements.note.value,expected_version:plan.version};
      if(button.dataset.action==='conclude')body.evidence_hash=plan.result.evidence_hash;
      button.disabled=true;
      try{await request(path,body,keyFor(path,body));lastCommand=null;await refresh(id)}
      catch(error){notice.textContent=error.message}finally{button.disabled=false}
    });
    addPair();
  }
  mount();document.addEventListener('DOMContentLoaded',mount);
})();
