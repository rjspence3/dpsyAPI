"use client";

import { useState, useCallback } from "react";
import Link from "next/link";
import { Button } from "@/components/ui/button";
import {
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
} from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Textarea } from "@/components/ui/textarea";
import { Badge } from "@/components/ui/badge";
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from "@/components/ui/select";
import {
  ArrowLeft,
  Plus,
  Trash2,
  Copy,
  Check,
  ChevronDown,
  ChevronUp,
  Loader2,
  RotateCcw,
} from "lucide-react";

const API_BASE_URL =
  process.env.NEXT_PUBLIC_API_URL ||
  "https://dspyapi-production.up.railway.app";

type ApiProvider = "anthropic" | "openai";

interface Example {
  input: string;
  output: string;
}

interface RegattaReport {
  baseline_model: string;
  optimized_model: string;
  baseline_cost_per_1k: number;
  optimized_cost_per_1k: number;
  savings_pct: number;
  accuracy_baseline: number;
  accuracy_optimized: number;
  examples_tested: number;
}

interface OptimizeResponse {
  optimized_prompt: string;
  original_prompt: string;
  regatta_report: RegattaReport;
  optimization_time_seconds: number;
}

const MODELS: Record<ApiProvider, { optimizer: string; target: string }> = {
  anthropic: {
    optimizer: "claude-3-5-sonnet",
    target: "claude-haiku-3-5",
  },
  openai: {
    optimizer: "gpt-4o",
    target: "gpt-4o-mini",
  },
};

function emptyExample(): Example {
  return { input: "", output: "" };
}

export default function DemoPage() {
  const [apiKey, setApiKey] = useState("");
  const [provider, setProvider] = useState<ApiProvider>("anthropic");
  const [optimizerModel, setOptimizerModel] = useState(
    MODELS.anthropic.optimizer
  );
  const [targetModel, setTargetModel] = useState(MODELS.anthropic.target);
  const [basePrompt, setBasePrompt] = useState("");
  const [taskDescription, setTaskDescription] = useState("");
  const [examples, setExamples] = useState<Example[]>([
    emptyExample(),
    emptyExample(),
  ]);

  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [result, setResult] = useState<OptimizeResponse | null>(null);

  const [originalCollapsed, setOriginalCollapsed] = useState(true);
  const [copied, setCopied] = useState(false);

  const handleProviderChange = useCallback((value: string) => {
    const next = value as ApiProvider;
    setProvider(next);
    setOptimizerModel(MODELS[next].optimizer);
    setTargetModel(MODELS[next].target);
  }, []);

  const addExample = useCallback(() => {
    setExamples((prev) =>
      prev.length < 10 ? [...prev, emptyExample()] : prev
    );
  }, []);

  const removeExample = useCallback((index: number) => {
    setExamples((prev) => prev.filter((_, i) => i !== index));
  }, []);

  const updateExample = useCallback(
    (index: number, field: keyof Example, value: string) => {
      setExamples((prev) =>
        prev.map((ex, i) => (i === index ? { ...ex, [field]: value } : ex))
      );
    },
    []
  );

  const validate = (): string | null => {
    if (!apiKey.trim()) return "API key is required.";
    if (!basePrompt.trim()) return "Base prompt is required.";
    if (examples.length < 2) return "At least 2 examples are required.";
    for (let i = 0; i < examples.length; i++) {
      if (!examples[i].input.trim() || !examples[i].output.trim()) {
        return `Example ${i + 1} is incomplete — both input and output are required.`;
      }
    }
    return null;
  };

  const handleSubmit = async () => {
    const validationError = validate();
    if (validationError) {
      setError(validationError);
      return;
    }

    setError(null);
    setLoading(true);
    setResult(null);

    try {
      const response = await fetch(`${API_BASE_URL}/optimize`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          api_key: apiKey,
          api_provider: provider,
          optimizer_model: optimizerModel,
          target_model: targetModel,
          base_prompt: basePrompt,
          task_description: taskDescription || undefined,
          examples: examples.map((ex) => ({
            input: ex.input,
            output: ex.output,
          })),
        }),
      });

      if (!response.ok) {
        const data = (await response.json().catch(() => ({}))) as {
          detail?: string;
        };
        throw new Error(
          data.detail || `Request failed with status ${response.status}`
        );
      }

      const data = (await response.json()) as OptimizeResponse;
      setResult(data);
    } catch (err) {
      setError(
        err instanceof Error ? err.message : "An unexpected error occurred."
      );
    } finally {
      setLoading(false);
    }
  };

  const handleCopy = async () => {
    if (!result) return;
    await navigator.clipboard.writeText(result.optimized_prompt);
    setCopied(true);
    setTimeout(() => setCopied(false), 2000);
  };

  const handleReset = () => {
    setResult(null);
    setError(null);
    setOriginalCollapsed(true);
  };

  if (result) {
    return (
      <main className="min-h-screen bg-background">
        <nav className="border-b border-border/40 bg-background/95 backdrop-blur supports-[backdrop-filter]:bg-background/60">
          <div className="container mx-auto flex h-14 max-w-3xl items-center justify-between px-4">
            <Link href="/">
              <button className="flex items-center gap-1.5 text-sm text-muted-foreground transition-colors hover:text-foreground">
                <ArrowLeft className="h-3.5 w-3.5" />
                dspyAPI
              </button>
            </Link>
            <span className="font-mono text-xs text-muted-foreground">
              Optimization complete
            </span>
          </div>
        </nav>

        <div className="container mx-auto max-w-3xl px-4 py-10 space-y-6">
          {/* Metrics */}
          <Card>
            <CardHeader className="pb-4">
              <div className="flex items-center justify-between">
                <CardTitle className="text-lg">Optimization Report</CardTitle>
                <Badge variant="secondary" className="font-mono text-xs">
                  {result.optimization_time_seconds}s
                </Badge>
              </div>
            </CardHeader>
            <CardContent>
              <div className="grid grid-cols-2 gap-4 sm:grid-cols-4">
                <div className="space-y-1">
                  <p className="text-xs text-muted-foreground">Cost savings</p>
                  <p className="text-2xl font-bold text-green-600 dark:text-green-400">
                    {result.regatta_report.savings_pct.toFixed(0)}%
                  </p>
                </div>
                <div className="space-y-1">
                  <p className="text-xs text-muted-foreground">
                    Baseline accuracy
                  </p>
                  <p className="text-2xl font-bold">
                    {(result.regatta_report.accuracy_baseline * 100).toFixed(0)}
                    %
                  </p>
                </div>
                <div className="space-y-1">
                  <p className="text-xs text-muted-foreground">
                    Optimized accuracy
                  </p>
                  <p className="text-2xl font-bold">
                    {(result.regatta_report.accuracy_optimized * 100).toFixed(
                      0
                    )}
                    %
                  </p>
                </div>
                <div className="space-y-1">
                  <p className="text-xs text-muted-foreground">
                    Examples tested
                  </p>
                  <p className="text-2xl font-bold">
                    {result.regatta_report.examples_tested}
                  </p>
                </div>
              </div>
              <div className="mt-4 flex flex-wrap gap-2 text-xs text-muted-foreground">
                <span className="font-mono">
                  {result.regatta_report.baseline_model} → $
                  {result.regatta_report.baseline_cost_per_1k}/1k tokens
                </span>
                <span>→</span>
                <span className="font-mono">
                  {result.regatta_report.optimized_model} → $
                  {result.regatta_report.optimized_cost_per_1k}/1k tokens
                </span>
              </div>
            </CardContent>
          </Card>

          {/* Optimized prompt */}
          <Card>
            <CardHeader className="pb-4">
              <div className="flex items-center justify-between">
                <CardTitle className="text-lg">Optimized Prompt</CardTitle>
                <Button
                  size="sm"
                  variant="outline"
                  onClick={handleCopy}
                  className="gap-1.5"
                >
                  {copied ? (
                    <>
                      <Check className="h-3.5 w-3.5" /> Copied
                    </>
                  ) : (
                    <>
                      <Copy className="h-3.5 w-3.5" /> Copy
                    </>
                  )}
                </Button>
              </div>
              <CardDescription>
                Drop this into your LLM call to replace the original prompt.
              </CardDescription>
            </CardHeader>
            <CardContent>
              <pre className="whitespace-pre-wrap rounded-md bg-muted p-4 font-mono text-sm leading-relaxed">
                {result.optimized_prompt}
              </pre>
            </CardContent>
          </Card>

          {/* Original prompt (collapsible) */}
          <Card>
            <button
              className="flex w-full items-center justify-between p-6 text-left"
              onClick={() => setOriginalCollapsed((c) => !c)}
            >
              <span className="font-semibold text-sm">Original Prompt</span>
              {originalCollapsed ? (
                <ChevronDown className="h-4 w-4 text-muted-foreground" />
              ) : (
                <ChevronUp className="h-4 w-4 text-muted-foreground" />
              )}
            </button>
            {!originalCollapsed && (
              <CardContent className="pt-0">
                <pre className="whitespace-pre-wrap rounded-md bg-muted p-4 font-mono text-sm leading-relaxed">
                  {result.original_prompt}
                </pre>
              </CardContent>
            )}
          </Card>

          <div className="flex justify-center pt-2">
            <Button
              variant="outline"
              onClick={handleReset}
              className="gap-2"
            >
              <RotateCcw className="h-4 w-4" /> Try Another
            </Button>
          </div>
        </div>
      </main>
    );
  }

  return (
    <main className="min-h-screen bg-background">
      <nav className="border-b border-border/40 bg-background/95 backdrop-blur supports-[backdrop-filter]:bg-background/60">
        <div className="container mx-auto flex h-14 max-w-3xl items-center justify-between px-4">
          <Link href="/">
            <button className="flex items-center gap-1.5 text-sm text-muted-foreground transition-colors hover:text-foreground">
              <ArrowLeft className="h-3.5 w-3.5" />
              dspyAPI
            </button>
          </Link>
          <span className="font-mono text-xs font-semibold">
            Prompt Optimizer
          </span>
        </div>
      </nav>

      <div className="container mx-auto max-w-3xl px-4 py-10">
        <div className="mb-8">
          <h1 className="text-2xl font-bold tracking-tight">
            Optimize a Prompt
          </h1>
          <p className="mt-1 text-sm text-muted-foreground">
            Provide your prompt, a few labeled examples, and your API key.
            DSPy&apos;s BootstrapFewShot will find an optimized version that
            runs on a cheaper model.
          </p>
        </div>

        <div className="space-y-6">
          {/* API credentials */}
          <Card>
            <CardHeader>
              <CardTitle className="text-base">API Credentials</CardTitle>
            </CardHeader>
            <CardContent className="space-y-4">
              <div className="space-y-2">
                <Label htmlFor="api-key">
                  Your Anthropic or OpenAI API Key
                </Label>
                <Input
                  id="api-key"
                  type="password"
                  placeholder="sk-ant-... or sk-..."
                  value={apiKey}
                  onChange={(e) => setApiKey(e.target.value)}
                  autoComplete="off"
                />
                <p className="text-xs text-muted-foreground">
                  Used only for this request. Never logged or stored.
                </p>
              </div>

              <div className="grid gap-4 sm:grid-cols-3">
                <div className="space-y-2">
                  <Label>API Provider</Label>
                  <Select value={provider} onValueChange={handleProviderChange}>
                    <SelectTrigger>
                      <SelectValue />
                    </SelectTrigger>
                    <SelectContent>
                      <SelectItem value="anthropic">Anthropic</SelectItem>
                      <SelectItem value="openai">OpenAI</SelectItem>
                    </SelectContent>
                  </Select>
                </div>

                <div className="space-y-2">
                  <Label>Optimizer Model</Label>
                  <Select
                    value={optimizerModel}
                    onValueChange={setOptimizerModel}
                  >
                    <SelectTrigger>
                      <SelectValue />
                    </SelectTrigger>
                    <SelectContent>
                      {provider === "anthropic" ? (
                        <SelectItem value="claude-3-5-sonnet">
                          claude-3-5-sonnet
                        </SelectItem>
                      ) : (
                        <SelectItem value="gpt-4o">gpt-4o</SelectItem>
                      )}
                    </SelectContent>
                  </Select>
                </div>

                <div className="space-y-2">
                  <Label>Target Model</Label>
                  <Select value={targetModel} onValueChange={setTargetModel}>
                    <SelectTrigger>
                      <SelectValue />
                    </SelectTrigger>
                    <SelectContent>
                      {provider === "anthropic" ? (
                        <SelectItem value="claude-haiku-3-5">
                          claude-haiku-3-5
                        </SelectItem>
                      ) : (
                        <SelectItem value="gpt-4o-mini">gpt-4o-mini</SelectItem>
                      )}
                    </SelectContent>
                  </Select>
                </div>
              </div>
            </CardContent>
          </Card>

          {/* Prompt */}
          <Card>
            <CardHeader>
              <CardTitle className="text-base">Prompt</CardTitle>
            </CardHeader>
            <CardContent className="space-y-4">
              <div className="space-y-2">
                <Label htmlFor="base-prompt">Base Prompt to Optimize</Label>
                <Textarea
                  id="base-prompt"
                  placeholder="Enter the prompt you want to optimize..."
                  className="min-h-[120px] font-mono text-sm"
                  value={basePrompt}
                  onChange={(e) => setBasePrompt(e.target.value)}
                />
              </div>

              <div className="space-y-2">
                <Label htmlFor="task-description">
                  Task Description{" "}
                  <span className="text-muted-foreground">(optional)</span>
                </Label>
                <Input
                  id="task-description"
                  placeholder="e.g. Classify customer support tickets by urgency"
                  value={taskDescription}
                  onChange={(e) => setTaskDescription(e.target.value)}
                />
              </div>
            </CardContent>
          </Card>

          {/* Examples */}
          <Card>
            <CardHeader>
              <div className="flex items-center justify-between">
                <div>
                  <CardTitle className="text-base">Examples</CardTitle>
                  <CardDescription className="mt-1">
                    Provide 2–10 labeled input/output pairs. More examples
                    improve optimization quality.
                  </CardDescription>
                </div>
                <Badge variant="outline" className="font-mono text-xs">
                  {examples.length} / 10
                </Badge>
              </div>
            </CardHeader>
            <CardContent className="space-y-4">
              {examples.map((example, index) => (
                <div
                  key={index}
                  className="rounded-md border border-border/60 p-4 space-y-3"
                >
                  <div className="flex items-center justify-between">
                    <span className="text-xs font-medium text-muted-foreground font-mono">
                      Example {index + 1}
                    </span>
                    {examples.length > 2 && (
                      <button
                        onClick={() => removeExample(index)}
                        className="text-muted-foreground transition-colors hover:text-destructive"
                        aria-label={`Remove example ${index + 1}`}
                      >
                        <Trash2 className="h-3.5 w-3.5" />
                      </button>
                    )}
                  </div>
                  <div className="space-y-2">
                    <Label htmlFor={`example-input-${index}`}>Input</Label>
                    <Textarea
                      id={`example-input-${index}`}
                      placeholder="Input text..."
                      className="min-h-[64px] text-sm"
                      value={example.input}
                      onChange={(e) =>
                        updateExample(index, "input", e.target.value)
                      }
                    />
                  </div>
                  <div className="space-y-2">
                    <Label htmlFor={`example-output-${index}`}>Output</Label>
                    <Textarea
                      id={`example-output-${index}`}
                      placeholder="Expected output..."
                      className="min-h-[64px] text-sm"
                      value={example.output}
                      onChange={(e) =>
                        updateExample(index, "output", e.target.value)
                      }
                    />
                  </div>
                </div>
              ))}

              {examples.length < 10 && (
                <Button
                  variant="outline"
                  size="sm"
                  onClick={addExample}
                  className="w-full gap-2"
                >
                  <Plus className="h-3.5 w-3.5" /> Add Example
                </Button>
              )}
            </CardContent>
          </Card>

          {/* Error */}
          {error && (
            <div className="rounded-md border border-destructive/50 bg-destructive/10 px-4 py-3 text-sm text-destructive">
              {error}
            </div>
          )}

          {/* Submit */}
          <Button
            size="lg"
            className="w-full gap-2"
            onClick={handleSubmit}
            disabled={loading}
          >
            {loading ? (
              <>
                <Loader2 className="h-4 w-4 animate-spin" />
                Optimizing prompt… this may take a minute
              </>
            ) : (
              <>Optimize Prompt →</>
            )}
          </Button>

          {loading && (
            <p className="text-center text-xs text-muted-foreground">
              DSPy is running BootstrapFewShot with your examples. Typical
              run: 30–90 seconds.
            </p>
          )}
        </div>
      </div>
    </main>
  );
}
