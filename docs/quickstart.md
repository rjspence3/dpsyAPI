# Quickstart

Get your first optimized AI agent running in under 30 minutes.

---

## Prerequisites

- An account at [thearbitragefactory.com](https://thearbitragefactory.com)
- An OpenAI API key (used by the backend during optimization)

---

## Step 1 — Create a Project

1. Sign in and click **New Project**.
2. Give your project a name (e.g. "Sentiment Classifier").
3. Define your schema — what goes in and what comes out:

```json
{
  "inputs": [
    {
      "name": "text",
      "type": "str",
      "description": "Customer review text"
    }
  ],
  "outputs": [
    {
      "name": "sentiment",
      "type": "str",
      "description": "positive, neutral, or negative"
    }
  ]
}
```

4. Click **Create Project**. Copy and save the API key shown — it won't be displayed again.

---

## Step 2 — Generate Training Data

The platform generates synthetic training examples from your schema using GPT-4o.

1. On your project page, click **Start** next to "1. Generate Data".
2. Wait for the job to complete (~5 minutes for 50 examples).
3. You'll see a status badge update from `queued` → `running` → `completed`.

---

## Step 3 — Optimize Your Agent

Once data generation is complete:

1. Click **Start** next to "2. Optimize Agent".
2. The optimizer runs MIPROv2 to find the best prompts for your cheaper target model.
3. Wait for the job to complete (~15 minutes).

When complete, the **Optimization Results** panel shows:
- Cost per 1,000 calls (before vs. after)
- Accuracy comparison
- Cost savings ratio (e.g. 12x cheaper)

---

## Step 4 — Deploy

1. Click **Deploy Optimized Agent** from the results panel.
2. On the deployment page you'll find:
   - Your inference endpoint URL
   - Your API key (masked, with copy button)
   - Code examples in cURL, Python, and JavaScript

---

## Step 5 — Call the Inference API

```bash
curl -X POST "https://api.thearbitragefactory.com/api/runtime/invoke" \
  -H "X-API-Key: dspy_sk_your_key_here" \
  -H "Content-Type: application/json" \
  -d '{"inputs": {"text": "This product is incredible!"}}'
```

Response:
```json
{
  "sentiment": "positive"
}
```

---

## Python Example

```python
import requests

API_KEY = "dspy_sk_your_key_here"
ENDPOINT = "https://api.thearbitragefactory.com/api/runtime/invoke"

response = requests.post(
    ENDPOINT,
    headers={"X-API-Key": API_KEY},
    json={"inputs": {"text": "This product is incredible!"}}
)

print(response.json())  # {"sentiment": "positive"}
```

---

## What Just Happened?

The platform:
1. Used GPT-4o to generate 50 labeled examples matching your schema
2. Ran DSPy's MIPROv2 optimizer to find prompts that make `gpt-4o-mini` match GPT-4o's accuracy
3. Saved the compiled DSPy program — your optimized agent
4. Deployed it behind an API endpoint that runs `gpt-4o-mini` with the tuned prompts

The result is an agent with similar accuracy at a fraction of the cost.

---

## Next Steps

- [API Reference](./api-reference.md) — Full endpoint documentation
- Regenerate your API key from the deployment page if it's ever compromised
- Create multiple projects for different tasks (e.g. classification, extraction, summarization)
