import { QueryCache, QueryClient, queryOptions, useQueryClient } from "@tanstack/react-query";
import {
  ApiError,
  type RequestDetail,
  type Status,
  getRequest,
  getSession,
  listRequests,
} from "./api";

/** New requests, late suggestions and the work of other reviewers show up without a reload. */
const POLL_INTERVAL = 5_000;

export const sessionQuery = queryOptions({
  queryKey: ["session"],
  queryFn: getSession,
  staleTime: Infinity,
});

export const listQuery = (status: Status) =>
  queryOptions({
    queryKey: ["requests", status],
    queryFn: () => listRequests(status),
    refetchInterval: POLL_INTERVAL,
  });

export const requestQuery = (id: string) =>
  queryOptions({
    queryKey: ["request", id],
    queryFn: () => getRequest(id),
    refetchInterval: POLL_INTERVAL,
  });

/** Shows a changed request at once and refreshes the lists it may have moved between. */
export function useShowChanged(): (request: RequestDetail) => Promise<void> {
  const queryClient = useQueryClient();
  return async (request) => {
    const { queryKey } = requestQuery(request.id);
    // An answer that is still on its way is older and must not replace this one.
    await queryClient.cancelQueries({ queryKey });
    queryClient.setQueryData(queryKey, request);
    void queryClient.invalidateQueries({ queryKey: ["requests"] });
  };
}

const sessionChanges = new BroadcastChannel("approval-inbox-session");

/** Drops everything that was loaded so far. All tabs share the cookie, so all of them do it. */
export function startOver(client: QueryClient): Promise<void> {
  sessionChanges.postMessage(null);
  return client.resetQueries();
}

export function createQueryClient(): QueryClient {
  const client: QueryClient = new QueryClient({
    // "always": a call without a network fails at once, instead of waiting for one in silence.
    defaultOptions: {
      queries: { retry: false, networkMode: "always" },
      mutations: { networkMode: "always" },
    },
    queryCache: new QueryCache({
      onError: (error) => {
        const sessionEnded = error instanceof ApiError && error.status === 401;
        if (sessionEnded) client.setQueryData(sessionQuery.queryKey, null);
      },
    }),
  });
  sessionChanges.addEventListener("message", () => void client.resetQueries());
  return client;
}
