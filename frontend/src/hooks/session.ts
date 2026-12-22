import { useMutation, useQuery, useQueryClient, type QueryClient } from "@tanstack/react-query";
import { keys } from "@/lib/query-keys";
import { account } from "@/services/account";
import type { SessionInfo } from "@/types/api";

/** When the person changes, everything loaded for the previous one is dropped from memory. */
function dropOtherData(client: QueryClient, next: SessionInfo) {
  const before = client.getQueryData<SessionInfo>(keys.session);
  if (before && before.user?.id !== next.user?.id) client.removeQueries({ predicate: (q) => q.queryKey[0] !== keys.session[0] });
}

export function useSession() {
  const client = useQueryClient();
  return useQuery({
    queryKey: keys.session,
    queryFn: async ({ signal }) => { const next = await account.session(signal); dropOtherData(client, next); return next; },
    // Another tab may have signed out or in as someone else.
    staleTime: 60_000, refetchOnWindowFocus: "always",
    refetchInterval: (query) => (query.state.status === "error" ? 10_000 : false),
  });
}
/** Categories are shared by all users, so only the administrator may change them. */
export const useIsAdmin = () => useSession().data?.user?.is_admin ?? false;

function useAccountAction<T>(mutationFn: (input: T) => Promise<SessionInfo>) {
  const client = useQueryClient();
  return useMutation({
    mutationFn,
    onSuccess: async (next) => {
      await client.cancelQueries();
      dropOtherData(client, next);
      client.setQueryData(keys.session, next);
    },
  });
}
export const useLogin = () => useAccountAction(account.login);
export const useSignup = () => useAccountAction(account.signup);
export const useLogout = () => useAccountAction<void>(account.logout);
