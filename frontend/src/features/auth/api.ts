import { apiFetch } from "@/lib/api";
import type { MeResponse } from "@/lib/api-server";

export type { MeResponse };

export type Credentials = {
  email: string;
  password: string;
};

export function login(credentials: Credentials) {
  return apiFetch<MeResponse>("/api/v1/auth/login/", {
    method: "POST",
    body: credentials,
  });
}

export function signup(body: Credentials & { password_confirm: string }) {
  return apiFetch<MeResponse>("/api/v1/auth/signup/", {
    method: "POST",
    body,
  });
}

export function logout() {
  return apiFetch<void>("/api/v1/auth/logout/", { method: "POST" });
}

export function fetchMe() {
  return apiFetch<MeResponse>("/api/v1/auth/me/");
}
