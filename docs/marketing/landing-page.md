# The Arbitrage Factory

## Hero

### Stop Overpaying for AI. Start Optimizing It.

Your AI agents don't need the most expensive model. They need the right one, trained the right way. The Arbitrage Factory compiles optimized DSPy agents that match frontier API quality at a fraction of the cost.

**Up to 30x cost reduction. Quality preserved where it counts.**

[Start Optimizing] [See the Data]

---

## Value Propositions

### 1. Frontier Quality, Local Prices

In controlled experiments across 9 task categories, optimized local models matched or exceeded GPT-5.2's baseline on 5 out of 9 tasks. phi4 (14B, running locally at $0) tied GPT-5.2 ($0.66/task) at 90% on code generation. On extraction, optimized phi4 scored 84% vs GPT-5.2's unoptimized 44% — a $0 model nearly doubling the frontier baseline.

### 2. Optimization That Actually Works

DSPy compilation isn't fine-tuning. It's automatic prompt engineering: selecting the right few-shot demonstrations and instruction phrasing for your specific task. In our experiment, the best-responding model gained +14.2pp average accuracy across 9 tasks. Even the least-responsive model gained +7.9pp. Optimization turned mediocre baselines into production-ready agents — mistral jumped from 10% to 54% on classification with a single optimization pass.

### 3. Define Once, Deploy Anywhere

No ML expertise required. Define your input/output schema, generate training data with a teacher model, and compile your optimized agent — all through a simple API. Your compiled agent serves inference at gpt-4o-mini prices, targeting gpt-4o-level quality.

---

## Cost Comparison

### Before vs After: 1,000 API Calls

| | Baseline (GPT-4o) | Optimized (GPT-4o-mini) | Savings |
|---|---|---|---|
| **Input cost** | $2.50 | $0.075 | 33x |
| **Output cost** | $1.50 | $0.060 | 25x |
| **Total per 1,000 calls** | **$4.00** | **$0.135** | **~30x** |

*Based on average 500 input tokens and 100 output tokens per call. OpenAI published pricing as of 2025. Cost reduction is a pricing projection; accuracy experiments tested GPT-4o and GPT-5.2, not GPT-4o-mini directly.*

---

## The Classification Story

The most dramatic result from our experiments: Mistral 7B started at 10% accuracy on Banking77 classification — essentially random. After MIPROv2 optimization, it jumped to 54% (+44pp, the largest single lift among local models). Meanwhile, GPT-4o *dropped* from 56% to 46% — its optimization backfired. A $0 local model leapfrogged a paid API through optimization alone.

This pattern — where optimization response matters more than model identity — repeated across tasks. Variance analysis showed that tasks determine optimization response 2x more than model choice. **The model matters less than how you use it.**

---

## How It Works

### Step 1: Define Your Schema

Tell us what goes in and what comes out. Input fields, output fields, types, and descriptions. That's your AI agent's contract.

```json
{
  "inputs": [{"name": "email_body", "type": "str", "desc": "Raw email text"}],
  "outputs": [
    {"name": "vendor", "type": "str", "desc": "Vendor name"},
    {"name": "total", "type": "float", "desc": "Invoice total in USD"}
  ]
}
```

### Step 2: Generate Training Data

Our teacher model (GPT-4o) generates diverse, high-quality synthetic examples matching your schema. 50 examples is enough for most tasks. Takes under 5 minutes.

### Step 3: Deploy Your Optimized Agent

BootstrapFewShot compilation selects the best demonstrations and prompt structure for your task. Your agent runs on GPT-4o-mini at ~30x lower cost. Serve it via a simple REST API with your project API key.

```bash
curl -X POST https://api.thearbitragefactory.com/v1/invoke \
  -H "X-API-Key: sk_proj_your_key" \
  -d '{"email_body": "Invoice #1234 from Acme Corp. Total: $150.00"}'
```

```json
{"vendor": "Acme Corp", "total": 150.00}
```

---

## Key Results

| Metric | Value |
|---|---|
| Tasks where optimized local models matched GPT-5.2 baseline | 5 out of 9 |
| Best average accuracy improvement from optimization | +14.2pp (qwen2.5:7b across 9 tasks) |
| Optimization lift range across 6 models | +7.9pp to +14.2pp average |
| Largest single-task lift (local models) | +44pp (mistral, classification) |
| API cost reduction (gpt-4o → gpt-4o-mini pricing) | ~30x per 1,000 calls* |
| Rank inversions (local optimized beating API optimized) | 14 cases across 9 tasks |
| Models tested | 8 models across 9 task categories |
| Total evaluation runs | 175 |

---

## CTA

### Ready to stop overpaying for AI?

Define your schema. Generate your data. Deploy your optimized agent. It takes minutes, not months.

[Start Optimizing — Free Tier Available]

Or join the waitlist for early access to self-hosted model support, MIPROv2 optimization, and team collaboration.

[Join the Waitlist]
