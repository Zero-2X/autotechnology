/* Reproducible technical experiment workspaces tied to approved content claims. */
(() => {
  'use strict';
  const esc=value=>String(value??'').replace(/[&<>"']/g,char=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[char]));
  const base=()=>String(window.__workflowRuntimeConfig?.apiBase||(typeof state!=='undefined'?state.settings?.apiBase:'http://127.0.0.1:8000')).replace(/\/$/,'');
  const request=async(path,options={})=>{
    const response=await fetch(base()+path,{...options,headers:{...(options.body?{'Content-Type':'application/json'}:{}),...(options.headers||{})}});
    let payload={};try{payload=await response.json()}catch{throw new Error('实验工作区服务返回无效响应')}
    if(!response.ok)throw new Error(payload?.detail?.message||payload?.detail?.code||'实验工作区请求失败');
    return payload.data;
  };
  const post=(body,key)=>({method:'POST',headers:{'Content-Type':'application/json','Idempotency-Key':key},body:JSON.stringify(body)});
  const can=permission=>typeof window.__consoleCan==='function'&&window.__consoleCan(permission);
  const newKey=()=>`c09-${crypto.randomUUID?.()||`${Date.now()}-${Math.random().toString(16).slice(2)}`}`;
  const notify=message=>{if(typeof toast==='function')toast(message)};
  const modal=()=>{
    let layer=document.querySelector('#studioExperimentLayer');
    if(layer)return layer;
    layer=document.createElement('div');layer.id='studioExperimentLayer';layer.className='modal-backdrop';
    layer.innerHTML='<section class="modal" role="dialog" aria-modal="true" aria-labelledby="studioExperimentTitle" style="max-height:94vh;display:flex;flex-direction:column"><header class="modal-head"><h2 id="studioExperimentTitle">可复现实验工作区</h2><button type="button" class="close" data-experiment-close aria-label="关闭">×</button></header><div class="modal-body" data-experiment-body style="overflow:auto;max-height:76vh"></div><footer class="modal-foot" style="display:flex;gap:8px"><button type="button" class="ghost-btn" data-experiment-clear>新建工作区</button><button type="button" class="ghost-btn" data-experiment-close>关闭</button><button type="button" class="primary-btn" data-experiment-save>保存工作区版本</button></footer></section>';
    document.body.appendChild(layer);
    layer.addEventListener('click',event=>{if(event.target===layer)layer.classList.remove('open')});
    return layer;
  };
  const open=async draftId=>{
    const item=(typeof state!=='undefined'?state.contents:[]).find(row=>row.id===draftId);
    const briefId=item?.generation?.topic_brief_id;
    if(!item||!briefId)return;
    const layer=modal();layer.dataset.draftId=draftId;layer.dataset.briefId=briefId;layer.dataset.editWorkspaceId='';layer.dataset.expectedVersion='';
    layer.querySelector('[data-experiment-body]').innerHTML='<p class="studio-note">正在检查 C05 底稿和实验历史…</p>';
    layer.classList.add('open');
    try{
      const [briefResult,history]=await Promise.all([
        request(`/internal/topic-briefs/${encodeURIComponent(briefId)}`),
        request(`/internal/content/studio/experiments?draft_id=${encodeURIComponent(draftId)}`),
      ]);
      const brief=briefResult?.brief||briefResult;
      if(brief.status!=='approved'||!brief.grounding_content_hash)throw new Error('底稿未批准或没有 C05 grounding，不能创建实验工作区');
      layer.__item=item;layer.__brief=brief;layer.__history=history;
      render(layer);
    }catch(error){
      layer.querySelector('[data-experiment-body]').innerHTML=`<div class="studio-note error">${esc(error.message||'无法读取实验工作区')}</div>`;
      layer.querySelector('[data-experiment-save]').hidden=true;
    }
  };
  function render(layer){
    const item=layer.__item,brief=layer.__brief,history=layer.__history||{};
    const claims=(brief.claim_specs||[]).filter(claim=>claim&&typeof claim.claim_key==='string');
    const canWrite=can('resource:write'),canRun=can('operation:run'),runner=history.runner_configured===true;
    const versions=history.versions||[],runs=history.runs||[];
    const runRows=runs.length?runs.map(run=>`<li><b>${esc(run.status)}</b> · ${esc(run.workspace_id.slice(0,8))} / v${run.workspace_version} · ${esc((run.blocked_reason||'').replaceAll('_',' '))}<small style="display:block;color:#667085">${esc(run.recorded_at)} · manifest ${esc(run.manifest_hash.slice(0,12))}</small></li>`).join(''):'<li class="studio-note">尚无运行记录</li>';
    const versionRows=versions.length?versions.map(row=>`<li class="experiment-version-row"><span><b>v${row.version}</b> · ${esc(row.hypothesis)}<small style="display:block;color:#667085">${esc(row.recorded_at)} · ${row.files.length} 个文件 · ${esc(row.manifest_hash.slice(0,12))}</small></span><span style="display:flex;gap:6px;flex-wrap:wrap"><button type="button" class="tiny-btn" data-experiment-revise="${esc(row.workspace_id)}" data-experiment-version="${row.version}" ${canWrite?'':'disabled'}>复制为新版本</button><button type="button" class="tiny-btn" data-experiment-run="${esc(row.workspace_id)}" data-experiment-version="${row.version}" ${canRun&&runner?'':'disabled'}>运行 v${row.version}</button></span></li>`).join(''):'<li class="studio-note">还没有工作区版本</li>';
    layer.querySelector('[data-experiment-body]').innerHTML=`
      <div class="studio-note">把实验假设、Claim、代码文件、依赖锁、镜像摘要、命令和随机种子固定成版本。运行通过只表示隔离任务退出码为 0，不证明技术 Claim 正确，也不会自动写入底稿或审批。</div>
      ${runner?'':`<div class="studio-note" style="margin-top:10px">运行环境未配置，未执行。此环境不会回退到宿主 Python、PowerShell 或 WSL。</div>`}
      ${!canWrite?'<div class="studio-note">当前身份只有查看权限，不能创建或修改工作区。</div>':''}
      <div class="field"><label for="experimentHypothesis">实验假设</label><input id="experimentHypothesis" maxlength="2000" placeholder="例如：在固定测试集上，方案 B 的准确率高于方案 A"></div>
      <div class="field"><label for="experimentMethod">实验步骤与判定方法</label><textarea id="experimentMethod" maxlength="4000" rows="3" placeholder="写清输入、比较对象、指标、测量步骤和通过条件"></textarea></div>
      <fieldset class="field" style="border:0;padding:0;margin:0"><legend style="font-size:12px;font-weight:700;margin-bottom:7px">关联已批准 Claim</legend><div style="display:grid;gap:7px">${claims.length?claims.map(claim=>`<label style="display:flex;gap:8px;align-items:flex-start;font-size:12px;font-weight:400"><input type="checkbox" data-experiment-claim="${esc(claim.claim_key)}"><span><b>${esc(claim.claim_key)}</b> · ${esc(claim.statement||'')}</span></label>`).join(''):'<small>底稿没有 Claim，不能创建工作区。</small>'}</div></fieldset>
      <div class="field-row"><div class="field"><label for="experimentSeed">固定随机种子</label><input id="experimentSeed" type="number" min="0" max="4294967295" value="1"></div><div class="field"><label for="experimentImage">镜像 SHA-256</label><input id="experimentImage" maxlength="64" value="${esc(history.runner_image_digest||'')}" placeholder="64 位 hex 摘要"></div></div>
      <div class="field"><label for="experimentCommands">结构化命令 JSON</label><textarea id="experimentCommands" rows="2" spellcheck="false">[["python","main.py"]]</textarea><small>仅允许 python、pytest、ruff、mypy；不接受 shell 字符串。</small></div>
      <div class="field"><label for="experimentFiles">工作区文本文件 JSON</label><textarea id="experimentFiles" rows="8" spellcheck="false">${esc(JSON.stringify({'main.py':'print("Add your controlled experiment here")\n','requirements.lock':'# Pin every dependency used by this experiment\n'},null,2))}</textarea><small>必须包含一个依赖锁文件；最多 20 个 UTF-8 文件，单文件 256 KB、总计 1 MB。禁止密钥和网络模块。</small></div>
      <div class="field-row"><div class="field"><label for="experimentCpu">CPU 预算（ms）</label><input id="experimentCpu" type="number" min="1" max="600000" value="60000"></div><div class="field"><label for="experimentMemory">内存（MB）</label><input id="experimentMemory" type="number" min="1" max="2048" value="512"></div><div class="field"><label for="experimentTimeout">超时（ms）</label><input id="experimentTimeout" type="number" min="1" max="120000" value="30000"></div></div>
      <div class="field"><b>不可变工作区版本</b><ul style="list-style:none;padding:0;display:grid;gap:8px;margin:8px 0">${versionRows}</ul></div>
      <div class="field"><b>运行历史</b><ul style="padding-left:18px;display:grid;gap:8px;margin:8px 0">${runRows}</ul></div>`;
    const saveButton=layer.querySelector('[data-experiment-save]');saveButton.hidden=!canWrite||!claims.length;saveButton.disabled=!canWrite||!claims.length;
    saveButton.textContent='保存工作区版本';
    layer.dataset.runnerConfigured=runner?'true':'false';
  }
  document.addEventListener('click',event=>{
    const button=event.target.closest?.('[data-content-experiment]');if(!button)return;
    event.preventDefault();event.stopPropagation();open(button.dataset.contentExperiment);
  });
  document.addEventListener('click',event=>{
    const button=event.target.closest?.('[data-experiment-close]');if(button)button.closest('#studioExperimentLayer')?.classList.remove('open');
    if(event.target.closest?.('[data-experiment-clear]')){const layer=event.target.closest('#studioExperimentLayer');if(layer){layer.dataset.editWorkspaceId='';layer.dataset.expectedVersion='';render(layer);}}
  });
  document.addEventListener('click',async event=>{
    const button=event.target.closest?.('[data-experiment-revise]');if(!button)return;
    const layer=button.closest('#studioExperimentLayer');if(!layer||!can('resource:write'))return;
    button.disabled=true;
    try{
      const detail=await request(`/internal/content/studio/experiments/${encodeURIComponent(button.dataset.experimentRevise)}/versions/${button.dataset.experimentVersion}`);
      const row=detail.workspace,files=detail.workspace_files;
      layer.dataset.editWorkspaceId=row.workspace_id;layer.dataset.expectedVersion=String(row.version);
      layer.querySelector('#experimentHypothesis').value=row.hypothesis;layer.querySelector('#experimentMethod').value=row.method_summary;
      layer.querySelector('#experimentSeed').value=row.seed;layer.querySelector('#experimentImage').value=row.image_digest;
      layer.querySelector('#experimentCommands').value=JSON.stringify(row.commands,null,2);layer.querySelector('#experimentFiles').value=JSON.stringify(files,null,2);
      layer.querySelector('#experimentCpu').value=row.cpu_ms;layer.querySelector('#experimentMemory').value=row.memory_mb;layer.querySelector('#experimentTimeout').value=row.timeout_ms;
      layer.querySelectorAll('[data-experiment-claim]').forEach(input=>input.checked=row.claim_keys.includes(input.dataset.experimentClaim));
      layer.querySelector('[data-experiment-save]').textContent=`保存为 v${row.version+1}`;
    }catch(error){window.toast?.(error.message||'读取版本失败')}finally{button.disabled=false}
  });
  document.addEventListener('click',async event=>{
    const button=event.target.closest?.('[data-experiment-save]');if(!button)return;
    const layer=button.closest('#studioExperimentLayer');if(!layer||!can('resource:write'))return;
    const body={
      draft_id:layer.dataset.draftId,topic_brief_id:layer.dataset.briefId,
      hypothesis:layer.querySelector('#experimentHypothesis').value,
      method_summary:layer.querySelector('#experimentMethod').value,
      claim_keys:[...layer.querySelectorAll('[data-experiment-claim]:checked')].map(input=>input.dataset.experimentClaim),
      seed:Number(layer.querySelector('#experimentSeed').value),image_digest:layer.querySelector('#experimentImage').value,
      cpu_ms:Number(layer.querySelector('#experimentCpu').value),memory_mb:Number(layer.querySelector('#experimentMemory').value),timeout_ms:Number(layer.querySelector('#experimentTimeout').value),
    };
    button.disabled=true;button.textContent='正在保存…';
    try{
      body.commands=JSON.parse(layer.querySelector('#experimentCommands').value);
      body.workspace_files=JSON.parse(layer.querySelector('#experimentFiles').value);
      if(layer.dataset.editWorkspaceId){body.workspace_id=layer.dataset.editWorkspaceId;body.expected_version=Number(layer.dataset.expectedVersion)}
      await request('/internal/content/studio:experiments',post(body,newKey()));
      notify('实验工作区版本已追加保存');
      layer.dataset.editWorkspaceId='';layer.dataset.expectedVersion='';await open(layer.dataset.draftId);
    }catch(error){notify(error.message||'保存失败')}
    finally{button.disabled=false;button.textContent='保存工作区版本'}
  });
  document.addEventListener('click',async event=>{
    const button=event.target.closest?.('[data-experiment-run]');if(!button)return;
    if(!can('operation:run')||button.disabled)return;
    button.disabled=true;
    try{
      const result=await request(`/internal/content/studio/experiments/${encodeURIComponent(button.dataset.experimentRun)}:run`,post({version:Number(button.dataset.experimentVersion)},newKey()));
      notify(result.status==='passed'?'隔离实验运行通过':result.status==='blocked'?'实验未执行：隔离运行环境不可用':`实验运行状态：${result.status}`);
      await open(button.closest('#studioExperimentLayer').dataset.draftId);
    }catch(error){notify(error.message||'运行请求失败')}
    finally{button.disabled=false}
  });
})();
