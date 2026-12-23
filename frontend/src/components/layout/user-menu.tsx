import { DEMO } from "@/demo/config";
import { CircleUserRound, LogOut, ShieldCheck } from "lucide-react";
import { Link } from "react-router";
import { toast } from "sonner";
import { useLogout, useSession } from "@/hooks/session";
import { cn } from "@/lib/utils";
import { errorMessage } from "../common/states";
import { Button } from "../ui/core";
import { Popover } from "../ui/overlays";

export function UserMenu({ collapsed }: { collapsed?: boolean }) {
  const session = useSession().data, user = session?.user, visitor = DEMO || session?.demo, logout = useLogout();
  if (!user) return null;
  return (
    <Popover align="start" className="w-60 p-3" trigger={
      <button type="button" aria-label={`Account: ${user.email}`} className={cn("flex h-8 w-full items-center gap-2 rounded-lg px-2.5 text-xs text-muted hover:bg-surface-2 hover:text-foreground", collapsed && "w-8 justify-center px-0")}>
        <CircleUserRound className="size-4 shrink-0" aria-hidden />{!collapsed && <span className="truncate">{user.email}</span>}
      </button>}>
      <p className="truncate text-[13px] font-medium" title={user.email}>{user.email}</p>
      <p className="text-xs text-muted">{visitor ? "Demo visitor" : user.is_admin ? "Administrator" : "Member"}</p>
      {!visitor && <Button asChild className="mt-3 w-full" size="sm"><Link to="/account"><ShieldCheck />Account security</Link></Button>}
      <Button className="mt-2 w-full" size="sm" loading={logout.isPending} onClick={() => logout.mutate(undefined, { onError: (e) => toast.error(errorMessage(e)) })}>{!logout.isPending && <LogOut />}{visitor ? "Leave the demo" : "Sign out"}</Button>
    </Popover>
  );
}
