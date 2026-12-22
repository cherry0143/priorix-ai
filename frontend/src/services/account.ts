import type { Credentials, SessionInfo } from "@/types/api";
import { request, V1 } from "./api-client";

export const account = {
  session: (signal?: AbortSignal) => request<SessionInfo>(`${V1}/auth/session`, { signal }),
  login: (body: Credentials) => request<SessionInfo>(`${V1}/auth/login`, { body }),
  signup: (body: Credentials) => request<SessionInfo>(`${V1}/auth/signup`, { body }),
  logout: () => request<SessionInfo>(`${V1}/auth/logout`, { method: "POST" }),
};
