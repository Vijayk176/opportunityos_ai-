/**
 * Deadlines are stored as exact instants (timestamptz) plus the provider's time zone name.
 * The form shows the deadline as local time IN THAT ZONE (e.g. 23:59 Berlin time), whatever the admin's own zone is.
 */
function offsetMs(utcMs: number, timeZone: string): number {
  const parts = Object.fromEntries(
    new Intl.DateTimeFormat("en-US", {
      timeZone,
      hourCycle: "h23",
      year: "numeric",
      month: "2-digit",
      day: "2-digit",
      hour: "2-digit",
      minute: "2-digit",
      second: "2-digit",
    })
      .formatToParts(new Date(utcMs))
      .map((p) => [p.type, p.value]),
  );
  const asUtc = Date.UTC(+parts.year, +parts.month - 1, +parts.day, +parts.hour, +parts.minute, +parts.second);
  return asUtc - Math.floor(utcMs / 1000) * 1000;
}

/** "2027-01-30T23:59" in Europe/Berlin -> "2027-01-30T22:59:00.000Z" */
export function zonedLocalToIso(local: string, timeZone: string): string {
  const [date, time] = local.split("T");
  const [y, m, d] = date.split("-").map(Number);
  const [hh, mm] = time.split(":").map(Number);
  const guess = Date.UTC(y, m - 1, d, hh, mm);
  const first = guess - offsetMs(guess, timeZone);
  // second pass handles the hour around a daylight-saving change
  return new Date(guess - offsetMs(first, timeZone)).toISOString();
}

/** Inverse of zonedLocalToIso, for filling the form. */
export function isoToZonedLocal(iso: string, timeZone: string): string {
  const ms = new Date(iso).getTime();
  return new Date(ms + offsetMs(ms, timeZone)).toISOString().slice(0, 16);
}

export function allTimeZones(): string[] {
  return typeof Intl.supportedValuesOf === "function" ? Intl.supportedValuesOf("timeZone") : ["UTC"];
}
