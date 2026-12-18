import Link from "next/link";
import { Compass } from "lucide-react";

export function Logo() {
  return (
    <Link href="/" className="flex items-center gap-2 font-semibold tracking-tight" aria-label="OpportunityOS AI home">
      <span className="flex size-8 items-center justify-center rounded-lg bg-primary text-primary-foreground">
        <Compass className="size-5" aria-hidden />
      </span>
      <span>
        OpportunityOS <span className="text-accent">AI</span>
      </span>
    </Link>
  );
}
