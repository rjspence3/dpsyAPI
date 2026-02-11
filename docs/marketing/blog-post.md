# We Tested Whether Small Models Can Replace GPT-5.2. Here's What Happened.

*A systematic experiment in intelligence arbitrage: optimizing cheap models to match expensive ones.*

---

## The Hypothesis

There's a pricing asymmetry in the LLM market. Frontier models like GPT-5.2 charge $0.66 per task. Local models running on commodity hardware cost effectively $0. The quality gap between them is real — but is it fundamental, or is it a prompt engineering gap?

We call this **intelligence arbitrage**: the bet that most of the performance difference between expensive and cheap models comes from how they're prompted, not from raw capability. If you could systematically optimize prompts for cheap models, you could close the gap and pocket the difference.

DSPy — Stanford's framework for programming language models — provides the machinery to test this. Its optimizers (BootstrapFewShot, MIPROv2) automatically select few-shot demonstrations and tune instruction phrasing for specific tasks. No fine-tuning, no gradient descent. Just better prompts, selected algorithmically.

We ran the experiment.

---

## The Setup

**8 models** spanning the cost spectrum:
- Frontier APIs: GPT-5.2, GPT-4o
- Local models: phi4 (14B), qwen2.5:7b (7B), mistral (7B), llama3.2 (3B)
- Reasoning models: qwen3:4b (4B), deepseek-r1:7b (7B)
- Price range: $0.00 (local) to $0.66/task (GPT-5.2)

**9 task categories** drawn from established benchmarks:
- Agentic (StrategyQA), analysis (BoolQ), classification (Banking77), code (HumanEval), extraction (CoNLL-2003), math (GSM8K), QA (HotPotQA), RAG (SQuAD), synthesis (XSum)

**175 evaluation runs** total across five experimental phases. n=50 examples per evaluation, deterministic (temperature=0), with verified train/eval separation.

The core protocol for Phase 1 (6 models x 9 tasks x 2 conditions = 108 runs):
1. Evaluate each model's zero-shot baseline on the task
2. Optimize using MIPROv2 with GPT-4o as teacher (3 seeds, best-of-3 by dev score)
3. Evaluate the optimized program on the same held-out test set
4. Compare optimized vs baseline accuracy

---

## Finding 1: Yes, on 5 Out of 9 Tasks

The headline result: **optimized local models matched or exceeded GPT-5.2's baseline on 5 out of 9 task categories** — extraction, QA, synthesis, RAG, and code.

This doesn't mean a 7B model suddenly became as smart as a frontier system. It means that for those specific, well-defined tasks, the optimized prompt + few-shot demos eliminated the practical quality gap. The tasks where arbitrage succeeded shared a common trait: structured outputs where the evaluation metric rewarded format compliance as much as reasoning.

The 4 tasks where the gap persisted — agentic reasoning, analysis, classification, and math — were ones where raw capability (multi-hop reasoning, large knowledge bases) is the bottleneck, not prompting. Though even here, the gap compressed: the baseline range across models shrank from 88pp to 66pp on math after optimization.

---

## Finding 2: The Rank Inversions

The most interesting results weren't the averages. They were the rank inversions — cases where a $0 model outperformed a $0.66 one.

**Extraction: phi4 84% vs GPT-5.2 baseline 44%**

The most dramatic arbitrage case. On structured extraction (CoNLL-2003 NER), optimized phi4 nearly doubled GPT-5.2's unoptimized score. All six models clustered in a tight 40-52% band at baseline — the frontier had no inherent advantage on this task. Optimization then amplified differences massively (range expanded from 12pp to 46pp). Note: GPT-5.2 optimized reached 94%, so the frontier can recover with its own optimization. But the point stands: an unoptimized API call is leaving performance on the table.

**Code generation: phi4 90% vs GPT-5.2 90%**

A tie at baseline, effectively unchanged by optimization (0pp delta for 5 of 6 models; GPT-5.2 saw -2pp, within noise). MIPROv2 chose 0 demos for every model. phi4 is a 14B parameter model running locally at $0. GPT-5.2 charges $0.66 per task. Same accuracy. Code generation requires capabilities that few-shot prompting cannot unlock, but the baseline parity means you're paying for nothing.

**Classification: Mistral 7B 10% → 54%, leapfrogging GPT-4o**

The most striking rank inversion. Mistral started at 10% — 46pp behind GPT-4o's 56%. After MIPROv2 optimization, mistral surged to 54% (+44pp, the largest single lift among local models) while GPT-4o *dropped* to 46% (-10pp, the largest regression). A $0 local 7B model leapfrogged a paid API model. The +44pp gain was driven by optimization teaching mistral the Banking77 label format; the -10pp GPT-4o regression suggests MIPROv2's instructions over-constrained a model that was already well-calibrated.

---

## Finding 3: Two Failure Modes

Not every optimization helped. We observed two systematic failure modes:

### Instruction Damage

In some cases, the optimizer's rewritten instructions actually hurt performance. The original human-written prompt was clear; the optimized version was technically accurate but harder for the model to follow. This happened most often with reasoning tasks where the instruction needed to convey nuance that template-based optimization flattened.

**Takeaway**: Optimization isn't monotonically improving. You need to evaluate the optimized program against the baseline and keep whichever is better.

### Demo Interference

On some tasks, the few-shot demonstrations confused the model instead of helping it. This typically happened when the demonstrations were edge cases or when the task required generalization beyond the demonstration distribution. The model would overfit to surface patterns in the demos instead of learning the underlying task.

**Takeaway**: More demos isn't always better. The quality and representativeness of demonstrations matters more than quantity. BootstrapFewShot's automatic selection helps, but isn't infallible.

---

## Finding 4: The First Demo Is Disproportionately Valuable

The Phase 3 demo curve experiment decomposed optimization into instruction effects and per-demo effects. The results were striking: the first demonstration often provided the largest single accuracy jump.

- **phi4 on math**: n=0 → n=1 = **+20pp** (54% to 74%). The largest single-demo gain in the experiment. Subsequent demos added diminishing returns.
- **phi4 on RAG**: n=0 → n=1 = **+10pp** (80% to 90%). This single demo recovered all the damage done by MIPROv2's instruction rewriting (-8pp), plus gained 2pp on top.
- **llama3.2 on math**: Overall +26pp gain across 5 demos, though unevenly distributed (0, +8, +12, +4, +2pp per demo). Smaller models benefit from more examples even when individual gains are inconsistent.

This has practical implications: if you're budget-constrained, even a single well-chosen demonstration gets you most of the optimization benefit for capable models. Smaller models (3B) benefit from more examples.

Across all 6 Phase 1 models, the average improvement from MIPROv2 optimization ranged from **+7.9pp** (GPT-4o) to **+14.2pp** (qwen2.5:7b). The best-responding model improved 8/9 tasks. Even the least-responsive model improved 5/9.

---

## What This Means

The experiment confirms the core thesis behind our product:

1. **The model is not the moat.** For well-defined tasks with structured outputs, prompt optimization closes most of the gap between cheap and expensive models. The competitive advantage isn't access to GPT-5.2 — it's knowing how to get GPT-4o-mini to perform like it.

2. **Optimization should be automated.** The difference between an unoptimized and optimized prompt is consistently large (+7.9pp to +14.2pp average across models). Manual prompt engineering is both tedious and suboptimal. DSPy's algorithmic approach — trying combinations of demos and instructions, evaluating each — finds configurations that humans miss. It also finds failure modes (instruction damage, demo interference) that humans wouldn't detect without systematic evaluation.

3. **Cost matters at scale.** GPT-5.2 costs $0.66 per 50-example task evaluation. The same evaluation on local phi4 costs $0. The ~30x cost difference between GPT-4o and GPT-4o-mini (based on typical token usage) is irrelevant at 100 calls/day but transformative at 100,000. If optimization can maintain quality at the lower price point, the ROI is immediate and compounding.

This is why we built The Arbitrage Factory: a platform that automates the entire optimization pipeline — from schema definition to synthetic data generation to compiled agent deployment. Define what your AI should do, and we'll find the cheapest way to do it well.

---

## Methodology

- **Evaluation metric**: Task-specific deterministic metrics — exact match, F1, ROUGE-L threshold (7/9 tasks use fully deterministic evaluation)
- **Optimizer**: MIPROv2 with GPT-4o as teacher, 3 seeds (10, 20, 30), best-of-3 by dev score
- **Demo selection**: Binary — MIPROv2 chose 0 or 5 demos per program (never intermediate), a pattern we investigate in Phase 3
- **Sample size**: n=50 examples per evaluation, deterministic (temperature=0)
- **Train/eval separation**: Verified across all 9 tasks (7 use HuggingFace built-in splits, 2 use deterministic/cross-dataset splits)
- **Infrastructure**: Local models via Ollama; API models via OpenAI endpoints

Full experiment data, progressive demo curves, and reasoning model baselines are available in our experiment appendix (175 evaluation runs across 5 phases).

---

## Caveats

We believe in showing our work, including its limitations.

**Sample size**: n=50 per evaluation, binary outcomes. Standard error at p=50% is approximately 7pp. This means deltas of ±4pp or smaller (roughly 18 of 54 entries in our delta matrix) are not statistically distinguishable from zero. The large effects we highlight (mistral +44pp classification, phi4 +32pp extraction, math gains of +26 to +36pp) are well outside the noise band. Small negative deltas (-2pp to -4pp) should be read as "no detectable effect" rather than confirmed regressions.

**Synthesis metric saturation**: The synthesis task uses a binary ROUGE-L threshold that saturates at 100% for models producing reasonable summaries. Phase 3 confirmed this ceiling: both phi4 and llama3.2 scored 100% at baseline on DSPy 3.1.3. Synthesis results are included in aggregates but provide limited discriminative power.

**DSPy version confound**: The experiment spans DSPy 2.6.x (llama3.2/mistral optimized, all baselines) and DSPy 3.1.3 (phi4/qwen2.5/gpt-5.2 optimized, all Phase 3-5). Phase 3 baseline re-evaluations showed 2-4pp shifts between versions, plus a synthesis jump from ~42% to 100%. Cross-model comparisons implicitly assume framework version doesn't matter, but it does. Within-phase comparisons are internally consistent.

**Teacher-as-judge**: GPT-4o serves as the MIPROv2 teacher (generating optimized instructions and demos). For tasks with model-based evaluation metrics, this could create circularity. In practice, 7/9 tasks use deterministic metrics where this is not a factor.

**Best-of-3 selection**: Each optimization runs 3 seeds, keeping the best by dev score. This inflates reported scores slightly relative to single-seed optimization — a form of selection bias that favors the optimized condition.

---

*The Arbitrage Factory is building the platform to make intelligence arbitrage accessible to every AI team. [Start optimizing today.]*
