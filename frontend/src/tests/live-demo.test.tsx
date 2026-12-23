import { screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { openApp, stubBackend } from "./harness";

const user = userEvent.setup(), SESSION = "/api/v1/auth/session", demo = (signedIn: boolean) => ({ body: { user: signedIn ? { id: 1, email: "demo@priorix.local", is_admin: false } : null, second_step: false, signup_open: false, google: false, demo: true } });
describe("public live demo", () => {
  it("opens with one click, has no password field, and warns that it is shared", async () => {
    let inside = false; const calls = stubBackend(({ path }) => { if (path.endsWith("/demo/enter")) { inside = true; return demo(true); } return path === SESSION ? demo(inside) : undefined; });
    openApp("/"); const open = await screen.findByRole("button", { name: "Open the live demo" }); expect(document.querySelector("input")).toBeNull(); expect(screen.getByRole("note")).toHaveTextContent("do not enter real emails");
    await user.click(open); expect(await screen.findByRole("link", { name: /Total emails/ })).toBeInTheDocument(); expect(screen.getByText("Shared live demo.")).toBeInTheDocument(); expect(calls.some((c) => c.path === "/api/v1/demo/enter" && c.method === "POST")).toBe(true);
  });
  it("does not offer account changes or Gmail in the shared account", async () => { stubBackend(({ path }) => (path === SESSION ? demo(true) : undefined)); openApp("/settings"); await screen.findByText("Display"); expect(screen.queryByText("Account security")).not.toBeInTheDocument(); expect(screen.queryByRole("heading", { name: "Gmail" })).not.toBeInTheDocument(); });
});
