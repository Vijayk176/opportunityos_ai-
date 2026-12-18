import { STATUS_LABELS, STATUS_VARIANT } from "@/components/applications/status";
import { Badge } from "@/components/ui/badge";
import type { ApplicationStatus } from "@/lib/types";

export function StatusBadge({ status }: { status: ApplicationStatus }) {
  return <Badge variant={STATUS_VARIANT[status]}>{STATUS_LABELS[status]}</Badge>;
}
