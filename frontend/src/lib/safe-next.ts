/**
 * Where to go after logging in. Only paths on THIS site are allowed (no open redirect).
 *
 * Rejected: "https://evil.example", "//evil.example" (protocol-relative) and "/\evil.example", because browsers
 * treat a backslash like a slash in URLs, so "/\evil.example" would also leave the site.
 */
export function safeNext(value: string | string[] | undefined, fallback = "/dashboard"): string {
  const path = Array.isArray(value) ? value[0] : value;
  if (!path || !path.startsWith("/") || path.startsWith("//") || path.includes("\\")) return fallback;
  if (/[\u0000-\u001f\u007f]/.test(path)) return fallback; // tabs/newlines are stripped by browsers: "/\t/evil"
  return path;
}
