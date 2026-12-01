# BROWSER-C05 验收证据

日期：2026-11-03。环境：本地 Windows、临时 SQLite、Playwright Chromium、合成选题/来源/权利数据。

## 验收结果

- 定向回归：`34 passed, 1 warning in 33.62s`。唯一警告是 Starlette 测试客户端引用 AnyIO `BlockingPortal` 别名的弃用提示，与 C05 无关。
- 前端语法：`node --check apps/web-console/src/assets/topic-grounding.js` 通过。
- 浏览器 UI：`tests/integration/test_topic_grounding_ui.py` 通过；创建简报、从只读来源摘录选取逐字 quote、提交核证、查看服务端 locator、单独审核者批准均完成。
- 页面在 1440px 和 390px 宽度下 `document.documentElement.scrollWidth <= innerWidth`，未发现横向溢出；桌面和手机截图已目视检查。
- 离线恢复：Knowledge Claim、Evidence、Claim/Evidence 关联、状态事件和 C01 来源记录均在新目录恢复后可读取。

## 覆盖的拒绝路径

- 客户端伪造 Evidence 引用被 API 拒绝；自动化身份不能核证，创建者不能审批自己的版本。
- 引用必须逐字出现在指定快照中；越界 occurrence、未关联的 Claim/plan、过期/不可用快照、篡改材料 hash、未覆盖 locale 的授权和跨租户调用均失败，且不留下可核证 Claim/Evidence。
- 相同幂等键与相同 payload 返回相同结果；相同键改用不同 payload 返回稳定冲突。
- 来源权利撤销后，grounding 复核、lock 和 approve 均失败，草稿仍保持 draft；RightGuard 记录实际审核者与 trace。
- UI 流程使用本地合成路由，无外站请求、模型推理/翻译请求或发布/投递命令。页面产生的状态与 health 检查均为本地只读请求。

## 可复现命令

```powershell
$env:PYTHONPATH='.'
pytest tests/unit/topic/test_grounding.py tests/unit/topic/test_brief.py tests/integration/test_topic_grounding_api.py tests/integration/test_topic_brief.py tests/integration/test_topic_grounding_ui.py tests/unit/operations/test_offline_backup.py -q
node --check apps/web-console/src/assets/topic-grounding.js
```

## 截图

- 桌面：`.local/quality-pilot/browser-c05/topic-grounding-desktop.png`
- 390px 手机：`.local/quality-pilot/browser-c05/topic-grounding-mobile.png`

验收全程使用临时数据库和合成资料。没有读取真实订阅或访问真实来源，没有调用模型、翻译服务或平台，不代表已完成生产环境的外部权利核验或真实平台发布验收。
