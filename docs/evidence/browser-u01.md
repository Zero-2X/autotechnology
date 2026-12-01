# BROWSER-U01 本地验收证据

日期：2026-11-02。范围：工作台公共设计变量、既有完成样式层和安全/登录组件。没有变更账号、业务接口或投递规则，没有真实服务启停或平台操作。

## 完成内容

- 新增 design-tokens.css，统一语义色、字号、系统字体、间距、圆角、阴影、控件高度和动效。旧变量通过单处别名继续兼容，包括旧导航/深色操作/圆角/阴影名称。
- 移除 index 内四套以及 workspace-design 内两套、product-finish 内一套 :root 调色，避免加载顺序重新带回蓝色边线。改造原完成层，保留现有布局和事件。
- 主内容白色，侧栏轻暖灰，近黑主要操作；成功/警告/危险/信息使用独立语义色。主按钮与登录按钮共用 action，公共输入/按钮标准高度 44px，密集按钮保留 36px。
- 登录、账号健康、发布恢复和能力清单使用共同颜色与文字层级；独立挂载安全组件保留默认回退。清楚的键盘焦点、减少动画偏好生效。
- 没有外部字体/CDN、图片生成或新素材；现有文字封面是代码原有的排版占位，不称为 AI 生成图片。

## 可重放验证

```powershell
python -m pytest tests/integration/test_design_tokens_ui.py tests/integration/test_account_health_ui.py tests/integration/test_browser_recovery_ui.py tests/integration/test_console_auth_ui.py -q
```

最终 6 passed，21.57 秒。完整页面测试用实际静态代码和合成 API 路由，覆盖桌面/390px 窄屏、导航、44px 控件、公共圆角、键盘焦点、减少动画及主题变量动态改变。原页面初始化的只读 guard POST 和状态投影 PUT 由假路由处理；未出现平台发布/浏览器打开/回复请求，所有请求均拦截，未访问真实服务。

运行时检查曾发现首页按钮仍被高优先级旧样式写死颜色，以及额外内联 :root 覆盖新变量；已迁移后重跑。早期测试误把既有合成初始化请求当作视觉变更副作用，现只允许上述两类假接口，仍严格拒绝平台动作和外部请求。

已目视检查完整页面截图，桌面与手机宽度无横向溢出。全页手机截图中的固定底部导航保持初始视口位置，不表示它固定在长图的底端。

- `.local/quality-pilot/browser-u01/overview-desktop.png`
- `.local/quality-pilot/browser-u01/accounts-desktop.png`
- `.local/quality-pilot/browser-u01/overview-mobile.png`
- `.local/quality-pilot/browser-u01/accounts-mobile.png`
- `.local/quality-pilot/browser-u01/login-mobile.png`

网页构建 `.local/browser-u01-build`、diff 空白、任务卡、计划、引用和 OpenAPI 门禁通过。原基线仍含计划内迁移缺项及 OpenAPI catalog_missing=37、反向缺项=11；本项没有新增 API。收尾重建并检查代码清点。

## 源文件 SHA-256

|文件|SHA-256|
|---|---|
|apps/web-console/src/assets/design-tokens.css|2821e760643b047069b2b5bd7a0cc457f6911f0f5eb417eb42ba1a4884e41041|
|apps/web-console/src/assets/product-finish.css|9db1e21d980e9ec783f04e838425286225a22d5a64333284c3c7512925f0ab36|
|apps/web-console/src/assets/workspace-design.css|f3ffd8c048a8ac8fa3e7b9343233de2186178554abcfd8b5515febe025afa400|
|apps/web-console/src/assets/console-auth.css|6a04b579fce77a6e5147a15f29600169c60dc0140349daee9976f0517d148dc5|
|apps/web-console/src/assets/account-health.css|a908bbbbc8859fe309b0cf5776c2f0f0d97968a82101a5e169e9e7fbabc095e5|
|apps/web-console/src/assets/browser-recovery.css|3e01617df508b14d81c68d1ccc5974e846df70328d04cbc44145af8de2ffa8c7|
|apps/web-console/src/assets/platform-capabilities.css|e52f8ec311db290c658f752bdbfa3bd08bb428717206f1b1a5ffa69745b572a2|
|apps/web-console/src/index.html|e77f83933e633789573c3954be80e4585ac261535e2b9f3cb3b054e9b7add859|

## 边界

这是公共视觉基础与隔离页面验收，不是所有页面重设计或完整无障碍认证。历史特定页面硬编码、深层 DOM 修补和更完整的设计组件迁移留给 U09，导航/入口由 U02 继续，首页优先级由 U03 继续。本项未启动或重启真实服务；运行中的静态页面需使用同版本资源并刷新。历史 A11/A12 哈希保留各项当时的验收版本。
