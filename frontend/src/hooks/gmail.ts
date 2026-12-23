import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useEffect, useRef } from "react";
import { keys } from "@/lib/query-keys";
import { gmail } from "@/services/account";
import type { GmailStatus } from "@/types/api";
import { refreshAfterImport } from "./queries";

/** Follows the import. On your own computer the backend runs it by itself; on the public website `useGmailOnDemand` asks for it. */
export const useGmail = () => useQuery({ queryKey: keys.gmail, queryFn: ({ signal }) => gmail.status(signal), staleTime: 10_000, refetchInterval: (query) => (query.state.data?.syncing && !query.state.data.on_demand ? 2000 : 60_000) });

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
/** The public website's servers stop between requests, so the open page asks for the next part of an import until it is done. Used once, by the workspace. */
export function useGmailOnDemand() {
  const status = useGmail(), { mutate, isPending } = useGmailSync(), asked = useRef(0), g = status.data, seen = status.dataUpdatedAt;
  useEffect(() => {
    if (!g?.on_demand || !g.address || g.needs_reconnect || g.last_error || isPending || asked.current === seen) return;
    if (!g.syncing && g.last_synced_at && Date.now() - Date.parse(g.last_synced_at) < 5 * 60_000) return;
    asked.current = seen; // after a failed request, wait for the next status before trying again
    mutate();
  }, [g, seen, isPending, mutate]);
}
/** Leaves the app for Google's permission page. */
export const useGmailConnect = () => useMutation({ mutationFn: gmail.connect, onSuccess: ({ url }) => { window.location.assign(url); } });
