/* Present existing manual support controls without changing support actions. */
(() => {
  'use strict';
  const host=document.querySelector('#view-inbox .inbox-layout');
  const risk=document.querySelector('#replyRiskSelect');
  if(!host||!risk)return;
  host.classList.add('inbox-workspace');
  const panel=document.createElement('aside');panel.id='inboxThreadInfo';panel.className='panel inbox-thread-info';
  panel.setAttribute('aria-labelledby','inboxThreadInfoTitle');
  panel.innerHTML='<div class="panel-head"><h2 id="inboxThreadInfoTitle">处理信息</h2></div><div class="inbox-thread-info-body"><dl data-inbox-thread-facts></dl><div data-inbox-risk-slot></div><a href="#/settings/knowledge" data-workspace-route="settings/knowledge">客服知识与试答 ↗</a><p class="inbox-info-note">知识和发送资格由现有证据校验及账号授权规则核对。</p></div>';
  panel.querySelector('[data-inbox-risk-slot]').append(risk.closest('.field'));host.append(panel);
  const reply=document.querySelector('#replyText');
  if(reply&&!document.querySelector('label[for="replyText"]')){const label=document.createElement('label');label.htmlFor='replyText';label.textContent='回复草稿';reply.before(label)}
  function render(){
    const thread=state.inbox.find(item=>item.id===currentThread),facts=panel.querySelector('[data-inbox-thread-facts]');
    risk.disabled=!thread||['escalated','human_owned','sent_unverified','reply_submitted','done','verified'].includes(thread.status);
    const account=thread?inboxAccountForThread(thread):null;
    const rows=thread?[
      ['绑定账号',account?.name||'未绑定账号'],['平台',account?.platform||thread.platform||'未记录'],
      ['账号 ID',account?.id||'未绑定'],['平台消息 ID',thread.external_id||thread.externalId||'未记录，需人工核对'],
      ['处理状态',labels[thread.status]||thread.status||'待处理'],
      ['接手人',thread.humanHandoff?.owner||thread.humanHandoff?.accepted_by||'未记录'],
      ['转人工原因',thread.humanReviewReason||'未记录'],
    ]:[['会话','选择左侧会话查看处理信息']];
    facts.replaceChildren(...rows.map(([name,value])=>{const row=document.createElement('div'),dt=document.createElement('dt'),dd=document.createElement('dd');dt.textContent=name;dd.textContent=String(value);row.append(dt,dd);return row}));
  }
  const original=window.renderConversation;
  if(typeof original==='function')window.renderConversation=function(){const result=original.apply(this,arguments);render();return result};
  document.addEventListener('workspace:navigate',event=>{if(event.detail.view==='inbox')render()});
  render();
})();
