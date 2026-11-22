# 前沿模型发布台账

> 用途：一手事实快照，供面试、论文动机段、帖子核验复用。每条必须有来源与核验日期。
> 纪律：只记官方页 / 文档 / 通讯社可确认的事实；口径未确认的标出来。

## 记录格式

```
- YYYY-MM-DD | 事件 | 一手来源 | 状态 | 对我的影响
  状态：已核实 / 单一来源 / 存疑 / 已撤销
```

## GPT-6 系列（核验日 2026-10-24）

- 2026-09-03 | GPT-6 Astra 发布。98% FrontierMath Tier 4、99.9% ARC-AGI-3、100% ExploitBench，官方措辞均为"已达该测评上限" | openai.com/index/gpt-6-astra | 已核实 | 三个头部榜同日饱和 → 区分度归零，是评测方法论的现成论据
- 2026-09-03 | Astra 规格：上下文 1.05M tokens、最大输出 128K、$10 / $50 per M tokens、文本+图像输入 | 央视引 OpenAI 官方资料 | 已核实 | 长 agent 循环成本极高，不适合做默认路由
- 2026-09-03 | Astra 为首个达到 Preparedness「Critical」网络安全级别的模型；官方称前代无防护时 48% 概率越权操作，Astra 未出现 | 官方页 + CNBC 转述 | 已核实 | "未经授权行为率"可作为 agent-redteam 的新指标
- 2026-09-06 | 黄仁勋 X 发文「AGI has arrived」，称 Astra 用 ~10 万颗 GB200 NVLink72 训练、下一步 40 万颗 | 中央社 / 中国证券网 | 已核实 | 厂商+供应商的 AGI 叙事同源，需与能力证据分开看
- 2026-09-22 | 新增 GPT-6 Sol / Luna；Sol $2 per M input | TechCrunch（经 thebrief 转述） | 单一来源 | 循环层应路由到 Sol/Luna
- 2026-09-下旬 | GPT-6.1 Sol：接近 Astra 的 agentic 能力，价格更低 | Reuters（经 thebrief 转述） | 单一来源 | 待用官方页复核
- 2026-10-07/09 | GPT-6 全面开放：付费 Sol、免费 Luna；推出 Intelligent UI（流式生成可交互界面）；周活 12 亿 | OpenAI 产品公告 + 广州日报/北京日报 | 已核实 | 交互层从文本变运行时，是"Agent 栈"真正的变化点
- 2026-10 前后 | 原定 10 月发布的 GPT-6.1 Astra 在内部安全测试后取消 | Reuters（经 thebrief 转述） | 单一来源 | 比"首个 Critical 级"更重要的反面事实，帖子普遍遗漏
- 2026-10 | GPT-Live-1 进 API：全双工，$0.05/分钟，可把推理委派给 Astra 等后端；Tau3 83.6% vs GPT-Realtime-2.1 45.7% | openai.com/index/introducing-gpt-live-1-in-the-api | 已核实 | 语音 agent 的成本结构变了（按时长而非 token）

## Atria Dawn（上海人工智能实验室，核验日 2026-10-27）

- 2026-10-14 | 正式版（Atria Dawn）README 从 Preview 切到 full release，当时代重仍标 Coming soon；托管 API 已可用 | github.com/atria-asi/Atria-Dawn 提交历史（经 ai-tldr 转述） | 单一来源 | 「10-27 炸裂发布」的传播时点与事实上线时点差 13 天
- 2026-10-23 | 正式版权重与 FP8 权重上线 Hugging Face（internlm/Atria-Dawn）与 ModelScope；353 个权重文件、BF16 约 1.5TB、FP8 约 0.76TB | HF 仓库 + tsnmedia 实测文件数 | 已核实 | 「全开放权重」成立；本地跑起来需多机多卡，官方未公布硬件要求
- 2026-10-27 | ModelScope 在 X 宣布该发布，中文社区帖同日爆发 | aicoder 新闻页 | 单一来源 | 解释了传播日，不改变 10-23 的权重可用日
- 规格 | 上下文 512K（Preview 256K）、纯文本输入（图片被 400 拒绝）、MIT、SGLang v0.5.13.post1+ / vLLM v0.23.0+、model id `Atria-Dawn`、OpenAI 兼容 `discovery-api.intern-ai.org.cn/v1`、国际端点 `api.atria-asi.ai/v1` | GitHub README_CN 原文 | 已核实 | 帖子这部分全对；10-23 前有二手稿写 256K，系引旧版 README
- 归属 | 基座为 744B MoE GLM-5.2（智谱 Z.ai 开源），Atria Dawn 是在其上的后训练；HF metadata 记约 753B 参数 / 架构 glm_moe_dsa / 256 路由专家 8 激活 | explainx 引 HF metadata + tsnmedia 引 config.json | 已核实 | 「744B 新模型」宜表述为「GLM-5.2 后训练 753B」，避免把基座功劳记在上海 AI Lab 头上
- 分数（全部 vendor-reported，无第三方复现） | AutomationBench 54.7（Opus 5 49.4）、SkillsBench 67.8（63.7）、WideSearch 84.6（84.0）、CyberGym 86.8（Opus 5 未列） | README 评测表 / atria-asi.ai | 已核实数值，未复现 | WideSearch 仅 +0.6，属噪声量级，不能作「反超」证据
- 反向分数（同一张表） | SWE-bench Pro 61.7 vs Opus 5 76.5；Terminal-Bench 2.1 81.0 vs 90.2；NL2Repo-Bench 50.0 vs 79.9；Harbor-Index 17.3 vs 41.0；DeepSWE 49.3 vs 72.6；JobBench 57.5 vs 68 | 同一 README 表 | 已核实 | 「全面领先」不成立：赢在检索/自动化/安全，输在工程编码
- CyberGym 口径冲突 | 第三方 Proximal 实测 Opus 5（=Claude Fable 5.1 / Opus 5）CyberGym pass@1 为 81.0%，其修正版 CyberGym-Verified 为 87.8%；同文测 Kimi K3 81.9、GLM 5.3 82.8，与 Atria 表内 78.7 / 84.5 不一致 | proximal.ai/blog/cybergym-cyberrl | 已核实（第三方） | 「CyberGym 86.8 反超 Opus 5」未经证实；且该文称 CyberGym 已接近饱和、归因方法不可靠

## Particle-1（Particle AI，核验日 2026-10-29）

- 2026-10-28 | Particle-1 发布：对 DeepSeek V4.1 Flash（1017）做 RL 后训练，rank-64 LoRA 覆盖全层 experts、可训参数约 1.25%，GSPO 更新，Miles/SGLang/Megatron 基础设施；已上自家 API、OpenRouter、Vercel AI Gateway | particle.ai/blog/introducing-particle-1 + OpenRouter 列表 + Vercel 公告 | 已核实（存在与渠道） | 归属是 Mixpanel 创始人 Suhail Doshi 的 Particle，与 DeepSeek/梁文锋无关——中文帖子「梁圣徒弟」是玩梗，勿写进正式材料
- 2026-10-28 | 数字声明：四基准（Terminal-Bench 2.1 / ReactBench / ADE Bench / DeepSWE 1.1）输出 token 少 28.4%~52.2%、每任务成本低 34.4%~51.6%；汇总表 Particle-1 $0.2211 / 59,580 tok / 72.57%，基座 $0.3368 / 83,246 tok / 71.15%，GLM 5.3 Flash $0.6523 / 98,155 tok / 66.82% | 发布博文（Terminus 2 harness、512k、temp 1、top_p 0.95、每任务 16 rollouts、成本按 95% cache hit 估算） | 数值已核实，**无第三方复现**；Particle 自认 1.4pp 通过率优势在置信区间内 → 只能表述为「无显著精度损失」
- 2026-10-28 | 定价口径冲突：发布博文 $0.30/$0.006/$1.20（未缓存输入/缓存/输出，与基座同价），OpenRouter 列表 $0.25/$1.00、cache read $0.03、上下文 1,048,576 | explainx 逐项对比 | 已核实冲突，未解释 | 预算一律按实际调用的 provider 现价重算，别沿用 95% cache hit 假设
- 2026-10-28 | 未开源权重（仅 API）；域外基准与基座接近：GPQA-D 90.40 vs 90.91、Tau Airlines 86.00 vs 88.00、MMLU 86.08 vs 85.98、BabyVision 89.18 vs 89.60 | 发布博文 | 已核实（vendor-reported） | 薄 adapter 继承基座优缺点；Tau Airlines -2pp 是四项里最大落差
- 2026-10-28 | 反面证据在厂商自己的合同审阅 sweep 里：adapter 强度 1x→8x 时 token 省 24.6%→78.7%，但 8/8 全过降到 3/8 通过；Particle 自述「把有用的限定条件连同冗余分析一起压掉了」 | 发布博文（Harvey LAB 单任务，每组 8 rollouts） | 已核实（厂商自述，n=8 不足） | 「少 token」是旋钮不是免费午餐；评测时须查跳过测试/文档/错误处理

## OpenScale（第三方推理 API 广告帖，核验日 2026-10-29）

- 2026-10-27 | OpenScale（@openscale_hq，X 付费广告）宣传「无限令牌、统一价格 / Unlimited tokens. One flat price. Try from $5」，称在 DeepSeek V4.1 Flash 上运行编码代理、包含 GLM 5.3 Flash | X 广告帖截图 | **部分属实（核心口径与官网矛盾）** | 广告口径不可直接转述；「无限/包月」方案在官网不可见（可能需登录后可见，无法 live 复核）
- 快照 | openscale.so 官网（2026-10-29 实抓）定价为**纯 PAYG 按 token 计费**：1M tokens $0.39 线性价，自述 "billed only for tokens used / no commitments"；模型目录：DeepSeek V4.1 Flash $0.06/$0.003 缓存/$0.24（5 折 promo，1M 上下文，200+ tok/s）、GLM 5.3 Flash $0.12/$0.024/$0.40（8 折 promo，100+ tok/s）、Muse Glimmer 30B $0.30/$0.04/$1.20 且 22:00-05:00 UTC+8 免费 | openscale.so 首页 | 已核实 | 全站无 $5 订阅档；$5 最合理读法是预充值起投额，官网未见明示
- 归属 | OpenScale = YC 孵化、LatentSpace 打造、注册地新加坡的推理 API；Anthropic/OpenAI Responses/Chat Completions 三协议兼容，官方宣称 Chat/Messages 请求不留存（Responses 保留 30 天） | subconscious.dev 横评页（竞品来源，非中立）+ openscale.so 自述 | 前者单一来源，后者已核实 | 第三方中转：请求内容对方服务器可见，密钥与敏感代码勿走



- Terminal-Bench Science 0.1：Astra 64.6%、Claude Fable 5.1 52.6%、成本低约 31%。数值来自官方页图表，**口径未确认**（成本估算方法未披露）。
- Sol / Luna 的完整定价与上下文，需回官方 pricing 页。

## Particle-1 第二轮：中文 X 帖二次传播（2026-11-14 核验）

- 时间线 | X @NFT_Chen（SuSu_酥酥）帖 2026-11-14 06:40 前后发，标注「现在已上线」；实际发布日 2026-10-28 → **旧闻新发 17 天**，中文圈传播滞后一个版本周期 | particle.ai/blog/introducing-particle-1（Oct 28, 2026）| 已核实 | 帖内所有数字逐一比对博文，无一虚报
- 数字逐条 | 45%（博文 ~45% avg）、最高省 52%（博文 28.4–52.2%）、$0.3368→$0.2211、通过率 72.57 vs 71.15、rank-64 LoRA≈1.25% —— 全部与博文一致 | 博文正文+脚注 | 已核实 | 唯一取整放大：账单「降 34%~52%」，博文是 34.4%–**51.6%**
- 口径失真 | 帖称「置信区间内持平甚至微优」；博文原话仅 "within the confidence intervals of the base model"，未主张更优。+1.42pp 不能读成提升 | 博文 Results 段 | **部分属实（口径偏差）** | 与 10-29 台账结论一致：只能表述为「无显著精度损失」
- 归属 | 帖标签 #梁文锋 #大胖鱼 + 开场「梁圣徒弟来了」；Particle 创始人 Suhail Doshi（Mixpanel/Playground AI），投资方 YC / Caffeinated / 8VC，about 页团队背景为 diffusion 模型、浏览器、网络协议、数据库，**无线索指向 DeepSeek** | particle.ai/about（2026-11-14 实抓）| 不实（玩梗被当成事实传播）| 唯一真实关系：DeepSeek V4.1 Flash 是它的基座，同时在平台上被当竞品售卖
- **跨平台价差（本轮新增）** | Particle 平台标价 ≈ DeepSeek 官方**高峰价**×1.06：$0.30/$0.006/$1.20 vs 官方高峰 2元/0.04元/8元每百万（≈$0.282/$0.0056/$1.13）。而官方**空闲时段价 = 高峰 5 折** | 博文脚注 2-3 + api-docs.deepseek.com/zh-cn/quick_start/pricing（2026-11-14 实抓）| 已核实 | 按同比例 0.47 折算：基座在官方空闲价下每任务 ≈ $0.3368×0.47 = **$0.158 < Particle-1 的 $0.2211**。**「省 45% token」只在同单价前提下等于省钱**；换回 DeepSeek 官方闲时价，基座反而便宜约 40%
- 逃生口 | Particle 有 Flex 档（忙时排队）全价 5 折 → Particle-1 输出 $0.60 vs DeepSeek 官方闲时 $0.563，基本打平，token 优势此时才真正兑现 | pricing FAQ 第 03 条 | 已核实 | 想真省钱：Particle-1 走 Flex，或等 DeepSeek 官方自己上后训练版
- 反面证据复核 | 博文自曝 Harvey LAB 单任务 adapter 8× 强度时通过率 8/8→3/8；仍无任何公开第三方复现 token 效率 | 博文 Generalization 段 + HN/Reddit 无相关讨论串 | 已核实 | 「45%」是厂商单口径单 harness（Terminus 2 / mini-swe-agent）结果，非通用结论

## 不可采信来源（黑名单）

- `techpulse.press`：称 GPT-6 于 10-08 发布、10M 上下文、$5/$25、某高管 10-04 辞职，与 OpenAI 官方页及央视报道全线矛盾，且自造 FAQ 与代码示例。
