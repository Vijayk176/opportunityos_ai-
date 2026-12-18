"use client";

import { useState } from "react";
import { useRouter } from "next/navigation";
import { useForm } from "react-hook-form";
import { zodResolver } from "@hookform/resolvers/zod";
import { z } from "zod";
import { AlertCircle, CheckCircle2, Loader2 } from "lucide-react";

import { Button } from "@/components/ui/button";
import { Card, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { NativeSelect } from "@/components/ui/native-select";
import { api, ApiError } from "@/lib/api";
import type { Profile, ProfileInput, ProfileOptions } from "@/lib/types";

/** Same limits as backend/app/schemas/profile.py (the API checks everything again). */
const schema = z
  .object({
    degree_level_code: z.string(),
    academic_field_slug: z.string(),
    institution_name: z.string().max(200),
    cgpa: z.string().regex(/^$|^\d{1,2}(\.\d{1,2})?$/, "Use a number like 3.40"),
    cgpa_scale: z.enum(["4.00", "5.00", "10.00"]),
    graduation_year: z.string().regex(/^$|^(19[9]\d|20\d\d|2100)$/, "Use a year like 2027"),
    nationality_code: z.string(),
    residence_country_code: z.string(),
    interests_text: z.string().max(2000),
    preferred_countries: z.array(z.string()).max(15, "Choose up to 15 countries"),
    preferred_categories: z.array(z.string()),
    funding_preference: z.enum(["any", "fully_funded", "partially_funded"]),
  })
  .refine((v) => v.cgpa === "" || Number(v.cgpa) <= Number(v.cgpa_scale), {
    message: "CGPA cannot be higher than the scale",
    path: ["cgpa"],
  });

type Values = z.infer<typeof schema>;

function toValues(p: Profile): Values {
  return {
    degree_level_code: p.degree_level_code ?? "",
    academic_field_slug: p.academic_field_slug ?? "",
    institution_name: p.institution_name ?? "",
    cgpa: p.cgpa ?? "",
    cgpa_scale: p.cgpa_scale,
    graduation_year: p.graduation_year ? String(p.graduation_year) : "",
    nationality_code: p.nationality_code ?? "",
    residence_country_code: p.residence_country_code ?? "",
    interests_text: p.interests_text ?? "",
    preferred_countries: p.preferred_countries,
    preferred_categories: p.preferred_categories,
    funding_preference: p.funding_preference,
  };
}

function toInput(v: Values): ProfileInput {
  const orNull = (s: string) => (s.trim() === "" ? null : s.trim());
  return {
    degree_level_code: orNull(v.degree_level_code),
    academic_field_slug: orNull(v.academic_field_slug),
    institution_name: orNull(v.institution_name),
    cgpa: orNull(v.cgpa),
    cgpa_scale: v.cgpa_scale,
    graduation_year: v.graduation_year ? Number(v.graduation_year) : null,
    nationality_code: orNull(v.nationality_code),
    residence_country_code: orNull(v.residence_country_code),
    interests_text: orNull(v.interests_text),
    preferred_countries: v.preferred_countries,
    preferred_categories: v.preferred_categories,
    funding_preference: v.funding_preference,
  };
}

function FieldError({ id, message }: { id: string; message?: string }) {
  return message ? (
    <p id={`${id}-error`} className="text-sm text-destructive">
      {message}
    </p>
  ) : null;
}

export function ProfileForm({ profile, options }: { profile: Profile; options: ProfileOptions }) {
  const router = useRouter();
  const [serverError, setServerError] = useState<string | null>(null);
  const [savedAt, setSavedAt] = useState<string | null>(null);
  const {
    register,
    handleSubmit,
    reset,
    formState: { errors, isSubmitting, isDirty },
  } = useForm<Values>({ resolver: zodResolver(schema), defaultValues: toValues(profile) });

  async function onSubmit(values: Values) {
    setServerError(null);
    setSavedAt(null);
    try {
      const saved = await api.updateProfile(toInput(values));
      reset(toValues(saved));
      setSavedAt(new Date().toLocaleTimeString("en-GB", { hour: "2-digit", minute: "2-digit" }));
      router.refresh(); // completeness bar + eligibility panels use the new data
    } catch (error) {
      setServerError(error instanceof ApiError ? error.message : "Could not save your profile.");
    }
  }

  const describedBy = (name: keyof Values) => (errors[name] ? `${name}-error` : undefined);

  return (
    <form onSubmit={handleSubmit(onSubmit)} noValidate className="flex flex-col gap-6">
      <Card className="gap-4">
        <CardHeader>
          <CardTitle>Studies</CardTitle>
          <CardDescription>Used to check degree, field and CGPA requirements.</CardDescription>
        </CardHeader>
        <div className="grid gap-4 sm:grid-cols-2">
          <div className="flex flex-col gap-2">
            <Label htmlFor="degree_level_code">Current degree level</Label>
            <NativeSelect id="degree_level_code" {...register("degree_level_code")}>
              <option value="">Not set</option>
              {options.degree_levels.map((o) => (
                <option key={o.value} value={o.value}>{o.label}</option>
              ))}
            </NativeSelect>
          </div>
          <div className="flex flex-col gap-2">
            <Label htmlFor="academic_field_slug">Field of study</Label>
            <NativeSelect id="academic_field_slug" {...register("academic_field_slug")}>
              <option value="">Not set</option>
              {options.fields.map((o) => (
                <option key={o.value} value={o.value}>{o.label}</option>
              ))}
            </NativeSelect>
          </div>
          <div className="flex flex-col gap-2 sm:col-span-2">
            <Label htmlFor="institution_name">University / institution</Label>
            <Input id="institution_name" maxLength={200} {...register("institution_name")} />
          </div>
          <div className="flex flex-col gap-2">
            <Label htmlFor="cgpa">CGPA</Label>
            <div className="flex gap-2">
              <Input
                id="cgpa"
                inputMode="decimal"
                placeholder="e.g. 3.40"
                aria-invalid={Boolean(errors.cgpa)}
                aria-describedby={describedBy("cgpa")}
                {...register("cgpa")}
              />
              <Label htmlFor="cgpa_scale" className="sr-only">CGPA scale</Label>
              <NativeSelect id="cgpa_scale" className="w-28" {...register("cgpa_scale")}>
                <option value="4.00">/ 4.00</option>
                <option value="5.00">/ 5.00</option>
                <option value="10.00">/ 10.00</option>
              </NativeSelect>
            </div>
            <FieldError id="cgpa" message={errors.cgpa?.message} />
          </div>
          <div className="flex flex-col gap-2">
            <Label htmlFor="graduation_year">Expected graduation year</Label>
            <Input
              id="graduation_year"
              inputMode="numeric"
              placeholder="e.g. 2028"
              aria-invalid={Boolean(errors.graduation_year)}
              aria-describedby={describedBy("graduation_year")}
              {...register("graduation_year")}
            />
            <FieldError id="graduation_year" message={errors.graduation_year?.message} />
          </div>
        </div>
      </Card>

      <Card className="gap-4">
        <CardHeader>
          <CardTitle>Citizenship and residence</CardTitle>
          <CardDescription>Many scholarships are limited to certain countries.</CardDescription>
        </CardHeader>
        <div className="grid gap-4 sm:grid-cols-2">
          <div className="flex flex-col gap-2">
            <Label htmlFor="nationality_code">Nationality</Label>
            <NativeSelect id="nationality_code" {...register("nationality_code")}>
              <option value="">Not set</option>
              {options.countries.map((o) => (
                <option key={o.value} value={o.value}>{o.label}</option>
              ))}
            </NativeSelect>
          </div>
          <div className="flex flex-col gap-2">
            <Label htmlFor="residence_country_code">Country of residence</Label>
            <NativeSelect id="residence_country_code" {...register("residence_country_code")}>
              <option value="">Not set</option>
              {options.countries.map((o) => (
                <option key={o.value} value={o.value}>{o.label}</option>
              ))}
            </NativeSelect>
          </div>
        </div>
      </Card>

      <Card className="gap-4">
        <CardHeader>
          <CardTitle>Interests and preferences</CardTitle>
          <CardDescription>Used for recommendations. Preferences never make you ineligible.</CardDescription>
        </CardHeader>
        <div className="flex flex-col gap-2">
          <Label htmlFor="interests_text">What do you want to work on or study?</Label>
          <textarea
            id="interests_text"
            rows={3}
            maxLength={2000}
            placeholder="e.g. Machine learning, databases, funded master's programs in Europe"
            className="w-full rounded-md border border-input bg-card px-3 py-2 text-sm shadow-xs focus-visible:outline-none focus-visible:ring-[3px] focus-visible:ring-ring/50"
            {...register("interests_text")}
          />
        </div>
        <fieldset className="flex flex-col gap-2">
          <legend className="mb-2 text-sm font-medium">Opportunity types</legend>
          <div className="flex flex-wrap gap-x-5 gap-y-2">
            {options.categories.map((o) => (
              <label key={o.value} className="flex cursor-pointer items-center gap-2 text-sm">
                <input type="checkbox" value={o.value} className="size-4 accent-[var(--accent)]" {...register("preferred_categories")} />
                {o.label}
              </label>
            ))}
          </div>
        </fieldset>
        <fieldset className="flex flex-col gap-2">
          <legend className="mb-2 text-sm font-medium">Countries you would like to go to</legend>
          <div className="grid max-h-48 grid-cols-2 gap-x-4 gap-y-1.5 overflow-y-auto rounded-md border p-3 sm:grid-cols-3">
            {options.countries.map((o) => (
              <label key={o.value} className="flex cursor-pointer items-center gap-2 text-sm">
                <input type="checkbox" value={o.value} className="size-4 accent-[var(--accent)]" {...register("preferred_countries")} />
                {o.label}
              </label>
            ))}
          </div>
          <FieldError id="preferred_countries" message={errors.preferred_countries?.message} />
        </fieldset>
        <div className="flex flex-col gap-2 sm:max-w-64">
          <Label htmlFor="funding_preference">Funding preference</Label>
          <NativeSelect id="funding_preference" {...register("funding_preference")}>
            <option value="any">Any funding</option>
            <option value="fully_funded">Fully funded only</option>
            <option value="partially_funded">Partially funded or better</option>
          </NativeSelect>
        </div>
      </Card>

      <div className="sticky bottom-0 flex flex-wrap items-center gap-3 border-t bg-background/90 py-3 backdrop-blur">
        <Button type="submit" disabled={isSubmitting}>
          {isSubmitting && <Loader2 className="animate-spin" aria-hidden />}
          Save profile
        </Button>
        {savedAt && !isDirty && (
          <span role="status" className="flex items-center gap-1.5 text-sm text-success">
            <CheckCircle2 className="size-4" aria-hidden /> Saved at {savedAt}
          </span>
        )}
        {isDirty && <span className="text-sm text-muted-foreground">You have unsaved changes.</span>}
        {serverError && (
          <p role="alert" className="flex items-center gap-2 text-sm text-destructive">
            <AlertCircle className="size-4 shrink-0" aria-hidden /> {serverError}
          </p>
        )}
      </div>
    </form>
  );
}
