import { useCallback, useEffect, useState } from "react";
import { ApiError } from "../api";
import { boardApi, type Board } from "./api";

export const REFRESH_MS = 5000;

export type BoardState = {
  /** The last Board the server sent; kept while offline so Tickets stay visible. */
  board: Board | null;
  /** When `board` was fetched. */
  updatedAt: Date | null;
  /** The last refresh failed to reach the server (or the server failed). */
  offline: boolean;
  /** No Board cookie for this Market: nothing Claimed here yet. */
  noBoard: boolean;
};

/** Fetch this Market's Board now and every 5 seconds while the page is open. */
export function useBoard(marketId: number): BoardState & { refresh: () => Promise<void> } {
  const [state, setState] = useState<BoardState>({
    board: null,
    updatedAt: null,
    offline: false,
    noBoard: false,
  });

  const refresh = useCallback(async () => {
    try {
      const board = await boardApi.board(marketId);
      setState({ board, updatedAt: new Date(), offline: false, noBoard: false });
    } catch (error) {
      if (error instanceof ApiError && error.status === 401) {
        setState((s) => ({ ...s, noBoard: true, offline: false }));
      } else {
        setState((s) => ({ ...s, offline: true }));
      }
    }
  }, [marketId]);

  useEffect(() => {
    void refresh();
    const timer = window.setInterval(() => void refresh(), REFRESH_MS);
    return () => window.clearInterval(timer);
  }, [refresh]);

  return { ...state, refresh };
}
