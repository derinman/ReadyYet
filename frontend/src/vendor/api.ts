import { api } from "../api";

export type Vendor = { id: number; display_name: string };

export const vendorApi = {
  me: () => api<Vendor>("/api/vendor/me"),
  signIn: (login: string, password: string) =>
    api<Vendor>("/api/vendor/sign-in", { method: "POST", body: { login, password } }),
  signOut: () => api<void>("/api/vendor/sign-out", { method: "POST" }),
};
