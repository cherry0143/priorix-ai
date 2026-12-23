import type { Credentials, GmailStatus, RecoveryCodes, Security, SessionInfo, TotpSetup } from "@/types/api";
import { request, V1 } from "./api-client";

export const account = {
  session: (signal?: AbortSignal) => request<SessionInfo>(`${V1}/auth/session`, { signal }),
  login: (body: Credentials) => request<SessionInfo>(`${V1}/auth/login`, { body }),
  enterDemo: () => request<SessionInfo>(`${V1}/demo/enter`, { method: "POST" }),
  signup: (body: Credentials) => request<SessionInfo>(`${V1}/auth/signup`, { body }),
  logout: () => request<SessionInfo>(`${V1}/auth/logout`, { method: "POST" }),
  secondStep: (code: string) => request<SessionInfo>(`${V1}/auth/second-step`, { body: { code } }),
  google: (link: boolean) => request<{ url: string }>(`${V1}/auth/google/start`, { body: { link } }),
  security: (signal?: AbortSignal) => request<Security>(`${V1}/auth/security`, { signal }),
  password: (body: { password: string; current_password: string }) => request<Security>(`${V1}/auth/password`, { body }),
  unlinkGoogle: (current_password: string) => request<Security>(`${V1}/auth/google/unlink`, { body: { current_password } }),
  setupTwoStep: (current_password: string) => request<TotpSetup>(`${V1}/auth/two-step/setup`, { body: { current_password } }),
  enableTwoStep: (code: string) => request<RecoveryCodes>(`${V1}/auth/two-step/enable`, { body: { code } }),
  recoveryCodes: (current_password: string) => request<RecoveryCodes>(`${V1}/auth/two-step/recovery-codes`, { body: { current_password } }),
  disableTwoStep: (current_password: string) => request<Security>(`${V1}/auth/two-step/disable`, { body: { current_password } }),
  revoke: (id: string | null) => request<Security>(`${V1}/auth/sessions/revoke`, { body: { id } }),
};
export const gmail = {
  status: (signal?: AbortSignal) => request<GmailStatus>(`${V1}/gmail`, { signal }),
  connect: () => request<{ url: string }>(`${V1}/gmail/connect`, { method: "POST" }),
  sync: () => request<GmailStatus>(`${V1}/gmail/sync`, { method: "POST" }),
  disconnect: (delete_emails: boolean) => request<GmailStatus>(`${V1}/gmail/disconnect`, { body: { delete_emails } }),
};
