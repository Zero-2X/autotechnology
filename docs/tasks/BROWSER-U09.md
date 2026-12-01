# BROWSER-U09 — 组件统一及旧 DOM 修补迁移

状态：done（组件提取、显式挂载、旧修补迁移及隔离验收通过）。依赖：U01–U08。首批工作与本轮完整收尾分别记录在审计证据中。

## 实施前审计

内容、素材库、系列操作与发布队列均监听渲染结果，再追加/移动节点。workspace-design 另外创建旧发布筛选器，由新组件清理；质量卡从中文 DOM 文字解析分数、发布状态和图片来源。多组观察器存在重复执行、短暂错误展示和事件焦点不稳定的问题。

## 实现规格

1. 为内容和发布页面建立唯一渲染完成通知；按名称注册组件，重复注册替换，支持注销，保留原渲染函数的参数、this 和返回值。
2. 首批迁移内容库过滤/布局、质量信号、素材库、系列入口、发布队列过滤/详情和操作分组；由完整原渲染结束后按固定顺序调用，移除相应观察器和旧发布筛选器的创建/销毁兼容代码。
3. 质量分数、发布状态和图片来源直接来自记录；正文含“已发布”或“ImageGen”等词不能改变记录状态或图片 provenance。空值不当成零分，分数限制为 0–100。
4. 后续将内容卡片/质量/媒体以及公共折叠操作组集中为可复用组件，并把对应内联样式迁移到语义变量；保持已有按钮 ID/data 属性、权限和事件。
5. 建立剩余旧修补清单：封面/导出/账号删除、浏览器按钮与会话面板、模态框增强等；逐项确认触发来源、迁移或保留理由及回归证据。不得只删除观察器而漏掉功能。
6. 不改发布执行方式、平台 API、浏览器自动操作或客服授权；组件仅进行界面投影，内部业务写入仍由既有处理器执行。

## Given–When–Then

1. 给定注册的内容/队列组件 → 执行一次原渲染 → 每个组件各执行一次，卡片操作/质量/素材区域无重复。
2. 给定同名重复注册或注销 → 再渲染 → 只执行最新注册，注销后不执行。
3. 给定正文有假分数/状态/来源词 → 展示 → 只使用实际结构化字段，未审核/未确认来源不提升状态。
4. 给定筛选/排序与展开操作 → 同步或重新渲染 → 筛选和原动作保持，组件不引起业务状态变化。
5. 给定桌面/窄屏 → 内容和发布页面 → 空态、素材和详情可用，没有整页溢出或页面脚本异常。

## allowed_paths

`apps/web-console/src/index.html`、`apps/web-console/src/assets/workspace-render.js`、`apps/web-console/src/assets/workspace-design.js`、`apps/web-console/src/assets/workspace-design.css`、`apps/web-console/src/assets/publishing-queue-view.js`、`apps/web-console/src/assets/studio-series.js`、`tests/integration/test_workspace_recent_ui.py`、`docs/tasks/BROWSER-U09.md`、`docs/evidence/browser-u09-audit.md`、`docs/design-system.md`、`docs/task-registry-browser.yaml`、`docs/browser-development-plan.md`。

组件提取补充路径：`apps/web-console/src/assets/content-quality.js`、`apps/web-console/src/assets/content-quality.css`。

本轮进一步迁移路径：`apps/web-console/src/assets/content-card.js`、`apps/web-console/src/assets/content-extensions.js`、`apps/web-console/src/assets/publish-action-group.js`、`apps/web-console/src/assets/content-components.css`、`apps/web-console/src/assets/source-library.js`。旧 `content-quality.css` 已由统一组件样式替代。

真实可见交互路径的回归更新：`tests/integration/test_studio_series_ui.py`、`tests/integration/test_cross_locale_fact_review_ui.py`，先展开统一工具组再操作内部控件。

## 验证与回滚

JavaScript/内联脚本解析、任务卡与注册表、隔离 Chromium 生命周期/质量/内容/队列/系列/素材回归及构建。所有网络使用合成服务；不以真实发布或回复验收。回滚时恢复被迁移的调用路径和观察器，避免只回滚通知文件导致组件不再更新。
