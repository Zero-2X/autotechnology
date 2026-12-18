'use strict';

import { safeHttpUrl } from './url.js';

/*
 * Hotspot desk client.
 *
 * Trust boundary: the only human voices on this page are the verbatim quotes
 * under 专家观点.  The 编辑部圆桌 section is AI-generated and is always
 * labelled as such; never merge the two sections or relabel one as the other.
 * Publishing always stops before the operator clicks Publish on the official
 * page (`auto_publish` is false server-side).
 */
const LOCAL_ORG_ID = '00000000-0000-4000-8000-000000000001';
const LOCAL_ACTOR_ID = '00000000-0000-4000-8000-000000000002';
const PLATFORMS = ['小红书', '抖音'];
const STATUS_LABELS = {
  detected: '待核验', verified: '已核验', unverified_source: '来源未通过',
  rejected: '已拒绝', promoted: '已采用',
};
const CATEGORY_LABELS = {
  new_model: '新模型', agent_capability: 'Agent 能力', landing: '技术落地', other: '其他',
};
const SOURCE_TYPE_LABELS = {
  official_blog: '官方博客', paper: '论文', interview: '访谈', social: '社交媒体',
  talk: '演讲', other: '其他',
};
const VERDICT_LABELS = { pass: '通过', warn: '提醒', reject: '拒绝' };
const DIMENSION_LABELS = {
  novelty: '新颖度', impact: '影响力', verifiability: '可核验性', timing_window: '时间窗口',
  accuracy: '准确性', depth: '深度', readability: '可读性',
  expert_citation_density: '专家引用密度', hook_strength: '钩子强度',
};
const DIMENSION_ORDER = [
  'novelty', 'impact', 'verifiability', 'timing_window',
  'accuracy', 'depth', 'readability', 'expert_citation_density', 'hook_strength',
];
const STAGE_LABELS = { verify: '来源核验', gather: '引用核验' };

const state = {
  items: [],
  selectedId: null,
  detail: null,
  csrf: '',
  authRequired: false,
  authenticated: false,
  devTenant: false,
};

const $ = (selector) => document.querySelector(selector);

function append(node, children) {
  for (const child of children.flat(Infinity)) {
    if (child === null || child === undefined || child === false) continue;
    node.append(child instanceof Node ? child : document.createTextNode(String(child)));
  }
}

function h(tag, attrs = {}, ...children) {
  const node = document.createElement(tag);
  for (const [key, value] of Object.entries(attrs)) {
    if (value === null || value === undefined || value === false) continue;
    if (key === 'class') node.className = value;
    else if (key === 'text') node.textContent = value;
    else if (key === 'dataset') Object.assign(node.dataset, value);
    else node.setAttribute(key, value === true ? '' : String(value));
  }
  append(node, children);
  return node;
}

// Only http(s) URLs become links.  Anything else (javascript:, data:, …)
// is rendered as plain text so a model-supplied URL cannot become an href.
function linkOrText(url, label = url) {
  const href = safeHttpUrl(url);
  const text = label || url || '';
  return href
    ? h('a', { href, target: '_blank', rel: 'noopener noreferrer' }, text)
    : h('span', {}, text);
}

function newKey() {
  if (globalThis.crypto && typeof globalThis.crypto.randomUUID === 'function') {
    return globalThis.crypto.randomUUID();
  }
  return `desk-${Date.now().toString(36)}-${Math.random().toString(36).slice(2, 12)}`;
}

function average(aggregate) {
  const values = Object.values(aggregate || {}).filter((value) => typeof value === 'number');
  if (!values.length) return null;
  return Math.round(values.reduce((sum, value) => sum + value, 0) / values.length);
}

function orderedEntries(record) {
  const keys = Object.keys(record || {});
  return [
    ...DIMENSION_ORDER.filter((key) => keys.includes(key)),
    ...keys.filter((key) => !DIMENSION_ORDER.includes(key)).sort(),
  ].map((key) => [key, record[key]]);
}

function round1(value) {
  return Number.isFinite(value) ? Math.round(value * 10) / 10 : value;
}

function fmtDay(item) {
  const stamp = item.detected_at || item.created_at || item.updated_at;
  return typeof stamp === 'string' && stamp.length >= 10 ? stamp.slice(0, 10) : '未知日期';
}

function fmtTime(value) {
  return typeof value === 'string' && value.length >= 19
    ? value.slice(0, 19).replace('T', ' ')
    : '';
}

function setPill(text, kind = '') {
  const pill = $('#api-state');
  pill.textContent = text;
  pill.className = `pill${kind ? ` ${kind}` : ''}`;
}

function showNotice(message, kind = '', action = null) {
  const notice = $('#notice');
  notice.replaceChildren();
  notice.className = `notice${kind ? ` ${kind}` : ''}`;
  if (!message) {
    notice.hidden = true;
    return;
  }
  notice.append(h('span', {}, message));
  if (action) {
    const button = h('button', { type: 'button', class: 'tiny ghost notice-action' }, action.label);
    button.addEventListener('click', action.onClick);
    notice.append(button);
  }
  notice.hidden = false;
}

async function request(path, { method = 'GET', body, idempotencyKey } = {}) {
  const headers = {};
  if (body !== undefined) headers['Content-Type'] = 'application/json';
  if (method !== 'GET') {
    if (state.csrf) headers['X-CSRF-Token'] = state.csrf;
    headers['Idempotency-Key'] = idempotencyKey || newKey();
  }
  // Development has no auth middleware to bind the local workspace identity,
  // so the page supplies the local org/actor ids it is served for.  When auth
  // is on, the server discards these and uses the session identity.
  if (state.devTenant) {
    headers['X-Org-Id'] = LOCAL_ORG_ID;
    headers['X-Actor-Id'] = LOCAL_ACTOR_ID;
  }
  let response;
  try {
    response = await fetch(path, {
      method,
      headers,
      body: body === undefined ? undefined : JSON.stringify(body),
      credentials: 'same-origin',
      cache: 'no-store',
    });
  } catch (error) {
    throw new Error(`无法连接后台服务：${error.message || '网络错误'}`);
  }
  let payload = null;
  try { payload = await response.json(); } catch { payload = null; }
  if (!response.ok) {
    const detail = payload ? payload.detail : null;
    const code = detail && typeof detail === 'object' ? detail.code : '';
    const message = (detail && typeof detail === 'object' && detail.message)
      || (typeof detail === 'string' ? detail : '')
      || `请求失败（HTTP ${response.status}）`;
    const error = new Error(code ? `${code}：${message}` : message);
    error.code = code || '';
    error.status = response.status;
    if (response.status === 401) {
      state.authenticated = false;
      showNotice('登录已失效。请重新登录控制台后刷新本页。', 'bad');
    }
    throw error;
  }
  return payload ? payload.data : null;
}

// -- session ---------------------------------------------------------------

async function loadSession() {
  const data = await request('/internal/auth/session');
  state.authRequired = Boolean(data && data.authentication_required);
  state.authenticated = Boolean(data && data.authenticated);
  state.csrf = (data && data.csrf_token) || '';
  // Dev mode has no session identity; see `request` above.
  state.devTenant = !state.authRequired;
  return data;
}

function lockForAuth() {
  setPill('需要登录', 'bad');
  showNotice('热点雷达需要控制台登录。请先在控制台登录，然后刷新此页。', 'bad', {
    label: '重新检查登录',
    onClick: () => boot(),
  });
  const run = $('#run-btn');
  const refresh = $('#refresh-btn');
  run.disabled = true;
  refresh.disabled = true;
  renderEmptyDetail('登录后才能查看热点。');
  renderEmptyActions();
}

// -- list ------------------------------------------------------------------

function statusBadge(status) {
  return h('span', { class: `badge s-${status || 'detected'}` },
    STATUS_LABELS[status] || status || '未知状态');
}

function scoreBadgeNodes(score) {
  const nodes = [];
  const hotspot = score && score.hotspot ? average(score.hotspot.aggregate) : null;
  const output = score && score.output ? average(score.output.aggregate) : null;
  if (hotspot !== null) nodes.push(h('span', { class: 'badge hotspot' }, `热点 ${hotspot}`));
  if (output !== null) nodes.push(h('span', { class: 'badge output' }, `产出 ${output}`));
  return nodes;
}

function renderList() {
  const list = $('#hotspot-list');
  list.replaceChildren();
  $('#list-count').textContent = state.items.length ? `${state.items.length} 条` : '';
  if (!state.items.length) {
    list.append(h('li', { class: 'empty-block' },
      h('div', { class: 'icon', 'aria-hidden': 'true' }, '◎'),
      h('p', { class: 'empty' }, '还没有热点。点右上角「扫描热点」开始第一次扫描。'),
    ));
    return;
  }
  for (const item of state.items) {
    const badges = h('span', { class: 'badges' },
      statusBadge(item.status), scoreBadgeNodes(item.score));
    const card = h('button', {
      type: 'button',
      class: `card${item.id === state.selectedId ? ' active' : ''}`,
      'aria-current': item.id === state.selectedId ? 'true' : 'false',
    },
      h('span', { class: 'title' }, item.title),
      h('span', { class: 'meta' },
        `${CATEGORY_LABELS[item.category] || item.category || '未分类'} · ${fmtDay(item)}`),
      badges,
    );
    card.addEventListener('click', () => { selectHotspot(item.id); });
    list.append(h('li', {}, card));
  }
}

async function loadList() {
  const params = new URLSearchParams({ limit: '100' });
  const status = $('#filter-status').value;
  const category = $('#filter-category').value;
  if (status) params.set('status', status);
  if (category) params.set('category', category);
  const data = await request(`/internal/hotspots?${params.toString()}`);
  state.items = Array.isArray(data && data.items) ? data.items : [];
  if (state.selectedId && !state.items.some((item) => item.id === state.selectedId)) {
    state.selectedId = null;
    state.detail = null;
    renderEmptyDetail();
    renderEmptyActions();
  }
  renderList();
}

async function selectHotspot(id) {
  state.selectedId = id;
  renderList();
  const pane = $('#detail');
  pane.replaceChildren(h('p', { class: 'empty' }, '正在读取热点详情…'));
  try {
    state.detail = await request(`/internal/hotspots/${encodeURIComponent(id)}`);
  } catch (error) {
    state.detail = null;
    pane.replaceChildren(h('p', { class: 'error' }, error.message));
    renderEmptyActions('无法读取详情。');
    return;
  }
  // The list endpoint does not include scores; once a detail is loaded, keep
  // its score on the list row so the badges fill in without extra requests.
  if (state.detail && state.detail.score) {
    const item = state.items.find((row) => row.id === id);
    if (item) item.score = state.detail.score;
    renderList();
  }
  renderDetail();
  renderActions();
}

// -- detail ----------------------------------------------------------------

function renderEmptyDetail(message = '从左侧选择一条热点，查看来源、专家引用、AI 圆桌与产出稿。') {
  $('#detail').replaceChildren(h('div', { class: 'empty-block' },
    h('div', { class: 'icon', 'aria-hidden': 'true' }, '☰'),
    h('p', { class: 'empty' }, message),
  ));
}

function renderEmptyActions(message = '选择一条热点后可在这里评分、拒绝或准备发布。') {
  $('#actions').replaceChildren(h('p', { class: 'empty' }, message));
}

function sourceSection(sources) {
  const section = h('section', { class: 'section sources' },
    h('h3', {}, '来源（服务器回抓核验）'),
    h('p', { class: 'section-note' }, '服务器已重新抓取每个链接；未通过核验的来源不会进入后续流程。'),
  );
  if (!sources.length) {
    section.append(h('p', { class: 'empty' }, '没有来源记录。'));
    return section;
  }
  for (const source of sources) {
    const url = source.url || '';
    const title = source.title || url || '未命名来源';
    const link = url ? linkOrText(url, title) : h('span', {}, title);
    const stateText = source.fetch_ok
      ? `已抓取${source.http_status ? ` · HTTP ${source.http_status}` : ''}${source.fetched_at ? ` · ${fmtTime(source.fetched_at)}` : ''}`
      : `未通过 · ${source.fetch_error || '尚未核验'}`;
    section.append(h('div', { class: 'source-item' },
      h('div', {}, link),
      h('div', { class: `who ${source.fetch_ok ? 'fetch-ok' : 'fetch-bad'}` }, stateText),
      url && source.title ? h('div', { class: 'who' }, url) : null,
    ));
  }
  return section;
}

function quoteSection(evidence) {
  const verified = evidence.filter((row) => row.quote_verified);
  const unverified = evidence.length - verified.length;
  const section = h('section', { class: 'section quotes' },
    h('h3', {}, '专家观点（逐字引用，可溯源）'),
    h('p', { class: 'section-note' }, '以下是真实人物的公开表述，已在其来源页面逐字命中；点击链接可回原文核对。'),
  );
  if (!verified.length) {
    section.append(h('p', { class: 'empty' }, '暂无通过逐字核验的专家引用。'));
  }
  for (const row of verified) {
    const who = [row.speaker, row.speaker_role, row.speaker_org].filter(Boolean).join(' · ');
    const typeLabel = SOURCE_TYPE_LABELS[row.source_type] || row.source_type || '';
    section.append(h('div', { class: 'quote-item' },
      h('p', { class: 'claim' }, `“${row.claim_quote}”`),
      h('div', { class: 'who' }, who || '未署名'),
      h('div', { class: 'who' },
        [typeLabel, row.published_at ? fmtDay({ detected_at: row.published_at }) : ''].filter(Boolean).join(' · ')),
      row.source_url
        ? h('div', {}, linkOrText(row.source_url, row.source_url))
        : null,
    ));
  }
  if (unverified > 0) {
    section.append(h('p', { class: 'section-note' },
      `另有 ${unverified} 条模型引用未在来源页面逐字命中，已丢弃，未参与圆桌与产出。`));
  }
  return section;
}

function seatCard(seat) {
  const verdict = seat.verdict || '';
  const dims = orderedEntries(seat.dimensions)
    .map(([key, value]) => `${DIMENSION_LABELS[key] || key} ${round1(value)}`)
    .join(' · ');
  return h('div', { class: 'seat' },
    h('div', { class: 'seat-head' },
      h('span', { class: 'seat-name' }, seat.persona || seat.seat_id || '席位'),
      h('span', { class: 'verdict ' + verdict }, VERDICT_LABELS[verdict] || verdict || '未知'),
    ),
    h('div', { class: 'seat-model' },
      [seat.seat_id, seat.model].filter(Boolean).join(' · ')),
    h('p', { class: 'rationale' }, seat.rationale || '（无理由说明）'),
    dims ? h('div', { class: 'seat-model' }, dims) : null,
    seat.dissent ? h('p', { class: 'dissent' }, `分歧：${seat.dissent}`) : null,
  );
}

function panelSection(panel) {
  const section = h('section', { class: 'section ai' },
    h('h3', {}, '编辑部圆桌（AI 生成，非真实专家）'),
    h('div', { class: 'ai-banner' }, 'AI 生成内容 · 不代表真实专家或当事人意见'),
  );
  if (!panel) {
    section.append(h('p', { class: 'empty' },
      '尚无 AI 圆桌结论。来源和专家引用全部通过核验后才会生成圆桌与评分。'));
    return section;
  }
  section.append(h('p', { class: 'consensus' }, `共识：${panel.consensus || '（未给出）'}`));
  section.append(h('p', { class: 'section-note' },
    `裁决：${VERDICT_LABELS[panel.decider_verdict] || panel.decider_verdict || '未知'}` +
    (panel.model_disclosure === 'ai_panel_not_human_experts' ? ' · 已标注为 AI 圆桌' : '')));
  for (const seat of panel.seats || []) section.append(seatCard(seat));
  if (Array.isArray(panel.dissent) && panel.dissent.length) {
    section.append(h('p', { class: 'section-note' },
      `分歧记录：${panel.dissent.map((row) => `${row.seat_id}：${row.note}`).join('；')}`));
  }
  return section;
}

function importedCover(draft, platform) {
  const assets = (draft && Array.isArray(draft.media_assets)) ? draft.media_assets : [];
  return assets.find((asset) => asset
    && asset.kind === 'cover'
    && asset.platform === platform
    && asset.source !== 'placeholder_svg'
    && /^data:image\/(jpeg|png|webp);base64,/.test(String(asset.data_uri || ''))) || null;
}

function readFileAsDataUrl(file) {
  return new Promise((resolve, reject) => {
    const reader = new FileReader();
    reader.onload = () => resolve(String(reader.result || ''));
    reader.onerror = () => reject(new Error('图片读取失败'));
    reader.readAsDataURL(file);
  });
}

function compressImage(file) {
  return new Promise((resolve, reject) => {
    const bitmap = new Image();
    const url = URL.createObjectURL(file);
    bitmap.onload = () => {
      URL.revokeObjectURL(url);
      const scale = Math.min(1, 1600 / Math.max(bitmap.naturalWidth, bitmap.naturalHeight));
      const canvas = document.createElement('canvas');
      canvas.width = Math.max(1, Math.round(bitmap.naturalWidth * scale));
      canvas.height = Math.max(1, Math.round(bitmap.naturalHeight * scale));
      canvas.getContext('2d').drawImage(bitmap, 0, 0, canvas.width, canvas.height);
      canvas.toBlob(async (blob) => {
        if (!blob) {
          reject(new Error('图片处理失败'));
          return;
        }
        try {
          resolve(await readFileAsDataUrl(blob));
        } catch (error) {
          reject(error);
        }
      }, 'image/jpeg', 0.85);
    };
    bitmap.onerror = () => {
      URL.revokeObjectURL(url);
      reject(new Error('图片无法解码'));
    };
    bitmap.src = url;
  });
}

function coverImportRow(hotspot, draft, platform) {
  const row = h('div', { class: 'cover-row' });
  const existing = importedCover(draft, platform);
  const status = h('span', { class: 'muted' },
    existing ? '已导入配图' : '将由系统生成主题配图（可手动更换）');
  const input = h('input', { type: 'file', accept: 'image/jpeg,image/png,image/webp', hidden: true });
  const button = h('button', { type: 'button', class: 'tiny' }, existing ? '更换配图' : '导入配图');
  const error = h('span', { class: 'error' });
  row.append(h('strong', {}, platform), status, button, input, error);
  button.addEventListener('click', () => input.click());
  input.addEventListener('change', async () => {
    const file = input.files && input.files[0];
    input.value = '';
    if (!file) return;
    button.disabled = true;
    error.textContent = '';
    try {
      const dataUri = await compressImage(file);
      await request(`/internal/hotspots/${encodeURIComponent(hotspot.id)}:cover`, {
        method: 'POST',
        body: { platform, data_uri: dataUri, source: 'operator_import' },
      });
      showNotice(`已导入 ${platform} 配图。`, 'ok');
      await selectHotspot(hotspot.id);
    } catch (failure) {
      error.textContent = failure.message;
      button.disabled = false;
    }
  });
  return row;
}

function draftSection(hotspot, draft) {
  const section = h('section', { class: 'section' }, h('h3', {}, '产出稿'));
  if (!draft || !Array.isArray(draft.variants) || !draft.variants.length) {
    section.append(h('p', { class: 'empty' }, '暂无产出稿。'));
    return section;
  }
  section.append(h('p', { class: 'section-note' },
    `草稿 ${draft.draft_id || ''} · 平台：${(draft.platforms || []).join(' / ') || '—'}`));
  for (const variant of draft.variants) {
    const cover = importedCover(draft, variant.platform);
    const coverBlock = h('div', { class: 'cover' });
    if (cover) {
      coverBlock.append(h('img', {
        src: cover.data_uri, alt: cover.alt || `${variant.platform} 配图`, class: 'cover-preview',
      }));
    }
    coverBlock.append(coverImportRow(hotspot, draft, variant.platform));
    const tags = Array.isArray(variant.hashtags) ? variant.hashtags.filter(Boolean) : [];
    const tagBlock = tags.length
      ? h('div', { class: 'tags' },
          h('span', { class: 'muted' }, '话题检索词（发布时从小红书候选中选真实热门话题）：'),
          ...tags.map((tag) => h('span', { class: 'tag-chip' },
            String(tag).startsWith('#') ? tag : `#${tag}`)))
      : null;
    section.append(h('div', { class: 'variant' },
      h('div', { class: 'variant-head' },
        h('strong', {}, variant.platform || '未标注平台'),
        variant.title ? h('span', { class: 'muted' }, variant.title) : null,
      ),
      h('div', { class: 'body' }, variant.body || ''),
      tagBlock,
      coverBlock,
    ));
  }
  const missingPlatforms = PLATFORMS.filter(
    (name) => !(draft.platforms || []).includes(name)
      && !draft.variants.some((variant) => variant.platform === name));
  if (missingPlatforms.length) {
    const expandButton = h('button', { type: 'button', class: 'tiny' },
      `补充 ${missingPlatforms.join(' / ')} 文案`);
    expandButton.addEventListener('click', async () => {
      expandButton.disabled = true;
      try {
        await request(`/internal/hotspots/${encodeURIComponent(hotspot.id)}:expand`, {
          method: 'POST', body: { platforms: missingPlatforms },
        });
        showNotice(`已补充 ${missingPlatforms.join(' / ')} 文案。`, 'ok');
        await selectHotspot(hotspot.id);
      } catch (failure) {
        showNotice(failure.message, 'bad');
        expandButton.disabled = false;
      }
    });
    section.append(expandButton);
  }
  return section;
}

function renderDetail() {
  const data = state.detail;
  const pane = $('#detail');
  pane.replaceChildren();
  if (!data || !data.hotspot) {
    renderEmptyDetail('详情为空。');
    return;
  }
  const hotspot = data.hotspot;
  const evidence = Array.isArray(data.evidence) ? data.evidence : [];
  const header = h('div', { class: 'detail-head' },
    h('h2', {}, hotspot.title),
    h('p', { class: 'summary' }, hotspot.summary || ''),
    h('div', { class: 'badges' },
      statusBadge(hotspot.status),
      h('span', { class: 'badge' }, CATEGORY_LABELS[hotspot.category] || hotspot.category || '未分类'),
      h('span', { class: 'badge' }, `检出 ${fmtDay(hotspot)}`),
      hotspot.deduplicated ? h('span', { class: 'badge' }, '去重命中') : null,
      hotspot.version ? h('span', { class: 'badge' }, `版本 ${hotspot.version}`) : null,
    ),
  );
  pane.append(header);
  pane.append(sourceSection(Array.isArray(hotspot.sources) ? hotspot.sources : []));
  pane.append(quoteSection(evidence));
  pane.append(panelSection(data.panel));
  pane.append(draftSection(hotspot, data.draft));
}

// -- actions ---------------------------------------------------------------

function scoreCard(label, score) {
  const card = h('div', { class: 'score-card' });
  card.append(h('div', { class: 'kind' }, label));
  if (!score || !score.aggregate) {
    card.classList.add('empty-card');
    card.append(h('div', {}, '尚未评分'));
    return card;
  }
  const total = average(score.aggregate);
  card.append(h('div', { class: 'total' }, total === null ? '—' : String(total)));
  const dims = h('div', { class: 'dims' });
  for (const [key, value] of orderedEntries(score.aggregate)) {
    dims.append(h('div', { class: 'dim' },
      h('span', {}, DIMENSION_LABELS[key] || key),
      h('b', {}, String(round1(value))),
    ));
  }
  card.append(dims);
  if (score.scoring_version) {
    card.append(h('div', { class: 'kind' }, score.scoring_version));
  }
  return card;
}

function rejectBlock(hotspot) {
  const section = h('div', { class: 'action-block' }, h('h3', {}, '拒绝热点'));
  const textarea = h('textarea', {
    rows: '2', maxlength: '2048', placeholder: '拒绝原因（会写入审计事件）',
    'aria-label': '拒绝原因',
  });
  const error = h('p', { class: 'error' });
  const button = h('button', { type: 'button', class: 'danger tiny' }, '拒绝这条热点');
  button.addEventListener('click', async () => {
    const reason = textarea.value.trim();
    if (!reason) {
      error.textContent = '请填写拒绝原因。';
      textarea.focus();
      return;
    }
    error.textContent = '';
    button.disabled = true;
    button.textContent = '正在拒绝…';
    try {
      await request(`/internal/hotspots/${encodeURIComponent(hotspot.id)}:reject`, {
        method: 'POST', body: { reason },
      });
      showNotice(`已拒绝「${hotspot.title}」。`, '');
      await loadList();
      await selectHotspot(hotspot.id);
    } catch (failure) {
      error.textContent = failure.message;
      button.disabled = false;
      button.textContent = '拒绝这条热点';
    }
  });
  section.append(textarea, h('div', { class: 'publish-hint' }, '拒绝后该条不会再进入圆桌与发布流程。'), button, error);
  return section;
}

function publishBlock(hotspot, draft) {
  const section = h('div', { class: 'action-block' }, h('h3', {}, '一键发布（停在人工点发布前）'));
  const variants = (draft && Array.isArray(draft.variants)) ? draft.variants : [];
  const hasDraft = variants.length > 0;
  // Both platforms stay selectable so the operator can see the structured
  // reason (DRAFT_PLATFORM_MISSING / PUBLISH_VIDEO_REQUIRED) instead of a
  // silently missing option.  Each option is annotated when the draft lacks
  // that platform's variant.
  const variantPlatforms = new Set(variants.map((item) => item.platform));
  const platform = h('select', { 'aria-label': '发布平台' },
    ...PLATFORMS.map((name) => h('option', { value: name },
      variantPlatforms.has(name) ? name : `${name}（当前草稿无此平台文案）`)));
  const account = h('input', {
    type: 'text', value: 'default', maxlength: '200', 'aria-label': '账号键',
    placeholder: '账号键（本地浏览器 profile）',
  });
  const openAccount = h('button', { type: 'button', class: 'tiny' }, '打开账号窗口（登录）');
  const accountResult = h('div', { class: 'result', hidden: true });
  openAccount.addEventListener('click', async () => {
    openAccount.disabled = true;
    accountResult.hidden = true;
    try {
      const key = account.value.trim();
      const job = await request(`/internal/hotspots/accounts/${encodeURIComponent(key)}:open`, {
        method: 'POST',
        body: { platform: platform.value },
      });
      accountResult.className = 'result info';
      accountResult.textContent =
        `已打开 ${platform.value} 官方窗口（任务 ${(job && job.job_id) || '—'}）。请在窗口里完成登录/验证，然后回到这里再点「打开发布页」。`;
      accountResult.hidden = false;
    } catch (failure) {
      accountResult.className = 'result bad';
      accountResult.textContent = failure.message;
      accountResult.hidden = false;
    } finally {
      openAccount.disabled = false;
    }
  });
  const button = h('button', { type: 'button', class: 'primary' }, '打开发布页');
  const result = h('div', { class: 'result', hidden: true });
  const showResult = (text, kind) => {
    result.textContent = text;
    result.className = `result ${kind}`;
    result.hidden = false;
  };
  const PUBLISH_PENDING = new Set([
    'command_queued', 'browser_starting', 'browser_running', 'closing_window', 'preparing',
    'retrying_publish_surface', 'dispatching',
  ]);
  const PUBLISH_TERMINAL = new Set([
    'draft_prepared', 'operator_action_required', 'login_required', 'failed',
    'publish_submitted', 'submitted_unknown', 'verified',
  ]);
  const launchStatusPath = (platformName, jobId) => (
    platformName === '小红书'
      ? `/internal/xhs/launches/${encodeURIComponent(jobId)}`
      : `/internal/platforms/${encodeURIComponent(platformName)}/browser/launches/${encodeURIComponent(jobId)}`
  );
  const sleep = (ms) => new Promise((resolve) => setTimeout(resolve, ms));
  const watchPublishJob = async (platformName, jobId) => {
    if (!jobId) return;
    const started = Date.now();
    for (;;) {
      let status = null;
      let error = '';
      try {
        status = await request(launchStatusPath(platformName, jobId));
        error = (status && status.error) || '';
      } catch (failure) {
        error = failure.message;
      }
      const state = status && status.status ? status.status : '';
      const waited = Math.round((Date.now() - started) / 1000);
      if (status && status.error && PUBLISH_TERMINAL.has(state)) {
        showResult(`需要人工处理（${state}）：${status.error}。任务 ${jobId} · ${platformName}`, 'bad');
        return;
      }
      if (state === 'draft_prepared') {
        showResult(`已填入标题、正文与配图（等待 ${waited} 秒）。请到已打开的官方窗口核对后手动点「发布」。任务 ${jobId} · ${platformName}`, 'ok');
        return;
      }
      if (state === 'publish_submitted' || state === 'submitted_unknown' || state === 'verified') {
        showResult(`已提交「${platformName}」发布（状态 ${state}），请到平台回查结果。任务 ${jobId}`, 'ok');
        return;
      }
      if (PUBLISH_TERMINAL.has(state)) {
        showResult(`需要人工处理（${state}）${error ? `：${error}` : ''}。任务 ${jobId} · ${platformName}`, 'bad');
        return;
      }
      if (state && !PUBLISH_PENDING.has(state) && error) {
        showResult(`任务异常（${state}）：${error}。任务 ${jobId}`, 'bad');
        return;
      }
      if (waited > 240) {
        showResult(`浏览器仍在填写中（已等待 ${waited} 秒）。请查看官方窗口；任务 ${jobId}`, 'info');
        return;
      }
      showResult(`正在打开官方窗口并填写标题、正文与配图…（已等待 ${waited} 秒，任务 ${jobId}）`, 'info');
      await sleep(2000);
    }
  };
  if (!hasDraft) {
    section.append(h('p', { class: 'empty' }, '当前没有产出稿；发布前需要一次完整扫描。'));
    button.disabled = true;
  }
  // 小红书 needs an imported raster cover before a publish can run.  Show the
  // status and the import control right next to the publish button so the
  // operator does not have to hunt for it in 产出稿.
  const coverSlot = h('div', { class: 'publish-cover' });
  const refreshCoverSlot = () => {
    coverSlot.replaceChildren();
    const selected = platform.value;
    if (selected === '小红书') {
      coverSlot.append(coverImportRow(hotspot, draft, '小红书'));
    }
  };
  platform.addEventListener('change', refreshCoverSlot);
  refreshCoverSlot();
  button.addEventListener('click', async () => {
    button.disabled = true;
    showResult('正在打开官方创作者中心…', 'info');
    try {
      const job = await request(`/internal/hotspots/${encodeURIComponent(hotspot.id)}:publish`, {
        method: 'POST',
        body: { platform: platform.value, account_key: account.value.trim() },
      });
      const id = job && job.job_id ? job.job_id : '';
      showResult('发布任务已排队，正在打开官方创作者中心并填写内容…', 'info');
      await watchPublishJob(platform.value, id);
    } catch (failure) {
      showResult(failure.message, 'bad');
    } finally {
      button.disabled = !hasDraft;
    }
  });
  section.append(
    h('div', { class: 'publish-form' },
      h('div', { class: 'row' },
        h('label', { class: 'field' }, h('span', {}, '平台'), platform),
        h('label', { class: 'field' }, h('span', {}, '账号键'), account),
      ),
      coverSlot,
      h('p', { class: 'publish-hint' },
        '发布会在本机打开官方创作者中心并填入内容，不会自动点发布。小红书自动生成主题配图（也可手动导入）；抖音按草稿文案自动渲染竖屏视频并上传，同时勾选「内容由AI生成」自主声明。若提示账号需要登录，先点「打开账号窗口（登录）」。'),
      h('div', { class: 'row' }, openAccount, button),
      accountResult,
    ),
    result,
  );
  return section;
}

function renderActions() {
  const pane = $('#actions');
  pane.replaceChildren();
  const data = state.detail;
  if (!data || !data.hotspot) {
    renderEmptyActions();
    return;
  }
  const hotspot = data.hotspot;
  const scores = data.score || {};
  pane.append(h('div', { class: 'action-block' },
    h('h3', {}, '评分'),
    h('div', { class: 'score-grid' },
      scoreCard('热点价值', scores.hotspot),
      scoreCard('产出质量', scores.output),
    ),
  ));
  if (hotspot.status !== 'rejected' && hotspot.status !== 'promoted') {
    pane.append(rejectBlock(hotspot));
  }
  if (hotspot.status === 'rejected') {
    pane.append(h('div', { class: 'action-block' },
      h('h3', {}, '发布'),
      h('p', { class: 'empty' }, '这条热点已被拒绝，不再提供发布。'),
    ));
  } else {
    pane.append(publishBlock(hotspot, data.draft));
  }
}

// -- run -------------------------------------------------------------------

function openRunDialog() {
  const dialog = $('#run-dialog');
  $('#run-error').textContent = '';
  if (typeof dialog.showModal === 'function') dialog.showModal();
  else dialog.setAttribute('open', '');
  $('#run-query').focus();
}

async function submitRun(event) {
  event.preventDefault();
  const dialog = $('#run-dialog');
  const submit = $('#run-submit');
  const errorNode = $('#run-error');
  const query = $('#run-query').value.trim();
  const platforms = [...dialog.querySelectorAll('input[type="checkbox"]:checked')]
    .map((input) => input.value);
  if (!query) {
    errorNode.textContent = '请填写检索主题。';
    return;
  }
  if (!platforms.length) {
    errorNode.textContent = '至少选择一个目标平台。';
    return;
  }
  errorNode.textContent = '';
  submit.disabled = true;
  submit.textContent = '扫描中…';
  let run;
  try {
    run = await request('/internal/hotspots:run', {
      method: 'POST', body: { query, platforms },
    });
  } catch (failure) {
    // Keep the dialog open so the operator can fix the query and retry.
    errorNode.textContent = failure.message;
    submit.disabled = false;
    submit.textContent = '开始扫描';
    return;
  }
  dialog.close();
  submit.disabled = false;
  submit.textContent = '开始扫描';
  const status = run && run.status;
  if (status === 'blocked') {
    const stage = STAGE_LABELS[run.stage] || run.stage || '未知阶段';
    showNotice(`扫描已在「${stage}」阶段被拦截：${run.reason || '未通过代码级检查'}`, 'bad');
  } else {
    showNotice('扫描完成，已生成草稿与评分。', 'ok');
  }
  const candidate = run && run.candidate;
  if (!candidate || !candidate.id) return;
  try {
    await loadList();
    // A candidate that the active status/category filter hides would be
    // selected yet not visible in the list; clear the filters in that case.
    if (!state.items.some((item) => item.id === candidate.id)) {
      $('#filter-status').value = '';
      $('#filter-category').value = '';
      await loadList();
    }
    await selectHotspot(candidate.id);
  } catch (failure) {
    showNotice(`扫描结果已保存，但刷新列表失败：${failure.message}`, 'bad');
  }
}

// -- wiring ----------------------------------------------------------------

function wire() {
  $('#refresh-btn').addEventListener('click', () => {
    loadList().catch((error) => showNotice(error.message, 'bad'));
  });
  $('#filter-status').addEventListener('change', () => {
    loadList().catch((error) => showNotice(error.message, 'bad'));
  });
  $('#filter-category').addEventListener('change', () => {
    loadList().catch((error) => showNotice(error.message, 'bad'));
  });
  $('#run-btn').addEventListener('click', openRunDialog);
  $('#run-cancel').addEventListener('click', () => $('#run-dialog').close());
  $('#run-form').addEventListener('submit', submitRun);
}

async function boot() {
  setPill('检测中…');
  showNotice('');
  const run = $('#run-btn');
  const refresh = $('#refresh-btn');
  run.disabled = false;
  refresh.disabled = false;
  renderEmptyDetail('正在读取登录状态…');
  renderEmptyActions('正在读取登录状态…');
  try {
    await loadSession();
  } catch (error) {
    setPill('无法连接', 'bad');
    showNotice(`无法连接后台服务：${error.message}`, 'bad', { label: '重试', onClick: () => boot() });
    renderEmptyDetail('后台服务不可用。');
    renderEmptyActions('后台服务不可用。');
    return;
  }
  if (state.authRequired && !state.authenticated) {
    lockForAuth();
    return;
  }
  setPill('已连接', 'ok');
  try {
    await loadList();
  } catch (error) {
    setPill('读取失败', 'bad');
    showNotice(`读取热点列表失败：${error.message}`, 'bad', { label: '重试', onClick: () => boot() });
    renderEmptyDetail('无法读取热点列表。');
    renderEmptyActions('无法读取热点列表。');
    return;
  }
  if (state.items.length) {
    const first = state.selectedId && state.items.some((item) => item.id === state.selectedId)
      ? state.selectedId
      : state.items[0].id;
    await selectHotspot(first);
  } else {
    renderEmptyDetail();
    renderEmptyActions();
  }
}

wire();
boot();
