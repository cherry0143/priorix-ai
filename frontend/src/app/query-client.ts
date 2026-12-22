import { MutationCache, QueryCache, QueryClient } from "@tanstack/react-query";
import { keys } from "@/lib/query-keys";
import { ApiError } from "@/services/api-client";

export function createQueryClient(): QueryClient {
  // The sign-in ended: ask the backend who is signed in, which leads to the sign-in page.
  const onError = (error: unknown) => { if (error instanceof ApiError && error.code === "not_signed_in") void client.invalidateQueries({ queryKey: keys.session }); };
  const client = new QueryClient({
    queryCache: new QueryCache({ onError }), mutationCache: new MutationCache({ onError }),
    defaultOptions: {
      queries: {
        staleTime: 30_000,
        gcTime: 10 * 60_000,
        refetchOnWindowFocus: false,
        retry: (failures, error) => failures < 2 && error instanceof ApiError && error.transient,
        retryDelay: (attempt) => Math.min(500 * 2 ** attempt, 4000),
      },
      // Repeating a write could store it twice, so a person decides whether to try again.
      mutations: { retry: false },
    },
  });
  return client;
}
