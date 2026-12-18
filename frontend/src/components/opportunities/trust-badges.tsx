import { BadgeCheck, CircleHelp, FlaskConical, TriangleAlert } from "lucide-react";

import { formatDate } from "@/components/opportunities/format";
import { Badge } from "@/components/ui/badge";
import type { OpportunitySummary } from "@/lib/types";

/**
 * Honest trust labels. "Verified" appears ONLY when an administrator verified the listing
 * (verification_status = 'verified' in the database), never because data was AI-extracted.
 */
export function TrustBadges({
  opportunity,
  lastVerifiedAt,
}: {
  opportunity: Pick<OpportunitySummary, "verification_status" | "is_sample_data">;
  lastVerifiedAt?: string | null;
}) {
  return (
    <>
      {opportunity.is_sample_data && (
        <Badge variant="outline" title="Fictional listing created for demonstration. Do not apply.">
          <FlaskConical aria-hidden /> Sample data
        </Badge>
      )}
      {opportunity.verification_status === "verified" && (
        <Badge variant="success">
          <BadgeCheck aria-hidden /> Verified{lastVerifiedAt ? ` ${formatDate(lastVerifiedAt)}` : ""}
        </Badge>
      )}
      {opportunity.verification_status === "needs_review" && (
        <Badge variant="warning">
          <TriangleAlert aria-hidden /> Needs review
        </Badge>
      )}
      {opportunity.verification_status === "unverified" && (
        <Badge variant="outline">
          <CircleHelp aria-hidden /> Not verified yet
        </Badge>
      )}
    </>
  );
}
