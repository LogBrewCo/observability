import { store } from "./store.js";

export async function createSession(token) {
  const record = await store.refresh(token);
  return { userId: record.session.userId, expiresAt: record.session.expiresAt };
}
