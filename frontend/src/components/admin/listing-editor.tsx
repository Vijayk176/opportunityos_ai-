"use client";

import { useState, useTransition } from "react";
import Link from "next/link";
import { AlertTriangle, BadgeCheck, ExternalLink, History, Link2, Loader2, RefreshCw, Trash2 } from "lucide-react";

import { EVENT_LABELS, SOURCE_TYPE_LABELS, STATUS_ACTION_LABELS, STATUS_LABELS, VERIFICATION_LABELS } from "@/components/admin/labels";
import { ListingForm } from "@/components/admin/listing-form";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { NativeSelect } from "@/components/ui/native-select";
import { api, ApiError } from "@/lib/api";
import type { AdminOpportunityDetail, AdminReference, ConflictDetail, ListingStatus, SourceType } from "@/lib/types";

const when = new Intl.DateTimeFormat("en-GB", { dateStyle: "medium", timeStyle: "short" });

function ConflictBanner({ conflict, onReload, reloading }: { conflict: ConflictDetail; onReload: () => void; reloading: boolean }) {
  return (
    <div role="alert" className="flex flex-col gap-3 rounded-lg border border-warning/60 bg-warning/15 p-4" data-testid="conflict-banner">
      <p className="flex items-start gap-2 font-medium">
        <AlertTriangle className="mt-0.5 size-5 shrink-0" aria-hidden />
        {conflict.message}
      </p>
      <p className="text-sm">
        Saved by <strong>{conflict.updated_by ?? "another administrator"}</strong>
        {conflict.updated_at ? ` at ${when.format(new Date(conflict.updated_at))}` : ""}. The listing is now at version{" "}
        {conflict.current_version}. Your edits are still in the form below. Copy anything you need before reloading.
      </p>
      <Button variant="outline" size="sm" className="self-start" onClick={onReload} disabled={reloading}>
        {reloading ? <Loader2 className="animate-spin" aria-hidden /> : <RefreshCw aria-hidden />} Load the latest version
      </Button>
    </div>
  );
}

type Props = { initial: AdminOpportunityDetail; reference: AdminReference };

/** Edit form + publishing + verification + sources for one listing. Every action sends the version it saw. */
export function ListingEditor({ initial, reference }: Props) {
  const [listing, setListing] = useState(initial);
  const [formKey, setFormKey] = useState(0); // a new key re-creates the form with fresh values after a reload
  const [conflict, setConflict] = useState<ConflictDetail | null>(null);
  const [actionError, setActionError] = useState<string | null>(null);
  const [pending, startTransition] = useTransition();

  function run(action: () => Promise<AdminOpportunityDetail>, after?: () => void) {
    setActionError(null);
    startTransition(async () => {
      try {
        setListing(await action());
        setConflict(null);
        after?.();
      } catch (e) {
        if (e instanceof ApiError && e.status === 409 && e.detail) setConflict(e.detail as unknown as ConflictDetail);
        else setActionError(e instanceof ApiError ? e.message : "Something went wrong. Please try again.");
      }
    });
  }

  function reload() {
    run(() => api.adminOpportunityFromBrowser(listing.id), () => setFormKey((k) => k + 1));
  }

  return (
    <div className="flex flex-col gap-6">
      <header className="flex flex-col gap-3">
        <div className="flex flex-wrap items-center gap-2">
          <Badge variant={listing.status === "published" ? "success" : "secondary"}>{STATUS_LABELS[listing.status]}</Badge>
          <Badge variant={listing.verification_status === "verified" ? "success" : listing.verification_status === "needs_review" ? "warning" : "outline"}>
            {VERIFICATION_LABELS[listing.verification_status]}
          </Badge>
          {listing.is_sample_data && <Badge variant="outline">Sample data</Badge>}
          <span className="text-sm text-muted-foreground tabular-nums" data-testid="listing-version">
            Version {listing.version} · updated {when.format(new Date(listing.updated_at))}
          </span>
        </div>
        <h1 className="text-2xl font-semibold tracking-tight">{listing.title}</h1>
        {listing.status === "published" && (
          <Link href={`/opportunities/${listing.slug}`} className="inline-flex items-center gap-1 self-start text-sm text-accent hover:underline">
            View public page <ExternalLink className="size-3" aria-hidden />
          </Link>
        )}
      </header>

      {conflict && <ConflictBanner conflict={conflict} onReload={reload} reloading={pending} />}
      {actionError && (
        <p role="alert" className="rounded-lg border border-destructive/40 bg-destructive/10 p-3 text-sm">{actionError}</p>
      )}

      <div className="grid gap-6 lg:grid-cols-[1fr_22rem]">
        <ListingForm
          key={formKey}
          reference={reference}
          listing={listing}
          save={(input) => api.updateOpportunity(listing.id, { ...input, version: listing.version })}
          onSaved={(saved) => {
            setListing(saved);
            setConflict(null);
          }}
          onConflict={setConflict}
        />
        <aside className="flex flex-col gap-4">
          <StatusCard listing={listing} pending={pending} onChange={(to) => run(() => api.changeListingStatus(listing.id, { to_status: to, version: listing.version }))} />
          <VerificationCard listing={listing} pending={pending} run={run} />
          <SourcesCard listing={listing} pending={pending} run={run} />
          <HistoryCard listing={listing} />
        </aside>
      </div>
    </div>
  );
}

function StatusCard({ listing, pending, onChange }: { listing: AdminOpportunityDetail; pending: boolean; onChange: (to: ListingStatus) => void }) {
  return (
    <Card className="gap-3">
      <CardHeader>
        <CardTitle>Publishing</CardTitle>
        <CardDescription>
          Only published listings are visible to students. Published listings are archived, never deleted, because
          students may be tracking them.
        </CardDescription>
      </CardHeader>
      <div className="flex flex-wrap gap-2">
        {listing.allowed_status_changes.map((to) => (
          <Button key={to} size="sm" variant={to === "published" ? "default" : "outline"} disabled={pending} onClick={() => onChange(to)}>
            {STATUS_ACTION_LABELS[to]}
          </Button>
        ))}
      </div>
    </Card>
  );
}

type Run = (action: () => Promise<AdminOpportunityDetail>, after?: () => void) => void;

function VerificationCard({ listing, pending, run }: { listing: AdminOpportunityDetail; pending: boolean; run: Run }) {
  const [action, setAction] = useState<"verified" | "marked_needs_review" | "unverified">("verified");
  const [note, setNote] = useState("");
  const [sourceId, setSourceId] = useState<string>(listing.sources[0] ? String(listing.sources[0].id) : "");
  const [error, setError] = useState<string | null>(null);
  const effectiveSource = listing.sources.some((s) => String(s.id) === sourceId) ? sourceId : listing.sources[0] ? String(listing.sources[0].id) : "";

  return (
    <Card className="gap-3">
      <CardHeader>
        <CardTitle className="flex items-center gap-2">
          <BadgeCheck className="size-5 text-accent" aria-hidden /> Verification
        </CardTitle>
        <CardDescription>
          A person confirms the facts against an official source. Editing a key fact later sets it back to
          &quot;needs review&quot;.
          {listing.last_verified_at ? ` Last verified ${when.format(new Date(listing.last_verified_at))}.` : ""}
        </CardDescription>
      </CardHeader>
      {listing.is_sample_data ? (
        <p className="text-sm text-muted-foreground">This is fictional sample data, so it can never be verified.</p>
      ) : (
        <form
          className="flex flex-col gap-2"
          onSubmit={(e) => {
            e.preventDefault();
            if (note.trim().length < 5) {
              setError("Write a short note on what you checked (at least 5 characters).");
              return;
            }
            if (action === "verified" && !effectiveSource) {
              setError("Add the official source you checked first (Official sources, below).");
              return;
            }
            setError(null);
            run(
              () => api.verifyListing(listing.id, { action, note: note.trim(), source_id: effectiveSource ? Number(effectiveSource) : null, version: listing.version }),
              () => setNote(""),
            );
          }}
        >
          <Label htmlFor="verify-action">Mark as</Label>
          <NativeSelect id="verify-action" value={action} onChange={(e) => setAction(e.target.value as typeof action)}>
            <option value="verified">Verified</option>
            <option value="marked_needs_review">Needs review</option>
            <option value="unverified">Not verified</option>
          </NativeSelect>
          <Label htmlFor="verify-source">Source checked</Label>
          <NativeSelect id="verify-source" value={effectiveSource} onChange={(e) => setSourceId(e.target.value)}>
            {listing.sources.length === 0 && <option value="">No source yet</option>}
            {listing.sources.map((s) => (
              <option key={s.id} value={s.id}>{s.title ?? s.url}</option>
            ))}
          </NativeSelect>
          <Label htmlFor="verify-note">Note</Label>
          <textarea
            id="verify-note"
            rows={2}
            value={note}
            onChange={(e) => setNote(e.target.value)}
            placeholder="e.g. Deadline and CGPA match the official page."
            className="w-full rounded-md border border-input bg-card px-3 py-2 text-sm"
          />
          {error && <p className="text-sm text-destructive">{error}</p>}
          <Button type="submit" size="sm" disabled={pending} className="self-start">Save verification</Button>
        </form>
      )}
    </Card>
  );
}

function SourcesCard({ listing, pending, run }: { listing: AdminOpportunityDetail; pending: boolean; run: Run }) {
  const [url, setUrl] = useState("");
  const [title, setTitle] = useState("");
  const [type, setType] = useState<SourceType>("official_webpage");
  const [primary, setPrimary] = useState(listing.sources.length === 0);
  const [error, setError] = useState<string | null>(null);
  return (
    <Card className="gap-3">
      <CardHeader>
        <CardTitle className="flex items-center gap-2">
          <Link2 className="size-5 text-accent" aria-hidden /> Official sources
        </CardTitle>
      </CardHeader>
      {listing.sources.length === 0 ? (
        <p className="text-sm text-muted-foreground">No source recorded yet.</p>
      ) : (
        <ul className="flex flex-col gap-2 text-sm">
          {listing.sources.map((s) => (
            <li key={s.id} className="flex items-start justify-between gap-2">
              <div className="flex min-w-0 flex-col">
                <a href={s.url} target="_blank" rel="noopener noreferrer" className="break-all hover:underline">{s.title ?? s.url}</a>
                <span className="text-xs text-muted-foreground">
                  {SOURCE_TYPE_LABELS[s.source_type]}
                  {s.is_primary ? " · primary" : ""}
                  {s.last_checked_at ? ` · checked ${when.format(new Date(s.last_checked_at))}` : ""}
                </span>
              </div>
              <Button variant="ghost" size="sm" disabled={pending} aria-label={`Remove source ${s.title ?? s.url}`}
                onClick={() => run(() => api.deleteSource(listing.id, s.id))}>
                <Trash2 aria-hidden />
              </Button>
            </li>
          ))}
        </ul>
      )}
      <form
        className="flex flex-col gap-2 border-t pt-3"
        onSubmit={(e) => {
          e.preventDefault();
          if (!/^https?:\/\/\S+$/.test(url.trim())) {
            setError("Enter a link that starts with http:// or https://");
            return;
          }
          setError(null);
          run(() => api.addSource(listing.id, { url: url.trim(), source_type: type, title: title.trim() || null, is_primary: primary }), () => {
            setUrl("");
            setTitle("");
            setPrimary(false);
          });
        }}
      >
        <Label htmlFor="source-url">Add a source</Label>
        <Input id="source-url" type="url" placeholder="https://..." value={url} onChange={(e) => setUrl(e.target.value)} />
        <Input aria-label="Source title" placeholder="Title (optional)" value={title} onChange={(e) => setTitle(e.target.value)} />
        <NativeSelect aria-label="Source type" value={type} onChange={(e) => setType(e.target.value as SourceType)}>
          {Object.entries(SOURCE_TYPE_LABELS).map(([v, l]) => (
            <option key={v} value={v}>{l}</option>
          ))}
        </NativeSelect>
        <label className="flex items-center gap-2 text-sm">
          <input type="checkbox" className="size-4 accent-[var(--accent)]" checked={primary} onChange={(e) => setPrimary(e.target.checked)} />
          Primary source
        </label>
        {error && <p className="text-sm text-destructive">{error}</p>}
        <Button type="submit" size="sm" variant="outline" disabled={pending} className="self-start">Add source</Button>
      </form>
    </Card>
  );
}

function HistoryCard({ listing }: { listing: AdminOpportunityDetail }) {
  return (
    <Card className="gap-3">
      <CardHeader>
        <CardTitle className="flex items-center gap-2">
          <History className="size-5 text-accent" aria-hidden /> Verification history
        </CardTitle>
      </CardHeader>
      {listing.verification_events.length === 0 ? (
        <p className="text-sm text-muted-foreground">No verification activity yet.</p>
      ) : (
        <ol className="flex flex-col gap-3 text-sm">
          {listing.verification_events.map((e) => (
            <li key={e.id} className="flex flex-col gap-0.5 border-l-2 pl-3">
              <span className="font-medium">{EVENT_LABELS[e.action] ?? e.action}</span>
              {e.note && <span>{e.note}</span>}
              <span className="text-xs text-muted-foreground">
                {e.admin_name} · {when.format(new Date(e.created_at))}
                {e.source_url ? ` · ${e.source_url}` : ""}
              </span>
            </li>
          ))}
        </ol>
      )}
    </Card>
  );
}
