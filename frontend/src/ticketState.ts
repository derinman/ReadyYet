import type { TicketState } from "./vendor/api";

/** What each Ticket state is called on screen, for the Board and the Vendor screen alike. */
export const TICKET_STATE_LABEL: Record<TicketState, string> = {
  waiting: "製作中",
  ready: "可取餐",
  collected: "已取餐",
  cancelled: "已取消",
};
