/* Structured content quality and media presentation; called after rendering. */
(() => {
      // Editorial quality is part of the product surface. Keep the existing
      // content/action DOM untouched and add a compact, readable signal band
      // after each content card is rendered.
      const scoreValue = window.__contentCard.score;
      const decorateContentCards = () => {
        document.querySelectorAll('#contentGrid .content-card').forEach(card => {
          if (card.dataset.editorialMetrics === 'true') return;
           const item = state.contents.find(row => row.id === card.dataset.contentId);
           const itemQuality = item?.quality || {};
           const editorial = scoreValue(itemQuality.editorial_score)??scoreValue(itemQuality.score);
           const readiness = scoreValue(itemQuality.readiness_score)??scoreValue(itemQuality.score);
           const body = String(item?.body||'');
           const isPublished = item?.status==='published';
           const sourceReady = itemQuality.source_rights_ready === true || (itemQuality.checks || []).some(check => check.key === 'source_rights' && check.passed === true);
           const modelDraft = itemQuality.draft_origin === 'model' || item?.generation?.source === 'model';
           const missingVideo = Array.isArray(itemQuality.missing_video_asset_for) && itemQuality.missing_video_asset_for.length > 0;
           const signals = [];
           if (sourceReady) signals.push('<span class="editorial-signal ready">来源已记录</span>');
           else signals.push('<span class="editorial-signal warn">来源待复核</span>');
           if (modelDraft) signals.push('<span class="editorial-signal">模型起草 · 编辑可改</span>');
           const evidenceCheck = (itemQuality.checks || []).find(check => check.key === 'concrete_evidence');
           if (evidenceCheck?.passed === true) signals.push('<span class="editorial-signal ready">有具体细节线索</span>');
           else if (evidenceCheck?.passed === false || body.length < 180) signals.push('<span class="editorial-signal warn">证据信号待补</span>');
           if (missingVideo) signals.push('<span class="editorial-signal warn">需要视频素材</span>');
          if (isPublished) signals.push('<span class="editorial-signal ready">已留发布记录</span>');
          const qualityBlock = document.createElement('section');
          qualityBlock.className = 'editorial-quality';
          qualityBlock.setAttribute('aria-label', '编辑质量信号');
          const editorialValue = editorial ?? 0;
          const readinessValue = readiness ?? 0;
          qualityBlock.innerHTML = `<div class="editorial-quality-head"><strong>草稿检查</strong><span>${editorial !== null || readiness !== null ? '规则检查，不代表浏览量' : '等待质量检查'}</span></div><div class="editorial-quality-row"><span>表达完整度</span><div class="editorial-quality-track"><i style="width:${editorialValue}%"></i></div><b>${editorial !== null ? editorialValue : '—'}</b></div><div class="editorial-quality-row"><span>发布准备度</span><div class="editorial-quality-track"><i style="width:${readinessValue}%"></i></div><b>${readiness !== null ? readinessValue : '—'}</b></div><div class="editorial-signals">${signals.join('')}</div>`;
          const foot = card.querySelector('.content-foot');
          if (foot) foot.after(qualityBlock);
          else card.querySelector('.content-card-body')?.append(qualityBlock);
          card.dataset.editorialMetrics = 'true';
        });
      };
      window.renderContentQuality=decorateContentCards;
      decorateContentCards();
    })();
