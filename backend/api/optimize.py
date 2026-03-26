"""
Stateless prompt optimizer endpoint.

No auth, no Firestore, no GCS. User supplies their own API key, used for
this request only — never logged or persisted.
"""

import asyncio
import logging
import time
from typing import Optional

import dspy
from fastapi import APIRouter, HTTPException, Request
from pydantic import BaseModel, field_validator
from slowapi import Limiter
from slowapi.util import get_remote_address

logger = logging.getLogger(__name__)

router = APIRouter()
_limiter = Limiter(key_func=get_remote_address)

# Cost per 1k output tokens (simplified for demo regatta report)
# Sources: OpenAI/Anthropic pricing pages, approximate at time of writing
_COST_PER_1K: dict[str, float] = {
    "gpt-4o": 0.015,
    "gpt-4o-mini": 0.0003,
    "gpt-3.5-turbo": 0.002,
    "claude-3-5-sonnet": 0.015,
    "claude-haiku-3-5": 0.00125,
}

_PROVIDER_PREFIX: dict[str, str] = {
    "openai": "openai",
    "anthropic": "anthropic",
}


class Example(BaseModel):
    input: str
    output: str


class OptimizeRequest(BaseModel):
    api_key: str
    api_provider: str = "openai"
    optimizer_model: str = "gpt-4o"
    target_model: str = "gpt-4o-mini"
    base_prompt: str
    task_description: Optional[str] = None
    examples: list[Example]

    @field_validator("examples")
    @classmethod
    def validate_examples(cls, v: list[Example]) -> list[Example]:
        if len(v) < 2:
            raise ValueError("At least 2 examples required")
        if len(v) > 10:
            raise ValueError("At most 10 examples allowed")
        return v

    @field_validator("api_key")
    @classmethod
    def validate_api_key(cls, v: str) -> str:
        if not v or len(v) < 10:
            raise ValueError("API key appears invalid")
        return v

    @field_validator("api_provider")
    @classmethod
    def validate_provider(cls, v: str) -> str:
        if v.lower() not in _PROVIDER_PREFIX:
            raise ValueError(f"api_provider must be one of: {list(_PROVIDER_PREFIX)}")
        return v.lower()

    @field_validator("base_prompt")
    @classmethod
    def validate_base_prompt(cls, v: str) -> str:
        if not v.strip():
            raise ValueError("base_prompt must not be empty")
        return v


class RegattaReport(BaseModel):
    baseline_model: str
    optimized_model: str
    baseline_cost_per_1k: float
    optimized_cost_per_1k: float
    savings_pct: float
    accuracy_baseline: float
    accuracy_optimized: float
    examples_tested: int


class OptimizeResponse(BaseModel):
    optimized_prompt: str
    original_prompt: str
    regatta_report: RegattaReport
    optimization_time_seconds: float


class _PromptModule(dspy.Module):
    """Simple DSPy module: single input → single output."""

    def __init__(self) -> None:
        self.predict = dspy.Predict("input -> output")

    def forward(self, input: str) -> dspy.Prediction:  # type: ignore[override]
        return self.predict(input=input)


def _build_model_string(provider: str, model: str) -> str:
    prefix = _PROVIDER_PREFIX[provider]
    return f"{prefix}/{model}"


def _exact_match(prediction: str, expected: str) -> bool:
    return prediction.strip().lower() == expected.strip().lower()


def _evaluate(program: _PromptModule, trainset: list[dspy.Example]) -> float:
    correct = 0
    for example in trainset:
        try:
            pred = program(input=example.input)
            if _exact_match(pred.output, example.output):
                correct += 1
        except Exception as exc:
            logger.debug("Evaluation call failed: %s", exc)
    return correct / len(trainset) if trainset else 0.0


def _extract_demo_text(optimized_program: _PromptModule) -> list[str]:
    """Pull bootstrapped few-shot examples from the compiled program."""
    demos = []
    for predictor in optimized_program.predictors():
        for demo in getattr(predictor, "demos", []):
            inp = getattr(demo, "input", None)
            out = getattr(demo, "output", None)
            if inp and out:
                demos.append(f"Input: {inp}\nOutput: {out}")
    return demos


def _run_optimization(request: OptimizeRequest) -> OptimizeResponse:
    """
    Blocking DSPy optimization. Called via asyncio.to_thread() so the event
    loop stays unblocked and the dspy.context() remains thread-local.
    """
    start_time = time.time()

    teacher_model_str = _build_model_string(request.api_provider, request.optimizer_model)
    student_model_str = _build_model_string(request.api_provider, request.target_model)

    teacher_lm = dspy.LM(teacher_model_str, api_key=request.api_key, cache=False)
    student_lm = dspy.LM(student_model_str, api_key=request.api_key, cache=False)

    trainset = [
        dspy.Example(input=ex.input, output=ex.output).with_inputs("input")
        for ex in request.examples
    ]

    def metric(example: dspy.Example, prediction: dspy.Prediction, trace: object = None) -> bool:
        return _exact_match(prediction.output, example.output)

    # BootstrapFewShot: teacher finds good demonstrations, student benefits from them
    with dspy.context(lm=teacher_lm):
        program = _PromptModule()
        optimizer = dspy.BootstrapFewShot(
            metric=metric,
            max_bootstrapped_demos=min(3, len(trainset)),
            max_labeled_demos=min(4, len(trainset)),
            max_rounds=1,
        )
        optimized_program = optimizer.compile(program, trainset=trainset)

    # Build the "optimized prompt" the user would copy into their app
    demo_lines = _extract_demo_text(optimized_program)
    instructions = request.base_prompt
    if request.task_description:
        instructions = f"{request.base_prompt}\n\nTask: {request.task_description}"

    if demo_lines:
        optimized_prompt = (
            instructions
            + "\n\n--- Optimized Few-Shot Examples ---\n\n"
            + "\n\n".join(demo_lines)
        )
    else:
        optimized_prompt = instructions

    # Evaluate baseline (teacher, no demos) vs optimized (student, with demos)
    with dspy.context(lm=teacher_lm):
        accuracy_baseline = _evaluate(_PromptModule(), trainset)

    with dspy.context(lm=student_lm):
        accuracy_optimized = _evaluate(optimized_program, trainset)

    # Cost comparison
    baseline_cost = _COST_PER_1K.get(request.optimizer_model, 0.015)
    optimized_cost = _COST_PER_1K.get(request.target_model, 0.0003)
    savings_pct = (
        (baseline_cost - optimized_cost) / baseline_cost * 100
        if baseline_cost > 0
        else 0.0
    )

    elapsed = time.time() - start_time

    return OptimizeResponse(
        optimized_prompt=optimized_prompt,
        original_prompt=request.base_prompt,
        regatta_report=RegattaReport(
            baseline_model=request.optimizer_model,
            optimized_model=request.target_model,
            baseline_cost_per_1k=round(baseline_cost, 6),
            optimized_cost_per_1k=round(optimized_cost, 6),
            savings_pct=round(savings_pct, 1),
            accuracy_baseline=round(accuracy_baseline, 3),
            accuracy_optimized=round(accuracy_optimized, 3),
            examples_tested=len(trainset),
        ),
        optimization_time_seconds=round(elapsed, 1),
    )


@router.post("/", response_model=OptimizeResponse)
@_limiter.limit("5/minute")
async def optimize_prompt(request: Request, body: OptimizeRequest) -> OptimizeResponse:
    """
    Stateless prompt optimizer. Accepts a base prompt + labeled examples,
    runs BootstrapFewShot with the user's API key, returns an optimized prompt
    plus a cost/accuracy delta report.
    """
    try:
        result = await asyncio.to_thread(_run_optimization, body)
        return result
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))
    except Exception as exc:
        logger.error("Optimization failed: %s", exc, exc_info=True)
        raise HTTPException(
            status_code=500,
            detail="Optimization failed. Verify your API key and model names, then try again.",
        )
