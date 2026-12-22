import { useSyncExternalStore } from "react";
import type { Status } from "./api";
import { STATUS_LABELS } from "./labels";

export interface Route {
  status: Status;
  requestId: string | null;
}

/** The address holds the open list and the open request, so the back button and reload work. */
export function routeTo(status: Status, requestId = ""): string {
  return `#/${status}/${requestId}`;
}

export function parseRoute(hash: string): Route {
  const [, status = "", requestId] = hash.split("/");
  return {
    status: status in STATUS_LABELS ? (status as Status) : "open",
    requestId: requestId || null,
  };
}

function subscribe(onChange: () => void): () => void {
  window.addEventListener("hashchange", onChange);
  return () => {
    window.removeEventListener("hashchange", onChange);
  };
}

export function useRoute(): Route {
  return parseRoute(useSyncExternalStore(subscribe, () => window.location.hash));
}
