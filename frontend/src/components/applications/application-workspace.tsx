"use client";

import { useState, useTransition, type FormEvent } from "react";
import { useRouter } from "next/navigation";
import {
  CheckCircle2, Circle, FileText, History, ListChecks, Plus, Save, Trash2, TriangleAlert,
} from "lucide-react";

import { StatusBadge } from "@/components/applications/status-badge";
import { STATUS_LABELS } from "@/components/applications/status";
import { formatDate } from "@/components/opportunities/format";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { NativeSelect } from "@/components/ui/native-select";
import { api, ApiError } from "@/lib/api";
import type { ApplicationDetail, ApplicationEvent, ApplicationStatus } from "@/lib/types";

const dateTime = new Intl.DateTimeFormat("en-GB", { dateStyle: "medium", timeStyle: "short" });

function eventText(e: ApplicationEvent): string {
  switch (e.event_type) {
    case "created":
      return `Started tracking (${STATUS_LABELS[e.to_status ?? "interested"]})`;
    case "status_changed":
      return `${STATUS_LABELS[e.from_status!]} → ${STATUS_LABELS[e.to_status!]}`;
    case "task_added":
      return `Added to checklist: ${e.message}`;
    case "task_completed":
      return `Completed: ${e.message}`;
    case "deadline_changed":
      return e.message ?? "Target date changed";
    case "note_updated":
      return "Notes updated";
  }
}

/** Shared error handling: a 409 means another tab changed it, so we reload the latest version. */
function useMutation(app: ApplicationDetail, setApp: (a: ApplicationDetail) => void) {
  const [error, setError] = useState<string | null>(null);
  const [pending, startTransition] = useTransition();

  function run(action: () => Promise<ApplicationDetail | void>, onDone?: () => void) {
    setError(null);
    startTransition(async () => {
      try {
        const result = await action();
        if (result) setApp(result); // every write returns the fresh application from the database
        onDone?.();
      } catch (err) {
        setError(err instanceof ApiError ? err.message : "Something went wrong. Please try again.");
        if (err instanceof ApiError && err.status === 409) {
          // Optimistic-lock conflict: load the latest version so the next attempt uses it.
          try {
            setApp(await api.applicationFromBrowser(app.id));
          } catch {
            // keep the old copy; the error message is already shown
          }
        }
      }
    });
  }
  return { run, error, pending };
}

function ErrorText({ message }: { message: string | null }) {
  if (!message) return null;
  return (
    <p role="alert" className="flex items-start gap-1.5 text-sm text-destructive">
      <TriangleAlert className="mt-0.5 size-4 shrink-0" aria-hidden /> {message}
    </p>
  );
}

function StatusPanel({ app, setApp }: { app: ApplicationDetail; setApp: (a: ApplicationDetail) => void }) {
  const { run, error, pending } = useMutation(app, setApp);
  const [next, setNext] = useState<ApplicationStatus | "">("");
  const [message, setMessage] = useState("");

  function submit(e: FormEvent) {
    e.preventDefault();
    if (!next) return;
    run(
      () => api.changeStatus(app.id, { to_status: next, version: app.version, message: message || undefined }),
      () => {
        setNext("");
        setMessage("");
      },
    );
  }

  return (
    <Card className="gap-3">
      <CardHeader>
        <CardTitle className="flex items-center gap-2">
          Current stage <StatusBadge status={app.status} />
        </CardTitle>
        <CardDescription>
          {app.submitted_at ? `Submitted on ${formatDate(app.submitted_at)}. ` : ""}
          Each change is saved together with its history entry and audit record in one database transaction.
        </CardDescription>
      </CardHeader>
      {app.allowed_next_statuses.length === 0 ? (
        <p className="text-sm text-muted-foreground">This application is finished. No further stage changes are possible.</p>
      ) : (
        <form onSubmit={submit} className="flex flex-col gap-3">
          <div className="grid gap-3 sm:grid-cols-2">
            <div className="flex flex-col gap-1.5">
              <Label htmlFor="to_status">Move to</Label>
              <NativeSelect id="to_status" value={next} onChange={(e) => setNext(e.target.value as ApplicationStatus)} required>
                <option value="">Choose a stage…</option>
                {app.allowed_next_statuses.map((s) => (
                  <option key={s} value={s}>
                    {STATUS_LABELS[s]}
                  </option>
                ))}
              </NativeSelect>
            </div>
            <div className="flex flex-col gap-1.5">
              <Label htmlFor="status_message">Note (optional)</Label>
              <Input
                id="status_message"
                value={message}
                maxLength={500}
                onChange={(e) => setMessage(e.target.value)}
                placeholder="e.g. Submitted through the portal"
              />
            </div>
          </div>
          <Button type="submit" disabled={!next || pending} className="self-start">
            {pending ? "Saving…" : "Update stage"}
          </Button>
          <ErrorText message={error} />
        </form>
      )}
    </Card>
  );
}

function DetailsForm({ app, setApp }: { app: ApplicationDetail; setApp: (a: ApplicationDetail) => void }) {
  const { run, error, pending } = useMutation(app, setApp);
  const [notes, setNotes] = useState(app.notes ?? "");
  const [deadline, setDeadline] = useState(app.personal_deadline ?? "");
  const [saved, setSaved] = useState(false);

  function submit(e: FormEvent) {
    e.preventDefault();
    setSaved(false);
    run(
      () => api.updateApplication(app.id, { version: app.version, notes: notes || null, personal_deadline: deadline || null }),
      () => setSaved(true),
    );
  }

  return (
    <Card className="gap-3">
      <CardHeader>
        <CardTitle className="flex items-center gap-2">
          <FileText className="size-5 text-accent" aria-hidden /> Your notes and target date
        </CardTitle>
      </CardHeader>
      <form onSubmit={submit} className="flex flex-col gap-3">
        <div className="flex flex-col gap-1.5">
          <Label htmlFor="personal_deadline">Personal target date</Label>
          <Input
            id="personal_deadline"
            type="date"
            value={deadline}
            onChange={(e) => setDeadline(e.target.value)}
            className="sm:max-w-56"
          />
        </div>
        <div className="flex flex-col gap-1.5">
          <Label htmlFor="notes">Notes</Label>
          <textarea
            id="notes"
            value={notes}
            maxLength={5000}
            rows={4}
            onChange={(e) => setNotes(e.target.value)}
            className="w-full rounded-md border border-input bg-card px-3 py-2 text-sm shadow-xs focus-visible:outline-none focus-visible:ring-[3px] focus-visible:ring-ring/50"
            placeholder="Who to ask for references, questions for the provider, ideas for your essay…"
          />
        </div>
        <div className="flex items-center gap-3">
          <Button type="submit" variant="outline" disabled={pending}>
            <Save aria-hidden /> {pending ? "Saving…" : "Save"}
          </Button>
          {saved && !pending && !error && (
            <span role="status" className="text-sm text-success">
              Saved
            </span>
          )}
        </div>
        <ErrorText message={error} />
      </form>
    </Card>
  );
}

function Checklist({ app, setApp }: { app: ApplicationDetail; setApp: (a: ApplicationDetail) => void }) {
  const { run, error, pending } = useMutation(app, setApp);
  const [title, setTitle] = useState("");
  const [taskType, setTaskType] = useState<"task" | "document">("task");
  const [due, setDue] = useState("");

  function add(e: FormEvent) {
    e.preventDefault();
    if (!title.trim()) return;
    run(
      () => api.addTask(app.id, { title, task_type: taskType, due_date: due || null }),
      () => {
        setTitle("");
        setDue("");
      },
    );
  }

  return (
    <Card className="gap-3">
      <CardHeader>
        <CardTitle className="flex items-center gap-2">
          <ListChecks className="size-5 text-accent" aria-hidden /> Checklist
          <span className="text-sm font-normal text-muted-foreground">
            {app.tasks_done} of {app.tasks_total} done
          </span>
        </CardTitle>
      </CardHeader>
      {app.tasks.length > 0 ? (
        <ul className="flex flex-col divide-y">
          {app.tasks.map((t) => (
            <li key={t.id} className="flex items-center gap-3 py-2">
              <button
                type="button"
                onClick={() => run(() => api.updateTask(app.id, t.id, { is_done: !t.is_done }))}
                disabled={pending}
                aria-label={t.is_done ? `Mark "${t.title}" as not done` : `Mark "${t.title}" as done`}
                aria-pressed={t.is_done}
                className="cursor-pointer rounded-full text-muted-foreground hover:text-foreground disabled:opacity-50"
              >
                {t.is_done ? <CheckCircle2 className="size-5 text-success" aria-hidden /> : <Circle className="size-5" aria-hidden />}
              </button>
              <div className="flex flex-1 flex-col">
                <span className={t.is_done ? "text-muted-foreground line-through" : ""}>{t.title}</span>
                <span className="text-xs text-muted-foreground">
                  {t.task_type === "document" ? "Document" : "Task"}
                  {t.due_date ? ` · due ${formatDate(t.due_date)}` : ""}
                </span>
              </div>
              <Button
                variant="ghost"
                size="icon"
                className="size-8"
                onClick={() => run(() => api.deleteTask(app.id, t.id))}
                disabled={pending}
                aria-label={`Delete "${t.title}"`}
              >
                <Trash2 aria-hidden />
              </Button>
            </li>
          ))}
        </ul>
      ) : (
        <p className="text-sm text-muted-foreground">No items yet. Add the documents and steps this application needs.</p>
      )}
      <form onSubmit={add} className="flex flex-col gap-2 border-t pt-3 sm:flex-row sm:items-end">
        <div className="flex flex-1 flex-col gap-1.5">
          <Label htmlFor="task_title">New item</Label>
          <Input id="task_title" value={title} maxLength={200} onChange={(e) => setTitle(e.target.value)} placeholder="e.g. Upload transcript" />
        </div>
        <div className="flex flex-col gap-1.5">
          <Label htmlFor="task_type">Type</Label>
          <NativeSelect id="task_type" value={taskType} onChange={(e) => setTaskType(e.target.value as "task" | "document")}>
            <option value="task">Task</option>
            <option value="document">Document</option>
          </NativeSelect>
        </div>
        <div className="flex flex-col gap-1.5">
          <Label htmlFor="task_due">Due (optional)</Label>
          <Input id="task_due" type="date" value={due} onChange={(e) => setDue(e.target.value)} />
        </div>
        <Button type="submit" disabled={pending || !title.trim()}>
          <Plus aria-hidden /> Add
        </Button>
      </form>
      <ErrorText message={error} />
    </Card>
  );
}

function Timeline({ events }: { events: ApplicationEvent[] }) {
  return (
    <Card className="gap-3">
      <CardHeader>
        <CardTitle className="flex items-center gap-2">
          <History className="size-5 text-accent" aria-hidden /> History
        </CardTitle>
        <CardDescription>Recorded by the database. Entries cannot be edited.</CardDescription>
      </CardHeader>
      <ol className="flex flex-col gap-3 border-l pl-4">
        {events.map((e) => (
          <li key={e.id} className="relative">
            <span className="absolute top-1.5 -left-[21px] size-2.5 rounded-full bg-accent" aria-hidden />
            <p className="text-sm">{eventText(e)}</p>
            {e.event_type === "status_changed" && e.message && <p className="text-sm text-muted-foreground">“{e.message}”</p>}
            <time dateTime={e.created_at} className="text-xs text-muted-foreground">
              {dateTime.format(new Date(e.created_at))}
            </time>
          </li>
        ))}
      </ol>
    </Card>
  );
}

function DeleteZone({ app }: { app: ApplicationDetail }) {
  const router = useRouter();
  const [confirming, setConfirming] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [pending, startTransition] = useTransition();

  function remove() {
    startTransition(async () => {
      try {
        await api.deleteApplication(app.id);
        router.push("/applications");
        router.refresh();
      } catch (err) {
        setError(err instanceof ApiError ? err.message : "Could not delete.");
      }
    });
  }

  return (
    <div className="flex flex-col gap-2 rounded-xl border border-destructive/30 p-4">
      <p className="text-sm text-muted-foreground">
        Stop tracking removes this application, its checklist and its history. The audit log keeps a record that it was
        deleted.
      </p>
      {confirming ? (
        <div className="flex flex-wrap gap-2">
          <Button variant="outline" className="border-destructive text-destructive" onClick={remove} disabled={pending}>
            <Trash2 aria-hidden /> {pending ? "Deleting…" : "Yes, delete permanently"}
          </Button>
          <Button variant="ghost" onClick={() => setConfirming(false)} disabled={pending}>
            Cancel
          </Button>
        </div>
      ) : (
        <Button variant="ghost" className="self-start text-destructive" onClick={() => setConfirming(true)}>
          <Trash2 aria-hidden /> Stop tracking
        </Button>
      )}
      <ErrorText message={error} />
    </div>
  );
}

export function ApplicationWorkspace({ initial }: { initial: ApplicationDetail }) {
  const [app, setApp] = useState(initial);
  return (
    <div className="grid gap-6 lg:grid-cols-[1fr_22rem]">
      <div className="flex flex-col gap-6">
        <StatusPanel app={app} setApp={setApp} />
        <Checklist app={app} setApp={setApp} />
        <DetailsForm app={app} setApp={setApp} />
      </div>
      <div className="flex flex-col gap-6">
        <Timeline events={app.events} />
        {app.opportunity.is_sample_data && (
          <Badge variant="outline" className="self-start">
            Tracking a sample listing
          </Badge>
        )}
        <DeleteZone app={app} />
      </div>
    </div>
  );
}
