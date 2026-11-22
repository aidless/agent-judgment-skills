---
version: 0.1
name: page-assertion-card-scoping
description: 判一张 UI 卡片的行为，断言必须切到该卡 DOM 范围内——同一句文案常在多张卡渲染且各自阈值不同，全页断言会让兄弟卡替本卡回答，两个方向都可能被代答。管三件事：切断言域（按卡头切 HTML 段、找不到就判红、隔离该卡读的全部外部源）、判来源唯一性（同句文案是否跨卡、断言前先确认）、给「切卡」本身配守卫（故意指错卡头必须红，且先断言注入前提为真）。Use when writing or fixing an assertion about one card, panel, or widget on a rendered page, when a page-wide assertIn/assertNotIn fails or passes for reasons unrelated to the card under test, when a test patches only part of what a card renders, or when isolating the unit under test. 触发词：卡片断言、切卡、这张卡、全页断言、兄弟卡、同一句文案、只patch了一路、盘上真产物漏进来。Not for proving a new guard test can go red — two directional mutations and pinning the counter-fixture near the threshold are guard-test-two-direction-mutation; not for changing an already-shipped criterion (verify-criterion-change-before-trusting-it); not for verifying a count or a path before citing it (measurement-ruler-attribution).
metadata:
  version: "0.1"
  root-note: 参考案例来自 paperreview-local 工程（模板 tech_overview.html 两处渲染同一句、阈值 168 与 72）。该工程会移动或改名——引用具体路径与行号前先 stat 一次；查不到就只留规则与判别式，换一个当前工程里的同类页面例子，不要让一个查无此处的例子承重。
---

# 页面卡片断言的作用域

## Overview

一条判「这张卡会不会说某句话」的断言，如果在整页 HTML 上判，那它量的不是这张卡。同一句文案被多张卡
渲染是常态（各卡各有一套阈值与数据源），全页判等于把判决权交给整页里任何一个恰好说出这句话的单元。

判据形式化：被测对象是元素 `E`，但断言的搜索域是 `S` 且 `S ⊋ E`。**先证明 `E` 才是 `S` 里那个该被读的
元素**——不成立就先切断言域，再谈断言内容。

## 1. 切断言域

### 1.0 排障入口：先打印命中归属，再分叉产品缺陷还是判据缺陷

本节是 §1.1 的排障入口，不是独立的一格规程。触发场景：全页 `assertIn`/`assertNotIn` 红了或绿了，
但你说不清是产品坏了还是判据坏了。**先印归属，再动任何一侧。**

1. **打印归属。** 取命中那句的上下文，连同每张相关卡各自的**阈值与读数**一起印：命中数、分别属于哪张卡、
   那张卡读的是什么阈值、当前值是多少。只印"页面上出现了那句话"没有信息量。
2. **按归属二选一分叉。**
   - 命中落在**别的卡**上 → **判据缺陷**。被测卡按自己的阈值是对的，判决权被兄弟单元代答了。走 §1.1–§1.3 切断言域。
   - 命中落在**被测卡自己**身上 → **产品缺陷**。这张卡按自己的阈值确实该说这句话，改断言是在掩盖。
   - 两处以上都命中 → 记 `SCOPE_AMBIGUOUS`，切之前不许动生产。
3. **阈值必须成对印进归属行。** 只写"过期"而不写 `72` 与 `168`，读者无从判断"过期"指哪张卡——本例正是
   72 与 168 让"盘上探针 78h"和"被测卡 17.2h"看起来互相矛盾，而两张卡其实各自都对。

反证夹具的取值怎么贴阈值，见 `guard-test-two-direction-mutation`，本节不重复。

### 1.1 先问这句话在页面上唯一吗

写断言前，在渲染结果里搜那句文案，统计命中数与它们各自的归属卡片。

- 命中 1 处 → 可以先不动作用域。
- 命中 ≥2 处 → **全页断言作废**，先切到元素级。
- 命中 0 处 → 先确认渲染路径真的走到了（模板条件、变量名、mock 目标），不要先改判据。

命中计数要在**真实隔离条件下**做：只 patch 被测卡自己的那一路读数，其他卡读的真值先留着——那正是要找的干扰源。

### 1.2 按稳定锚点切段，不要按位置切

用卡头/标题这类用户可见文本作锚点切分，不要用出现次序或 `split` 的下标——页面加一张卡就会让全部下标位移。

```python
CARD_HEAD = "本地库有多新（时效前沿）"   # 类属性，让守卫测试能改指

def _card(self, reading):
    """只取本卡那一段 HTML。"""
    raw = self._page(reading)
    for chunk in raw.split('<div class="card">'):
        if self.CARD_HEAD in chunk:
            return chunk
    self.fail("页面上找不到「%s」这张卡——本类量的就是它" % self.CARD_HEAD)
```

**找不到必须 `fail`，不许返回空串或退回整页。** 返回空串会让 `assertNotIn` 恒真（假绿），退回整页就等于没切。
这两条与「自检返回恒定值先问量存不存在」是同一个病：域取到了不代表量到了。

锚点要在模板里 grep 一次确认逐字存在——锚点写错和锚点不存在都会让 `_card` 静默走 `fail` 分支，
而 `assertNotIn` 那个方向仍会绿。

### 1.3 隔离该卡读的全部外部源，不是你注意到的那些

一张卡通常读多个来源。patch 了一路不等于隔离了这张卡——**没 patch 的那几路会读盘上真值，并用它自己
的阈值正常渲染出该说的话**。于是一个「新鲜」的断言被一个「确实该红」的兄弟读数判红，而被测卡根本没参与。

做法：列出这张卡**模板里每一个**插值对应的读取函数，逐个 patch 或冻结。本例里被测卡的读数被 patch 了，
相邻卡的 `arxiv_probe` 没被 patch，于是盘上那份 78 小时的真产物（超过它自己的 72 小时阈值）把那句话
渲染了出来。断言红的不是产品，是漏掉的隔离。

判别式：`grep` 一遍模板里该卡的全部条件分支，逐个对上 mock 列表。列表长度对不上就还漏着。

## 2. 给「切卡」本身配守卫

切完不改回原样就收工，等于没验。守卫测试：把锚点**故意指到兄弟卡**，测试必须红。

```python
def test_red_the_card_scope_actually_excludes_the_other_stale_card(self):
    page = self._card(self._reading(age_hours=0.2))
    self.CARD_HEAD = "在线后端通路（本机实测）"      # 故意指错
    wrong = self._card(self._reading(age_hours=0.2))
    self.assertIsNotNone(wrong)
    self.assertIn("小时没重测", wrong,
                  "注入前提：真探针产物已 78h > 72h ⇒ 隔壁那张卡此刻**是**红的")
    self.assertNotIn("小时没重测", page,
                     "切错卡就抓到隔壁那句——本卡 0.2h 不该被别的卡判红")
```

两条要求：

1. **先断言注入前提为真。** 上面那句 `assertIn(..., wrong)` 不是废话：它保证此刻兄弟卡**确实**在渲染那句
   话。前提若已随盘上数据漂移（真产物被清掉或刷新成新鲜的），这条守卫会在前提不成立时静默全绿——
   一个永不红的守卫比没有更坏，因为它会被当成"已验证"。
2. **守卫自己要被变异过。** 拆掉 `_card` 的切分（让它退回整页）必须让它红。切分逻辑改对了没改坏，
   光看全绿看不出来。

判作用域是否切对，可直接读断言消息里打印的那段 HTML——比回头翻产物快。

## 3. 收尾

- 断言消息带上被比的那段（`msg=page` 或截断窗口），失败时不用重新渲染一次。
- 反证侧的夹具值怎么取，见 `guard-test-two-direction-mutation`（贴阈值那条规矩本 Skill 不重复）。
- 报告实际条数与全量结果：`Ran N tests / FAILED (failures=..)`，不给"已验证"。
- 若本轮同时改了生产代码（模板阈值、渲染条件），还原后 grep 确认该字面量回到原值再跑全量。

## Related

- 新加的守卫「能不能红」——两个方向的变异与反证夹具钉阈值：`guard-test-two-direction-mutation`。
- 改已发布的判据本身（放宽/收紧正则、重述规则、移动阈值）：`verify-criterion-change-before-trusting-it`。
- 报数前验尺（路径手抄、恒零标记、分母口径）：`measurement-ruler-attribution`。
