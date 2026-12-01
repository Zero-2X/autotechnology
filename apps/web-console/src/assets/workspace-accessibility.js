/* Names and focus behavior only; no business actions or form values change. */
(() => {
  'use strict';
  const sheet=document.createElement('link');sheet.rel='stylesheet';sheet.href='assets/workspace-accessibility.css';
  const ready=new Promise(resolve=>sheet.addEventListener('load',resolve,{once:true}));document.head.append(sheet);
  let sequence=0,current=null,lastTrigger=null;
  const dialogs=new Set(),observed=new WeakSet(),returns=new WeakMap(),isolation=new Map();
  const visible=node=>node?.isConnected&&node.checkVisibility()&&node.getClientRects().length>0;
  const authLocked=()=>document.documentElement.matches('.console-auth-locked,.console-auth-pending');
  function id(node){if(!node.id){do{sequence++}while(document.getElementById('workspace-field-'+sequence));node.id='workspace-field-'+sequence}return node.id}
  function refresh(root=document){
    for(const label of root.querySelectorAll('label:not([for])')){
      const fields=label.parentElement.querySelectorAll('input:not([type=hidden]),select,textarea');
      if(fields.length===1&&!fields[0].labels?.length)label.htmlFor=id(fields[0]);
    }
    for(const region of root.querySelectorAll('.table-wrap,.account-table-viewport')){
      if(!region.hasAttribute('tabindex'))region.tabIndex=0;
      region.setAttribute('role','region');
      if(!region.hasAttribute('aria-label')){
        const title=region.querySelector('caption')?.textContent||region.closest('.panel,section')?.querySelector('h2,h3')?.textContent||'数据';
        region.setAttribute('aria-label',title.trim()+'表格，可横向滚动');
      }
    }
  }
  function focusables(dialog){return [...dialog.querySelectorAll('a[href],button,input,select,textarea,[tabindex]')].filter(node=>visible(node)&&!node.disabled&&!node.closest('[inert]')&&node.tabIndex>=0)}
  function enter(dialog){
    const fields=focusables(dialog),first=fields.find(node=>node.matches('input:not([type=checkbox]):not([type=radio]),select,textarea'))||fields[0]||dialog;
    if(first===dialog&&!dialog.hasAttribute('tabindex'))dialog.tabIndex=-1;
    first.focus({preventScroll:true});
  }
  function release(){
    for(const [root,previous] of isolation)if(root.isConnected)root.inert=previous||(root.matches('.shell')&&authLocked());
    isolation.clear();
  }
  function bodyRoot(node){while(node.parentElement&&node.parentElement!==document.body)node=node.parentElement;return node}
  function isolate(dialog){
    release();document.documentElement.classList.toggle('workspace-dialog-open',Boolean(dialog));if(!dialog)return;
    const roots=new Set([document.querySelector('.shell'),document.querySelector('.workspace-skip-link'),...[...dialogs].filter(node=>node.isConnected).map(bodyRoot)]);
    for(const root of roots){
      if(!root||root.contains(dialog)||root===document.body)continue;
      const previous=root.inert&&!(root.matches('.shell')&&authLocked());isolation.set(root,previous);root.inert=true;
    }
  }
  function priority(dialog){
    if(dialog.classList.contains('console-auth-overlay'))return 2000000;
    if(dialog.matches(':modal'))return 1000000;
    let value=0;for(let node=dialog;node&&node!==document.body;node=node.parentElement)value=Math.max(value,parseInt(getComputedStyle(node).zIndex)||0);
    return value;
  }
  function sync(){
    const login=[...dialogs].find(node=>node.classList.contains('console-auth-overlay')&&visible(node));
    if(login)for(const native of document.querySelectorAll('dialog[open]'))native.close();
    const next=[...dialogs].filter(visible).sort((a,b)=>priority(a)-priority(b)).at(-1)||null;
    if(next)refresh(next);
    if(next===current){isolate(next);return}
    const previous=current,restore=previous?returns.get(previous):null;
    if(next&&!returns.has(next)){
      const active=document.activeElement;
      const candidate=visible(active)&&active!==document.body&&!next.contains(active)?active:lastTrigger;
      returns.set(next,next.contains(candidate)?null:candidate);
    }
    current=next;isolate(next);
    if(previous&&!visible(previous))returns.delete(previous);
    if(previous&&!visible(previous)&&visible(restore)&&!restore.disabled&&!restore.closest('[inert]')&&(!next||next.contains(restore))){restore.focus({preventScroll:true});return}
    if(next&&!next.contains(document.activeElement))enter(next);
    else if(!next&&previous&&(!visible(document.activeElement)||document.activeElement===document.body))document.querySelector('.view.active h1')?.focus({preventScroll:true});
  }
  // Observe overlay visibility only. Components continue to own their markup.
  const visibility=new MutationObserver(sync);
  function discover(){
    for(const dialog of document.querySelectorAll('[role=dialog],dialog')){
      dialogs.add(dialog);
      if(!dialog.hasAttribute('aria-label')&&!dialog.hasAttribute('aria-labelledby')){
        const heading=dialog.querySelector('h1,h2,h3');if(heading)dialog.setAttribute('aria-labelledby',id(heading));
      }
      for(let node=dialog;node&&node!==document.body;node=node.parentElement){
        if(observed.has(node))continue;observed.add(node);visibility.observe(node,{attributes:true,attributeFilter:['class','hidden','open']});
      }
    }
    sync();
  }
  new MutationObserver(discover).observe(document.body,{childList:true});
  document.addEventListener('click',event=>{const trigger=event.target.closest('button,a,summary,input,select,textarea');if(trigger)lastTrigger=trigger},true);
  document.addEventListener('focusin',event=>{if(current&&visible(current)&&!current.contains(event.target))enter(current)},true);
  document.addEventListener('keydown',event=>{
    if(!current||!visible(current))return;
    if(event.key==='Tab'){
      const nodes=focusables(current),first=nodes[0],last=nodes.at(-1);
      if(!nodes.length){event.preventDefault();enter(current)}
      else if(event.shiftKey&&(document.activeElement===first||!current.contains(document.activeElement))){event.preventDefault();last.focus()}
      else if(!event.shiftKey&&(document.activeElement===last||!current.contains(document.activeElement))){event.preventDefault();first.focus()}
    }
    if(event.key==='Escape'&&!current.matches('dialog')){
      const close=current.querySelector('#closeModal,button[aria-label="关闭"],[data-c10-close]');
      if(close){event.preventDefault();event.stopImmediatePropagation();close.click()}
    }
  },true);
  document.querySelector('.workspace-skip-link')?.addEventListener('click',event=>{event.preventDefault();document.querySelector('#workspaceMain')?.focus()});
  document.addEventListener('workspace:navigate',()=>refresh());
  for(const view of ['content','publishing','accounts','modal'])window.__workspaceRender.subscribe(view,'accessible-names',()=>refresh());
  window.__workspaceAccessibility={refresh,ready};refresh();discover();
})();
