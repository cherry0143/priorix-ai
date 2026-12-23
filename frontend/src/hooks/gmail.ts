import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useEffect, useRef } from "react";
import { keys } from "@/lib/query-keys";
import { gmail } from "@/services/account";
import type { GmailStatus } from "@/types/api";
import { refreshAfterImport } from "./queries";

/** The backend imports new mail by itself; this only follows what it is doing. */
export const useGmail = () => useQuery({ queryKey: keys.gmail, queryFn: ({ signal }) => gmail.status(signal), staleTime: 10_000, refetchInterval: (query) => (query.state.data?.syncing ? 2000 : 60_000) });

/** Reloads the visible lists when an import has added mail. Used once, by the workspace. */
export function useGmailRefresh() {
  const client = useQueryClient(), data = useGmail().data, seen = useRef<string | null>(null);
  const progress = data ? `${data.last_synced_at}|${data.done}` : null;
  useEffect(() => {
    if (progress && seen.current && seen.current !== progress) void refreshAfterImport(client);
    seen.current = progress ?? seen.current;
  }, [progress, client]);
}

function useGmailAction<T>(mutationFn: (input: T) => Promise<GmailStatus>) {
  const client = useQueryClient();
  return useMutation({ mutationFn, onSuccess: (next) => { client.setQueryData(keys.gmail, next); } });
}
export const useGmailSync = () => useGmailAction<void>(gmail.sync);
export function useGmailDisconnect() {
  const client = useQueryClient(), action = useGmailAction((delete_emails: boolean) => gmail.disconnect(delete_emails));
  return { ...action, disconnect: (deleteEmails: boolean, options: { onSuccess: () => void; onError: (error: unknown) => void }) => action.mutate(deleteEmails, { onError: options.onError, onSuccess: () => { if (deleteEmails) void refreshAfterImport(client); options.onSuccess(); } }) };
}
/** Leaves the app for Google's permission page. */
export const useGmailConnect = () => useMutation({ mutationFn: gmail.connect, onSuccess: ({ url }) => { window.location.assign(url); } });
