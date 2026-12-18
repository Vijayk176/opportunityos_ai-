"use client";

import { useRef, useState, useTransition } from "react";
import { CheckCircle2, Loader2, Trash2, Upload, XCircle } from "lucide-react";

import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Label } from "@/components/ui/label";
import { NativeSelect } from "@/components/ui/native-select";
import { api, ApiError, documentUrl, uploadDocument } from "@/lib/api";
import type { AdminDocumentRow, Option } from "@/lib/types";

const when = new Intl.DateTimeFormat("en-GB", { dateStyle: "medium" });
const REVIEW_VARIANT = { approved: "success", pending: "warning", rejected: "destructive" } as const;

type Props = { initial: AdminDocumentRow[]; opportunities: Option[] };

export function DocumentsManager({ initial, opportunities }: Props) {
  const [rows, setRows] = useState(initial);
  const [opportunityId, setOpportunityId] = useState("");
  const [message, setMessage] = useState<{ ok: boolean; text: string } | null>(null);
  const [confirmDelete, setConfirmDelete] = useState<number | null>(null);
  const [pending, startTransition] = useTransition();
  const fileRef = useRef<HTMLInputElement>(null);

  function act(work: () => Promise<string>) {
    setMessage(null);
    startTransition(async () => {
      try {
        const text = await work();
        setRows(await api.adminDocumentsFromBrowser());
        setMessage({ ok: true, text });
      } catch (e) {
        setMessage({ ok: false, text: e instanceof ApiError ? e.message : "Something went wrong. Please try again." });
      }
    });
  }

  return (
    <div className="flex flex-col gap-6">
      <Card className="gap-4">
        <CardHeader>
          <CardTitle>Upload an official PDF</CardTitle>
          <CardDescription>
            The text is extracted, split into page-numbered chunks and embedded in one transaction. Only PDFs with
            selectable text, up to 10 MB. The same file cannot be uploaded twice.
          </CardDescription>
        </CardHeader>
        <form
          className="flex flex-col gap-3 sm:flex-row sm:items-end"
          onSubmit={(e) => {
            e.preventDefault();
            const file = fileRef.current?.files?.[0];
            if (!file) {
              setMessage({ ok: false, text: "Choose a PDF file first." });
              return;
            }
            act(async () => {
              const r = await uploadDocument(file, opportunityId ? Number(opportunityId) : null);
              if (fileRef.current) fileRef.current.value = "";
              return `Uploaded ${file.name}: ${r.page_count} page(s), ${r.chunk_count} searchable chunk(s).`;
            });
          }}
        >
          <div className="flex flex-1 flex-col gap-2">
            <Label htmlFor="doc-file">PDF file</Label>
            <input id="doc-file" ref={fileRef} type="file" accept="application/pdf,.pdf" className="text-sm file:mr-3 file:rounded-md file:border file:bg-card file:px-3 file:py-1.5" />
          </div>
          <div className="flex flex-1 flex-col gap-2">
            <Label htmlFor="doc-opportunity">Listing</Label>
            <NativeSelect id="doc-opportunity" value={opportunityId} onChange={(e) => setOpportunityId(e.target.value)}>
              <option value="">Not linked to a listing</option>
              {opportunities.map((o) => (
                <option key={o.value} value={o.value}>{o.label}</option>
              ))}
            </NativeSelect>
          </div>
          <Button type="submit" disabled={pending}>
            {pending ? <Loader2 className="animate-spin" aria-hidden /> : <Upload aria-hidden />} Upload
          </Button>
        </form>
        {message && (
          <p role={message.ok ? "status" : "alert"} className={message.ok ? "text-sm text-success" : "text-sm text-destructive"}>
            {message.text}
          </p>
        )}
      </Card>

      <Card className="relative gap-3 overflow-x-auto">
        <CardHeader>
          <CardTitle>All documents ({rows.length})</CardTitle>
          <CardDescription>Only approved documents are searched by the assistant or downloadable by students.</CardDescription>
        </CardHeader>
        {rows.length === 0 ? (
          <p className="text-sm text-muted-foreground">No documents uploaded yet.</p>
        ) : (
          <table className="w-full text-left text-sm">
            <thead className="text-muted-foreground">
              <tr>
                <th scope="col" className="py-2 font-medium">File</th>
                <th scope="col" className="py-2 font-medium">Listing</th>
                <th scope="col" className="py-2 text-right font-medium">Pages / chunks</th>
                <th scope="col" className="py-2 font-medium">Review</th>
                <th scope="col" className="py-2 font-medium"><span className="sr-only">Actions</span></th>
              </tr>
            </thead>
            <tbody>
              {rows.map((d) => (
                <tr key={d.id} className="border-t align-top">
                  <td className="py-2 pr-3">
                    <a href={documentUrl(d.id)} target="_blank" rel="noopener noreferrer" className="hover:underline">{d.original_filename}</a>
                    <div className="text-xs text-muted-foreground">
                      {(d.file_size_bytes / 1024).toFixed(0)} KB · {d.uploaded_by_name} · {when.format(new Date(d.created_at))}
                    </div>
                  </td>
                  <td className="py-2 pr-3">{d.opportunity_title ?? <span className="text-muted-foreground">None</span>}</td>
                  <td className="py-2 pr-3 text-right tabular-nums">{d.page_count ?? "?"} / {d.chunk_count}</td>
                  <td className="py-2 pr-3"><Badge variant={REVIEW_VARIANT[d.review_status]}>{d.review_status}</Badge></td>
                  <td className="py-2">
                    <div className="flex flex-wrap justify-end gap-1">
                      {d.review_status !== "approved" && (
                        <Button size="sm" variant="outline" disabled={pending} onClick={() => act(async () => {
                          await api.reviewDocument(d.id, "approved");
                          return `${d.original_filename} approved.`;
                        })}>
                          <CheckCircle2 aria-hidden /> Approve
                        </Button>
                      )}
                      {d.review_status !== "rejected" && (
                        <Button size="sm" variant="outline" disabled={pending} onClick={() => act(async () => {
                          await api.reviewDocument(d.id, "rejected");
                          return `${d.original_filename} rejected. The assistant no longer uses it.`;
                        })}>
                          <XCircle aria-hidden /> Reject
                        </Button>
                      )}
                      {confirmDelete === d.id ? (
                        <>
                          <Button size="sm" variant="outline" className="border-destructive text-destructive" disabled={pending} onClick={() => act(async () => {
                            await api.deleteDocument(d.id);
                            setConfirmDelete(null);
                            return `${d.original_filename} and its chunks were permanently deleted.`;
                          })}>
                            Delete permanently
                          </Button>
                          <Button size="sm" variant="ghost" onClick={() => setConfirmDelete(null)}>Cancel</Button>
                        </>
                      ) : (
                        <Button size="sm" variant="ghost" aria-label={`Delete ${d.original_filename}`} onClick={() => setConfirmDelete(d.id)}>
                          <Trash2 aria-hidden />
                        </Button>
                      )}
                    </div>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        )}
      </Card>
    </div>
  );
}
