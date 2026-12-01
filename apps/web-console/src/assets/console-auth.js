(() => {
  'use strict';
  const nativeFetch = window.fetch.bind(window);
  const base = String(window.__workflowRuntimeConfig?.apiBase || 'http://127.0.0.1:8000').replace(/\/$/, '');
  const apiOrigin = new URL(base).origin;
  // Development without authentication has no credentialed CORS response.
  // Missing configuration keeps the secure, authenticated default.
  const sessionCredentials = window.__workflowRuntimeConfig?.authenticationRequired === false ? 'same-origin' : 'include';
  const labels = {owner:'管理员', editor:'编辑', reviewer:'审核', operator:'运营', viewer:'只读'};
  let session = null, overlay, identity, errorText = '', initialized, expiredUserId = null;
  const ready = new Promise(resolve => { initialized = resolve; });
  document.documentElement.classList.add('console-auth-pending');

  window.__consoleCan = permission => session?.authentication_required === false || Boolean(session?.user && (session.user.roles.includes('owner') || session.user.permissions.includes(permission)));
  window.__consoleIsOwner = () => Boolean(session?.authenticated && session.user?.roles.includes('owner'));

  function paint() {
    if (!overlay) return;
    const locked = !session || (session.authentication_required && !session.authenticated);
    overlay.hidden = !locked;
    document.documentElement.classList.toggle('console-auth-locked', Boolean(locked));
    document.documentElement.classList.remove('console-auth-pending');
    const shell = document.querySelector('.shell');
    if (shell) shell.inert = Boolean(locked);
    overlay.querySelector('[data-auth-error]').textContent = errorText;
    overlay.querySelector('[data-auth-help]').textContent = session?.configured === false && session?.authentication_required
      ? '还没有控制台用户。请在本机运行用户管理命令创建管理员后登录。'
      : '使用你的控制台身份登录。平台账号的登录仍在各自专用浏览器中完成。';
    identity.hidden = !session?.authenticated;
    identity.querySelector('span').textContent = session?.user ? `${session.user.username} · ${session.user.roles.map(role => labels[role] || role).join(' / ')}` : '';
    if (locked) overlay.querySelector('[name=username]')?.focus();
    document.dispatchEvent(new Event('workflow-console-auth-changed'));
  }

  async function refresh() {
    const controller = new AbortController();
    const timeout = setTimeout(() => controller.abort(), 6000);
    try {
      const response = await nativeFetch(`${base}/internal/auth/session`, {credentials:sessionCredentials, cache:'no-store', signal:controller.signal});
      if (!response.ok) throw new Error('身份服务未就绪，请确认后台已更新并启动。');
      const data = (await response.json()).data;
      if (typeof data?.authentication_required !== 'boolean') throw new Error('身份服务响应无效，请检查后台版本。');
      session = data;
      errorText = '';
    } catch (error) {
      session = {authentication_required:true, authenticated:false};
      errorText = error.name === 'AbortError' ? '身份服务连接超时，请检查后台连接。' : error.message || '无法连接身份服务，请检查后台连接。';
    } finally {
      clearTimeout(timeout);
      initialized();
      paint();
    }
  }

  window.fetch = async (input, init = {}) => {
    const url = new URL(input instanceof Request ? input.url : String(input), location.href);
    // Never attach console cookies/CSRF to a model endpoint or another service.
    if (url.origin !== apiOrigin) return nativeFetch(input, init);
    await ready;
    if (session.authentication_required && !session.authenticated) {
      return new Response(JSON.stringify({detail:{code:'AUTH_REQUIRED',message:'请先登录控制台'}}), {status:401,headers:{'Content-Type':'application/json'}});
    }
    const method = String(init.method || (input instanceof Request ? input.method : 'GET')).toUpperCase();
    const headers = new Headers(init.headers || (input instanceof Request ? input.headers : undefined));
    if (session.authentication_required && !['GET','HEAD','OPTIONS'].includes(method)) headers.set('X-CSRF-Token', session.csrf_token);
    const response = await nativeFetch(input, {...init, headers, credentials:session.authentication_required ? 'include' : init.credentials});
    if (response.status === 401 && session.authentication_required) {
      expiredUserId = session.user?.id || expiredUserId;
      session = {...session, authenticated:false, user:null, csrf_token:null};
      errorText = '登录已失效，请重新登录。未提交的内容仍保留在当前页面。';
      paint();
    } else if (response.status === 403 && session.authentication_required) {
      response.clone().json().then(body => { if (typeof window.toast === 'function') window.toast(body?.detail?.message || '当前身份没有此操作权限'); }).catch(() => {});
    }
    return response;
  };

  function mount() {
    overlay = document.createElement('section');
    overlay.className = 'console-auth-overlay';
    overlay.setAttribute('role', 'dialog');
    overlay.setAttribute('aria-modal', 'true');
    overlay.setAttribute('aria-labelledby', 'consoleAuthTitle');
    overlay.innerHTML = '<form class="console-auth-card"><h1 id="consoleAuthTitle">登录工作台</h1><p data-auth-help></p><label>用户名<input name="username" autocomplete="username" required maxlength="64"></label><label>密码<input name="password" type="password" autocomplete="current-password" required maxlength="128"></label><div class="console-auth-error" data-auth-error role="alert" aria-live="polite"></div><button type="submit">登录</button><button class="console-auth-retry" type="button" data-auth-retry>重新检查连接</button></form>';
    document.body.appendChild(overlay);
    identity = document.createElement('div');
    identity.className = 'console-identity';
    identity.innerHTML = '<span></span><button type="button">退出登录</button>';
    (document.querySelector('.top-actions') || document.body).appendChild(identity);
    overlay.querySelector('[data-auth-retry]').addEventListener('click', refresh);
    overlay.querySelector('form').addEventListener('submit', async event => {
      event.preventDefault();
      const button = overlay.querySelector('[type=submit]');
      const password = overlay.querySelector('[name=password]');
      button.disabled = true;
      try {
        const response = await nativeFetch(`${base}/internal/auth/login`, {method:'POST',credentials:'include',headers:{'Content-Type':'application/json'},body:JSON.stringify({username:overlay.querySelector('[name=username]').value.trim(),password:password.value})});
        password.value = '';
        const payload = await response.json();
        if (!response.ok) throw new Error(payload?.detail?.message || '登录失败');
        session = payload.data;
        errorText = '';
        if (expiredUserId && expiredUserId === session.user?.id) {
          // Same-user reauthentication preserves unsaved edits without replaying
          // writes. A later explicit save still checks the server revision.
          expiredUserId = null;
          paint();
          if (typeof window.health === 'function') window.health();
        } else {
          // A different identity always starts from freshly hydrated state.
          location.reload();
        }
      } catch (error) {
        errorText = error.message || '登录失败，请检查连接。';
        paint();
      } finally {
        password.value = '';
        button.disabled = false;
      }
    });
    identity.querySelector('button').addEventListener('click', async () => {
      try {
        const response = await nativeFetch(`${base}/internal/auth/logout`, {method:'POST',credentials:'include',headers:{'X-CSRF-Token':session.csrf_token}});
        if (!response.ok && response.status !== 401) throw new Error('退出失败，请稍后重试。');
        session = {...session, authenticated:false, user:null, csrf_token:null};
        expiredUserId = null;
        errorText = '';
        paint();
      } catch (error) {
        if (typeof window.toast === 'function') window.toast(error.message);
      }
    });
    paint();
  }
  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', mount);
  else mount();
  refresh();
})();
