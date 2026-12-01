/* Home controls use the same persisted operations policy as the queue. */
(() => {
  const panel = document.createElement('section');
  panel.id = 'automationHome';
  panel.className = 'panel';
  panel.innerHTML = `<div class="panel-head"><div><h2>自动发布</h2><p data-run role="status">正在读取发布设置…</p></div>
    <button class="primary-btn" data-toggle disabled>读取中</button></div>
    <div class="panel-body"><p data-generation hidden></p><div data-setup hidden><p data-setup-note></p><button class="ghost-btn" data-setup-action></button></div><p data-next></p><button class="tiny-btn" data-edit hidden>编辑待发稿件</button>
    <button class="tiny-btn" data-requeue hidden>用当前稿件重新排队</button>
    <p data-last></p><button class="text-link" data-work-nav="publishing">管理发布队列 →</button>
    <p role="alert" data-error></p></div>
    <div class="panel-head"><div><h2>抖音自动回复</h2><p data-reply-state>正在读取账号配置…</p></div>
    <button class="ghost-btn" data-work-nav="inbox">管理自动回复</button></div>
    <div class="panel-body"><div data-reply-accounts></div><p data-reply-error role="alert"></p><p data-receipt>正在读取回复记录…</p></div>`;
  document.querySelector('#calmHome').before(panel);
  const field = name => panel.querySelector('[data-' + name + ']');
  document.addEventListener('douyin:unavailable', ({detail}) => {
    field('reply-state').textContent = detail || '无法读取自动回复，请检查后台连接。';
    field('reply-accounts').replaceChildren();
    field('receipt').textContent = '回复记录读取失败';
  });
  document.addEventListener('douyin:automation', ({detail}) => {
    const accounts = Object.entries(detail.controls?.accounts || {}).filter(([,config]) => config.enabled)
      .map(([id]) => state.accounts.find(account => account.id === id)?.name || id);
    const active = accounts.length && detail.browser_reply_enabled && detail.scheduler_enabled;
    field('reply-state').textContent = accounts.length
      ? (active ? '已开启 · ' : '后台已暂停 · ') + accounts.join('、')
      : '尚未开启。选择账号和已发布作品后即可开启。';
    const buttons = field('reply-accounts');
    buttons.replaceChildren();
    for (const [id, config] of Object.entries(detail.controls?.accounts || {})) {
      if (!config.content_ids?.length) continue;
      const button = document.createElement('button');
      button.className = 'ghost-btn';
      button.dataset.account = id;
      button.dataset.enable = String(!config.enabled);
      const account = state.accounts.find(row => row.id === id);
      button.textContent = (config.enabled ? '暂停回复 · ' : '启动回复 · ') + (account?.name || id);
      buttons.append(button);
    }
    const latest = detail.latest_verified_reply || (detail.comments || []).filter(comment => comment.status === 'verified')
      .sort((left,right) => String(right.attempted_at || '').localeCompare(String(left.attempted_at || '')))[0];
    field('receipt').textContent = latest
      ? '最近已确认回复 · ' + latest.author + '：' + latest.message + '　回复：' + latest.reply
      : '暂无已确认的回复';
  });
  document.addEventListener('studio:jobs', ({detail:jobs}) => {
    const job = jobs.find(job => ['running','queued','failed','interrupted'].includes(job.status));
    const note = field('generation');
    note.hidden = !job;
    if (job) {
      const labels = {running:'正在生成',queued:'等待生成',failed:'生成失败',interrupted:'生成中断'};
      note.textContent = [labels[job.status],job.command.topic,
        '完成 '+job.batches.filter(batch => batch.completed).length+'/'+job.batches.length+' 批',
        job.error?.message].filter(Boolean).join(' · ');
    }
  });
  let savingReply = false;
  field('reply-accounts').addEventListener('click', async event => {
    const button = event.target.closest('button[data-account]');
    if (!button || savingReply) return;
    savingReply = true;
    button.disabled = true;
    try {
      const policy = await request('operations/policy');
      const controls = policy.reply_controls;
      const id = button.dataset.account;
      if (!controls?.accounts?.[id]?.content_ids?.length) throw new Error('请先选择这个账号需要回复的作品。');
      const accounts = {...controls.accounts, [id]:{...controls.accounts[id], enabled:button.dataset.enable === 'true'}};
      await request('operations/policy', {method:'PUT', headers:{'Content-Type':'application/json'},
        body:JSON.stringify({...policy, reply_controls:{...controls, accounts},
          allow_browser_reply:Object.values(accounts).some(account => account.enabled)})});
      field('reply-error').textContent = '';
      document.querySelector('#dyRefreshReplies').click();
    } catch (error) {
      field('reply-error').textContent = error.message;
    } finally {
      savingReply = false;
      button.disabled = false;
    }
  });
  let enabled, next, busy = false;

  async function request(path, options) {
    const base = String(state.settings.apiBase || 'http://127.0.0.1:8000').replace(/\/$/, '');
    const response = await fetch(base + '/internal/' + path, options);
    if (!response.ok) throw new Error('连接失败，请检查后台连接和账号权限。');
    return (await response.json()).data;
  }
  function describe(row) {
    const content = state.contents.find(item => item.id === row.content_id);
    const account = state.accounts.find(item => item.id === (row.account_id || row.requested_account));
    return [content?.title || row.content_id, row.platform, account?.name || '由后台分配账号'].join(' · ');
  }
  async function refresh(change = false) {
    if (busy || !serverStateLoaded) return;
    busy = true;
    field('toggle').disabled = true;
    try {
      if (change) {
        const policy = await request('operations/policy');
        const desired = !enabled;
        await request('operations/policy', {method:'PUT', headers:{'Content-Type':'application/json'},
          body:JSON.stringify({...policy, allow_browser_submit: desired || policy.allow_browser_submit,
            automation_controls:{...policy.automation_controls, continuous_publish_enabled:desired}})});
        document.dispatchEvent(new Event('home:publish-policy'));
      }
      const queue = await request('content/queue');
      enabled = queue.controls.continuous_publish_enabled === true;
      next = Object.hasOwn(queue, 'next_queue_id') ? queue.items.find(row => row.id === queue.next_queue_id)
        : queue.items.find(row => row.status === 'queued');
      next ||= queue.items.find(row => row.status === 'needs_update');
      const last = queue.items.filter(row => row.submitted_at).sort((a,b) => b.submitted_at.localeCompare(a.submitted_at))[0];
      field('run').textContent = queue.emergency_stop ? '全局已暂停，可在运营设置中查看原因' : enabled ? '已开启，后台按发布规则检查队列' : '已暂停，新稿件会留在队列中';
      field('toggle').textContent = enabled ? '暂停自动发布' : '启动自动发布';
      const accounts = state.accounts.filter(account => account.status !== 'demo');
      const connected = accounts.some(account => account.status === 'connected');
      field('setup').hidden = connected;
      field('setup-note').textContent = accounts.length ? '先登录要发布的平台账号，再开始发布。' : '先添加你要用来发布内容的平台账号。';
      field('setup-action').textContent = accounts.length ? '连接平台账号' : '添加第一个账号';
      field('setup-action').onclick = () => accounts.length ? window.__workspaceNavigation.go('accounts') : openModal('account');
      field('next').textContent = next ? '队首稿件 · ' + describe(next) + (next.reason ? ' · ' + next.reason : '') : '还没有待发稿件。到发布队列选择内容和平台即可加入。';
      field('edit').hidden = !next || !state.contents.some(item => item.id === next.content_id);
      field('requeue').hidden = next?.status !== 'needs_update' || field('edit').hidden;
      field('last').textContent = last ? '最近发布任务 · ' + describe(last) + ' · ' + ({verified:'已发布',submitted:'等待回执',outcome_unknown:'需要回查',dispatching:'正在提交',verification_required:'等待平台验证',needs_update:'需要修改稿件'}[last.status] || last.reason || '处理中') : '暂无提交记录';
      field('error').textContent = '';
    } catch (error) {
      enabled = undefined;
      field('run').textContent = '发布状态待确认';
      field('toggle').textContent = '重新读取';
      field('error').textContent = error.message;
    } finally {
      busy = false;
      field('toggle').disabled = false;
    }
  }
  field('toggle').onclick = () => refresh(enabled !== undefined);
  field('edit').onclick = () => next && window.__contentEditorPage?.open(next.content_id, field('edit'));
  field('requeue').onclick = async () => {
    const row = next;
    if (!row || row.status !== 'needs_update') return;
    const button = field('requeue');
    button.disabled = true;
    try {
      if (!save()) throw new Error('先完成草稿加载，再重新排队。');
      clearTimeout(window.__syncTimer);
      if (!await syncState()) throw new Error('草稿还未同步，请先保存修改。');
      await request('content/queue', {method:'POST', headers:{'Content-Type':'application/json'},
        body:JSON.stringify({content_id:row.content_id, platform:row.platform, account_id:row.requested_account})});
      await refresh();
    } catch (error) { field('error').textContent = error.message }
    finally { button.disabled = false }
  };
  const visibleRefresh = () => {
    if (panel.closest('.view').classList.contains('active') && !document.hidden) refresh();
  };
  document.addEventListener('workspace:navigate', visibleRefresh);
  setInterval(visibleRefresh, 5000);
  visibleRefresh();
})();
