(() => {
  'use strict';
  const $=(selector,root=document)=>root.querySelector(selector);
  const esc=value=>String(value??'').replace(/[&<>"']/g,char=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[char]));
  const can=permission=>!window.__consoleCan||window.__consoleCan(permission);
  const key=()=>crypto.randomUUID?.()||Array.from(crypto.getRandomValues(new Uint8Array(16)),byte=>byte.toString(16).padStart(2,'0')).join('');
  const base=()=>String(window.__workflowRuntimeConfig?.apiBase||(typeof state!=='undefined'?state.settings?.apiBase:'http://127.0.0.1:8000')).replace(/\/$/,'');
  let versions=[],busy=false;

  async function request(path,options={}){
    const response=await fetch(base()+path,{...options,headers:{...(options.body?{'Content-Type':'application/json'}:{}),...(options.headers||{})}});
    let payload={};try{payload=await response.json()}catch{throw new Error('术语服务返回无效响应')}
    if(!response.ok)throw new Error(payload?.detail?.message||payload?.detail?.code||'术语操作失败');
    return payload.data;
  }
  function post(body){return {method:'POST',headers:{'Idempotency-Key':key()},body:JSON.stringify(body)}}
  function status(message,tone=''){
    const node=$('[data-terminology-status]');if(!node)return;
    node.textContent=message;node.className=`terminology-workbench-status ${tone}`.trim();
  }
  function selectedLocale(){return $('[data-terminology-locale]')?.value||'zh-CN'}
  function showVersions(){
    const locale=selectedLocale(),items=versions.filter(item=>item.locale===locale);
    const list=$('[data-terminology-versions]');if(!list)return;
    list.innerHTML=items.length?items.map(item=>`<article class="terminology-version"><strong>${esc(item.locale)} · v${esc(item.version_no)}${item.version_no===items[0].version_no?' · 当前':''}</strong><small>${esc(item.entries?.length||0)} 个优选术语 · ${esc(item.locked_product_names?.length||0)} 个产品名</small><small>版本 ${esc(item.id)} · hash ${esc(item.content_hash)}</small><div class="terminology-version-terms">${(item.entries||[]).map(entry=>`<span>${esc(entry.source)} → ${esc(entry.target)}</span>`).join('')}${(item.locked_product_names||[]).length?`<span>锁定产品名：${(item.locked_product_names||[]).map(esc).join('、')}</span>`:''}</div></article>`).join(''):'<p class="terminology-workbench-status">当前语言还没有术语版本。</p>';
    const select=$('[data-terminology-check-version]');if(select){select.innerHTML=items.map(item=>`<option value="${esc(item.id)}">v${esc(item.version_no)} · ${esc(item.id.slice(0,8))}</option>`).join('');select.disabled=!items.length}
  }
  async function refresh(){
    const locale=selectedLocale();status('正在读取术语版本…');
    try{versions=await request(`/internal/terminology/glossaries?locale=${encodeURIComponent(locale)}&limit=50`);showVersions();status(`${versions.length} 个 ${locale} 版本 · 版本只追加，不可覆盖`,'success')}
    catch(error){showVersions();status(error.message,'error')}
  }
  function mount(){
    const grid=$('#view-settings .settings-grid');if(!grid||$('#terminologyWorkbench'))return;
    const card=document.createElement('section');card.className='terminology-workbench';card.id='terminologyWorkbench';
    card.innerHTML=`<header class="terminology-workbench-head"><div><h2>术语与翻译记忆</h2><p>为中英文平台固定优选译法，并按来源文本的 SHA-256 精确匹配已批准翻译。建议和规则检查仅供人工审阅，不会自动改写或批准草稿。</p></div><div class="terminology-workbench-controls"><label class="sr-only" for="terminologyLocale">目标语言</label><select id="terminologyLocale" data-terminology-locale><option>zh-CN</option><option>en-US</option></select><button type="button" class="ghost-btn" data-terminology-refresh>刷新</button></div></header><p class="terminology-workbench-status" data-terminology-status role="status" aria-live="polite"></p><div class="terminology-workbench-grid">
      <section class="terminology-workbench-card"><h3>现有术语版本</h3><p>按目标语言查看最近版本。生成时固定使用当前版本并记录其 ID 与内容 hash。</p><div class="terminology-version-list" data-terminology-versions></div></section>
      <section class="terminology-workbench-card"><h3>创建术语版本</h3><p>每行一组 source → target；提交后创建新版本，历史版本不可编辑。创建需要审核权限。</p><form data-terminology-create-glossary><div class="field"><label>优选术语</label><textarea name="entries" rows="5" maxlength="12000" placeholder="retrieval-augmented generation => 检索增强生成&#10;latency => 延迟"></textarea></div><div class="field"><label>锁定产品名（每行一个）</label><textarea name="locked_product_names" rows="2" maxlength="3000" placeholder="Acme Pro"></textarea></div><div class="terminology-workbench-actions"><button class="primary-btn" type="submit">创建新版本</button></div></form></section>
      <section class="terminology-workbench-card"><h3>录入已批准翻译</h3><p>同一 source 文本只有完全一致时才会命中。录入需要审核权限。</p><form data-terminology-create-memory><div class="field"><label>来源文本</label><textarea name="source_text" rows="2" maxlength="10000" required></textarea></div><div class="field"><label>已批准目标文本</label><textarea name="target_text" rows="2" maxlength="10000" required></textarea></div><div class="terminology-workbench-actions"><button class="primary-btn" type="submit">保存已批准翻译</button></div></form></section>
      <section class="terminology-workbench-card"><h3>查找精确匹配建议</h3><p>仅返回当前租户、语言和 source hash 都一致的已批准记录。</p><form data-terminology-suggest><div class="field"><label>来源文本</label><textarea name="source_text" rows="2" maxlength="10000" required></textarea></div><div class="terminology-workbench-actions"><button class="ghost-btn" type="submit">查找建议</button></div></form><pre class="terminology-result" data-terminology-suggestions hidden></pre></section>
      <section class="terminology-workbench-card"><h3>检查一段译文</h3><p>检查数字、代码、URL、产品名与当前版本术语，不会自动修正文字。</p><form data-terminology-check><div class="field"><label>术语版本</label><select data-terminology-check-version required></select></div><div class="field"><label>来源文本</label><textarea name="source_text" rows="2" maxlength="10000" required></textarea></div><div class="field"><label>目标文本</label><textarea name="target_text" rows="2" maxlength="10000" required></textarea></div><div class="terminology-workbench-actions"><button class="ghost-btn" type="submit">运行规则检查</button></div></form><pre class="terminology-result" data-terminology-check-result hidden></pre></section>
    </div>`;
    grid.appendChild(card);
    card.addEventListener('change',event=>{if(event.target.matches('[data-terminology-locale]'))refresh()});
    card.addEventListener('click',event=>{if(event.target.closest('[data-terminology-refresh]'))refresh()});
    card.addEventListener('submit',async event=>{
      const form=event.target;if(!form.matches('form[data-terminology-create-glossary],form[data-terminology-create-memory],form[data-terminology-suggest],form[data-terminology-check]'))return;
      event.preventDefault();if(busy)return;busy=true;const button=form.querySelector('[type=submit]');if(button)button.disabled=true;
      try{
        if(form.matches('[data-terminology-create-glossary]')){
          const values=new FormData(form),entries=String(values.get('entries')||'').split(/\r?\n/).map(line=>line.trim()).filter(Boolean).map(line=>{const match=line.split(/\s*(?:=>|\|)\s*/);if(match.length!==2||!match[0]||!match[1])throw new Error('术语请按“source => target”逐行填写');return {source:match[0],target:match[1]}}),locked=String(values.get('locked_product_names')||'').split(/[\r\n,，]/).map(item=>item.trim()).filter(Boolean);
          if(!can('approval:review'))throw new Error('当前身份没有创建术语版本的权限');
          const saved=await request('/internal/terminology/glossaries',post({locale:selectedLocale(),entries,locked_product_names:locked}));status(`已创建 ${saved.locale} v${saved.version_no} · ${saved.content_hash}`,'success');form.reset();await refresh();
        }else if(form.matches('[data-terminology-create-memory]')){
          if(!can('approval:review'))throw new Error('当前身份没有录入已批准翻译的权限');const values=new FormData(form);
          const saved=await request('/internal/terminology/memory',post({locale:selectedLocale(),source_text:String(values.get('source_text')).trim(),target_text:String(values.get('target_text')).trim()}));status(`已保存批准记录 ${saved.id} · ${selectedLocale()}`,'success');form.reset();
        }else if(form.matches('[data-terminology-suggest]')){
          const values=new FormData(form),items=await request('/internal/terminology/memory:suggest',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({locale:selectedLocale(),source_text:String(values.get('source_text')).trim()})});const out=$('[data-terminology-suggestions]',card);out.hidden=false;out.textContent=items.length?JSON.stringify(items.map(({id,target_text,source_hash})=>({id,target_text,source_hash})),null,2):'没有完全匹配的已批准翻译。';status(`${items.length} 条精确匹配建议`,'success');
        }else{
          const values=new FormData(form),issues=await request('/internal/terminology/check',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({glossary_version_id:$('[data-terminology-check-version]',form).value,source_text:String(values.get('source_text')).trim(),target_text:String(values.get('target_text')).trim()})});const out=$('[data-terminology-check-result]',card);out.hidden=false;out.textContent=issues.length?JSON.stringify(issues,null,2):'未发现数字、代码、URL、产品名或优选术语问题。';status(`${issues.length} 项规则检查 finding · 仍需人工核对事实与语义`,'success');
        }
      }catch(error){status(error.message,'error')}
      finally{busy=false;if(button)button.disabled=false}
    });
    refresh();
  }
  if(document.readyState==='loading')document.addEventListener('DOMContentLoaded',mount);else mount();
})();
