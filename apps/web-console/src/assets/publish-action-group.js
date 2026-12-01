/* Group existing action nodes; do not clone buttons or bind business handlers. */
(() => {
      window.renderPublishActionGroups = () => {
        document.querySelectorAll('#publishList .task-row').forEach(row => {
          if (row.dataset.publishActionsCompact === 'true') return;
          const side = row.querySelector('.task-side');
          if (!side) return;
          const buttons = [...side.querySelectorAll(':scope > .tiny-btn, :scope > .row-actions > .tiny-btn')];
          if (buttons.length < 4) return;
          const primary = buttons.find(button => button.matches('[data-publish-draft],[data-auto-publish],[data-content-export]')) || buttons[0];
          const extras = buttons.filter(button => button !== primary);
          const emptyParents = new Set();
          buttons.forEach(button => { if (button.parentElement?.classList.contains('row-actions')) emptyParents.add(button.parentElement); });
          emptyParents.forEach(parent => { if (!parent.children.length) parent.remove(); });
          const details = document.createElement('details');
          details.className = 'publish-action-group';
          const summary = document.createElement('summary');
          summary.innerHTML = `<span>更多平台操作</span><b class="publish-action-count">${extras.length}</b>`;
          const body = document.createElement('div');
          body.className = 'publish-action-group-body';
          extras.forEach(button => body.appendChild(button));
          details.append(summary, body);
          side.append(details);
          row.dataset.publishActionsCompact = 'true';
        });
      };
})();
