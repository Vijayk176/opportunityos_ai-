"use client";

import { useState } from "react";
import { useFieldArray, useForm, useWatch } from "react-hook-form";
import { zodResolver } from "@hookform/resolvers/zod";
import { z } from "zod";
import { AlertCircle, Loader2, Plus, Save, Trash2 } from "lucide-react";

import { RULE_TYPE_LABELS } from "@/components/admin/labels";
import { allTimeZones, isoToZonedLocal, zonedLocalToIso } from "@/components/admin/timezone";
import { Button } from "@/components/ui/button";
import { Card, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { NativeSelect } from "@/components/ui/native-select";
import { ApiError } from "@/lib/api";
import type { AdminOpportunityDetail, AdminReference, ConflictDetail, OpportunityInput, RuleType } from "@/lib/types";

const textarea =
  "w-full rounded-md border border-input bg-card px-3 py-2 text-sm shadow-xs focus-visible:outline-none focus-visible:ring-[3px] focus-visible:ring-ring/50";

const ruleSchema = z
  .object({
    rule_type: z.enum(["min_cgpa", "nationality", "residency", "max_age", "language", "work_experience", "other"]),
    country_operator: z.enum(["in", "not_in"]),
    value_numeric: z.string().regex(/^$|^\d{1,4}(\.\d{1,2})?$/, "Use a number like 3.00"),
    value_scale: z.string().regex(/^$|^\d{1,3}(\.\d{1,2})?$/, "Use a number like 4.00"),
    value_text: z.string().max(200),
    is_mandatory: z.boolean(),
    description: z.string().trim().min(5, "Describe the rule as the provider states it (at least 5 characters)").max(500),
    countries: z.array(z.string()),
  })
  .superRefine((r, ctx) => {
    if (r.rule_type === "min_cgpa") {
      if (!r.value_numeric) ctx.addIssue({ code: "custom", path: ["value_numeric"], message: "Required" });
      if (!r.value_scale) ctx.addIssue({ code: "custom", path: ["value_scale"], message: "Required" });
      if (r.value_numeric && r.value_scale && Number(r.value_numeric) > Number(r.value_scale))
        ctx.addIssue({ code: "custom", path: ["value_numeric"], message: "Cannot be higher than the scale" });
    }
    if (r.rule_type === "max_age" && !r.value_numeric)
      ctx.addIssue({ code: "custom", path: ["value_numeric"], message: "Required" });
    if ((r.rule_type === "nationality" || r.rule_type === "residency") && r.countries.length === 0)
      ctx.addIssue({ code: "custom", path: ["countries"], message: "Choose at least one country" });
  });

/** Same limits as backend/app/schemas/admin_opportunity.py; the API checks everything again. */
const schema = z
  .object({
    title: z.string().trim().min(5, "At least 5 characters").max(250),
    summary: z.string().max(500),
    description: z.string().trim().min(20, "At least 20 characters").max(20000),
    category_slug: z.string().min(1, "Choose a category"),
    organization_id: z.string().min(1, "Choose an organization"),
    country_code: z.string(),
    location_text: z.string().max(200),
    is_remote: z.boolean(),
    funding_type: z.enum(["fully_funded", "partially_funded", "unfunded", "unknown"]),
    benefits_text: z.string().max(5000),
    deadline_local: z.string(),
    deadline_timezone: z.string(),
    is_rolling: z.boolean(),
    application_url: z.string().trim().regex(/^https?:\/\/\S+$/, "Must start with http:// or https://"),
    degree_levels: z.array(z.string()),
    field_slugs: z.array(z.string()),
    rules: z.array(ruleSchema).max(20),
  })
  .refine((v) => !(v.is_rolling && v.deadline_local), {
    message: "A rolling opportunity has no fixed deadline. Clear the deadline or untick rolling.",
    path: ["deadline_local"],
  })
  .refine((v) => !v.deadline_local || v.deadline_timezone, {
    message: "Choose the time zone the provider uses for the deadline",
    path: ["deadline_timezone"],
  });

type Values = z.infer<typeof schema>;

const EMPTY_RULE: Values["rules"][number] = {
  rule_type: "min_cgpa",
  country_operator: "in",
  value_numeric: "",
  value_scale: "4.00",
  value_text: "",
  is_mandatory: true,
  description: "",
  countries: [],
};

function toValues(o: AdminOpportunityDetail | null): Values {
  if (!o) {
    return {
      title: "", summary: "", description: "", category_slug: "", organization_id: "", country_code: "",
      location_text: "", is_remote: false, funding_type: "unknown", benefits_text: "", deadline_local: "",
      deadline_timezone: "Asia/Karachi", is_rolling: false, application_url: "", degree_levels: [], field_slugs: [],
      rules: [],
    };
  }
  const tz = o.deadline_timezone ?? "UTC";
  return {
    title: o.title,
    summary: o.summary ?? "",
    description: o.description,
    category_slug: o.category_slug,
    organization_id: String(o.organization_id),
    country_code: o.country_code ?? "",
    location_text: o.location_text ?? "",
    is_remote: o.is_remote,
    funding_type: o.funding_type,
    benefits_text: o.benefits_text ?? "",
    deadline_local: o.deadline_at ? isoToZonedLocal(o.deadline_at, tz) : "",
    deadline_timezone: o.deadline_timezone ?? (o.deadline_at ? "UTC" : "Asia/Karachi"),
    is_rolling: o.is_rolling,
    application_url: o.application_url,
    degree_levels: o.degree_levels,
    field_slugs: o.field_slugs,
    rules: o.rules.map((r) => ({
      rule_type: r.rule_type,
      country_operator: r.operator === "not_in" ? "not_in" : "in",
      value_numeric: r.value_numeric ?? "",
      value_scale: r.value_scale ?? "",
      value_text: r.value_text ?? "",
      is_mandatory: r.is_mandatory,
      description: r.description,
      countries: r.countries,
    })),
  };
}

const OPERATOR: Record<RuleType, "gte" | "lte" | "text" | null> = {
  min_cgpa: "gte", max_age: "lte", nationality: null, residency: null, language: "text", work_experience: "text",
  other: "text",
};

function toInput(v: Values): OpportunityInput {
  const orNull = (s: string) => (s.trim() === "" ? null : s.trim());
  return {
    title: v.title.trim(),
    summary: orNull(v.summary),
    description: v.description.trim(),
    category_slug: v.category_slug,
    organization_id: Number(v.organization_id),
    country_code: orNull(v.country_code),
    location_text: orNull(v.location_text),
    is_remote: v.is_remote,
    funding_type: v.funding_type,
    benefits_text: orNull(v.benefits_text),
    deadline_at: v.deadline_local ? zonedLocalToIso(v.deadline_local, v.deadline_timezone) : null,
    deadline_timezone: v.deadline_local ? v.deadline_timezone : null,
    is_rolling: v.is_rolling,
    application_url: v.application_url.trim(),
    degree_levels: v.degree_levels,
    field_slugs: v.field_slugs,
    rules: v.rules.map((r) => {
      const isCountry = r.rule_type === "nationality" || r.rule_type === "residency";
      const usesNumber = r.rule_type === "min_cgpa" || r.rule_type === "max_age";
      return {
        rule_type: r.rule_type,
        operator: OPERATOR[r.rule_type] ?? r.country_operator,
        value_numeric: usesNumber ? orNull(r.value_numeric) : null,
        value_scale: r.rule_type === "min_cgpa" ? orNull(r.value_scale) : null,
        value_text: !isCountry && !usesNumber ? orNull(r.value_text) : null,
        is_mandatory: r.is_mandatory,
        description: r.description.trim(),
        countries: isCountry ? r.countries : [],
      };
    }),
  };
}

function FieldError({ message }: { message?: string }) {
  return message ? <p className="text-sm text-destructive">{message}</p> : null;
}

type Props = {
  reference: AdminReference;
  listing: AdminOpportunityDetail | null;
  /** Saves and returns the stored listing (create or versioned update). */
  save: (input: OpportunityInput) => Promise<AdminOpportunityDetail>;
  onSaved: (saved: AdminOpportunityDetail) => void;
  onConflict?: (detail: ConflictDetail) => void;
};

export function ListingForm({ reference, listing, save, onSaved, onConflict }: Props) {
  const [serverError, setServerError] = useState<string | null>(null);
  const [savedAt, setSavedAt] = useState<string | null>(null);
  const timeZones = allTimeZones();
  const {
    register,
    control,
    handleSubmit,
    reset,
    formState: { errors, isSubmitting, isDirty },
  } = useForm<Values>({ resolver: zodResolver(schema), defaultValues: toValues(listing) });
  const rules = useFieldArray({ control, name: "rules" });

  async function onSubmit(values: Values) {
    setServerError(null);
    setSavedAt(null);
    try {
      const saved = await save(toInput(values));
      reset(toValues(saved));
      setSavedAt(new Date().toLocaleTimeString());
      onSaved(saved);
    } catch (e) {
      if (e instanceof ApiError && e.status === 409 && e.detail && onConflict) {
        onConflict(e.detail as unknown as ConflictDetail);
        return;
      }
      setServerError(e instanceof ApiError ? e.message : "Something went wrong. Please try again.");
    }
  }

  const isRolling = useWatch({ control, name: "is_rolling" });
  const watchedRules = useWatch({ control, name: "rules" });

  return (
    <form onSubmit={handleSubmit(onSubmit)} noValidate className="flex flex-col gap-6" aria-label="Listing details">
      <Card className="gap-4">
        <CardHeader>
          <CardTitle>Basic information</CardTitle>
          <CardDescription>Copy facts from the official source. Do not guess missing details.</CardDescription>
        </CardHeader>
        <div className="flex flex-col gap-2">
          <Label htmlFor="title">Title</Label>
          <Input id="title" {...register("title")} aria-invalid={Boolean(errors.title)} />
          <FieldError message={errors.title?.message} />
        </div>
        <div className="flex flex-col gap-2">
          <Label htmlFor="summary">Summary (one sentence, shown on cards)</Label>
          <Input id="summary" maxLength={500} {...register("summary")} />
          <FieldError message={errors.summary?.message} />
        </div>
        <div className="flex flex-col gap-2">
          <Label htmlFor="description">Description</Label>
          <textarea id="description" rows={6} className={textarea} {...register("description")} aria-invalid={Boolean(errors.description)} />
          <FieldError message={errors.description?.message} />
        </div>
        <div className="flex flex-col gap-2">
          <Label htmlFor="benefits_text">Benefits</Label>
          <textarea id="benefits_text" rows={2} className={textarea} {...register("benefits_text")} />
        </div>
        <div className="grid gap-4 sm:grid-cols-2">
          <div className="flex flex-col gap-2">
            <Label htmlFor="category_slug">Category</Label>
            <NativeSelect id="category_slug" {...register("category_slug")} aria-invalid={Boolean(errors.category_slug)}>
              <option value="">Choose...</option>
              {reference.categories.map((c) => (
                <option key={c.value} value={c.value}>{c.label}</option>
              ))}
            </NativeSelect>
            <FieldError message={errors.category_slug?.message} />
          </div>
          <div className="flex flex-col gap-2">
            <Label htmlFor="organization_id">Organization</Label>
            <NativeSelect id="organization_id" {...register("organization_id")} aria-invalid={Boolean(errors.organization_id)}>
              <option value="">Choose...</option>
              {reference.organizations.map((o) => (
                <option key={o.value} value={o.value}>{o.label}</option>
              ))}
            </NativeSelect>
            <FieldError message={errors.organization_id?.message} />
          </div>
          <div className="flex flex-col gap-2">
            <Label htmlFor="funding_type">Funding</Label>
            <NativeSelect id="funding_type" {...register("funding_type")}>
              <option value="fully_funded">Fully funded</option>
              <option value="partially_funded">Partially funded</option>
              <option value="unfunded">Unfunded</option>
              <option value="unknown">Not stated</option>
            </NativeSelect>
          </div>
          <div className="flex flex-col gap-2">
            <Label htmlFor="application_url">Official application link</Label>
            <Input id="application_url" type="url" {...register("application_url")} aria-invalid={Boolean(errors.application_url)} />
            <FieldError message={errors.application_url?.message} />
          </div>
        </div>
      </Card>

      <Card className="gap-4">
        <CardHeader>
          <CardTitle>Location and deadline</CardTitle>
        </CardHeader>
        <div className="grid gap-4 sm:grid-cols-2">
          <div className="flex flex-col gap-2">
            <Label htmlFor="country_code">Country</Label>
            <NativeSelect id="country_code" {...register("country_code")}>
              <option value="">Not specific to one country</option>
              {reference.countries.map((c) => (
                <option key={c.value} value={c.value}>{c.label}</option>
              ))}
            </NativeSelect>
          </div>
          <div className="flex flex-col gap-2">
            <Label htmlFor="location_text">Location text</Label>
            <Input id="location_text" placeholder="e.g. Berlin, Germany" {...register("location_text")} />
          </div>
          <label className="flex items-center gap-2 text-sm">
            <input type="checkbox" className="size-4 accent-[var(--accent)]" {...register("is_remote")} /> Remote
          </label>
          <label className="flex items-center gap-2 text-sm">
            <input type="checkbox" className="size-4 accent-[var(--accent)]" {...register("is_rolling")} /> Rolling
            deadline (applications reviewed as they arrive)
          </label>
          <div className="flex flex-col gap-2">
            <Label htmlFor="deadline_local">Deadline (local time of the provider)</Label>
            <Input id="deadline_local" type="datetime-local" disabled={isRolling} {...register("deadline_local")} aria-invalid={Boolean(errors.deadline_local)} />
            <FieldError message={errors.deadline_local?.message} />
          </div>
          <div className="flex flex-col gap-2">
            <Label htmlFor="deadline_timezone">Deadline time zone</Label>
            <NativeSelect id="deadline_timezone" disabled={isRolling} {...register("deadline_timezone")}>
              {timeZones.map((tz) => (
                <option key={tz} value={tz}>{tz}</option>
              ))}
            </NativeSelect>
            <FieldError message={errors.deadline_timezone?.message} />
          </div>
        </div>
      </Card>

      <Card className="gap-4">
        <CardHeader>
          <CardTitle>Who it is for</CardTitle>
          <CardDescription>Used by the eligibility checker and by recommendations.</CardDescription>
        </CardHeader>
        <fieldset className="flex flex-col gap-2">
          <legend className="mb-2 text-sm font-medium">Degree levels</legend>
          <div className="flex flex-wrap gap-x-5 gap-y-2">
            {reference.degree_levels.map((d) => (
              <label key={d.value} className="flex items-center gap-2 text-sm">
                <input type="checkbox" value={d.value} className="size-4 accent-[var(--accent)]" {...register("degree_levels")} />
                {d.label}
              </label>
            ))}
          </div>
        </fieldset>
        <fieldset className="flex flex-col gap-2">
          <legend className="mb-2 text-sm font-medium">Fields of study</legend>
          <div className="grid gap-x-5 gap-y-2 sm:grid-cols-3">
            {reference.fields.map((f) => (
              <label key={f.value} className="flex items-center gap-2 text-sm">
                <input type="checkbox" value={f.value} className="size-4 accent-[var(--accent)]" {...register("field_slugs")} />
                {f.label}
              </label>
            ))}
          </div>
        </fieldset>
      </Card>

      <Card className="gap-4">
        <CardHeader>
          <CardTitle>Eligibility rules</CardTitle>
          <CardDescription>
            Structured rules let the checker say satisfied / not satisfied / unknown. Write each description in the
            provider&apos;s words.
          </CardDescription>
        </CardHeader>
        {rules.fields.length === 0 && <p className="text-sm text-muted-foreground">No structured rules yet.</p>}
        <ol className="flex flex-col gap-3">
          {rules.fields.map((field, i) => {
            const type = watchedRules?.[i]?.rule_type ?? field.rule_type;
            const e = errors.rules?.[i];
            const isCountry = type === "nationality" || type === "residency";
            return (
              <li key={field.id} className="flex flex-col gap-3 rounded-lg border p-3" data-testid="rule-row">
                <div className="flex flex-wrap items-end gap-3">
                  <div className="flex min-w-48 flex-col gap-1">
                    <Label htmlFor={`rules.${i}.rule_type`}>Rule {i + 1} type</Label>
                    <NativeSelect id={`rules.${i}.rule_type`} {...register(`rules.${i}.rule_type`)}>
                      {Object.entries(RULE_TYPE_LABELS).map(([value, label]) => (
                        <option key={value} value={value}>{label}</option>
                      ))}
                    </NativeSelect>
                  </div>
                  {type === "min_cgpa" && (
                    <>
                      <div className="flex w-28 flex-col gap-1">
                        <Label htmlFor={`rules.${i}.value_numeric`}>Minimum</Label>
                        <Input id={`rules.${i}.value_numeric`} inputMode="decimal" {...register(`rules.${i}.value_numeric`)} />
                      </div>
                      <div className="flex w-28 flex-col gap-1">
                        <Label htmlFor={`rules.${i}.value_scale`}>Out of</Label>
                        <Input id={`rules.${i}.value_scale`} inputMode="decimal" {...register(`rules.${i}.value_scale`)} />
                      </div>
                    </>
                  )}
                  {type === "max_age" && (
                    <div className="flex w-28 flex-col gap-1">
                      <Label htmlFor={`rules.${i}.value_numeric`}>Max age</Label>
                      <Input id={`rules.${i}.value_numeric`} inputMode="numeric" {...register(`rules.${i}.value_numeric`)} />
                    </div>
                  )}
                  {isCountry && (
                    <div className="flex w-44 flex-col gap-1">
                      <Label htmlFor={`rules.${i}.country_operator`}>Condition</Label>
                      <NativeSelect id={`rules.${i}.country_operator`} {...register(`rules.${i}.country_operator`)}>
                        <option value="in">Only these countries</option>
                        <option value="not_in">All except these</option>
                      </NativeSelect>
                    </div>
                  )}
                  {!isCountry && type !== "min_cgpa" && type !== "max_age" && (
                    <div className="flex min-w-48 flex-1 flex-col gap-1">
                      <Label htmlFor={`rules.${i}.value_text`}>Value</Label>
                      <Input id={`rules.${i}.value_text`} placeholder="e.g. IELTS 6.5" {...register(`rules.${i}.value_text`)} />
                    </div>
                  )}
                  <label className="flex items-center gap-2 pb-2 text-sm">
                    <input type="checkbox" className="size-4 accent-[var(--accent)]" {...register(`rules.${i}.is_mandatory`)} /> Required
                  </label>
                  <Button type="button" variant="ghost" size="sm" onClick={() => rules.remove(i)} aria-label={`Remove rule ${i + 1}`}>
                    <Trash2 aria-hidden />
                  </Button>
                </div>
                {isCountry && (
                  <div className="flex flex-col gap-1">
                    <Label htmlFor={`rules.${i}.countries`}>Countries (hold Ctrl to choose several)</Label>
                    <select
                      id={`rules.${i}.countries`}
                      multiple
                      size={6}
                      className={textarea}
                      {...register(`rules.${i}.countries`)}
                    >
                      {reference.countries.map((c) => (
                        <option key={c.value} value={c.value}>{c.label}</option>
                      ))}
                    </select>
                  </div>
                )}
                <div className="flex flex-col gap-1">
                  <Label htmlFor={`rules.${i}.description`}>Description</Label>
                  <Input id={`rules.${i}.description`} {...register(`rules.${i}.description`)} />
                </div>
                <FieldError
                  message={e?.description?.message ?? e?.value_numeric?.message ?? e?.value_scale?.message ?? e?.countries?.message}
                />
              </li>
            );
          })}
        </ol>
        <Button type="button" variant="outline" size="sm" className="self-start" onClick={() => rules.append(EMPTY_RULE)}>
          <Plus aria-hidden /> Add rule
        </Button>
      </Card>

      {serverError && (
        <p role="alert" className="flex items-start gap-2 rounded-lg border border-destructive/40 bg-destructive/10 p-3 text-sm">
          <AlertCircle className="mt-0.5 size-4 shrink-0" aria-hidden /> {serverError}
        </p>
      )}
      <div className="sticky bottom-0 flex items-center gap-3 border-t bg-background/95 py-3 backdrop-blur">
        <Button type="submit" disabled={isSubmitting}>
          {isSubmitting ? <Loader2 className="animate-spin" aria-hidden /> : <Save aria-hidden />}
          {listing ? "Save changes" : "Create draft"}
        </Button>
        {listing && isDirty && <span className="text-sm text-muted-foreground">You have unsaved changes.</span>}
        {savedAt && !isDirty && <span role="status" className="text-sm text-success">Saved at {savedAt}.</span>}
      </div>
    </form>
  );
}
