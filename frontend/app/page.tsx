import Link from "next/link";
import { Button } from "@/components/ui/button";
import { Badge } from "@/components/ui/badge";
import { ArrowRight, Zap, TrendingDown, Code2 } from "lucide-react";

export default function HomePage() {
  return (
    <main className="min-h-screen bg-background">
      {/* Nav */}
      <nav className="border-b border-border/40 bg-background/95 backdrop-blur supports-[backdrop-filter]:bg-background/60">
        <div className="container mx-auto flex h-14 max-w-5xl items-center justify-between px-4">
          <span className="font-mono text-sm font-semibold tracking-tight">
            dspyAPI
          </span>
          <Link href="/demo">
            <Button size="sm">
              Try Demo <ArrowRight className="h-3.5 w-3.5" />
            </Button>
          </Link>
        </div>
      </nav>

      {/* Hero */}
      <section className="container mx-auto max-w-5xl px-4 py-24 text-center">
        <Badge variant="secondary" className="mb-6 font-mono text-xs">
          Powered by DSPy MIPROv2
        </Badge>
        <h1 className="mb-4 text-4xl font-bold tracking-tight sm:text-5xl lg:text-6xl">
          Optimize your prompts.
          <br />
          <span className="text-muted-foreground">Slash your costs.</span>
        </h1>
        <p className="mx-auto mb-10 max-w-2xl text-lg text-muted-foreground">
          dspyAPI automatically optimizes your prompts with DSPy&apos;s
          BootstrapFewShot algorithm — moving from expensive frontier models to
          lightweight ones without sacrificing accuracy.
        </p>
        <div className="flex flex-col items-center gap-3 sm:flex-row sm:justify-center">
          <Link href="/demo">
            <Button size="lg" className="gap-2">
              Try Demo <ArrowRight className="h-4 w-4" />
            </Button>
          </Link>
          <a
            href="https://github.com/rjspence3/dpsyAPI"
            target="_blank"
            rel="noopener noreferrer"
          >
            <Button size="lg" variant="outline">
              View on GitHub
            </Button>
          </a>
        </div>
      </section>

      {/* Features */}
      <section className="border-t border-border/40 bg-muted/30">
        <div className="container mx-auto max-w-5xl px-4 py-20">
          <div className="grid gap-8 sm:grid-cols-3">
            <div className="flex flex-col gap-3">
              <div className="flex h-10 w-10 items-center justify-center rounded-lg bg-primary/10">
                <TrendingDown className="h-5 w-5 text-primary" />
              </div>
              <h3 className="font-semibold">10–30x cost reduction</h3>
              <p className="text-sm text-muted-foreground">
                Replace expensive GPT-4o or Claude Sonnet calls with optimized
                prompts running on Haiku or GPT-4o-mini — same accuracy.
              </p>
            </div>
            <div className="flex flex-col gap-3">
              <div className="flex h-10 w-10 items-center justify-center rounded-lg bg-primary/10">
                <Zap className="h-5 w-5 text-primary" />
              </div>
              <h3 className="font-semibold">Zero infrastructure</h3>
              <p className="text-sm text-muted-foreground">
                Bring your own API key. No accounts, no pipelines, no waiting.
                Optimization runs in minutes and returns a copy-paste prompt.
              </p>
            </div>
            <div className="flex flex-col gap-3">
              <div className="flex h-10 w-10 items-center justify-center rounded-lg bg-primary/10">
                <Code2 className="h-5 w-5 text-primary" />
              </div>
              <h3 className="font-semibold">Works with your stack</h3>
              <p className="text-sm text-muted-foreground">
                Anthropic and OpenAI supported. The output is a plain-text
                prompt — drop it into any LLM call.
              </p>
            </div>
          </div>
        </div>
      </section>

      {/* CTA */}
      <section className="container mx-auto max-w-5xl px-4 py-24 text-center">
        <h2 className="mb-4 text-3xl font-bold tracking-tight">
          Ready to optimize?
        </h2>
        <p className="mb-8 text-muted-foreground">
          Paste your prompt, add a few examples, and get an optimized version in
          minutes.
        </p>
        <Link href="/demo">
          <Button size="lg" className="gap-2">
            Try Demo — it&apos;s free <ArrowRight className="h-4 w-4" />
          </Button>
        </Link>
      </section>

      {/* Footer */}
      <footer className="border-t border-border/40">
        <div className="container mx-auto max-w-5xl px-4 py-8 text-center text-sm text-muted-foreground">
          <span className="font-mono">dspyAPI</span> · Stateless prompt
          optimization · Your API key is never stored.
        </div>
      </footer>
    </main>
  );
}
