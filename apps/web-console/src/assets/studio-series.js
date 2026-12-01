/* Tenant-scoped content columns, editorial series and localized draft slots. */
(() => {
  'use strict';
  const esc=value=>String(value??'').replace(/[&<>"']/g,char=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[char]));
  const base=()=>String(window.__workflowRuntimeConfig?.apiBase||(typeof state!=='undefined'?state.settings?.apiBase:'http://127.0.0.1:8000')).replace(/\/$/,'');
  const can=permission=>typeof window.__consoleCan==='function'&&window.__consoleCan(permission);
  const key=()=>`c10-${crypto.randomUUID?.()||`${Date.now()}-${Math.random().toString(16).slice(2)}`}`;
  const notify=message=>{if(typeof toast==='function')toast(message)};
  const post=(body)=>({method:'POST',headers:{'Content-Type':'application/json','Idempotency-Key':key()},body:JSON.stringify(body)});
  const request=async(path,options={})=>{
    const response=await fetch(base()+path,{...options,headers:{...(options.body?{'Content-Type':'application/json'}:{}),...(options.headers||{})}});
    let payload={};try{payload=await response.json()}catch{throw new Error('栏目与系列服务返回无效响应')}
    if(!response.ok)throw new Error(payload?.detail?.message||payload?.detail?.code||'栏目与系列请求失败');
    return payload.data;
  };
  const stateOf=()=>typeof state!=='undefined'?state:{contents:[]};
  const localeName={'zh-CN':'中文','en-US':'English'};
  const statusName={planned:'计划中',active:'进行中',paused:'已暂停',completed:'已完成',archived:'已归档'};
  let catalog={columns:[],series:[]},busy=false,panel=null,dialog=null;

  function ensurePanel(){
    if(panel?.isConnected)return panel;
    const host=document.querySelector('#view-content');if(!host)return null;
    panel=document.createElement('section');panel.id='studioEditorialPanel';panel.className='studio-editorial-panel';panel.setAttribute('aria-labelledby','studioEditorialTitle');
    panel.innerHTML='<div class="studio-editorial-head"><div><h2 id="studioEditorialTitle">栏目与内容系列</h2><p>栏目管理内容垂类；系列按集号整理成稿，并分别跟踪中文与英文稿。来源主题系列仍在来源库中管理。</p></div><div class="studio-editorial-actions"><button class="tiny-btn" data-c10-refresh>刷新</button><button class="tiny-btn" data-c10-new-column>新建栏目</button><button class="primary-btn" data-c10-new-series>新建系列</button></div></div><div class="studio-editorial-status" data-c10-status role="status"></div><div class="studio-editorial-columns" data-c10-content></div>';
    const toolbar=host.querySelector('.toolbar');toolbar?.after(panel);
    createLayer();
    panel.addEventListener('click',handlePanelClick);
    return panel;
  }

  function createLayer(){
    if(dialog?.isConnected)return dialog;
    dialog=document.createElement('div');dialog.id='studioEditorialDialog';dialog.className='studio-series-layer';dialog.hidden=true;
    dialog.innerHTML='<section class="studio-series-dialog" role="dialog" aria-modal="true"><header class="studio-series-dialog-head"><h2 data-c10-dialog-title>编辑栏目</h2><button type="button" class="tiny-btn" data-c10-close aria-label="关闭">关闭</button></header><form data-c10-form><div class="studio-series-dialog-body" data-c10-form-body></div><footer class="studio-series-dialog-foot"><button type="button" class="tiny-btn" data-c10-close>取消</button><button type="submit" class="primary-btn" data-c10-save>保存</button></footer></form></section>';
    dialog.addEventListener('click',event=>{if(event.target===dialog||event.target.closest('[data-c10-close]'))dialog.hidden=true});
    dialog.querySelector('form').addEventListener('submit',saveDialog);
    document.body.appendChild(dialog);return dialog;
  }

  function setStatus(message='',tone=''){
    const node=ensurePanel()?.querySelector('[data-c10-status]');if(!node)return;
    node.textContent=message;node.className=`studio-editorial-status${tone?' '+tone:''}`;
  }

  function episodeRow(series,number,locale){
    const item=series.episodes.find(row=>row.episode_no===number&&row.locale===locale),editable=series.column_status==='active'&&(series.status==='planned'||series.status==='active');
    if(item)return `<div class="studio-editorial-slot"><span><strong>${number}. ${localeName[locale]}</strong>${esc(item.draft_title)}<br><small>${esc(item.draft_id)}</small></span>${editable&&can('resource:write')?`<button type="button" class="tiny-btn" data-c10-remove data-series-id="${esc(series.id)}" data-episode="${number}" data-locale="${esc(locale)}" data-revision="${item.revision}">移除</button>`:''}</div>`;
    return `<div class="studio-editorial-slot"><span><strong>${number}. ${localeName[locale]}</strong>尚未关联</span>${editable&&series.column_status==='active'&&can('resource:write')?`<button type="button" class="tiny-btn" data-c10-assign-slot data-series-id="${esc(series.id)}" data-episode="${number}" data-locale="${esc(locale)}">选择草稿</button>`:''}</div>`;
  }

  function render(){
    const host=ensurePanel();if(!host)return;
    const columns=host.querySelector('[data-c10-content]');
    host.querySelector('[data-c10-new-column]').disabled=!can('resource:write');
    host.querySelector('[data-c10-new-series]').disabled=!can('resource:write')||!catalog.columns.some(row=>row.status==='active');
    if(!catalog.columns.length){columns.innerHTML='<div class="studio-editorial-empty">还没有受控栏目。先新建一个栏目，再创建内容系列或生成新稿。</div>';syncGenerator();return}
    columns.innerHTML=catalog.columns.map(column=>{
      const series=catalog.series.filter(item=>item.column_id===column.id),archived=column.status==='archived';
      return `<article class="studio-editorial-column"><div class="studio-editorial-column-head"><div><h3>${esc(column.name)} ${archived?'<span class="status gray">已归档</span>':''}</h3><p>${esc(column.description||'暂无栏目说明')} · 修订 ${column.revision}</p></div><div class="studio-editorial-column-actions"><button type="button" class="tiny-btn" data-c10-column-edit="${esc(column.id)}" ${can('resource:write')?'':'disabled'}>编辑</button>${can('resource:write')?`<button type="button" class="tiny-btn" data-c10-column-archive="${esc(column.id)}" data-next-status="${archived?'active':'archived'}">${archived?'重新启用':'归档'}</button>`:''}</div></div>${series.length?`<div class="studio-editorial-series-list">${series.map(item=>{
        const editable=!archived&&item.column_status==='active',slots=[];
        for(let number=1;number<=item.planned_episodes;number++)for(const locale of item.target_locales)slots.push(episodeRow(item,number,locale));
        return `<section class="studio-editorial-series"><div class="studio-editorial-series-top"><div><h4>${esc(item.title)}</h4><p>${esc(item.description||'暂无系列说明')} ${item.audience?`· 面向 ${esc(item.audience)}`:''}</p><div class="studio-editorial-tags"><span>${item.planned_episodes} 集计划</span>${item.target_locales.map(locale=>`<span>${localeName[locale]}</span>`).join('')}<span>${statusName[item.status]||esc(item.status)}</span>${archived?'<span>所属栏目已归档</span>':''}</div></div><div class="studio-editorial-column-actions"><button type="button" class="tiny-btn" data-c10-series-edit="${esc(item.id)}" ${editable&&can('resource:write')?'':'disabled'}>编辑</button></div></div><div class="studio-editorial-progress"><span>${item.filled_slots}/${item.planned_slots} 个语言稿位</span><i><b style="width:${item.coverage_percent}%"></b></i><span>${item.coverage_percent}%</span></div><div class="studio-editorial-slots">${slots.join('')}</div></section>`;
      }).join('')}</div>`:'<div class="studio-editorial-empty" style="margin-top:10px">栏目下尚无成稿系列。</div>'}</article>`;
    }).join('');
    syncGenerator();
  }

  async function refresh(){
    if(busy)return;busy=true;setStatus('正在读取租户栏目与系列…');
    try{const data=await request('/internal/content/studio/editorial');catalog={columns:data.columns||[],series:data.series||[]};setStatus('');render()}
    catch(error){catalog={columns:[],series:[]};render();setStatus(`${error.message}。暂时不能生成新稿或变更系列。`,'error');syncGenerator()}
    finally{busy=false}
  }

  function syncGenerator(){
    const select=document.querySelector('#modalContentPillar');if(!select)return;
    const previous=select.value,legacy=select.dataset.c10LegacyPillar||'';
    const active=catalog.columns.filter(item=>item.status==='active');
    select.innerHTML=active.map(item=>`<option value="${esc(item.name)}">${esc(item.name)}</option>`).join('');
    if(legacy&&!active.some(item=>item.name===legacy))select.insertAdjacentHTML('beforeend',`<option value="${esc(legacy)}">历史任务 · ${esc(legacy)}</option>`);
    const chosen=active.some(item=>item.name===previous)?previous:legacy||active[0]?.name||'';select.value=chosen;
    const required=document.querySelector('#modalBody [data-c10-column-required]');
    if(!active.length&&!legacy){
      if(!required){const message=document.createElement('div');message.dataset.c10ColumnRequired='true';message.textContent='当前没有可用栏目。新建并启用栏目后才能生成草稿。';const button=document.createElement('button');button.type='button';button.className='tiny-btn';button.dataset.c10ManageFromModal='true';button.textContent='前往栏目管理';message.appendChild(button);document.querySelector('#modalBody')?.appendChild(message)}
    }else required?.remove();
    const submit=document.querySelector('#confirmModal');
    if(submit&&document.querySelector('#modalTitle')?.textContent==='生成内容草稿')submit.disabled=!active.length&&!legacy;
    const label=document.querySelector('#confirmModal');if(label&&document.querySelector('#modalTitle')?.textContent==='生成内容草稿')label.textContent=legacy&&!active.some(item=>item.name===legacy)?'继续原生成任务':'生成并保存';
  }

  window.ensureStudioGenerationPillar=value=>{
    const select=document.querySelector('#modalContentPillar');if(!select||!value)return;
    const normalized=String(value).trim();if(!normalized)return;
    select.dataset.c10LegacyPillar=normalized;syncGenerator();select.value=normalized;
  };
  window.__workspaceRender.subscribe('modal','column-picker',()=>{if(document.querySelector('#modalContentPillar'))syncGenerator()});

  function openDialog(kind,row=null,slot=null,draftId=''){
    const layer=createLayer(),body=layer.querySelector('[data-c10-form-body]');layer.dataset.kind=kind;layer.dataset.id=row?.id||'';layer.dataset.revision=row?.revision||'';layer.dataset.slot=slot?JSON.stringify(slot):'';layer.dataset.draftId=draftId;layer.hidden=false;
    const title=layer.querySelector('[data-c10-dialog-title]');
    if(kind==='column'){
      title.textContent=row?'编辑栏目':'新建栏目';
      body.innerHTML=`<div class="field"><label for="c10Name">栏目名称</label><input id="c10Name" name="name" maxlength="80" required value="${esc(row?.name||'')}" placeholder="例如：AI 工程" /></div><div class="field"><label for="c10Description">栏目说明</label><textarea id="c10Description" name="description" maxlength="600" placeholder="栏目范围、读者和内容边界">${esc(row?.description||'')}</textarea></div>${row?`<div class="field"><label for="c10Status">状态</label><select id="c10Status" name="status"><option value="active" ${row.status==='active'?'selected':''}>启用</option><option value="archived" ${row.status==='archived'?'selected':''}>归档</option></select></div>`:''}`;
    }else if(kind==='series'){
      title.textContent=row?'编辑成稿系列':'新建成稿系列';
      const column=row?catalog.columns.find(item=>item.id===row.column_id):null;
      const statusOptions=['planned','active','paused','completed','archived'].map(status=>`<option value="${status}" ${(row?.status||'planned')===status?'selected':''}>${status}</option>`).join('');
      const localeOptions=['zh-CN','en-US'].map(locale=>`<label><input type="checkbox" name="target_locales" value="${locale}" ${(row?.target_locales||['zh-CN','en-US']).includes(locale)?'checked':''} />${localeName[locale]}</label>`).join('');
      body.innerHTML=`${row?`<div class="field"><label>所属栏目</label><input value="${esc(column?.name||'栏目已归档')}" disabled /></div>`:`<div class="field"><label for="c10Column">所属栏目</label><select id="c10Column" name="column_id" required>${catalog.columns.filter(item=>item.status==='active').map(item=>`<option value="${esc(item.id)}">${esc(item.name)}</option>`).join('')}</select></div>`}<div class="field"><label for="c10Name">系列名称</label><input id="c10Name" name="title" maxlength="120" required value="${esc(row?.title||'')}" placeholder="例如：RAG 系统工程实践" /></div><div class="field"><label for="c10Description">系列简介</label><textarea id="c10Description" name="description" maxlength="1000">${esc(row?.description||'')}</textarea></div><div class="field"><label for="c10Audience">目标读者</label><input id="c10Audience" name="audience" maxlength="240" value="${esc(row?.audience||'')}" placeholder="例如：负责知识库的后端工程师" /></div><div class="field"><label for="c10Episodes">计划集数</label><input id="c10Episodes" name="planned_episodes" type="number" min="1" max="100" required value="${row?.planned_episodes||5}" /></div><div class="field"><label>目标语言</label><div class="studio-series-locales">${localeOptions}</div></div>${row?`<div class="field"><label for="c10Status">状态</label><select id="c10Status" name="status">${statusOptions}</select></div>`:''}`;
    }else{
      title.textContent='把草稿加入系列';
      const drafts=(stateOf().contents||[]).filter(item=>item&&typeof item.id==='string'&&item.id&&typeof item.title==='string');
      const series=catalog.series.filter(item=>['planned','active'].includes(item.status)&&item.column_status==='active');
      const slotOptions=series.flatMap(item=>{const rows=[],columnName=catalog.columns.find(column=>column.id===item.column_id)?.name||'未分类';for(let episode=1;episode<=item.planned_episodes;episode++)for(const locale of item.target_locales){const existing=item.episodes.find(candidate=>candidate.episode_no===episode&&candidate.locale===locale);rows.push({value:`${item.id}|${episode}|${locale}`,series:item,column_name:columnName,episode,locale,existing})}return rows});
      const slotSelect=slotOptions.map(item=>`<option value="${esc(item.value)}">${esc(item.column_name)} / ${esc(item.series.title)} · 第 ${item.episode} 集 · ${localeName[item.locale]}${item.existing?`（将替换 ${esc(item.existing.draft_title)}）`:''}</option>`).join('');
      const draftOptions=drafts.map(item=>`<option value="${esc(item.id)}" ${item.id===draftId?'selected':''}>${esc(item.title)} · ${esc(item.id)}</option>`).join('');
      const preselected=slot?`${slot.series_id}|${slot.episode_no}|${slot.locale}`:'';
      body.innerHTML=`${slotOptions.length?`<div class="field"><label for="c10Slot">集号与语言</label><select id="c10Slot" name="slot" required>${slotSelect}</select></div>`:'<p class="studio-editorial-empty">没有可关联的计划/进行中系列槽位，请先创建系列并设置目标语言。</p>'}<div class="field"><label for="c10Draft">草稿</label><select id="c10Draft" name="draft_id" required ${drafts.length?'':'disabled'}>${draftOptions||'<option value="">当前没有可选草稿</option>'}</select></div><label class="studio-series-locales" data-c10-replace-line hidden><input type="checkbox" name="confirm_replace" value="yes" />确认替换当前位置已有的草稿关联</label><p class="studio-editorial-status">只保存草稿 ID 和标题快照；不会复制正文，也不会改变审批或发布状态。</p>`;
      const slotSelectNode=body.querySelector('#c10Slot');if(slotSelectNode){if(preselected)slotSelectNode.value=preselected;slotSelectNode.addEventListener('change',()=>updateReplaceLine(layer))}
      if(draftId)body.querySelector('#c10Draft').value=draftId;
      updateReplaceLine(layer);
      if(!slotOptions.length||!drafts.length)layer.querySelector('[data-c10-save]').disabled=true;
    }
  }

  function selectedSlot(layer){
    const value=layer.querySelector('#c10Slot')?.value||'';const [seriesId,episode,locale]=value.split('|');
    const series=catalog.series.find(item=>item.id===seriesId);const existing=series?.episodes.find(item=>item.episode_no===Number(episode)&&item.locale===locale);
    return {series_id:seriesId,episode_no:Number(episode),locale,existing};
  }
  function updateReplaceLine(layer){
    const line=layer.querySelector('[data-c10-replace-line]'),slot=selectedSlot(layer);if(!line)return;
    const replace=Boolean(slot.existing);line.hidden=!replace;
    const checkbox=line.querySelector('input');checkbox.required=replace;checkbox.checked=false;
    checkbox.onchange=()=>{layer.querySelector('[data-c10-save]').disabled=replace&&!checkbox.checked};
    layer.querySelector('[data-c10-save]').disabled=replace;
  }

  async function saveDialog(event){
    event.preventDefault();const layer=dialog,kind=layer.dataset.kind,form=event.currentTarget;
    if(!can('resource:write'))return notify('当前身份没有栏目和系列编辑权限');
    const button=layer.querySelector('[data-c10-save]');button.disabled=true;
    try{
      const values=Object.fromEntries(new FormData(form).entries());let url,command;
      if(kind==='column'){
        if(layer.dataset.id){url=`/internal/content/studio/editorial/columns/${encodeURIComponent(layer.dataset.id)}`;command={name:values.name.trim(),description:values.description||'',status:values.status,expected_revision:Number(layer.dataset.revision)}}
        else{url='/internal/content/studio/editorial/columns';command={name:values.name.trim(),description:values.description||''}}
        await request(url,post(command));
      }else if(kind==='series'){
        const locales=[...form.querySelectorAll('input[name="target_locales"]:checked')].map(item=>item.value).sort((a,b)=>['zh-CN','en-US'].indexOf(a)-['zh-CN','en-US'].indexOf(b));
        command={title:values.title.trim(),description:values.description||'',audience:values.audience||'',planned_episodes:Number(values.planned_episodes),target_locales:locales};
        if(layer.dataset.id){url=`/internal/content/studio/editorial/series/${encodeURIComponent(layer.dataset.id)}`;command.status=values.status;command.expected_revision=Number(layer.dataset.revision)}
        else{url='/internal/content/studio/editorial/series';command.column_id=values.column_id}
        await request(url,post(command));
      }else{
        const slot=selectedSlot(layer);if(slot.existing&&!values.confirm_replace)throw new Error('请先勾选确认替换已有草稿');
        const draft=(stateOf().contents||[]).find(item=>item.id===values.draft_id);if(!draft)throw new Error('选中的草稿已不存在，请刷新工作台');
        url=`/internal/content/studio/editorial/series/${encodeURIComponent(slot.series_id)}/episodes`;
        command={episode_no:slot.episode_no,locale:slot.locale,draft_id:draft.id,draft_title:draft.title,expected_revision:slot.existing?.revision||0};
        await request(url,post(command));
      }
      layer.hidden=true;await refresh();notify(kind==='assignment'?'草稿已加入成稿系列':'栏目与系列已保存');
    }catch(error){setStatus(error.message,'error');notify(error.message)}finally{button.disabled=false}
  }

  async function archiveColumn(column){
    const next=column.status==='active'?'archived':'active';
    if(next==='archived'&&!window.confirm(`归档“${column.name}”？栏目下的历史系列和草稿关联会保留。`))return;
    try{await request(`/internal/content/studio/editorial/columns/${encodeURIComponent(column.id)}`,post({name:column.name,description:column.description,status:next,expected_revision:column.revision}));await refresh();notify(next==='archived'?'栏目已归档':'栏目已重新启用')}
    catch(error){setStatus(error.message,'error');notify(error.message)}
  }

  async function removeEpisode(button){
    const {seriesId,episode,locale,revision}=button.dataset;
    if(!window.confirm(`移除第 ${episode} 集的 ${localeName[locale]} 稿件关联？草稿本身不会删除。`))return;
    try{await request(`/internal/content/studio/editorial/series/${encodeURIComponent(seriesId)}/episodes/${episode}/${encodeURIComponent(locale)}:remove`,post({expected_revision:Number(revision)}));await refresh();notify('草稿关联已移除')}
    catch(error){setStatus(error.message,'error');notify(error.message)}
  }

  function handlePanelClick(event){
    const target=event.target.closest('button');if(!target)return;
    if(target.matches('[data-c10-refresh]'))return refresh();
    if(target.matches('[data-c10-new-column]'))return openDialog('column');
    if(target.matches('[data-c10-new-series]'))return openDialog('series');
    if(target.matches('[data-c10-column-edit]'))return openDialog('column',catalog.columns.find(item=>item.id===target.dataset.c10ColumnEdit));
    if(target.matches('[data-c10-column-archive]'))return archiveColumn(catalog.columns.find(item=>item.id===target.dataset.c10ColumnArchive));
    if(target.matches('[data-c10-series-edit]'))return openDialog('series',catalog.series.find(item=>item.id===target.dataset.c10SeriesEdit));
    if(target.matches('[data-c10-assign-slot]'))return openDialog('assignment',null,{series_id:target.dataset.seriesId,episode_no:Number(target.dataset.episode),locale:target.dataset.locale});
    if(target.matches('[data-c10-remove]'))return removeEpisode(target);
  }

  document.addEventListener('click',event=>{
    const draftButton=event.target.closest('[data-c10-assign-draft]');
    if(draftButton){if(!can('resource:write'))return notify('当前身份没有栏目和系列编辑权限');return openDialog('assignment',null,null,draftButton.dataset.c10AssignDraft)}
    if(event.target.closest('[data-c10-manage-from-modal]')){dialog&&(dialog.hidden=true);if(typeof closeModal==='function')closeModal();if(typeof showView==='function')showView('content');ensurePanel()?.scrollIntoView({behavior:'smooth',block:'start'})}
    if(event.target.closest('[data-view="content"],[data-go="content"]'))refresh();
  });

  function ensureDraftActions(){
    document.querySelectorAll('#contentGrid [data-content-id]').forEach(card=>{
      if(card.querySelector('[data-c10-assign-draft]'))return;
      const actions=card.querySelector('.content-card-tools .row-actions')||card.querySelector('.content-foot,[data-content-actions]')||card;
      const button=document.createElement('button');button.type='button';button.className='tiny-btn';
      button.dataset.c10AssignDraft=card.dataset.contentId;button.textContent='加入系列';actions.appendChild(button);
    });
  }
  const contentGrid=document.querySelector('#contentGrid');
  if(contentGrid){
    window.__workspaceRender.subscribe('content','series-actions',ensureDraftActions);
  }

  function mount(){if(!ensurePanel())return;refresh()}
  mount();document.addEventListener('DOMContentLoaded',mount);
})();
