# 热点雷达 · 专家评议 · 双评分 · 一键发布（hotspot-desk）设计

日期：2026-12-14
状态：已与用户确认（方案 A：仓内新增模块 + 独立页面）
基础仓：`Zero-2X/autotechnology`
分支：`feature/hotspot-desk`

## 1. 问题

现状：该仓能造多平台文案、能审批、能经浏览器/官方 API 发布，但**选题靠人工**，热点来源、专家意见、质量判断都没有结构化的沉淀。用户要做的是：

1. 自动挖出值得写的新模型发布 / agent 能力突破 / 技术落地热点；
2. 发布时能带上**真实专家的权威意见**；
3. 给**热点价值**和**我们产出物的效果**各打一个分；
4. 在独立界面里点一下就能把内容推送到小红书/抖音创作者中心，**停在发布按钮前**由人确认。

## 2. 已确认决策

| 决策点 | 结论 |
|---|---|
| 落点 | 仓内新增模块 `modules/hotspot/` + 独立页面 `apps/hotspot-desk/` |
| 热点来源 | 用现有 `MODEL_PROVIDER`（zpproxy/webaiproxy）模型的联网能力 |
| 专家意见 | **两者都要**：真实公开言论（可溯源）+ 多模型 AI 圆桌 |
| 评分 | 双分：热点价值分 + 产出物质量分，多模型盲评取中位数 |
| 发布 | 复用现有 `distribution` + `platform_browser`，`auto_publish=False` 停在 `draft_prepared` |
| MVP 产出物 | 先做文字稿；视频后续接现有 `video.py`/`motion.py` |
| 前端 | 新的独立静态页面，不改 444KB 的 `web-console/index.html` |

## 3. 核心边界（两条铁律）

### 3.1 模型搜出来的链接必须回抓核验

模型联网会给链接，也可能编链接或张冠李戴。任何来源在进入专家取证前，必须由服务端回抓：

- URL 可达（2xx / 跟随重定向后可达）；
- 返回正文包含候选摘要里的关键片段；
- 记录 `fetched_hash`（正文 SHA-256）与 `fetched_at`。

任一不满足 → `status=unverified_source`，候选**不得进入第 ③ 段（专家取证）**。这不改动现有 `source_collection` 的合规采集依据模型，只是新增一条"候选级"核验。

### 3.2 真实专家 ≠ AI 圆桌

- `ExpertEvidence` 只存**逐字引用**（quote）+ 源 URL + 抓取 hash + 发布时间。不存转述、不存模型改写。回抓时逐字命中才算有效。
- `ExpertPanel` 是 **AI 评审团**，席位记录模型 ID 与人格设定。
- 二者在数据层、API、界面、导出稿中**必须分开呈现**：导出稿分"专家观点（附原文链接）"与"编辑部圆桌（AI 生成）"两节，AI 圆桌一节带明确标识。

## 4. 领域模型

新增 `modules/hotspot/`，沿用仓内既有风格：`sqlite3` + 不可变快照 + append-only 事件 + 幂等命令 + hash 校验（参照 `modules/topic/opportunity.py`）。

### 4.1 HotspotCandidate

```
id            TEXT PK
org_id        TEXT
title         TEXT
summary       TEXT
category      TEXT  -- new_model | agent_capability | landing | other
event_date    TEXT  -- 事件发生日（模型返回，可空）
detected_at   TEXT
status        TEXT  -- detected | unverified_source | verified | rejected | promoted
sources_json  TEXT  -- [{url, title, excerpt, fetch_ok, fetched_hash, fetched_at, http_status}]
payload_hash  TEXT
```

状态机：`detected → verified | unverified_source`；`verified → promoted | rejected`。
`unverified_source` / `rejected` 不可回退，只能由人工重新核验生成新候选（保留历史）。

### 4.2 ExpertEvidence

```
id               TEXT PK
org_id           TEXT
hotspot_id       TEXT FK -> hotspot_candidates(id)
speaker          TEXT
speaker_role     TEXT  -- 可空
speaker_org      TEXT  -- 可空
claim_quote      TEXT  -- 逐字引用
source_url       TEXT
source_type      TEXT  -- official_blog | paper | interview | social | talk | other
published_at     TEXT  -- 可空
fetched_hash     TEXT
quote_verified   INTEGER  -- 0/1，回抓逐字命中
captured_at      TEXT
```

`quote_verified=0` 的记录保留留痕，但不参与圆桌输入与导出稿。

### 4.3 ExpertPanel

```
id               TEXT PK
org_id           TEXT
hotspot_id       TEXT FK
evidence_ids_json TEXT  -- 参与输入的 ExpertEvidence（仅 quote_verified=1）
seats_json       TEXT   -- [{model, persona, verdict, dimensions, rationale, dissent}]
consensus        TEXT
dissent_json     TEXT
decider_verdict  TEXT
model_disclosure TEXT   -- 固定 "ai_panel_not_human_experts"
created_at       TEXT
snapshot_hash    TEXT
```

席位结构：3 评审 + 1 Decider，沿用 harness 的异构原则（不同厂商/不同人格），具体模型由配置给出，缺席位时报错而非降级静默补齐。

### 4.4 HotspotScore / OutputScore

```
-- 共用一张表，用 kind 区分
hotspot_scores (
  id             TEXT PK
  org_id         TEXT
  hotspot_id     TEXT FK
  kind           TEXT  -- hotspot | output
  deliverable_ref TEXT -- output 分才填：draft_id 或 variant 标识
  dimensions_json TEXT -- 各维度原始分 + 聚合分
  raw_scores_json TEXT -- [{model, per_dimension}]
  aggregate_json TEXT  -- 中位数
  snapshot_hash  TEXT
  scoring_version TEXT -- hotspot-score-v1 / output-score-v1
  created_at     TEXT
)
```

维度：
- hotspot：`novelty` / `impact` / `verifiability` / `timing_window`
- output：`accuracy` / `depth` / `readability` / `expert_citation_density` / `hook_strength`

聚合用**中位数**（比均值抗单模型跑飞），每维 0–100，两分独立快照。

### 4.5 事件与命令表

沿用现有模式，新增：

- `hotspot_events`（append-only，禁止 UPDATE/DELETE 触发器）
- `hotspot_commands`（org_id + idempotency_key 主键，payload_hash 冲突检测）

## 5. 流水线

`modules/hotspot/pipeline.py`，六段，每段写库后可中断续跑：

```
① discover  模型联网搜索 → 草拟候选     → status=detected
② verify    回抓来源，核验可达+命中     → verified / unverified_source
③ gather    模型检索真实发言人逐字引用   → ExpertEvidence（回抓核验）
④ panel     3 评审 + 1 Decider 基于证据  → ExpertPanel
⑤ score     HotspotScore + OutputScore  → 不可变快照
⑥ draft     组装 build_content_studio   → draft，再评 OutputScore
```

硬约束：
- ② 不通过，③④⑤⑥ 一律不执行（代码级前置断言，不是提示）。
- ③ 的所有输入必须 `quote_verified=1`。
- ④ 的输入只来自 ①②③ 的已落库数据，不重新联网。
- ⑥ 交给 `build_content_studio(command, model_result=...)`，不重写造稿逻辑。

## 6. 模型调用

- 复用 `modules/model_gateway/` 的 provider 配置（`MODEL_PROVIDER` / `MODEL_BASE_URL` / `MODEL_ID`）。
- 联网搜索：在请求消息里显式要求模型返回结构化 `{title, summary, category, event_date, sources:[{url,...}]}`。因为当前网关是通用 chat completions，不保证供应商侧真的联网；因此**② 的回抓核验是唯一事实来源**——模型声称的任何链接都必须过回抓，否则作废。这一点写进代码注释与文档，避免后人误以为"模型说搜了就是真的"。
- 若供应商不支持联网，① 会产出空或低质候选；此时流水线报 `SEARCH_UNSUPPORTED` 而不是编造候选。

## 7. 界面（apps/hotspot-desk/）

纯静态页面，沿用 `apps/web-console` 的构建方式（`node scripts/build.mjs`，输出 `index.html + assets/`）。

三栏：

- 左：热点列表（状态/类别/双分筛选），卡片显示标题、双分徽章、状态。
- 中：详情。来源卡片（可点开原文）、**真实专家观点**（逐字引用 + 作者/机构/链接）、**编辑部圆桌（AI）**（共识/分歧/Decider）、**产出稿**（各平台变体预览）。
- 右：操作面板。双分、圆桌席位状态、按钮：重新核验 / 评分 / 一键发布 ▾。

一键发布流程：

1. 选平台（小红书 / 抖音）。
2. 调 `launch_platform_session(platform, account_key, target="publish", auto_publish=False, content=...)`。
3. 复用现有 profile 登录态 → 打开创作者中心 → 自动填标题/正文/图。
4. 停在 `draft_prepared`，人工点发布。
5. 人工登记已发布 / 回填链接，沿用现有 `reservations.confirm_published`。

## 8. API

新增 `/internal/hotspots` 路由组，挂在现有 FastAPI app（`apps/api/main.py`）上，鉴权复用现有 console auth：

```
GET   /internal/hotspots?status=&category=&min_score=
GET   /internal/hotspots/{id}
POST  /internal/hotspots:discover       -- 触发 ①（幂等键）
POST  /internal/hotspots/{id}:verify    -- 触发 ②
POST  /internal/hotspots/{id}:gather    -- 触发 ③
POST  /internal/hotspots/{id}:panel     -- 触发 ④
POST  /internal/hotspots/{id}:score     -- 触发 ⑤
POST  /internal/hotspots/{id}:draft     -- 触发 ⑥
POST  /internal/hotspots/{id}:reject
GET   /internal/hotspots/{id}/scores
POST  /internal/hotspots/{id}/publish   -- 调 launch_platform_session，返回 job_id
```

所有写命令要求 `Idempotency-Key`，权限沿用现有 `resource:read` / `resource:write` 约定。

## 9. 错误处理

- 联网失败/供应商不支持 → `SEARCH_UNSUPPORTED` / `DISCOVERY_FAILED`，不产生候选。
- 回抓失败 → 候选 `unverified_source`，带 `fetch_ok=false` 的 source 明细。
- 引用回抓未命中 → `ExpertEvidence.quote_verified=0`，不参与后续。
- 圆桌缺席位 → `PANEL_QUORUM_MISSING`，不静默降级。
- 评分模型返回非法维度 → `INVALID_SCORE_COMPONENT`，整次评分失败不落快照。
- 发布中浏览器异常 → 复用现有 `submitted_unknown` / `verification_required` 语义，不重发。

## 10. 测试

- 单元：每个聚合根的状态机、幂等命令、快照 hash 复算；② 的核验逻辑用假 fetcher；③ 的逐字命中判定。
- 集成：流水线 ①→⑥ 在假模型 + 假 fetcher 下跑通；② 失败时 ③④⑤⑥ 被阻断；`ai_panel_not_human_experts` 标识存在。
- API：鉴权、幂等键冲突、非法状态转换。
- 不写真实外网测试；全部用注入的 fetcher/model stub。

## 11. 不在本轮范围

- 视频/配音产出（后续接现有 `video.py` / `motion.py`）。
- 发布后的传播效果分（播放/完播/转发回捞）。
- 多租户 UI 与团队协作细节（沿用现有 auth）。
- 自动发布（`auto_publish=True`）——本轮固定停在发布前。
