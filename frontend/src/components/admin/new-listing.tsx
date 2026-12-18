"use client";

import { useRouter } from "next/navigation";

import { ListingForm } from "@/components/admin/listing-form";
import { api } from "@/lib/api";
import type { AdminReference } from "@/lib/types";

export function NewListing({ reference }: { reference: AdminReference }) {
  const router = useRouter();
  return (
    <ListingForm
      reference={reference}
      listing={null}
      save={(input) => api.createOpportunity(input)}
      onSaved={(saved) => router.push(`/admin/opportunities/${saved.id}`)}
    />
  );
}
