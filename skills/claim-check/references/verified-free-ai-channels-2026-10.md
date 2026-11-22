# 已核验免费 AI 渠道快照（2026-10-22，会过期，用前复核官网）

## 官方 / 半官方渠道（优先推荐）

| 渠道 | 核验事实 | 风险/注意 |
|---|---|---|
| DeepSeek 官方 API | 峰谷计价：高峰=北京时间工作日 9:00-12:00、14:00-18:00；闲时输出 ¥4/百万 token、缓存命中 ¥0.02/百万。官方从无"免费"，只有半价 | 最稳，国内直连；批量任务排闲时 |
| 阿里云百炼 | V4 Flash / V4 Pro 各 100 万 tokens 免费额度（多方教程口径） | 支付宝登录，国内稳定 |
| ModelScope | 日均 2000 次调用免费，单模型日限 500 次 | 钉钉/支付宝登录 |
| OpenCode Zen / OrcaRouter / NVIDIA Build | llmperks 收录的 3 个 DeepSeek V4.1 Flash 免费端点（2026-10-15 起 OpenCode 宣布免费） | 免费端点限速/可能要求数据用于改进 |

## 聚合器 / 中转站（Google 登录、无卡可薅）

| 渠道 | 核验事实 | 风险/注意 |
|---|---|---|
| ZenMux (zenmux.ai) | 新加坡 NexaMind；免费槽位机制真实（`deepseek-v4-flash-free`、`glm-5.3-free`，Claude Sonnet/Fable 曾限时免费）；Token Pack（1M/10M）为活动发放，非永久 | 促销逐月变；注册后需在 Model Restriction 填 `:free` 模型名 |
| Token Harbor (tokenharbor.ai) | 新加坡 PTE LTD；$0 档 `:free` 路由（deepseek-v4.1-flash:free、mimo-v2.6-flash:free），新号 $12 赠额，无卡 | 免费路由默认关闭、opt-in 后可能留存 prompt 用于训练；rolling 7 天额度；有中国 IP 被风控反馈 |
| BlazeRail (blazerail.com) | 官网现为"一次性存 $1"解锁 $0 模型+每日 Claude/GPT 额度（推文常写 $5，已过时） | 中转站，prompt 过第三方 |
| Whatstoken.ai | PAYG 网关，官网有时段补贴表（如 UTC-4 时区 00-08 点、20-24 点 Free，闲时按官方价折扣） | 页面 JS 渲染难 live 复核；时段按站点时区；补贴随时可撤 |
| LarpRouter (larprouter.com) | 真实存在（15 模型 live），但官网口径是 PAYG、最低 $1、crypto/redeem code 充值 | "免费"无法证实；推文多带返佣链接 |
| Perch AI (perchai.app) | 免费 Starter 每月 20,000 PT（约 $20 用量），无卡 | 不是公开 API！CLI/桌面/Web 产品，直连内部端点可能被封号；Starter 数据默认进训练计划（可关） |
| Alysis Code (alysiscode.com) | 开源 coding agent（GitHub: AlysisAi/alysis-code），官网确有"50 free credits/月" | 积分仅对其托管用量；本身 model-independent，自带 API key 更划算 |

## 工具 / 硬件类

| 渠道 | 核验事实 | 风险/注意 |
|---|---|---|
| InstaBox (instabox.sh) | YC P26（InsForge，CEO Hang Huang 前亚马逊 PM），2026-10-14 邀请制 beta；5 台 × 4C8G（共 20C/40G）、20G 存储、30 分钟空闲挂起、Google 登录+邀请码（数小时~3 天） | "12 月 1 日前免费"无官方佐证；beta 别放重要数据；地域不可选 |
| Kiro (kiro.dev) | AWS 出品；Claude Opus 5.5 真实存在（experimental，仅 Pro 及以上，1M 上下文，2.0x credit 倍率）；官方新用户优惠=首次升级得 $20 credit（仅够 Pro $20/月首月）；免费档 50 credits/月含 Sonnet 4.5/DeepSeek 3.2 等 | "40/200 刀套餐免费"不实；空储蓄卡套路有封号风险；social login 免费/个人档内容默认可能用于训练（可 opt out）；禁止经第三方 harness 使用订阅 |

## 通用背景

- 2026-10 语境：DeepSeek V4.1 Flash（552B MoE，MIT 权重）引发价格战，OpenCode/ZenMux/TokenHarbor 等以免费路由获客；免费=限时获客手段，不是常态。
- 大量"免费全模型"站点共用同一上游，速度与稳定性差（dev.to 行业分析口径）。

## 2026-10-29 追加：阿里云学生 300 元券 → Qoder CN Pro（官方，非返佣）

| 渠道 | 核验事实 | 风险/注意 |
|---|---|---|
| **云工开物 300 元学生券** | university.aliyun.com/buycenter 官方规则原文：中国高校在校生（专/本/硕/博/在职研）认证后，**每人每 12 个月 1 张**，券有效期 1 年；下单页选「Qoder CN 个人专业版 Pro 1 个月」自动抵扣 | 「每日数量有限，先到先得」；券不可与折扣叠加、同商品只抵 1 次、不可转让/外借（违规可收回权益）；**必须在阿里云下单页抵扣，Qoder 官网下单不行**；认证/领券/下单/登录须同一阿里云账号 |

- 同期官方活动（2026-10 在办）：千问会员教育计划、Meoo 学生 5 万积分、50 元全模型通兑券、挑战杯合作赛题。Qoder 侧另有 `Qoder 1024·创造力集结` SOTA Credits 补给包（第 4 轮 4,096 credits/天，10-28~10-30 每天 00:00 开放，当日 23:59 失效）。
- **竞赛不属于免费渠道**：2026 Qoder 高校创造力大赛（详见 workspace 台账）报名/提交截止 2026-11-30 18:00，奖金池 ¥88,500。

## 主要来源

kiro.dev/docs/billing、kiro.dev/docs/models、zenmux.ai、tokenharbor.ai/pricing、blazerail.com、larprouter.com、perchai.app/pricing、alysiscode.com、whatstoken.ai、instabox.sh、linux.do、llmperks.com、3520.net、usagebox.com、每日经济新闻（2026-10-19）

## 2026-10-25 追加（跑 ai-memory ab 时实测）

| 渠道 | 实测事实 | 风险/注意 |
|---|---|---|
| **Kilo Gateway 匿名档** | `https://kilo.ai/api/openrouter/v1` 的 `kilo-auto/free` **无需注册、无 API key** 即可调用；自动路由到 `reflection/beam`。OpenAI 兼容。GET `/api/gateway/models` 公开列出 156 个模型、其中 13 个 `:free` | 第三方网关可见全部请求内容；仅限非敏感流量。匿名档仅接受「无 Authorization 头」或「空 Bearer」，任何非空无效 token 返回 401 INVALID_TOKEN |
| OpenRouter `:free` | 官网 limits 页确认：历史充值 <10 credits → 20 请求/分、50 请求/天；≥10 credits → 20 请求/分、1000 请求/天。`GET /api/v1/key` 可查 `free_model_daily_requests` | 需注册拿 key；免费路由数据政策见其 ToS |
| ModelScope | `api-inference.modelscope.cn` 可达，`GET /v1/models` 免鉴权列出 37 个模型（DeepSeek-V4-Flash、Qwen3.5-27B、GLM-4.7-Flash 等） | 推理需单独 API Token（`~/.modelscope/credentials/session` 的 session 令牌**不能**用于 API，实测 401） |
| molab（marimo） | **不是 LLM API**，是 marimo 免费云 notebook：4C/32G，可挂 RTX Pro 6000 Blackwell 96GB，12 小时会话，90 分钟空闲关停；内置 W&B Inference 免费模型（含 Kimi-K2.6） | notebook 公共但不可发现；适合当算力用，不适合当 API |

## 2026-10-26 追加：订阅激活码转售（灰产，区别于中转型）

| 渠道 | 核验事实 | 风险/注意 |
|---|---|---|
| **shop.xiaocaoai.vip / Gemini Pro 18个月 ¥17** | 页面属实：¥17、自动发货、仅售「激活链接」、会员可见。售前条款原文：账号须**完全无**任何 Gemini / Google One / AI 方案 / 家庭组 / 免费试用；质保**只覆盖发货后 24h 内链接未被使用**；明确不保地区、不保风控、不保使用时长 | ① 18个月这一档与 **Jio（印度）官方 Google AI Pro 促销**口径完全吻合（jio.com/google-gemini-offer/：18个月、₹35,100、需 ₹349+ 5G 套餐、每个号码限兑 1 次、须全程维持套餐有效、活动期 2025-10-30→2026-10-29）——但「该店链接=Jio 码」为**推断，未证实**；② 中国大陆 / 香港 / 俄罗斯账号常见「不面向您所在的地点提供」；③ 只保 24h，过后不退不换 |
| **Google Antigravity 个人版** | 官方 pricing 页：个人版 **$0/月**（GA），含无限 Tab 补全、无限 Command 请求、基础每周速率限制；更高配额需 Google AI Pro / Ultra | 想用「反重力」不必买码——免费档已可用；付费只买速率与并行 agent 数 |
| **Gemini Pro ≠ Gemini API** | AI Pro 是消费级订阅（Gemini app / 5TB 存储 / NotebookLM / Veo / Antigravity 配额），**不等于 API 调用额度**；跑评测/批量仍走 AI Studio 或 Vertex 的独立计量 | 常见性质错配：把订阅当无限 API |

**区分一类风险**：2026-10-23 检察日报 / 重庆日报 / 陕西网信办集中报道的「低价 AI 会员」黑灰产，指的是**共享账号、中转网页、拆分 API 密钥**——用户数据经第三方服务器。本条属**激活码转售**，账号仍是自己的，数据不经卖家服务器，隐私风险显著低于中转类；主要风险是**权益中途掉落 + 违反 Jio/Google 促销条款 + 零质保**，而非数据泄露。

**本机网络实况（2026-10-25）**：`static.crates.io` / `openrouter.ai` / `kilo.ai` / `api-inference.modelscope.cn` / `api.moonshot.cn` / `open.bigmodel.cn` / `api.siliconflow.cn` / `dashscope.aliyuncs.com` / `api.deepseek.com` / `ark.cn-beijing.volces.com` 均可达；`api.openai.com` / `chatgpt.com` / `github.com` / `huggingface.co` / `generativelanguage.googleapis.com` / `api.llm7.io` / `molab.new` 被代理阻断（502）。

## 2026-10-27 追加：《今天值得拿的》三条（Databricks / 智谱 AutoClaw / Powerdrill）

| 渠道 | 核验事实（as-of 2026-10-27） | 卡片口径偏差 / 风险 |
|---|---|---|
| **Databricks Free Edition** | 免费、无卡、长期有效；但**仅 serverless**，不支持自定义 compute；**无 GPU 服务端点**、无 provisioned throughput、无 GPU 自定义模型与批量推理；SQL warehouse 限 1 个且仅 `2X-Small`；Jobs 每账号并发 5；App 3 个且启动 24h 后自动停；**出网仅白名单域名**；1 workspace + 1 metastore，无 Account Console；**明确禁止商用**，长期不活跃可被删号；LinkedIn 实名可解锁有限 AI Runtime（docs 更新 2026-10-18） | 卡片「完整 Data + AI 平台」不实——是受限 serverless 子集；「20 台自动关机」在官方文档中无对应表述（文档写的是超配额后 compute 当日关停）。**对 Kaggle 无用**：无 GPU + 出网白名单 → 装不了任意包、拉不了数据；有奖比赛涉商用条款需自查 |
| **智谱 AutoClaw** | 官方首页与第三方评测口径：新号 26,000 积分（约 $20，30 天有效）；月度登录积分仅付费档 Lite 5,000 / Pro 10,000 / Max 26,000；接入 GLM Coding Plan 限时 150% 额度加成；桌面端本地运行但上下文上行云端 | 卡片「升级到 2.2.0 自动到账 5000 积分」**未证实**——官网无 2.2.0 版本公告；5000 积分对应「Lite 档月度登录权益」或早期 5000 体验积分，触发条件被写错。智谱自家页面价值折算互相矛盾（60 元 / 109 元 / 120 元），折算数字不可作决策依据 |
| **Powerdrill Bloom Pro** | 官网 pricing 实测：Pro 标价 $16.58/月，年付 −20% → **$13.27/月**，首年 $159.20，次年起 $199/年；**仅年付**，无月付；Free 档 1,000 积分/日刷新；Pro 另加 5,000 积分/月 + 20 个定时任务 | 卡片「原价 $63.27/月」不实（真实原价 $16.58/月，$63.27 无出处）且 8 折与原价自相矛盾（$63.27×0.8≠$13.27）。Free 档 1,000/日 ≈ 3 万/月，**已超 Pro 的 5,000/月增量**，轻度使用无需付费 |
