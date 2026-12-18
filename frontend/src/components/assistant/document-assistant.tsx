"use client";

import { Fragment, useState, useTransition } from "react";
import Link from "next/link";
import { BookOpenText, ExternalLink, FileText, Loader2, MessageCircleQuestion, SearchX } from "lucide-react";

import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { api, ApiError, documentUrl } from "@/lib/api";
import type { AnswerSource, AssistantAnswer, KnowledgeDocument } from "@/lib/types";

const EXAMPLES = ["What is the minimum CGPA?", "Which documents do I need?", "How much is the stipend?"];

/** "text [1] more [2]" -> text with each [n] turned into a link to that source's page. */
function AnswerText({ text, sources }: { text: string; sources: AnswerSource[] }) {
  const parts = text.split(/(\[\d+\])/g);
  return (
    <p className="leading-relaxed">
      {parts.map((part, i) => {
        const match = /^\[(\d+)\]$/.exec(part);
        const source = match ? sources.find((s) => s.n === Number(match[1])) : undefined;
        if (!source) return <Fragment key={i}>{part}</Fragment>;
        return (
          <a
            key={i}
            href={documentUrl(source.document_id, source.page_number)}
            target="_blank"
            rel="noopener noreferrer"
            className="mx-0.5 rounded bg-accent/15 px-1 text-xs font-medium text-foreground underline decoration-accent underline-offset-2"
            title={`${source.document_name}, page ${source.page_number}`}
          >
            [{source.n}, p.{source.page_number}]
            <span className="sr-only"> (opens the PDF in a new tab)</span>
          </a>
        );
      })}
    </p>
  );
}

function SourceItem({ source, cited }: { source: AnswerSource; cited: boolean }) {
  return (
    <li className="flex flex-col gap-1 rounded-lg border p-3 text-sm">
      <div className="flex flex-wrap items-center gap-2">
        <span className="font-medium">[{source.n}]</span>
        <a
          href={documentUrl(source.document_id, source.page_number)}
          target="_blank"
          rel="noopener noreferrer"
          className="inline-flex items-center gap-1 hover:underline"
        >
          {source.document_name}, page {source.page_number} <ExternalLink className="size-3" aria-hidden />
          <span className="sr-only">(opens in a new tab)</span>
        </a>
        {cited && <Badge variant="accent">Used in the answer</Badge>}
      </div>
      <details>
        <summary className="cursor-pointer text-xs text-muted-foreground">Show the passage and how it was found</summary>
        <p className="mt-2 whitespace-pre-line text-muted-foreground">{source.excerpt}</p>
        <p className="mt-1 text-xs text-muted-foreground tabular-nums">
          Meaning match: {source.semantic_rank ? `rank ${source.semantic_rank}` : "not in top results"}
          {source.similarity !== null ? ` (similarity ${source.similarity.toFixed(2)})` : ""} · Keyword match:{" "}
          {source.keyword_rank ? `rank ${source.keyword_rank}` : "none"}
        </p>
      </details>
    </li>
  );
}

type Props = { slug: string; documents: KnowledgeDocument[]; isLoggedIn: boolean };

/** Ask questions about this listing's approved official PDFs. Answers always cite a page. */
export function DocumentAssistant({ slug, documents, isLoggedIn }: Props) {
  const [question, setQuestion] = useState("");
  const [asked, setAsked] = useState("");
  const [result, setResult] = useState<AssistantAnswer | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [pending, startTransition] = useTransition();

  function submit(q: string) {
    const trimmed = q.trim();
    if (trimmed.length < 3) {
      setError("Please type a question.");
      return;
    }
    setError(null);
    startTransition(async () => {
      try {
        setResult(await api.ask(slug, trimmed));
        setAsked(trimmed);
      } catch (e) {
        setResult(null);
        setError(e instanceof ApiError ? e.message : "Something went wrong. Please try again.");
      }
    });
  }

  const cited = new Set(result ? [...result.answer.matchAll(/\[(\d+)\]/g)].map((m) => Number(m[1])) : []);

  return (
    <Card className="gap-4" id="ask-documents">
      <CardHeader>
        <CardTitle className="flex items-center gap-2">
          <MessageCircleQuestion className="size-5 text-accent" aria-hidden /> Ask the official documents
        </CardTitle>
        <CardDescription>
          Answers come only from the approved PDFs below and cite the page they came from. If the documents do not
          say, the assistant tells you so.
        </CardDescription>
      </CardHeader>

      <ul className="flex flex-wrap gap-2 text-sm">
        {documents.map((d) => (
          <li key={d.id}>
            <a
              href={documentUrl(d.id)}
              target="_blank"
              rel="noopener noreferrer"
              className="inline-flex items-center gap-1.5 rounded-md border px-2.5 py-1 hover:bg-muted"
            >
              <FileText className="size-4 text-muted-foreground" aria-hidden />
              {d.original_filename}
              {d.page_count ? <span className="text-muted-foreground">· {d.page_count} p.</span> : null}
              <span className="sr-only">(opens in a new tab)</span>
            </a>
          </li>
        ))}
      </ul>

      {!isLoggedIn ? (
        <Button variant="outline" asChild className="self-start">
          <Link href={`/login?next=${encodeURIComponent(`/opportunities/${slug}#ask-documents`)}`}>Log in to ask a question</Link>
        </Button>
      ) : (
        <form
          className="flex flex-col gap-2"
          onSubmit={(e) => {
            e.preventDefault();
            submit(question);
          }}
        >
          <label htmlFor="assistant-question" className="text-sm font-medium">
            Your question
          </label>
          <div className="flex flex-col gap-2 sm:flex-row">
            <input
              id="assistant-question"
              value={question}
              onChange={(e) => setQuestion(e.target.value)}
              maxLength={300}
              placeholder="e.g. What IELTS score do I need?"
              className="h-9 flex-1 rounded-md border border-input bg-card px-3 text-sm shadow-xs focus-visible:outline-none focus-visible:ring-[3px] focus-visible:ring-ring/50"
            />
            <Button type="submit" disabled={pending}>
              {pending ? <Loader2 className="animate-spin" aria-hidden /> : <BookOpenText aria-hidden />}
              {pending ? "Searching..." : "Ask"}
            </Button>
          </div>
          <div className="flex flex-wrap items-center gap-2 text-xs text-muted-foreground">
            Try:
            {EXAMPLES.map((ex) => (
              <button
                key={ex}
                type="button"
                className="rounded-full border px-2.5 py-0.5 hover:bg-muted"
                onClick={() => {
                  setQuestion(ex);
                  submit(ex);
                }}
              >
                {ex}
              </button>
            ))}
          </div>
          {error && (
            <p role="alert" className="text-sm text-destructive">
              {error}
            </p>
          )}
        </form>
      )}

      {result && (
        <section aria-live="polite" aria-label="Answer" className="flex flex-col gap-3 border-t pt-4" data-testid="assistant-answer">
          <p className="text-sm text-muted-foreground">
            You asked: <span className="text-foreground">{asked}</span>
          </p>
          {result.found ? (
            <AnswerText text={result.answer} sources={result.sources} />
          ) : (
            <p className="flex items-start gap-2">
              <SearchX className="mt-0.5 size-4 shrink-0 text-muted-foreground" aria-hidden />
              {result.answer}
            </p>
          )}
          <ul className="flex flex-col gap-1 text-xs text-muted-foreground">
            {result.notes.map((n) => (
              <li key={n}>{n}</li>
            ))}
            <li>
              Search model: {result.retrieval_model}
              {result.llm_model ? ` · Language model: ${result.llm_model}` : ""}
            </li>
          </ul>
          {result.sources.length > 0 && (
            <div className="flex flex-col gap-2">
              <h3 className="text-sm font-medium">Sources</h3>
              <ul className="flex flex-col gap-2">
                {result.sources.map((s) => (
                  <SourceItem key={s.n} source={s} cited={cited.has(s.n)} />
                ))}
              </ul>
            </div>
          )}
        </section>
      )}
    </Card>
  );
}
