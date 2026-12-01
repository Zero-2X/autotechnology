/* UI routes only. Owner: team/web-console. Navigation never executes business actions. */
(() => {
  'use strict';
  const labels = {overview:'工作台',content:'内容库',sources:'来源库',publishing:'发布队列',inbox:'评论与私信',accounts:'账号',settings:'设置',tasks:'运营任务',pilot:'试点与排期'};
  const routes = Object.fromEntries(Object.entries(labels).map(([view,label])=>[view,{view,label}]));
  for (const [filter,label] of Object.entries({draft:'草稿',review:'待审核',ready:'待发布',submitted:'待平台回执',published:'已发布'})) {
    routes[`content/${filter}`]={view:'content',label,filter};
  }
  Object.assign(routes,{
    sources:{view:'sources',label:'来源库',parent:'content'},
    'publishing/recovery':{view:'publishing',label:'发布恢复',target:'.browser-recovery'},
    'accounts/health':{view:'accounts',label:'账号健康与停止',target:'.account-health'},
    'inbox/manual':{view:'inbox',label:'人工处理',target:'#manualInbox'},
    'settings/operations':{view:'settings',label:'运营规则',target:'#operationsPolicyCard'},
    'settings/knowledge':{view:'settings',label:'知识与试答',target:'#editorialSupportControls'},
    'settings/backup':{view:'settings',label:'业务导入与导出',target:'#workflowBackupCard'}
  });
  const context = {
    content:[['content','全部内容'],['content/review','待审核'],['sources','来源库']],
    sources:[['content','全部内容'],['content/review','待审核'],['sources','来源库']],
    publishing:[['publishing','发布队列'],['publishing/recovery','发布恢复']],
    accounts:[['accounts','账号列表'],['accounts/health','健康与停止']],
    inbox:[['inbox','自动回复'],['inbox/manual','人工处理']],
    settings:[['settings','常用设置'],['settings/operations','运营规则'],['settings/knowledge','知识与试答'],['settings/backup','数据备份']]
  };
  let current='overview', dialog;
  const known = key => typeof key==='string' && Object.hasOwn(routes,key);
  const editing = () => document.querySelector('#modalBackdrop')?.classList.contains('open');

  function hashFor(key,replace=false) {
    const hash='#/'+key;
    if(location.hash===hash)return true;
    try{history[replace?'replaceState':'pushState'](null,'',hash);return true}
    catch{location.hash=hash;return false}
  }
  function reveal(target) {
    for(let node=target;node;node=node.parentElement)if(node.tagName==='DETAILS')node.open=true;
  }
  function paint(key,{focus=true,render=true}={}) {
    const route=routes[key];current=key;
    if(dialog?.open)dialog.close();
    if(route.view==='content')document.querySelector('#contentFilter').value=route.filter||'all';
    if(render)renderWorkspaceView(route.view);
    const view=document.getElementById('view-'+route.view);
    const heading=view.querySelector('.page-head h1');
    if(heading){heading.id='workspace-title-'+route.view;heading.tabIndex=-1;heading.textContent=labels[route.view];view.setAttribute('aria-labelledby',heading.id)}
    const description=view.querySelector('[data-simple-description]');
    if(description)description.textContent=description.dataset.simpleDescription;
    document.querySelector('#crumbLabel').textContent=route.parent?`${labels[route.parent]} / ${route.label}`:route.label===labels[route.view]?route.label:`${labels[route.view]} / ${route.label}`;
    document.title=`${route.label} · AK Studio`;
    document.querySelectorAll('.nav-btn[data-view]').forEach(button=>{
      const selected=button.dataset.view===(route.parent||route.view);
      button.classList.toggle('active',selected);
      if(selected)button.setAttribute('aria-current','page');else button.removeAttribute('aria-current');
    });
    document.querySelectorAll('[data-workspace-route]').forEach(link=>{
      if(link.dataset.workspaceRoute===key)link.setAttribute('aria-current','page');else link.removeAttribute('aria-current');
    });
    document.querySelectorAll('.workspace-tools-trigger').forEach(button=>{
      button.classList.toggle('active',['tasks','pilot'].includes(route.view));
      button.title=['tasks','pilot'].includes(route.view)?`任务与工具 · ${route.label}`:'任务与工具';
    });
    const target=route.target?document.querySelector(route.target):null;
    if(target)reveal(target);
    document.dispatchEvent(new CustomEvent('workspace:navigate',{detail:{view:route.view,route:key}}));
    if(focus&&!editing())requestAnimationFrame(()=>{
      // A later route or editor opening supersedes this scheduled focus.
      if(current!==key||editing())return;
      const summary=target?.closest('details')?.querySelector(':scope>summary');
      const destination=summary||target?.querySelector('h2,h3')||target||heading;
      if(destination){destination.tabIndex=-1;destination.focus({preventScroll:true})}
      if(target)target.scrollIntoView({block:'start',behavior:'instant'});
      else window.scrollTo({top:0,behavior:'instant'});
    });
  }
  function go(key,options={}) {
    key=known(key)?key:'overview';
    if(window.__contentEditorPage?.beforeNavigate(key)===false){hashFor(current,true);return false}
    if(hashFor(key,options.replace))paint(key,options);
  }
  function fromHash() {
    const key=location.hash.startsWith('#/')?location.hash.slice(2):'';
    go(known(key)?key:'overview',{replace:true});
  }
  function mount() {
    dialog=document.querySelector('#workspaceNavigationDialog');
    document.querySelectorAll('.workspace-primary-nav .nav-btn').forEach(button=>{
      const label=labels[button.dataset.view];
      button.querySelector('span:last-child').textContent=label;
      button.setAttribute('aria-label',label);button.title=label;button.dataset.label=label;
    });
    for(const view of ['tasks','pilot']){
      const button=dialog.querySelector(`[data-view="${view}"]`);
      button.setAttribute('aria-label',labels[view]);button.title=labels[view];
    }
    for(const [view,items] of Object.entries(context)){
      const host=document.querySelector(`#view-${view} .page-head`);
      if(!host)continue;
      const nav=document.createElement('nav');nav.className='workspace-context-nav';nav.setAttribute('aria-label',labels[view]+'入口');
      for(const [key,label] of items){const link=document.createElement('a');link.href='#/'+key;link.dataset.workspaceRoute=key;link.textContent=label;nav.append(link)}
      host.after(nav);
    }
    const triggers=document.querySelectorAll('.workspace-tools-trigger');
    triggers.forEach(button=>{
      button.setAttribute('aria-expanded','false');
      button.addEventListener('click',()=>{if(!dialog.open)dialog.showModal();triggers.forEach(node=>node.setAttribute('aria-expanded','true'))});
    });
    dialog.addEventListener('close',()=>triggers.forEach(button=>button.setAttribute('aria-expanded','false')));
    dialog.querySelector('[data-workspace-close]').addEventListener('click',()=>dialog.close());
    document.addEventListener('click',event=>{
      const link=event.target.closest('[data-workspace-route]');
      if(!link||event.button!==0||event.metaKey||event.ctrlKey||event.shiftKey||event.altKey)return;
      event.preventDefault();go(link.dataset.workspaceRoute);
    });
    document.querySelector('#contentFilter').addEventListener('change',event=>{
      const key=event.target.value==='all'?'content':`content/${event.target.value}`;
      go(key,{focus:false,render:false});
    });
    window.addEventListener('hashchange',fromHash);
    fromHash();
  }
  window.__workspaceNavigation={go,get current(){return current}};
  if(document.readyState==='loading')document.addEventListener('DOMContentLoaded',mount);else mount();
})();
