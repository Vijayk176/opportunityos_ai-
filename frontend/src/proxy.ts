import { NextResponse, type NextRequest } from "next/server";

/**
 * Optimistic check only: if there is no session cookie at all, send the visitor to /login
 * before rendering. The real check (signature, expiry, role) happens in the API on every request.
 */
export function proxy(request: NextRequest) {
  if (!request.cookies.has("oos_access")) {
    const loginUrl = new URL("/login", request.url);
    loginUrl.searchParams.set("next", request.nextUrl.pathname);
    return NextResponse.redirect(loginUrl);
  }
  return NextResponse.next();
}

export const config = {
  matcher: ["/dashboard/:path*", "/admin/:path*", "/saved/:path*", "/applications/:path*", "/profile/:path*", "/recommendations/:path*", "/notifications/:path*"],
};
