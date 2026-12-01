(() => {
  'use strict';
  async function request(base, action, payload) {
    const response = await fetch(`${base.replace(/\/$/, '')}/internal/console/backups:${action}`, {
      method:'POST', headers:{'Content-Type':'application/json'}, body:JSON.stringify(payload)
    });
    const result = await response.json();
    if (!response.ok) throw new Error(result?.detail?.message || (response.status===409 ? '后台已更新，请核对最新数据后再导入' : '备份操作失败，数据未导入'));
    if (!result.data) throw new Error('备份服务响应无效');
    return result.data;
  }
  window.__workflowBackup = {
    async exportState(state, base) {
      const backup = await request(base, 'export', {state});
      const blob = new Blob([JSON.stringify(backup,null,2)], {type:'application/json;charset=utf-8'});
      const link = document.createElement('a');
      link.href = URL.createObjectURL(blob);
      link.download = `workflow-business-${new Date().toISOString().slice(0,10)}.json`;
      link.click();
      setTimeout(()=>URL.revokeObjectURL(link.href),1000);
      return backup;
    },
    async importState(file, base, expectedRevision) {
      if (Number(file.size||0)>128*1024*1024) throw new Error('备份文件超过 128 MB，未导入');
      let backup;
      try { backup=JSON.parse(await file.text()); }
      catch { throw new Error('文件不是有效 JSON，未导入'); }
      return request(base, 'import', {backup, expected_revision:expectedRevision});
    }
  };
})();
