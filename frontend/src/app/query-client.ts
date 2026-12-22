import { QueryClient } from "@tanstack/react-query";
import { ApiError } from "@/services/api-client";

export const createQueryClient = () =>
  new QueryClient({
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
