import { AlarmClock, CalendarClock, CalendarX, Infinity as InfinityIcon } from "lucide-react";

import { deadlineState, type DeadlineState } from "@/components/opportunities/format";
import { Badge } from "@/components/ui/badge";
import type { OpportunitySummary } from "@/lib/types";

const VARIANT: Record<DeadlineState["tone"], "destructive" | "warning" | "accent" | "secondary" | "outline"> = {
  expired: "destructive",
  urgent: "warning",
  soon: "accent",
  open: "secondary",
  rolling: "outline",
  none: "outline",
};

export function DeadlineBadge({
  opportunity,
}: {
  opportunity: Pick<OpportunitySummary, "deadline_at" | "is_rolling" | "is_expired" | "days_left">;
}) {
  const state = deadlineState(opportunity);
  const Icon =
    state.tone === "expired" ? CalendarX : state.tone === "urgent" ? AlarmClock : state.tone === "rolling" ? InfinityIcon : CalendarClock;
  return (
    <Badge variant={VARIANT[state.tone]}>
      <Icon aria-hidden /> {state.label}
    </Badge>
  );
}
