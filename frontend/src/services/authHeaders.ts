import { auth } from "./firebase";

export async function getAuthHeaders(
  extra?: Record<string, string>
): Promise<Record<string, string>> {
  const headers: Record<string, string> = { ...(extra || {}) };
  await auth.authStateReady();
  const user = auth.currentUser;
  if (!user) {
    throw new Error("Authentication required. Please sign in again.");
  }
  const token = await user.getIdToken();
  headers["Authorization"] = `Bearer ${token}`;
  return headers;
}
