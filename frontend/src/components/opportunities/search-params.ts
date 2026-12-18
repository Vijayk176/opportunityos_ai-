/** Keys the Discover page understands; anything else in the URL is ignored. */
export const FILTER_KEYS = ["q", "category", "country", "funding", "degree", "sort", "include_expired", "page"] as const;
export type FilterKey = (typeof FILTER_KEYS)[number];
export type DiscoverParams = Partial<Record<FilterKey, string>>;

type RawParams = Record<string, string | string[] | undefined>;

export function parseDiscoverParams(raw: RawParams): DiscoverParams {
  const parsed: DiscoverParams = {};
  for (const key of FILTER_KEYS) {
    const value = raw[key];
    const first = Array.isArray(value) ? value[0] : value;
    if (first && first.trim()) parsed[key] = first.trim();
  }
  return parsed;
}

/** Build a /opportunities URL, keeping current filters and overriding some (e.g. page). */
export function discoverHref(params: DiscoverParams, overrides: DiscoverParams = {}): string {
  const merged = { ...params, ...overrides };
  const query = new URLSearchParams();
  for (const key of FILTER_KEYS) {
    const value = merged[key];
    if (value && !(key === "page" && value === "1")) query.set(key, value);
  }
  const qs = query.toString();
  return qs ? `/opportunities?${qs}` : "/opportunities";
}

export function toApiQuery(params: DiscoverParams): URLSearchParams {
  const query = new URLSearchParams({ page_size: "12" });
  for (const key of FILTER_KEYS) {
    const value = params[key];
    if (value) query.set(key, key === "include_expired" ? "true" : value);
  }
  return query;
}
