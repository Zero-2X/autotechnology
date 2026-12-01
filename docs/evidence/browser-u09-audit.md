# BROWSER-U09 迁移审计

状态：done。首批迁移之后，本轮继续从当前工作树核对，完成组件提取和旧修补迁移；不代表整个浏览器开发清单完成。

## 首批实现

- `workspace-render.js` 为完整旧渲染器提供唯一完成边界；组件按名称注册/替换/注销，仍调用原渲染器，保留其参数/返回值。
- 内容库布局/过滤、系列入口、素材库和发布队列详情由完成通知调用；去除对应 MutationObserver、60ms 整理延迟、素材库导航/300ms 定时补画。
- 旧发布筛选器及创建后立即清理的兼容路径移除，保留唯一的发布队列工具。
- 内联发布操作组保留原渲染包装，移除其重复子树观察器；质量投影改为显式调用，分数/发布状态/图片 provenance 读取结构化记录。
- 质量与媒体投影已提取为 `content-quality.js`/`.css`，保持原样式加载顺序；真实 mediaData 封面不再叠加“文字草稿”占位。

## 首批留下的待办（本轮已迁移）

首批仍留有内容卡基础构造、studio 扩展和公共操作组，以及账号删除、浏览器操作按钮、模态增强、概览文字等观察器。本轮已完成以下收拢和明确刷新入口。

基础卡片现由 `content-card.js` 构造，质量分数共用同一数值归一函数；术语/事实/视频/审核扩展提取到 `content-extensions.js`。`content-components.css` 接管质量、事实与发布操作组的语义样式，旧 `content-quality.css` 删除。业务特有历史样式继续由其页面保留，不需要为组件迁移重写整个旧主题。

|剩余机制|触发来源|下一步|
|---|---|---|
|封面预览|原 contentGrid 直接子节点|已删除冗余兜底；基础渲染直接使用 mediaData/coverData|
|内容导出补钮|原 contentGrid 直接子节点|已删除冗余兜底；基础渲染包含导出按钮，原导出处理器保留|
|账号删除补钮|原 accountGrid 直接子节点|已迁移到 accounts 完成阶段，复用原处理器|
|浏览器按钮/平台桥|原整个 body 子树|连接面板异步加载完成后明确刷新；原发布渲染包装保留按钮处理器|
|模态确认、来源/栏目/制作选项|原 modalBody/Backdrop|生成弹窗增强后 notifyModal；组件按名注册，移除观察器与定时增强|
|浏览器预览动作|原 modalBody 子树|异步预览构造完成后明确挂载，未改执行方法|
|首页介绍修正|原 overviewLead 子节点|运行模式展示尊重页面既有介绍，不再相互覆盖|
|平台会话板|原 showView/renderAll 包装和 450ms 补画|publishing 完成阶段刷新，移除时间猜测|

## 首批验证

- 工作区/导航/原创贡献/系列/图片导入隔离 Chromium 回归：13 passed。
- 组件注册/替换/注销/DOM 非触发、结构化质量/状态/来源，以及旧启动检查：9 passed。
- 全部 58 段前端 JavaScript 解析、本地资源引用、61 项 registry 计数、U09 precision（scoped=1 precise=1 gaps=0）、registry refs（157 项零错误）、隔离前端构建及相关 tracked diff whitespace：通过。
- 清理冗余封面/导出观察器后的最终内容/图片导入专项：8 passed（`.local/quality-pilot/browser-u09-final.xml`）。
- 验证请求均为合成服务；没有执行真实平台操作或修改后台发布方式。

## 本轮完成审计

|任务规格|实际证据|
|---|---|
|统一渲染完成通知与注册|workspace-render 的 content/publishing/accounts/modal 阶段；Node 契约验证 this/参数/返回值；注册/替换/注销及初始化网络完成后的 DOM 非触发检查|
|迁移重复修补|index.html 与全部 JS 静态检查无 new MutationObserver；队列、素材、系列、账号、模态、平台板改为显式刷新；无 compact/增强定时补画|
|结构化质量/状态/来源|缺失/布尔/越界分数归一；正文假分数/状态/ImageGen 不改变数据展示；HTML 标题/正文/ID 转义检查|
|组件/对应样式提取|content-card、content-extensions、content-quality、publish-action-group 与语义样式；操作组保留原节点和监听器，重复调用不重复分组|
|旧修补逐项处理|上表覆盖所有首批残留；来源/栏目/事实/版本/实验/图片/视频工具及导航回归|
|业务边界|组件操作前后工作区状态保持；网络全部拦截，未触发真实发布、回复或登录；未改后台发布路径|

迭代中出现三类失败：初始素材清单正常刷新被测试误计为 DOM 触发（等待 networkidle 后计数）、折叠内隐藏内容的 inner_text 检查（展开后检查）、系列/事实按钮已迁入统一工具组而旧测试未展开（改为真实可见路径）。相关断言没有使用 force 点击或降低原业务验证。

最终去重合并本轮报告：**37 个不同用例最终通过，0 个未解决失败**。最后内容/模态/栏目/事实验收 12 passed，路由/平台面板/启动检查 11 passed；相关图片、版本、实验、镜头编辑和设计变量回归也通过。报告：`.local/quality-pilot/browser-u09-acceptance.xml`、`browser-u09-routing-final.xml` 等。

全部 59 段 JavaScript 解析、资源引用、任务卡 precision、157 项 registry refs、前端隔离构建、相关差异空白检查通过。桌面及 390px 截图已复核，见 `.local/quality-pilot/browser-u09/content-*.png`；窄屏无整页溢出，展开工具组后可操作质量/系列/媒体入口。更广的触屏尺寸、键盘和辅助技术验收继续由 U10 负责。
