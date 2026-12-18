import "server-only";

import { cookies } from "next/headers";

import { api, ApiError } from "@/lib/api";
import type { User } from "@/lib/types";

/** Must match AUTH_COOKIE_NAME in the backend settings. */
export const AUTH_COOKIE = "oos_access";

/** The incoming request's cookies as a header string, to forward to FastAPI. */
export async function cookieHeader(): Promise<string> {
  const store = await cookies();
  return store
    .getAll()
    .map((c) => `${c.name}=${c.value}`)
    .join("; ");
}

/**
 * Ask the API who is logged in. The API is the single source of truth: it verifies the
 * token signature, expiry and that the account is still active.
 */
export async function getCurrentUser(): Promise<User | null> {
  const store = await cookies();
  if (!store.has(AUTH_COOKIE)) return null;
  try {
    return await api.me(await cookieHeader());
  } catch (error) {
    if (error instanceof ApiError && error.status === 401) return null;
    throw error;
  }
}
