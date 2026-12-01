/* One completion hook per view; components run after legacy renderers finish. */
(() => {
  'use strict';
  const components={content:new Map(),publishing:new Map(),accounts:new Map(),settings:new Map(),modal:new Map()};
  function notify(view){for(const render of components[view].values())render()}
  window.__workspaceRender={
    notifyModal(){
      if(document.querySelector('#modalContentTitle')){
        const button=document.querySelector('#confirmModal');
        if(button&&button.textContent!=='生成中…')button.textContent='生成并保存';
      }
      notify('modal');
    },
    subscribe(view,name,render){
      if(!components[view])throw new Error('Unknown workspace view: '+view);
      components[view].set(name,render);render();
      return ()=>{if(components[view].get(name)===render)components[view].delete(name)};
    },
  };
  for(const [view,name] of [['content','renderContent'],['publishing','renderPublish'],['accounts','renderAccounts'],['settings','loadSettings']]){
    const original=window[name];
    if(typeof original!=='function')continue;
    window[name]=function(){
      const result=original.apply(this,arguments);
      if(view==='content'){window.renderContentExtensions?.();window.renderContentQuality?.()}
      if(view==='publishing')window.renderPublishActionGroups?.();
      notify(view);return result;
    };
  }
  window.renderContentExtensions?.();window.renderContentQuality?.();window.renderPublishActionGroups?.();
  if(window.ensureAccountDeleteButtons)window.__workspaceRender.subscribe('accounts','account-delete',window.ensureAccountDeleteButtons);
  if(window.renderPlatformRouteBoard)window.__workspaceRender.subscribe('publishing','platform-routes',window.renderPlatformRouteBoard);
  if(window.renderWorkspaceAssetShelf)window.__workspaceRender.subscribe('content','asset-shelf',window.renderWorkspaceAssetShelf);
})();
