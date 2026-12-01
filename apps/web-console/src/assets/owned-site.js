/* First-party editorial catalog and deployable bilingual site packages. */
(() => {
  const can=permission=>!window.__consoleCan||window.__consoleCan(permission);
  const newKey=()=>crypto.randomUUID?.()||Array.from(crypto.getRandomValues(new Uint8Array(16)),byte=>byte.toString(16).padStart(2,'0')).join('');
  async function request(path='',body,key){
    const base=String(window.__workflowRuntimeConfig?.apiBase||state.settings.apiBase||'http://127.0.0.1:8000').replace(/\/$/,'');
    const options=body?{method:'POST',headers:{'Content-Type':'application/json',...(key?{'Idempotency-Key':key}:{})},body:JSON.stringify(body)}:{};
    const response=await fetch(`${base}/internal/content/owned-site${path}`,options);
    if(response.ok&&path==='/export')return response.blob();
    const payload=await response.json();
    if(!response.ok)throw new Error(payload.detail?.message||'站点目录请求失败');
    return payload.data;
  }

  function mount(){
    const anchor=document.querySelector('#publishingExperimentPanel');
    if(!anchor||document.querySelector('#ownedSitePanel'))return;
    const panel=document.createElement('details');panel.id='ownedSitePanel';panel.className='panel';panel.style.marginBottom='20px';
    panel.innerHTML=`<summary class="panel-head" style="cursor:pointer"><h2>自有双语站</h2><span class="small-code">文章与订阅</span></summary>
      <div class="panel-body"><p class="studio-note">审核人员收录成对的中英文稿件，运营人员导出包含文章和 RSS/Atom 的完整站点包。</p>
      <button class="tiny-btn" type="button" data-site-refresh>刷新站点目录</button><p role="status" data-site-status class="studio-note"></p><div data-site-entries></div>
      <details data-site-review hidden><summary>审批站点文章</summary><form data-site-approve>
        <div class="field-row" style="flex-wrap:wrap"><div class="field"><label for="siteSlug">文章地址标识</label><input id="siteSlug" name="slug" pattern="[a-z0-9]+(-[a-z0-9]+)*" maxlength="80" placeholder="例如 rag-evaluation" required></div>
        <div class="field"><label for="siteAuthor">公开署名</label><input id="siteAuthor" name="author" maxlength="120" required></div></div>
        <div class="field"><label for="siteZh">中文审核稿</label><select id="siteZh" name="zh-CN" required></select></div>
        <div class="field"><label for="siteEn">英文审核稿</label><select id="siteEn" name="en-US" required></select></div>
        <div class="field"><label for="siteReviewNote">收录审核说明</label><textarea id="siteReviewNote" name="note" maxlength="1000" required rows="2"></textarea></div>
        <p><label><input type="checkbox" name="public_text_reviewed" required> 我已核对两篇文章可公开全文及其中的敏感内容</label></p>
        <div class="row-actions" style="justify-content:flex-start"><button type="submit" class="primary-btn">批准收录</button><button class="tiny-btn" type="button" data-site-clear>清空表单</button></div>
      </form></details>
      <form data-site-export hidden><div class="field"><label for="siteOrigin">站点访问地址</label><input id="siteOrigin" name="origin" type="url" maxlength="512" placeholder="https://notes.example.com" required></div>
        <button class="ghost-btn" type="submit">下载完整站点 ZIP</button><p class="studio-note">本机预览可填 HTTP 回环地址。部署时以新站点目录替换旧目录。</p></form></div>`;
    anchor.after(panel);
    const review=panel.querySelector('[data-site-review]'), form=panel.querySelector('[data-site-approve]');
    const exportForm=panel.querySelector('[data-site-export]'), notice=panel.querySelector('[data-site-status]');
    const list=panel.querySelector('[data-site-entries]');
    let entries=[], editing=null, pending;

    function idempotency(path,body){
      const signature=JSON.stringify([path,body]);
      if(pending?.signature!==signature)pending={signature,key:newKey()};
      return pending.key;
    }
    function choices(){
      for(const locale of ['zh-CN','en-US']){
        const select=form.elements[locale], previous=select.value;
        const options=state.contents.flatMap(draft=>['ready','submitted','published'].includes(draft.status)&&draft.approval
          ?(draft.variants||[]).filter(variant=>variant.locale===locale&&draft.approval.platforms?.includes(variant.platform))
            .map(variant=>new Option(`${variant.title||draft.title} · ${variant.platform}`,JSON.stringify({content_id:draft.id,platform:variant.platform}))) :[]);
        select.replaceChildren(new Option('请选择已审核稿件',''),...options);
        if([...select.options].some(option=>option.value===previous))select.value=previous;
      }
    }
    async function refresh(){
      try{
        entries=(await request()).articles;
        list.innerHTML=entries.length?`<ul>${entries.map(row=>`<li><strong>${esc(row.slug)}</strong> · v${row.version} · ${row.status==='approved'?'已收录':'已撤下'}
          <br>${esc(row.selections['zh-CN'].title)} / ${esc(row.selections['en-US'].title)}
          ${can('approval:review')?`<button type="button" class="tiny-btn" data-site-edit="${esc(row.slug)}">重新审批</button>${row.status==='approved'?`<button type="button" class="tiny-btn" data-site-withdraw="${esc(row.slug)}">撤下</button>`:''}`:''}</li>`).join('')}</ul>`:'<p>暂无收录文章。</p>';
        return true;
      }catch(error){notice.textContent=error.message;return false}
    }
    panel.addEventListener('toggle',()=>{if(panel.open){review.hidden=!can('approval:review');exportForm.hidden=!can('operation:run');choices();refresh()}});
    panel.querySelector('[data-site-refresh]').addEventListener('click',()=>{choices();refresh()});
    panel.querySelector('[data-site-clear]').addEventListener('click',()=>{editing=null;form.reset();form.elements.slug.readOnly=false});
    list.addEventListener('click',async event=>{
      const button=event.target.closest('[data-site-edit],[data-site-withdraw]');
      if(!button||!can('approval:review'))return;
      const row=entries.find(item=>item.slug===(button.dataset.siteEdit||button.dataset.siteWithdraw));
      if(!row)return;
      if(button.dataset.siteEdit){
        editing=row;form.reset();form.elements.slug.value=row.slug;form.elements.slug.readOnly=true;form.elements.author.value=row.author;
        choices();for(const locale of ['zh-CN','en-US']){const {content_id,platform}=row.selections[locale];form.elements[locale].value=JSON.stringify({content_id,platform})}
        review.open=true;return;
      }
      const note=window.prompt('填写撤下理由，重新导出后更新部署。');
      if(!note?.trim())return;
      const path=`/${encodeURIComponent(row.slug)}/withdraw`, body={expected_version:row.version,note:note.trim()};
      button.disabled=true;
      try{await request(path,body,idempotency(path,body));pending=null;if(await refresh())notice.textContent='已撤下，请重新导出站点包。'}
      catch(error){notice.textContent=error.message}finally{button.disabled=false}
    });
    form.addEventListener('submit',async event=>{
      event.preventDefault();if(!can('approval:review'))return;
      const button=event.submitter;
      const path=`/${encodeURIComponent(form.elements.slug.value)}/approve`;
      const body={expected_version:editing?.version||0,author:form.elements.author.value,note:form.elements.note.value,
        public_text_reviewed:form.elements.public_text_reviewed.checked,
        selections:Object.fromEntries(['zh-CN','en-US'].map(locale=>[locale,JSON.parse(form.elements[locale].value)]))};
      button.disabled=true;
      try{await request(path,body,idempotency(path,body));pending=null;editing=null;form.reset();form.elements.slug.readOnly=false;review.open=false;
        if(await refresh())notice.textContent='中英文文章已批准收录。'}
      catch(error){notice.textContent=error.message}finally{button.disabled=false}
    });
    exportForm.addEventListener('submit',async event=>{
      event.preventDefault();if(!can('operation:run'))return;
      const button=event.submitter;button.disabled=true;notice.textContent='正在复核授权并生成站点包…';
      try{
        const file=await request('/export',{origin:exportForm.elements.origin.value.trim()});
        const url=URL.createObjectURL(file), link=document.createElement('a');link.href=url;link.download='knowledge-site.zip';
        link.click();setTimeout(()=>URL.revokeObjectURL(url),1000);notice.textContent='站点包已生成，可从浏览器下载列表查看。';
      }catch(error){notice.textContent=error.message}finally{button.disabled=false}
    });
  }
  mount();document.addEventListener('DOMContentLoaded',mount);
})();
