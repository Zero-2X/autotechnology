/* A distribution task belongs to exactly one account and one platform. */
function createMatrixTasks(snapshot, sourceId, accountIds) {
  const source = snapshot.contents.find(row => row.id === sourceId);
  if (!source) throw new Error('请选择内容');
  const rootId = source.sourceContentId || source.id;
  const selected = [...new Set(accountIds)].map(id => {
    const account = snapshot.accounts.find(row => row.id === id && row.status !== 'demo');
    if (!account) throw new Error('所选账号不存在');
    const variant = source.variants?.find(row => row.platform === account.platform);
    if (!variant) throw new Error(`${account.platform} 缺少对应文案，请先生成平台变体`);
    return {account, variant};
  });
  if (!selected.length) throw new Error('至少选择一个账号');
  return selected.map(({account, variant}) => {
    const existing = snapshot.contents.find(row => (row.sourceContentId || row.id) === rootId && row.matrixAccountId === account.id);
    if (existing) return existing;
    const task = JSON.parse(JSON.stringify(source));
    if(task.generation?.job_id){task.generation.source_job_id=task.generation.job_id;delete task.generation.job_id}
    for (const key of ['deliveries','approval','publishedAt','submittedAt','platformPostId','scheduledAt']) delete task[key];
    Object.assign(task, {id:`${rootId}--${account.id}`, sourceContentId:rootId, matrixAccountId:account.id,
      accountId:account.id, account:account.name, variants:[JSON.parse(JSON.stringify(variant))],
      title:variant.title || source.title, body:variant.body || source.body, hashtags:variant.hashtags || [],
      status:'review', updated:'刚刚', version:1});
    task.mediaAssets=(task.mediaAssets || []).filter(asset=>!asset.platform || asset.platform===account.platform);
    task.imageRequests=(task.imageRequests || []).filter(asset=>!asset.platform || asset.platform===account.platform);
    snapshot.contents.unshift(task);
    return task;
  });
}
window.createMatrixTasks = createMatrixTasks;
(() => {
  const filterAccounts=()=>{
    const platform=document.querySelector('#matrixPlatformFilter')?.value||'';
    const query=(document.querySelector('#matrixAccountSearch')?.value||'').trim().toLowerCase();
    let shown=0;
    document.querySelectorAll('[data-matrix-account]').forEach(card=>{
      const account=state.accounts.find(row=>row.id===card.dataset.matrixAccount);
      const visible=account&&(account.status!=='demo'||platform==='演示平台')&&(!platform||account.platform===platform)&&(!query||[account.name,account.handle,account.owner,account.topics,account.id].join(' ').toLowerCase().includes(query));
      card.hidden=!visible;if(visible)shown++;
    });
    const count=document.querySelector('#matrixAccountCount');if(count)count.textContent=`${shown} / ${state.accounts.length} 个账号`;
  };
  const accountTools=()=>{
    const grid=document.querySelector('#accountGrid');if(!grid)return;
    if(!document.querySelector('#matrixAccountTools')){
      const bar=document.createElement('div');bar.id='matrixAccountTools';bar.style.cssText='display:flex;gap:12px;align-items:center;flex-wrap:wrap;margin:16px 0';
      bar.innerHTML='<select id="matrixPlatformFilter" aria-label="筛选账号平台"></select><input id="matrixAccountSearch" aria-label="搜索账号" placeholder="搜索账号、标识、负责人或栏目"><small id="matrixAccountCount"></small>';
      grid.before(bar);bar.addEventListener('input',filterAccounts);bar.addEventListener('change',filterAccounts);
    }
    const select=document.querySelector('#matrixPlatformFilter'),current=select.value;
    select.innerHTML='<option value="">全部平台</option>'+[...new Set(state.accounts.map(row=>row.platform))].map(platform=>`<option>${esc(platform)}</option>`).join('');select.value=current;
    filterAccounts();
  };
  const decorate = () => {
    const list = document.querySelector('#publishList');
    if (!list || document.querySelector('#matrixDistribute')) return;
    const bar=document.createElement('div');bar.style.cssText='display:flex;gap:12px;align-items:center;margin:12px 0';
    bar.innerHTML='<button class="primary-btn" id="matrixDistribute">矩阵分发</button><small>选择内容与多个账号；每个账号独立发布、独立追踪</small>';
    list.before(bar);
  };
  const choices = () => {
    const item=state.contents.find(row=>row.id===document.querySelector('#matrixSource')?.value);
    const platforms=new Set(item?.variants?.map(row=>row.platform)||[]);
    document.querySelector('#matrixAccounts').innerHTML=state.accounts.filter(row=>row.status!=='demo').map(account=>{
      const supported=platforms.has(account.platform);
      const previous=state.contents.find(row=>(row.sourceContentId||row.id)===(item?.sourceContentId||item?.id)&&row.matrixAccountId===account.id);
      return `<label style="display:flex;gap:10px;padding:12px;border-bottom:1px solid #edf0f5"><input type="checkbox" name="matrixAccount" value="${esc(account.id)}" ${supported?'':'disabled'}><span><strong>${esc(account.platform)} · ${esc(account.name)}</strong><small style="display:block">${esc(account.handle||account.id)} · ${esc(supported?(previous?'已有任务 · '+previous.status:'独立发布任务'):'缺少平台变体')}</small></span></label>`;
    }).join('');
  };
  document.addEventListener('click',async event=>{
    if(event.target.closest?.('#matrixDistribute')){
      modalMode='matrix-distribute';document.querySelector('#modalTitle').textContent='分发到账号矩阵';
      document.querySelector('#modalBody').innerHTML=`<div class="notice">重复选择同一账号会复用已有任务。已提交的任务不会再次发布。</div><div class="field"><label>内容</label><select id="matrixSource">${state.contents.filter(row=>!row.sourceContentId).map(row=>`<option value="${esc(row.id)}">${esc(row.title)}</option>`).join('')}</select></div><div id="matrixAccounts"></div>`;
      document.querySelector('#confirmModal').textContent='创建账号任务';document.querySelector('#modalBackdrop').classList.add('open');
      choices();document.querySelector('#matrixSource').addEventListener('change',choices);return;
    }
    if(event.target.id==='confirmModal'&&modalMode==='matrix-distribute'){
      event.preventDefault();event.stopImmediatePropagation();
      try{const tasks=createMatrixTasks(state,document.querySelector('#matrixSource').value,[...document.querySelectorAll('[name="matrixAccount"]:checked')].map(input=>input.value));save();if(!await syncState())throw new Error('任务尚未同步，请解决连接或版本冲突后发布');closeModal();renderAll();toast(`${tasks.length} 个账号任务已就绪，可在发布中心逐个直发`)}catch(error){toast(error.message)}
    }
  },true);
  const original=window.renderAccounts;
  if(typeof original==='function')window.renderAccounts=function(){original();accountTools()};
  decorate();accountTools();document.addEventListener('DOMContentLoaded',()=>{decorate();accountTools()});
})();
