(() => {
  const base=()=>String(state.settings.apiBase||'http://127.0.0.1:8000').replace(/\/$/,'');
  let snapshot={controls:{},comments:[],jobs:[]}, mounted=false;
  const request=async(path,options)=>{const response=await fetch(base()+path,options);const payload=await response.json();if(!response.ok)throw new Error(payload.detail?.message||'评论服务连接失败');return payload.data};
  const accountSelect=()=>document.querySelector('#dyReplyAccount');
  const labels={pending:'待处理',deferred:'等待下一批',dispatching:'发送中',outcome_unknown:'待回查，禁止重发',verified:'已回复并回查',already_replied:'已有回复',escalated:'转人工',running:'正在检查',launching:'正在启动',completed:'检查完成',login_required:'需要重新登录',binding_failed:'账号或作品需核对',risk_paused:'账号风险，已暂停',policy_paused:'运营规则已暂停',failed:'检查失败',interrupted:'上次检查中断，发送结果保留'};
  function renderAccounts(){
    const select=accountSelect(), previous=select.value;
    select.innerHTML=state.accounts.filter(a=>a.platform==='抖音'&&a.status!=='demo').map(a=>`<option value="${esc(a.id)}">${esc(a.name)}</option>`).join('');
    if([...select.options].some(o=>o.value===previous))select.value=previous;
  }
  function renderTargets(){
    const id=accountSelect().value, config=snapshot.controls.accounts?.[id]||{};
    document.querySelector('#dyReplyEnabled').checked=config.enabled===true;
    const contents=state.contents.filter(c=>c.deliveries?.['抖音']?.accountId===id&&c.deliveries['抖音'].status==='verified'&&/^\d+$/.test(String(c.deliveries['抖音'].externalId||c.platformPostId||'')));
    document.querySelector('#dyReplyTargets').innerHTML=contents.length?contents.map(c=>`<label style="display:block;margin:8px 0"><input type="checkbox" data-dy-reply-content="${esc(c.id)}" ${config.content_ids?.includes(c.id)?'checked':''}> ${esc(c.title)}</label>`).join(''):'暂无已回查且有视频 ID 的作品';
    document.querySelector('#dyReplyDaily').value=snapshot.controls.daily_reply??10;
    document.querySelector('#dyReplyPoll').value=(snapshot.controls.poll_interval_seconds??1800)/60;
    document.querySelector('#dyReplyWindows').value=(snapshot.controls.reply_windows||[]).join(',');
    renderReceipts();
  }
  function renderReceipts(){
    const id=accountSelect().value, job=snapshot.jobs.find(j=>j.account_id===id);
    const runtime=snapshot.browser_reply_enabled===false?'自动回复总开关已暂停':snapshot.scheduler_enabled===false?'后台调度关闭，仅可立即检查':'后台按设置自动检查';
    document.querySelector('#dyReplyJobStatus').textContent=(job?`${labels[job.status]||job.status} · ${new Date(job.updated_at).toLocaleString()}${job.result.reason?' · '+job.result.reason:''}`:'尚未运行评论检查')+' · '+runtime;
    const comments=snapshot.comments.filter(c=>c.account_id===id);
    document.querySelector('#dyReplyReceipts').innerHTML=comments.length?comments.map(c=>`<tr><td><b>${esc(c.author)}</b><p>${esc(c.message)}</p><small>评论 ID：${esc(c.comment_id)}</small></td><td>${esc(c.reply||'—')}</td><td><span class="status ${c.status==='verified'?'green':c.status==='escalated'?'red':'amber'}">${esc(labels[c.status]||c.status)}</span><small>${esc(c.reason||'')}</small></td></tr>`).join(''):'<tr><td colspan="3">检查后会显示平台的真实评论和回复结果</td></tr>';
  }
  async function refresh(reset=false){
    try{snapshot=await request('/internal/support/douyin/automation');document.dispatchEvent(new CustomEvent('douyin:automation',{detail:snapshot}));if(reset){renderAccounts();renderTargets()}else renderReceipts()}catch(error){document.querySelector('#dyReplyJobStatus').textContent=error.message;document.dispatchEvent(new CustomEvent('douyin:unavailable',{detail:error.message}))}
  }
  async function saveControls(enabled){
    const previous=await request('/internal/operations/policy'), id=accountSelect().value;
    if(!id)throw new Error('请先登记抖音账号');
    const content_ids=[...document.querySelectorAll('[data-dy-reply-content]:checked')].map(e=>e.dataset.dyReplyContent);
    if(enabled&&!content_ids.length)throw new Error('请选择已发布作品');
    if(content_ids.length>5)throw new Error('每个账号一次最多管理 5 条作品');
    const controls={...(previous.reply_controls||{}),accounts:{...(previous.reply_controls?.accounts||{}),[id]:{enabled,content_ids}},daily_reply:Number(document.querySelector('#dyReplyDaily').value),poll_interval_seconds:Number(document.querySelector('#dyReplyPoll').value)*60,min_reply_interval_seconds:previous.reply_controls?.min_reply_interval_seconds||120,reply_windows:document.querySelector('#dyReplyWindows').value.split(/[,，]/).map(v=>v.trim()).filter(Boolean)};
    await request('/internal/operations/policy',{method:'PUT',headers:{'Content-Type':'application/json'},body:JSON.stringify({...previous,reply_controls:controls,allow_browser_reply:Object.values(controls.accounts).some(c=>c.enabled)})});
    await refresh(true);
  }
  function mount(){
    if(mounted)return;const host=document.querySelector('#view-inbox');if(!host)return;mounted=true;
    const panel=document.createElement('div');panel.className='panel';panel.style.marginBottom='18px';panel.id='douyinCommentAutomation';
    panel.innerHTML='<div class="panel-head"><div><h2>抖音评论自动回复</h2><p>按账号、按作品管理，只回复真实来评。每批最多发送一条，发送后刷新回查。</p></div></div><div class="panel-body"><div class="field-row"><div class="field"><label>抖音账号</label><select id="dyReplyAccount"></select></div><div class="field"><label>每天最多回复</label><input type="number" id="dyReplyDaily" min="0" max="1000" value="10"></div><div class="field"><label>检查间隔（分钟，至少 15）</label><input type="number" id="dyReplyPoll" min="15" max="1440" value="30"></div></div><label><input type="checkbox" id="dyReplyEnabled"> 开启这个账号的自动回复</label><div id="dyReplyTargets"></div><p>技术和产品问题使用「连接与设置 → 客服知识」中该账号的已核实 FAQ。投诉、退款、隐私和知识不足转人工。此功能需要本机后台持续运行。</p><div class="head-actions"><button class="primary-btn" id="dySaveReplyControls">保存自动回复</button><button class="ghost-btn" id="dyCheckComments">立即检查</button><button class="ghost-btn" id="dyPauseReplies">暂停该账号</button><button class="ghost-btn" id="dyRefreshReplies">刷新记录</button></div><p id="dyReplyJobStatus"></p><div style="overflow:auto"><table style="width:100%"><thead><tr><th>真实评论</th><th>回复内容</th><th>发送与回查</th></tr></thead><tbody id="dyReplyReceipts"></tbody></table></div></div>';
    host.querySelector('.page-head').after(panel);
    const style=document.createElement('style');
    style.textContent='#douyinCommentAutomation .field-row{grid-template-columns:repeat(3,minmax(0,1fr));gap:16px}#douyinCommentAutomation .panel-head h2{display:flex;align-items:center;gap:10px}#douyinCommentAutomation .panel-head h2:before{content:"";width:8px;height:8px;border-radius:50%;background:#16a36f;box-shadow:0 0 0 5px #e8f7ef}#douyinCommentAutomation .panel-body>p{font-size:12px;color:#71809a;line-height:1.7}#dyReplyTargets{padding:10px 14px;margin:12px 0;border:1px solid #e4ebf5;border-radius:12px;background:#f8fafc}#dyReplyTargets label{font-size:13px}#dyReplyJobStatus{padding:12px 14px;border-radius:10px;background:#f4f7fb}#douyinCommentAutomation table{border-collapse:collapse;table-layout:fixed;text-align:left}#douyinCommentAutomation th{font-size:11px;color:#71809a;background:#f8fafc;padding:12px 14px;border-bottom:1px solid #e4ebf5}#douyinCommentAutomation th:first-child{width:37%}#douyinCommentAutomation th:nth-child(2){width:35%}#douyinCommentAutomation td{padding:16px 14px;font-size:13px;line-height:1.65;vertical-align:top;border-bottom:1px solid #edf1f6;overflow-wrap:anywhere}#douyinCommentAutomation td b{display:block;font-weight:650}#douyinCommentAutomation td p{margin:6px 0;color:#52637e}#douyinCommentAutomation td small{display:block;margin-top:7px;color:#8b99ad;font-size:10px}#douyinCommentAutomation table tr:last-child td{border-bottom:0}@media(max-width:760px){#douyinCommentAutomation .field-row{grid-template-columns:1fr}#douyinCommentAutomation table{min-width:660px}}';
    document.head.appendChild(style);
    panel.querySelector('#dyReplyTargets').insertAdjacentHTML('afterend','<div class="field"><label>允许回复时段（逗号分隔，使用运营时区）</label><input id="dyReplyWindows" placeholder="09:00-21:00"></div>');
    accountSelect().addEventListener('change',renderTargets);
    document.querySelector('#dySaveReplyControls').addEventListener('click',async()=>{try{await saveControls(document.querySelector('#dyReplyEnabled').checked);toast('账号自动回复设置已保存')}catch(e){toast(e.message)}});
    document.querySelector('#dyPauseReplies').addEventListener('click',async()=>{try{await saveControls(false);toast('该账号自动回复已暂停')}catch(e){toast(e.message)}});
    document.querySelector('#dyCheckComments').addEventListener('click',async event=>{const button=event.currentTarget;button.disabled=true;try{await request('/internal/support/douyin/comments:check',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({account_id:accountSelect().value})});toast('已启动真实评论检查');await refresh()}catch(e){toast(e.message)}finally{button.disabled=false}});
    document.querySelector('#dyRefreshReplies').addEventListener('click',()=>refresh(true));
    document.addEventListener('workspace:navigate',event=>{if(event.detail.view==='inbox')refresh(true)});
    renderAccounts();renderTargets();refresh(true);setTimeout(()=>refresh(true),2500);
    setInterval(()=>refresh(),15000); // Only local job receipts, no platform polling here.
  }
  mount();document.addEventListener('DOMContentLoaded',mount);
})();
