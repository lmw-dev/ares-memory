# Human Review — Memory Validation: Everton v0

**Reviewer:** lmw
**Date:** (pending)
**Source:** `data/cache/comparison_results.md` — Match 1: Everton vs Liverpool
**Review Status:** ⬜ Pending

---

## Instructions

本文件用于人工评估 memory-enriched analysis 相比 baseline 的增量价值。

对每条 memory 增量 insight，标注 `decision_impact`：

| 标签 | 含义 |
|------|------|
| `changed_pick` | 改变了最终判断方向（如从 Liverpool 胜 → Everton +1.5） |
| `changed_confidence` | 未改变方向但改变了置信度（如从 80% → 60%） |
| `changed_risk_flag` | 新增了 baseline 未识别的风险因素 |
| `explanation_only` | 解释了 baseline 已识别的因素，但未改变判断 |
| `noise` | 看起来高级但不改变任何判断的"装饰性"信息 |
| `harmful` | 可能误导判断的信息（错误类比、过度推断等） |

最终对每条 insight 标注 `useful` / `weak` / `harmful`。

---

## Match 1: Everton vs Liverpool (Merseyside Derby)

**Context:** Late-season derby. Everton fighting relegation. Liverpool as reigning champions.

---

### Insight 1: Set-Piece Decisiveness (30-40% goal share)

**Baseline 说了什么：** "Set-Pieces: A massive factor. Everton's attacking threat is heavily reliant on dead-ball situations."

**Memory 增量：** 量化了依赖程度 — "30-40% of goals from dead balls"，标记为 "lumpy" high-variance 策略。

**Decision Impact:** ⬜ `changed_pick` / `changed_confidence` / `changed_risk_flag` / `explanation_only` / `noise` / `harmful`

**Reviewer Notes:**
> (lmw 填写)

**Verdict:** ⬜ `useful` / `weak` / `harmful`

---

### Insight 2: Pickford as Key Swing Variable

**Baseline 说了什么：** 未提及 Pickford。

**Memory 增量：** "Everton's defensive numbers (xGA) are often better than expected due to elite shot-stopping. In a match where Liverpool will generate chances, his performance is a key swing variable."

**Decision Impact:** ⬜ `changed_pick` / `changed_confidence` / `changed_risk_flag` / `explanation_only` / `noise` / `harmful`

**Reviewer Notes:**
> (lmw 填写)

**Verdict:** ⬜ `useful` / `weak` / `harmful`

---

### Insight 3: Liverpool High-Line Vulnerability

**Baseline 说了什么：** 未提及 Liverpool 高线漏洞。

**Memory 增量：** "High defensive line susceptible to pace in behind (documented across both managerial eras)." 标记为结构性弱点，非短期 form。

**Decision Impact:** ⬜ `changed_pick` / `changed_confidence` / `changed_risk_flag` / `explanation_only` / `noise` / `harmful`

**Reviewer Notes:**
> (lmw 填写)

**Verdict:** ⬜ `useful` / `weak` / `harmful`

---

### Insight 4: Cross-Team Tactical Clash (Set-Piece vs High-Line)

**Baseline 说了什么：** 分别提到了 Everton 的定位球和 Liverpool 的进攻，但没有将两者交叉分析。

**Memory 增量：** "Everton's set-piece goal dependency (30-40%) directly intersects with Liverpool's persistent high defensive line vulnerability — a structural tactical clash worth monitoring."

**Decision Impact:** ⬜ `changed_pick` / `changed_confidence` / `changed_risk_flag` / `explanation_only` / `noise` / `harmful`

**Reviewer Notes:**
> (lmw 填写)

**Verdict:** ⬜ `useful` / `weak` / `harmful`

---

### Insight 5: Motivation Asymmetry (desperation vs professional duty)

**Baseline 说了什么：** "Everton will have desperation" + "Liverpool are in a tight title race"。定性描述。

**Memory 增量：** 量化为 "Everton: very_high (survival + derby) vs Liverpool: high (derby + institutional professionalism)"。引用了 2 个赛季的 survival pressure 模式。标记了 "passion vs desperation" 不对称。

**Decision Impact:** ⬜ `changed_pick` / `changed_confidence` / `changed_risk_flag` / `explanation_only` / `noise` / `harmful`

**Reviewer Notes:**
> (lmw 填写)

**Verdict:** ⬜ `useful` / `weak` / `harmful`

---

### Insight 6: Survival Pressure Transfer Uncertainty under Moyes

**Baseline 说了什么：** 未提及 manager 对 motivation 模式的影响。

**Memory 增量：** "Confidence is low-medium on whether it persists under Moyes (only ~4 months of data) or at a new stadium (Bramley-Moore Dock)." 明确标记了 confidence 下降。

**Decision Impact:** ⬜ `changed_pick` / `changed_confidence` / `changed_risk_flag` / `explanation_only` / `noise` / `harmful`

**Reviewer Notes:**
> (lmw 填写)

**Verdict:** ⬜ `useful` / `weak` / `harmful`

---

### Insight 7: Liverpool Aging Core Risk

**Baseline 说了什么：** 未提及。

**Memory 增量：** "Van Dijk (33+), Salah (32+) face a physically demanding, high-stakes game. Recovery and concentration risk exists."

**Decision Impact:** ⬜ `changed_pick` / `changed_confidence` / `changed_risk_flag` / `explanation_only` / `noise` / `harmful`

**Reviewer Notes:**
> (lmw 填写)

**Verdict:** ⬜ `useful` / `weak` / `harmful`

---

### Insight 8: Market Bias — Champions Premium + Derby Overvaluation

**Baseline 说了什么：** "Liverpool will be strong favourites... market may not fully price in the enormous situational boost to Everton."

**Memory 增量：** 具体化了 3 个 bias：global_favorite_premium、champions_premium、derby_overvaluation_risk。给出了方向性判断："market may slightly overvalue Liverpool."

**Decision Impact:** ⬜ `changed_pick` / `changed_confidence` / `changed_risk_flag` / `explanation_only` / `noise` / `harmful`

**Reviewer Notes:**
> (lmw 填写)

**Verdict:** ⬜ `useful` / `weak` / `harmful`

---

### Insight 9: Contract Uncertainty Shadow

**Baseline 说了什么：** 未提及。

**Memory 增量：** "Overhanging uncertainty for key players (Salah, Alexander-Arnold, Van Dijk) could be a subtle distraction in high-pressure moments." 标记 confidence: Low-Medium。

**Decision Impact:** ⬜ `changed_pick` / `changed_confidence` / `changed_risk_flag` / `explanation_only` / `noise` / `harmful`

**Reviewer Notes:**
> (lmw 填写)

**Verdict:** ⬜ `useful` / `weak` / `harmful`

---

### Insight 10: Slot-Era Controlled Football (fewer chaotic games)

**Baseline 说了什么：** 提到了 Klopp-era high press，但未区分 Slot。

**Memory 增量：** "Under Slot, Liverpool shifted toward more controlled, less chaotic football — fewer high-scoring chaotic games compared to Klopp era." 标记了对 under/over 市场的含义。

**Decision Impact:** ⬜ `changed_pick` / `changed_confidence` / `changed_risk_flag` / `explanation_only` / `noise` / `harmful`

**Reviewer Notes:**
> (lmw 填写)

**Verdict:** ⬜ `useful` / `weak` / `harmful`

---

## Summary Table

| # | Insight | Decision Impact | Verdict |
|---|---------|----------------|---------|
| 1 | Set-Piece 30-40% quantified | ⬜ | ⬜ |
| 2 | Pickford as swing variable | ⬜ | ⬜ |
| 3 | Liverpool high-line vulnerability | ⬜ | ⬜ |
| 4 | Cross-team tactical clash | ⬜ | ⬜ |
| 5 | Motivation asymmetry (quantified) | ⬜ | ⬜ |
| 6 | Survival pressure transfer uncertainty | ⬜ | ⬜ |
| 7 | Liverpool aging core risk | ⬜ | ⬜ |
| 8 | Market bias (3 specific biases) | ⬜ | ⬜ |
| 9 | Contract uncertainty shadow | ⬜ | ⬜ |
| 10 | Slot-era controlled football | ⬜ | ⬜ |

## Overall Assessment

**Memory 是否改变了你对这场比赛的最终判断？**
> (lmw 填写)

**最有价值的 1-2 条 insight 是什么？**
> (lmw 填写)

**是否存在 "看起来高级但不改变判断" 的 noise？**
> (lmw 填写)

**Memory 系统是否值得继续投入？**
> (lmw 填写)

---

## Next Actions

- [ ] lmw 完成本文件 review
- [ ] 根据 review 结果调整 memory synthesis prompt
- [ ] 根据 review 结果决定是否继续 Phase 3
