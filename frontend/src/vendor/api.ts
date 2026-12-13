import { api } from "../api";

export type Vendor = { id: number; display_name: string };

export const vendorApi = {
  me: () => api<Vendor>("/api/vendor/me"),
  signIn: (login: string, password: string) =>
    api<Vendor>("/api/vendor/sign-in", { method: "POST", body: { login, password } }),
  signOut: () => api<void>("/api/vendor/sign-out", { method: "POST" }),
};

export type TicketState = "waiting" | "ready" | "collected" | "cancelled";

export type Ticket = {
  id: number;
  number: number;
  state: TicketState;
  claimed: boolean;
  created_at: string;
};

/** Only the issue response carries the Claim URL: a path, `/claim/<code>`. */
export type IssuedTicket = Ticket & { claim_url: string };

export const ticketsApi = {
  issue: () => api<IssuedTicket>("/api/vendor/tickets", { method: "POST" }),
  list: (state?: "waiting" | "ready") =>
    api<Ticket[]>(state ? `/api/vendor/tickets?state=${state}` : "/api/vendor/tickets"),
};
