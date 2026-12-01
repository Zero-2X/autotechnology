# AK Studio 设计基础

本项对应 BROWSER-U01。方向是清晰、克制、有留白的内容工作台。白色主区与轻暖灰侧栏区分层次，近黑主要操作；成功、警告、危险和信息使用独立语义色，同时保留文字状态。统一变量位于 `apps/web-console/src/assets/design-tokens.css`，在页面内联及模块样式之前加载。

|用途|变量/规则|
|---|---|
|页面与表面|color-page、color-surface、color-sidebar、color-surface-subtle/hover/selected|
|文字|color-text、text-secondary、text-muted、text-inverse；系统字体 font-ui，不依赖远程字体|
|正文与辅助|text-base=14px、text-reading=16px、text-sm=13px、text-xs=12px；新公共控件辅助文字不低于 12px|
|标题|title-card=20px、title-section=26px、title-page=30–40px；手机标题 30px|
|间距|4/8/12/16/20/24/32/40/48/64px；用 space-*，避免相邻组件自行决定相近数值|
|圆角|small=6、control=10、media=12、panel=16、modal=20px；标签可用 pill|
|控件|标准高度 44px，密集表格按钮 36px；输入与按钮共用边框、字体和焦点|
|阴影|面板默认无阴影，弹窗使用 shadow-modal，焦点使用可见轮廓|
|动效|motion-fast=150ms；减少动画偏好下公共过渡/动画禁用|

旧 --ink、--line、--blue 等变量由同一文件映射到语义变量，原业务模块继续兼容；--blue 仍是近黑主要操作，信息提示使用 color-info。workspace-design 与 product-finish 不再重复定义 :root 调色。

主页面的公共按钮、输入、面板、表格和登录/安全/恢复/能力组件采用这些变量。单独挂载的安全组件带默认回退值。U09 继续清理历史特定页面的硬编码和 DOM 修补；本项不声称整个旧页面的所有像素已迁移，也不代替 U10 完整无障碍验收。

新增组件优先使用语义变量，不新增品牌蓝或临近灰色。不要使用全局 token 表达某一个视频画面或编辑素材的颜色；内容创作画布的设计与工作台主题分开。操作按钮 ID、权限、账号和发布状态属于业务边界，不能借视觉调整改变。

U09 首批迁移：`workspace-render.js` 在完整内容/队列渲染结束后调用命名组件。新增界面扩展应注册该完成阶段，避免再观察整个卡片子树并反复补画。`content-quality.js` 直接读取结构化分数、发布状态和图片 provenance，不从页面文案反推记录。质量样式已独立提取；旧色值和其他历史 DOM 修补仍在后续迁移范围内。

U09 收尾：基础卡片由 `content-card.js` 构造，`content-extensions.js` 负责术语/事实/视频/审核展示，`publish-action-group.js` 移动原操作节点并保留监听器，`content-components.css` 使用语义变量。原质量 CSS 已合并到统一组件样式。生成弹窗完成增强后显式调用 `notifyModal()`，来源、栏目、制作选项注册到 modal 阶段；账号删除、平台面板和异步预览各有明确刷新入口。主控制台不再使用 MutationObserver 修补。其他业务模块的页面特有历史样式仍可由后续设计/响应式任务继续调整，业务按钮和操作处理器保持原契约。

U10：`workspace-accessibility.css` 作为最后的交互层提供焦点、触屏尺寸、弹窗宽度与滚动约束。`workspace-accessibility.js` 通过已有渲染阶段关联标签，并只监听浮层可见性来管理焦点/背景隔离；不重新生成业务组件。浮层关闭复用原按钮处理器，身份锁保留独立所有权。新增表单优先在组件中直接写出正确的 label/for 或包裹关系；表格使用命名且可聚焦的独立滚动区域。

U11 持久化状态与核对界面沿用语义色、窄屏和焦点规则。U12 提供 `python scripts/check_workspace_visuals.py` 检查 24 个桌面/手机状态，默认只读版本化基线；环境/字体不同应先明确建独立基线，视觉调整后显式更新并逐图检查。具体流程见 `docs/runbooks/workspace-visual-regression.md`；不要提高差异阈值或遮罩业务区域来掩盖回退。
