/* Draft cost ledger. Costs are recorded in their original currency. */
(() => {
  const categories={model:'模型',image:'配图',video:'视频',labor:'人工',other:'其他'};
  const amount=(value,currency)=>new Intl.NumberFormat('zh-CN',{style:'currency',currency}).format(value/100);
  const number=value=>value==null?'未记录':Number(value).toLocaleString('zh-CN');
  const canRecord=()=>!window.__consoleCan||window.__consoleCan('operation:run');
  const newKey=()=>crypto.randomUUID?.()||Array.from(crypto.getRandomValues(new Uint8Array(16)),byte=>byte.toString(16).padStart(2,'0')).join('');
  async function request(content,path='',body){
    const base=String(window.__workflowRuntimeConfig?.apiBase||state.settings.apiBase||'http://127.0.0.1:8000').replace(/\/$/,'');
    const options=body?{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(body)}:{};
    const response=await fetch(`${base}/internal/content/costs/${encodeURIComponent(content)}${path}`,options);
    const payload=await response.json();
    if(!response.ok)throw new Error(payload.detail?.message||'成本记录暂不可用');
    return payload.data;
  }

  function mount(){
    const grid=document.querySelector('#contentGrid');
    if(!grid||document.querySelector('#contentCostPanel'))return;
    const panel=document.createElement('details');
    panel.id='contentCostPanel';panel.className='panel';panel.style.marginBottom='20px';
    panel.innerHTML=`<summary class="panel-head" style="cursor:pointer"><h2>内容成本</h2><span class="small-code">费用与用量</span></summary>
      <div class="panel-body"><div class="field"><label for="costContent">稿件</label><select id="costContent"></select></div>
      <p data-cost-notice role="status" class="studio-note"></p><div data-cost-summary></div>
      <form data-cost-form hidden><h3>登记费用</h3><div class="field-row" style="flex-wrap:wrap">
      <div class="field"><label for="costCategory">费用类型</label><select name="category" id="costCategory">${Object.entries(categories).map(([key,label])=>`<option value="${key}">${label}</option>`).join('')}</select></div>
      <div class="field"><label for="costAmount">金额</label><input name="amount" id="costAmount" type="text" inputmode="decimal" maxlength="12" placeholder="选填，最多两位小数"></div>
      <div class="field"><label for="costCurrency">币种</label><select name="currency" id="costCurrency"><option value="CNY">人民币</option><option value="USD">美元</option></select></div>
      <div class="field" data-labor-field hidden><label for="costLabor">人工分钟</label><input name="labor" id="costLabor" type="number" min="0" max="100000" step="1"></div></div>
      <div class="field"><label for="costNote">来源说明</label><input name="note" id="costNote" required maxlength="500" placeholder="账单或工时记录的简要说明"></div><button class="ghost-btn" type="submit">保存费用</button></form>
      <div data-cost-entries></div></div>`;
    grid.after(panel);
    const picker=panel.querySelector('#costContent');
    const form=panel.querySelector('[data-cost-form]');
    const notice=panel.querySelector('[data-cost-notice]');
    const summary=panel.querySelector('[data-cost-summary]');
    const entries=panel.querySelector('[data-cost-entries]');
    let lastRequest, readRevision=0;

    function render(data){
      const totals=Object.entries(data.amounts_minor).map(([currency,value])=>amount(value,currency));
      const model=data.model;
      summary.innerHTML=`<p><strong>已登记费用</strong> ${esc(totals.join(' · ')||'未记录')}<br><strong>人工分钟</strong> ${number(data.labor_minutes)}</p>
        <p class="studio-note"><strong>模型用量</strong> ${model.attempts==null?'未记录':`${number(model.attempts)} 次尝试 · ${number(model.failed)} 次失败 · ${number(model.pending)} 次待确认 · ${number(model.missing_usage)} 次缺用量`}
        <br>已报告 Token ${number(model.input_tokens)} 输入 / ${number(model.output_tokens)} 输出。费用按账单单独登记。</p>`;
      entries.innerHTML=data.entries.length?`<h3>最近费用记录</h3><ul>${data.entries.map(row=>`<li>
        <strong>${esc(categories[row.category]||row.category)}</strong> ${row.amount_minor==null?'':esc(amount(row.amount_minor,row.currency))}
        ${row.labor_minutes==null?'':`${number(row.labor_minutes)} 分钟`} · ${esc(row.note)}
        <small>${esc(new Date(row.created_at).toLocaleString())}</small>
        ${row.voided_at?`<small>已撤销 · ${esc(row.void_reason)}</small>`:canRecord()?`<button type="button" class="tiny-btn" data-cost-void="${esc(row.id)}">撤销</button>`:''}</li>`).join('')}</ul>`:'';
    }

    async function load(){
      const revision=++readRevision, id=picker.value;
      summary.textContent='';entries.textContent='';form.hidden=true;
      if(!id){notice.textContent='请选择已保存稿件。';return}
      notice.textContent='正在读取费用记录…';
      try{
        const data=await request(id);
        if(revision!==readRevision)return;
        notice.textContent='';render(data);form.hidden=!canRecord();
      }catch(error){if(revision===readRevision)notice.textContent=error.message}
    }
    function refreshOptions(){
      const selected=picker.value;
      picker.replaceChildren(new Option('请选择稿件',''),...state.contents.map(row=>new Option(row.title||row.id,row.id)));
      picker.value=Array.from(picker.options).some(option=>option.value===selected)?selected:'';
      load();
    }
    panel.addEventListener('toggle',()=>{if(panel.open)refreshOptions()});
    picker.addEventListener('change',()=>{form.reset();lastRequest=null;form.querySelector('[data-labor-field]').hidden=true;load()});
    form.elements.category.addEventListener('change',()=>{form.querySelector('[data-labor-field]').hidden=form.elements.category.value!=='labor'});
    form.addEventListener('submit',async event=>{
      event.preventDefault();
      const id=picker.value;
      if(!id||!canRecord())return;
      const button=form.querySelector('button');
      try{
        const amountText=form.elements.amount.value.trim();
        if(amountText&&!/^\d{1,9}(?:\.\d{1,2})?$/.test(amountText))throw new Error('金额最多保留两位小数');
        const [major,minor='']=amountText.split('.');
        const category=form.elements.category.value;
        const labor=form.elements.labor.value;
        const fields={category,currency:amountText?form.elements.currency.value:null,
          amount_minor:amountText?Number(major)*100+Number(minor.padEnd(2,'0')):null,
          labor_minutes:category==='labor'&&labor!==''?Number(labor):null,note:form.elements.note.value.trim()};
        const signature=JSON.stringify([id,fields]);
        if(lastRequest?.signature!==signature)lastRequest={signature,id:newKey()};
        button.disabled=true;
        await request(id,'',{id:lastRequest.id,...fields});
        if(picker.value===id){lastRequest=null;form.elements.amount.value='';form.elements.labor.value='';form.elements.note.value='';await load();toast('费用已保存')}
      }catch(error){if(picker.value===id)notice.textContent=error.message}finally{button.disabled=false}
    });
    entries.addEventListener('click',async event=>{
      const button=event.target.closest('[data-cost-void]');
      const id=picker.value;
      if(!button||!id||!canRecord())return;
      const reason=window.prompt('填写撤销理由。撤销记录会保留在账本中。');
      if(!reason?.trim())return;
      button.disabled=true;
      try{await request(id,`/${encodeURIComponent(button.dataset.costVoid)}:void`,{reason:reason.trim()});if(picker.value===id)await load()}
      catch(error){if(picker.value===id)notice.textContent=error.message}finally{button.disabled=false}
    });
  }
  mount();document.addEventListener('DOMContentLoaded',mount);
})();
