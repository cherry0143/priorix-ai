import { useMutation, useQuery, useQueryClient, type QueryClient } from "@tanstack/react-query";
import { keys } from "@/lib/query-keys";
import { account } from "@/services/account";
import type { Security, SessionInfo } from "@/types/api";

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

/** `welcome` may show that the person is in before the page changes. */
function useAccountAction<T>(mutationFn: (input: T) => Promise<SessionInfo>, welcome?: () => Promise<void>) {
  const client = useQueryClient();
  return useMutation({
    mutationFn,
    onSuccess: async (next) => {
      if (next.user) await welcome?.();
      await client.cancelQueries();
      dropOtherData(client, next);
      client.setQueryData(keys.session, next);
    },
  });
}
export const useLogin = (welcome?: () => Promise<void>) => useAccountAction(account.login, welcome);
export const useEnterDemo = (welcome?: () => Promise<void>) => useAccountAction<void>(account.enterDemo, welcome);
export const useSignup = (welcome?: () => Promise<void>) => useAccountAction(account.signup, welcome);
export const useLogout = () => useAccountAction<void>(account.logout);
export const useSecondStep = (welcome?: () => Promise<void>) => useAccountAction(account.secondStep, welcome);
/** Leaves the app for Google's sign-in page. */
export const useGoogleSignIn = () => useMutation({ mutationFn: account.google, onSuccess: ({ url }) => { window.location.assign(url); } });

// ------------------------------------------------------------------ account security
export const useSecurity = () => useQuery({ queryKey: keys.security, queryFn: ({ signal }) => account.security(signal) });
function useSecurityAction<T>(mutationFn: (input: T) => Promise<Security>) {
  const client = useQueryClient();
  return useMutation({ mutationFn, onSuccess: (next) => { client.setQueryData(keys.security, next); } });
}
export const useChangePassword = () => useSecurityAction(account.password);
export const useGoogleUnlink = () => useSecurityAction(account.unlinkGoogle);
export const useTwoStepDisable = () => useSecurityAction(account.disableTwoStep);
export const useRevokeSessions = () => useSecurityAction(account.revoke);
// These answers contain secrets, so they stay in the dialog that asked and are dropped with it.
export const useTwoStepSetup = () => useMutation({ mutationFn: account.setupTwoStep, gcTime: 0 });
function useCodes(mutationFn: (input: string) => ReturnType<typeof account.recoveryCodes>) {
  const client = useQueryClient();
  return useMutation({ mutationFn, gcTime: 0, onSuccess: () => { void client.invalidateQueries({ queryKey: keys.security }); } });
}
export const useTwoStepEnable = () => useCodes(account.enableTwoStep);
export const useRecoveryCodes = () => useCodes(account.recoveryCodes);
