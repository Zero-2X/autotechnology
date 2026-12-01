(() => {
  'use strict';

  const planFields = [
    ['next_accounts', '下一阶段账号总数', 2, 200],
    ['next_platforms', '下一阶段平台总数', 1, 30],
    ['min_publish_pct', '最低发布核实率（%）', 1, 100],
    ['min_translation_pct', '最低翻译审校通过率（%）', 1, 100],
    ['max_support_error_pct', '最高客服误答率（%）', 0, 100],
    ['max_cost_minor', '四周预算（最小货币单位）', 0, 1000000000],
    ['max_review_minutes', '四周人工审核分钟上限', 0, 100000],
  ];
  const weekFields = [
    ['translation_checked', '翻译抽查数', 0, 100000],
    ['translation_passed', '审校通过数', 0, 100000],
    ['support_checked', '客服抽查数', 0, 100000],
    ['support_errors', '误答数', 0, 100000],
    ['cost_minor', '本周成本（最小货币单位）', 0, 1000000000],
    ['review_minutes', '本周人工审核分钟', 0, 100000],
  ];
  const outcomes = { ready: '门槛达标，待审核', go: '批准下一阶段', hold: '暂缓扩张', pause: '暂停评审' };
  const stages = { small_cohort: '同平台小规模试点', second_platform: '第二个平台', gradual_growth: '小批次扩张' };
  const numbers = (fields) => fields.map(([name, label, min, max]) =>
    `<div class="field"><label>${label}<input type="number" name="${name}" min="${min}" max="${max}" required></label></div>`).join('');

  function rowList(container, rows) {
    container.replaceChildren(...rows.map((value) => {
      const item = document.createElement('li');
      item.textContent = value;
      return item;
    }));
  }

  function evidenceDetails(container, assessment) {
    container.replaceChildren(...assessment.evidence.map((entry, index) => {
      const item = document.createElement('li');
      const detail = document.createElement('details');
      const title = document.createElement('summary');
      const review = assessment.weekly_reviews[index]?.payload;
      title.textContent = `第 ${entry.week} 周 · 排期 ${entry.planned} 条 · 核实 ${entry.verified.length} 条 · 报表 ${entry.reported.length} 条 · ${review ? '已复核' : '待复核'}`;
      const refs = document.createElement('ul');
      rowList(refs, [
        ...(review ? [`人工周报 · ${review.evidence_ref}`] : []),
        ...entry.verified.map((row) => `浏览器回执 · ${row.job_id} · 作品 ${row.post_id}`),
        ...entry.reported.map((row) => `报表记录 · ${row.observation_id} · SHA-256 ${row.file_sha256}`),
      ]);
      if (entry.start_at) {
        const dates = document.createElement('p');
        dates.textContent = `${entry.start_at} 至 ${entry.end_at}`;
        detail.append(title, dates, refs);
      } else {
        detail.append(title, refs);
      }
      item.style.overflowWrap = 'anywhere';
      item.append(detail);
      return item;
    }));
  }

  function command(form, fields) {
    const data = Object.fromEntries(new FormData(form));
    for (const [name] of fields) data[name] = Number(data[name]);
    return data;
  }

  window.mountPilotExpansion = (body, run, api) => {
    const panel = document.createElement('details');
    panel.className = 'setting-card';
    panel.innerHTML = `
      <summary><strong>分阶段扩张评审</strong></summary>
      <p>核对连续四周试点。评审结果供运营决策使用。</p>
      <button class="ghost-btn" type="button" data-refresh>刷新证据</button>
      <p data-status role="status"></p>
      <div data-result hidden>
        <h3 data-recommendation></h3>
        <p data-totals></p>
        <ul data-weeks></ul>
        <ul data-blockers></ul>
        <p data-limits></p>
        <form data-plan hidden>
          <h3>预先登记扩张阈值</h3>
          <p>先创建跨度恰好为 28 天且尚未开始的试点。首次扩张在同一平台增至 2–3 个账号。</p>
          <div class="field"><label>预算币种<input name="currency" placeholder="CNY" pattern="[A-Z]{3}" maxlength="3" required></label></div>
          ${numbers(planFields)}
          <button class="ghost-btn" type="submit">冻结试点阈值</button>
        </form>
        <form data-week hidden>
          <h3>登记每周运营复核</h3>
          <div class="field"><label>周次<select name="number"><option value="1">第 1 周</option><option value="2">第 2 周</option><option value="3">第 3 周</option><option value="4">第 4 周</option></select></label></div>
          <div class="field"><label>周报证据引用<input name="evidence_ref" maxlength="500" required></label></div>
          <label class="approval-check"><input type="checkbox" name="major_warning">存在重大平台警告或待处理事故</label>
          ${numbers(weekFields)}
          <label class="approval-check"><input type="checkbox" name="review_completed" required>已核对本周规则、授权、失败和投诉、版权及人工审批、客服与 GEO 反馈</label>
          <button class="ghost-btn" type="submit">保存本周复核</button>
        </form>
        <form data-decision hidden>
          <h3>审核结论</h3>
          <div class="field"><label>结论<select name="decision"><option value="hold">暂缓扩张</option><option value="pause">暂停评审</option><option value="go">批准下一阶段</option></select></label></div>
          <div class="field"><label>原因<textarea name="reason" maxlength="500" required></textarea></label></div>
          <div class="field"><label>改进任务与下一步<textarea name="follow_up" maxlength="500" required></textarea></label></div>
          <div class="field"><label>合规复核证据<input name="controls_ref" maxlength="500"></label><small>批准时填写，涵盖平台可见操作、凭据、版权和高风险人工审核。</small></div>
          <label class="approval-check"><input type="checkbox" name="controls_passed">已复核合规证据，确认符合扩张门槛</label>
          <div class="field"><label>安全演练证据<input name="drill_ref" maxlength="500"></label><small>批准时填写，涵盖权限、提示注入、故障恢复、死信、离线恢复和紧急停止。</small></div>
          <label class="approval-check"><input type="checkbox" name="drills_passed">已核对演练结果，确认通过</label>
          <button class="primary-btn" type="submit">保存评审结论</button>
        </form>
        <h3>最近评审</h3>
        <ul data-history></ul>
      </div>`;
    body.append(panel);
    const find = (selector) => panel.querySelector(selector);
    const status = find('[data-status]');
    const planForm = find('[data-plan]');
    const weekForm = find('[data-week]');
    const decisionForm = find('[data-decision]');
    const path = `/internal/operations/pilot-runs/${encodeURIComponent(run.id)}/expansion`;
    let current, busy, attempt;

    function fillWeek() {
      const number = weekForm.elements.number.value;
      const stored = current.weekly_reviews[Number(number) - 1]?.payload;
      weekForm.reset();
      weekForm.elements.number.value = number;
      if (!stored) return;
      for (const [name] of weekFields) weekForm.elements[name].value = stored[name];
      weekForm.elements.evidence_ref.value = stored.evidence_ref;
      weekForm.elements.major_warning.checked = stored.major_warning;
      weekForm.elements.review_completed.checked = stored.review_completed;
    }

    async function load() {
      const data = await api(path);
      current = data.assessment;
      const { summary, plan, stage, recommendation } = current;
      find('[data-result]').hidden = false;
      find('[data-recommendation]').textContent = outcomes[recommendation];
      find('[data-totals]').textContent =
        `后台核实 ${summary.verified}/${summary.planned} 条 · 人工抽查翻译 ${summary.translation_passed}/${summary.translation_checked} · 客服误答 ${summary.support_errors}/${summary.support_checked}`;
      evidenceDetails(find('[data-weeks]'), current);
      rowList(find('[data-blockers]'), current.blocking);
      const limit = plan?.thresholds;
      find('[data-limits]').textContent = limit
        ? `${stages[stage] || '阶段待核对'} · 拟 ${limit.next_accounts} 个账号 / ${limit.next_platforms} 个平台 · 成本 ${summary.cost_minor}/${limit.max_cost_minor}（${limit.currency} 最小单位）· 工时 ${summary.review_minutes}/${limit.max_review_minutes} 分钟`
        : '尚无预先登记的扩张阈值。';
      const authenticated = window.__workflowRuntimeConfig?.authenticationRequired === true;
      const canRecord = authenticated && window.__consoleCan?.('operation:run');
      planForm.hidden = !canRecord || Boolean(plan) || run.status !== 'planned';
      weekForm.hidden = !canRecord || !plan;
      decisionForm.hidden = !authenticated || !window.__consoleCan?.('approval:review');
      const go = decisionForm.elements.decision.querySelector('[value=go]');
      go.disabled = recommendation !== 'ready';
      if (go.disabled && decisionForm.elements.decision.value === 'go') decisionForm.elements.decision.value = 'hold';
      fillWeek();
      const history = find('[data-history]');
      history.replaceChildren(...data.decisions.map(({ created_at, payload, actor_id }) => {
        const item = document.createElement('li');
        const detail = document.createElement('details');
        const heading = document.createElement('summary');
        heading.textContent = `${outcomes[payload.command.decision]} · ${new Date(created_at).toLocaleString('zh-CN')}`;
        const facts = document.createElement('ul');
        const reasons = document.createElement('ul');
        rowList(facts, [payload.command.reason, `后续 · ${payload.command.follow_up}`, `审核身份 · ${actor_id}`,
          `评审摘要 · ${payload.assessment.fingerprint}`,
          ...(payload.command.controls_ref ? [`合规复核 · ${payload.command.controls_ref}`] : []),
          ...(payload.command.drill_ref ? [`安全演练 · ${payload.command.drill_ref}`] : [])]);
        evidenceDetails(reasons, payload.assessment);
        detail.append(heading, facts, reasons);
        item.style.overflowWrap = 'anywhere';
        item.append(detail);
        return item;
      }));
    }

    async function runAction(action, message = '') {
      if (busy) return;
      busy = true;
      const buttons = [...panel.querySelectorAll('button')];
      buttons.forEach((button) => { button.disabled = true; });
      status.textContent = '正在读取或保存评审…';
      try {
        await action();
        status.textContent = message;
      } catch (error) {
        status.textContent = error.message;
      } finally {
        busy = false;
        buttons.forEach((button) => { button.disabled = false; });
      }
    }

    function submit(route, payload) {
      runAction(async () => {
        const key = JSON.stringify([route, payload]);
        if (attempt?.key !== key) attempt = { key, id: crypto.randomUUID() };
        await api(path + route, { method: 'POST', body: JSON.stringify({ command_id: attempt.id, ...payload }) });
        attempt = undefined;
        await load();
      }, '已保存。');
    }

    panel.addEventListener('toggle', () => { if (panel.open && !current) runAction(load); });
    find('[data-refresh]').addEventListener('click', () => runAction(load));
    weekForm.elements.number.addEventListener('change', fillWeek);
    planForm.addEventListener('submit', (event) => {
      event.preventDefault();
      submit('/plan', command(planForm, planFields));
    });
    weekForm.addEventListener('submit', (event) => {
      event.preventDefault();
      const { number, ...payload } = command(weekForm, weekFields);
      submit(`/weeks/${number}`, { ...payload, replaces: current.weekly_reviews[Number(number) - 1]?.id ?? null,
        review_completed: weekForm.elements.review_completed.checked, major_warning: weekForm.elements.major_warning.checked });
    });
    decisionForm.addEventListener('submit', (event) => {
      event.preventDefault();
      const payload = command(decisionForm, []);
      submit('/decisions', { ...payload, expected_fingerprint: current.fingerprint,
        controls_ref: payload.controls_ref.trim() || null, drill_ref: payload.drill_ref.trim() || null,
        controls_passed: decisionForm.elements.controls_passed.checked,
        drills_passed: decisionForm.elements.drills_passed.checked });
    });
  };
})();
