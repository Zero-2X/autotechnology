/* Dedicated content editor view; delegates persistence and validation to the existing editor. */
(() => {
  'use strict';
  const $=selector=>document.querySelector(selector);
  const statusLabels={draft:'草稿',review:'待审批',ready:'可发布',submitted:'待平台回执',published:'已发布'};
  const statusTones={draft:'gray',review:'amber',ready:'blue',submitted:'purple',published:'green'};
  let page,form,saveButton,dirtyLabel,activeId='',baseline='',hiddenSiblings=[],returnFocus=null,entryRoute='content',previousTitle='';

  function editorMode(){try{return modalMode}catch{return ''}}
  function formSnapshot(){return [...form.querySelectorAll('input,textarea,select')].map(control=>`${control.id||control.dataset.editField||''}\u0000${control.value}`).join('\u0001')}
  function isDirty(){return Boolean(activeId)&&formSnapshot()!==baseline}
  function updateDirty(){
    const dirty=isDirty();
    saveButton.disabled=!dirty;
    dirtyLabel.textContent=dirty?'有未保存的修改':'没有未保存的修改';
    page.classList.toggle('content-editor-dirty',dirty);
    window.__workspaceStateView?.render();
  }
  function connectLabels(){
    let index=0;
    form.querySelectorAll('.field').forEach(field=>{
      const label=field.querySelector('label'),control=field.querySelector('input,textarea,select');
      if(!label||!control)return;
      if(!control.id)control.id=`content-editor-field-${index++}`;
      label.htmlFor=control.id;
    });
  }
  function addRegeneration(section,item,variant){
    const button=document.createElement('button');
    button.type='button';button.className='ghost-btn';button.textContent='重新生成这版文案';
    const status=document.createElement('p');status.setAttribute('role','status');
    section.append(button,status);
    button.onclick=async()=>{
      button.disabled=true;status.textContent='正在生成'+variant.platform+'文案…';
      const fields=[...section.querySelectorAll('[data-edit-field]')];
      const values=fields.map(control=>control.value);
      try{
        const source=item.sourceRecord||{}, brief=item.creativeBrief||{};
        const base=String(state.settings.apiBase||'http://127.0.0.1:8000').replace(/\/$/,'');
        const response=await fetch(base+'/internal/content/studio:generate',{method:'POST',headers:{'Content-Type':'application/json'},
          body:JSON.stringify({topic:item.generationTopic||item.title,platforms:[variant.platform],language:variant.locale||item.generation?.language||'zh-CN',
            library_snapshot_id:item.generation?.library_snapshot_id,topic_brief_id:item.generation?.topic_brief_id,audience:item.generation?.audience,
            source_text:source.excerpt||'',source_url:source.source_url||'',rights_basis:source.rights_basis||'',
            audience_type:brief.audience_type,content_form:brief.content_form,visual_style:brief.visual_style,writing_style:item.generation?.writing_style||state.settings.writingStyle})});
        const payload=await response.json();
        if(!response.ok)throw new Error(payload.detail?.message||'生成失败，请重试');
        const result=payload.data?.variants?.find(row=>row.platform===variant.platform);
        if(!result?.body)throw new Error('没有收到完整文案，请重试');
        if(!section.isConnected||activeId!==String(item.id))return;
        if(fields.some((control,index)=>control.value!==values[index]))throw new Error('生成期间你修改了这版文案，已保留手动修改。');
        for(const control of fields){
          const key=control.dataset.editField;
          if(key==='hashtags'&&Array.isArray(result.hashtags))control.value=result.hashtags.join(' ');
          else if(typeof result[key]==='string')control.value=result[key];
        }
        updateDirty();status.textContent='已生成，核对后保存修改。';
      }catch(error){status.textContent=error.message}finally{button.disabled=false}
    };
  }
  function mount(){
    const host=$('#view-content');if(!host)return;
    page=document.createElement('section');page.id='contentEditorPage';page.className='content-editor-page';page.hidden=true;
    page.setAttribute('role','region');page.setAttribute('aria-labelledby','contentEditorHeading');
    page.innerHTML=`<header class="content-editor-heading"><div><button class="content-editor-back" type="button" data-editor-back>← 返回内容库</button><span class="workspace-eyebrow">内容编辑</span><h1 id="contentEditorHeading" data-editor-heading tabindex="-1">编辑内容</h1><p data-editor-title></p></div><span class="status gray" data-editor-status></span></header><div class="content-editor-layout"><div class="content-editor-main"><div class="content-editor-form" data-editor-form></div></div><aside class="content-editor-aside"><section><span>目标账号</span><strong data-editor-account></strong><small data-editor-platforms></small></section><details class="workspace-fold"><summary>生成依据</summary><div data-editor-inputs></div></details><section><span>保存规则</span><p>此页只编辑和保存内容，不会发布到平台。</p><p>编辑会使原审批失效；已可发布内容会退回待审批。</p></section></aside></div><footer class="content-editor-actions"><span data-editor-dirty role="status" aria-live="polite">没有未保存的修改</span><button class="primary-btn" type="button" data-editor-save disabled>保存修改</button></footer>`;
    host.append(page);
    form=page.querySelector('[data-editor-form]');saveButton=page.querySelector('[data-editor-save]');dirtyLabel=page.querySelector('[data-editor-dirty]');
    page.addEventListener('input',updateDirty);page.addEventListener('change',updateDirty);
    page.addEventListener('click',event=>{if(event.target.closest('[data-editor-save]')){event.preventDefault();save()}});
  }
  function closePage({restoreFocus=true}={}){
    const hadLegacyEditor=editorMode()==='content-edit';
    activeId='';baseline='';page.hidden=true;page.removeAttribute('data-content-id');form.replaceChildren();
    for(const [node,wasHidden] of hiddenSiblings)if(node.isConnected)node.hidden=wasHidden;
    hiddenSiblings=[];page.classList.remove('content-editor-dirty');document.title=previousTitle;
    if(hadLegacyEditor)window.closeModal?.();
    if(restoreFocus){const destination=returnFocus?.isConnected?returnFocus:$('#contentSearch');destination?.focus({preventScroll:true})}
    returnFocus=null;
    window.__workspaceStateView?.render();
  }
  function leave({navigation=false}={}){
    if(!activeId)return true;
    if(isDirty()&&!window.confirm('有尚未保存的修改。确定离开并丢弃这些修改吗？'))return false;
    closePage({restoreFocus:!navigation});return true;
  }
  function open(id,trigger){
    if(!serverStateLoaded)return toast('后台数据尚未加载，请先重试连接');
    const item=state.contents.find(row=>String(row.id)===String(id));
    if(!item)return toast('找不到这份内容');
    if(['submitted','published'].includes(item.status))return toast('已提交或发布的内容请新建草稿，避免改写发布记录');
    if(activeId&&!leave())return;
    if(!$('#view-content').classList.contains('active'))window.__workspaceNavigation?.go('content');
    returnFocus=trigger||document.activeElement;entryRoute=window.__workspaceNavigation?.current||'content';previousTitle=document.title;
    window.closeModal?.();window.openEditor?.('content-edit',item.id);
    if(editorMode()!=='content-edit')return;
    const source=$('#modalBody');if(!source)return;
    form.replaceChildren(...[...source.childNodes]);source.replaceChildren();
    connectLabels();
    form.querySelectorAll('[data-edit-variant]').forEach(section=>{
      const variant=item.variants?.[Number(section.dataset.editVariant)];
      if(variant)addRegeneration(section,item,variant);
    });
    const account=state.accounts.find(row=>row.id===item.accountId||row.name===item.account||row.id===item.account);
    const platforms=[...new Set((item.variants||[]).map(variant=>variant.platform).filter(Boolean))];
    page.querySelector('[data-editor-title]').textContent=item.title||'无标题内容';
    const badge=page.querySelector('[data-editor-status]');badge.className=`status ${statusTones[item.status]||'gray'}`;badge.textContent=statusLabels[item.status]||item.status;
    page.querySelector('[data-editor-account]').textContent=item.account||account?.name||'未指定账号';
    page.querySelector('[data-editor-platforms]').textContent=platforms.length?platforms.join(' · '):(account?.platform||'尚未指定平台');
    const sourceRecord=item.sourceRecord||{}, brief=item.creativeBrief||{};
    const inputs=page.querySelector('[data-editor-inputs]');
    inputs.replaceChildren();
    for(const [label,value] of [
      ['主题',item.generationTopic],['资料来源',sourceRecord.source_url||sourceRecord.attribution],
      ['素材摘录',sourceRecord.excerpt],['生成要求',[item.generation?.audience,item.generation?.writing_style,brief.audience_type_label,brief.content_form_label,brief.visual_style_label].filter(Boolean).join(' · ')]
    ]){
      const line=document.createElement('p');
      line.textContent=label+'：'+(value||'未记录');
      inputs.append(line);
    }
    activeId=String(item.id);page.dataset.contentId=activeId;
    const host=$('#view-content');hiddenSiblings=[...host.children].filter(node=>node!==page).map(node=>[node,node.hidden]);
    hiddenSiblings.forEach(([node])=>{node.hidden=true});$('#modalBackdrop')?.classList.remove('open');page.hidden=false;
    baseline=formSnapshot();document.title=`${item.title||'编辑内容'} · AK Studio`;updateDirty();
    requestAnimationFrame(()=>{
      if(activeId!==String(item.id))return;
      window.scrollTo({top:0,behavior:'instant'});
      page.querySelector('[data-editor-heading]')?.focus({preventScroll:true});
    });
  }
  function save(){
    if(!activeId||!isDirty())return;
    if(!serverStateLoaded||stateSyncConflict||backupImportInProgress)return toast('后台数据尚未就绪或存在冲突，编辑内容已保留，请先核对工作区状态');
    if(window.__consoleCan&&!window.__consoleCan('resource:write'))return toast('当前身份不能编辑内容，表单已保留');
    if(editorMode()!=='content-edit')return toast('编辑状态已结束，请重新打开内容');
    const confirmButton=$('#confirmModal');if(!confirmButton)return toast('保存按钮不可用');
    confirmButton.click();
    if(editorMode()!=='content-edit')closePage({restoreFocus:true});
  }

  document.addEventListener('click',event=>{
    const openButton=event.target.closest?.('[data-content-editor-open]');
    if(openButton){event.preventDefault();event.stopImmediatePropagation();open(openButton.dataset.contentEditorOpen,openButton);return}
    if(!activeId)return;
    if(event.target.closest?.('[data-editor-back]')){event.preventDefault();event.stopImmediatePropagation();leave();return}
    const outside=event.target.closest?.('.nav-btn[data-view],[data-workspace-route],[data-go],#generateTop,#newTaskTop,#openAccountTop');
    if(outside&&!page.contains(outside)&&!leave({navigation:true})){event.preventDefault();event.stopImmediatePropagation()}
  },true);
  document.addEventListener('keydown',event=>{
    if(!activeId||event.key!=='Escape'||document.querySelector('dialog[open]')||$('#modalBackdrop')?.classList.contains('open'))return;
    event.preventDefault();event.stopImmediatePropagation();leave();
  },true);
  window.addEventListener('beforeunload',event=>{if(isDirty()){event.preventDefault();event.returnValue=''}});
  window.__contentEditorPage={open,get active(){return Boolean(activeId)},get dirty(){return isDirty()},beforeNavigate(route){return !activeId||route===entryRoute||leave({navigation:true})},recovery(){return activeId?{draft_id:activeId,fields:[...form.querySelectorAll('input,textarea,select')].map(control=>({field:control.dataset.editField||control.id,label:control.labels?.[0]?.textContent||control.id,group:control.closest('[data-edit-variant]')?.querySelector('.studio-section-head strong')?.textContent||'',value:control.value}))}:null},discardForReload(){if(activeId)closePage({restoreFocus:false})}};
  mount();
})();
