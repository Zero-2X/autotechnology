/* Deterministic import rules for one-shot XHS inbox observations. */
(() => {
  const PLATFORM_ID = /^[A-Za-z0-9._:-]{1,200}$/;

  function normalizeExternalId(value) {
    if (value === undefined || value === null) return '';
    const id = String(value).trim();
    return PLATFORM_ID.test(id) ? id : '';
  }

  function ownerId(thread) {
    const aliases=[thread?.accountId,thread?.account_id].filter(value=>value!=null&&value!=='');
    if(aliases.some(value=>typeof value!=='string'||!value.trim())||new Set(aliases.map(value=>value.trim())).size>1)return '';
    const value=aliases[0]??thread?.account;
    return typeof value==='string'?value.trim():'';
  }

  function findDuplicate(threads, accountId, externalId, platform) {
    const stableId = normalizeExternalId(externalId);
    if (!stableId) return null;
    const matches=(Array.isArray(threads) ? threads : []).filter(thread =>
      ownerId(thread) === String(accountId) && (!platform || !thread.platform || thread.platform===platform) &&
      (normalizeExternalId(thread?.external_id ?? thread?.externalId) === stableId ||
       (Array.isArray(thread?.messages) && thread.messages.some(message =>
         normalizeExternalId(message?.external_message_id ?? message?.external_id) === stableId
       )))
    );
    if(matches.length>1)throw new Error('同一账号的平台消息 ID 对应多个会话，请先核对重复记录');
    return matches[0] || null;
  }

  function planScanImport(messages, threads, accountId, platform='小红书') {
    const rows = Array.isArray(messages) ? messages : [];
    const known = new Set();
    for (const thread of Array.isArray(threads) ? threads : []) {
      if(thread?.platform&&thread.platform!==platform)continue;
      const owner = ownerId(thread);
      const ids = [thread?.external_id ?? thread?.externalId,
        ...(Array.isArray(thread?.messages) ? thread.messages.map(message => message?.external_message_id ?? message?.external_id) : [])]
        .map(normalizeExternalId).filter(Boolean);
      if (owner === String(accountId)) for (const id of ids) known.add(JSON.stringify([owner, id]));
    }

    const items = [];
    let skipped = 0;
    let duplicates = 0;
    for (const row of rows) {
      const text = typeof row?.text === 'string' ? row.text.trim() : '';
      const id = normalizeExternalId(row?.external_id ?? row?.externalId);
      if (!text || !id) {
        skipped += 1;
        continue;
      }
      const key = JSON.stringify([String(accountId), id]);
      if (known.has(key)) {
        duplicates += 1;
        continue;
      }
      known.add(key);
      items.push({ external_id: id, text });
    }
    return { scanned: rows.length, items, skipped, duplicates };
  }

  window.__xhsInboxImports = { normalizeExternalId, findDuplicate, planScanImport };
})();
