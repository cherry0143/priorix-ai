import { zodResolver } from "@hookform/resolvers/zod";
import { Pencil, Plus, Tags } from "lucide-react";
import { useEffect, useState } from "react";
import { useForm } from "react-hook-form";
import { toast } from "sonner";
import { EmptyState, errorMessage, ErrorState, PageHeader, RowsSkeleton } from "@/components/common/states";
import { Button, Card, describe, Field, Input, Textarea } from "@/components/ui/core";
import { ConfirmationDialog, Dialog, Switch, Tooltip } from "@/components/ui/overlays";
import { useCategories, useConfusion, useDepartments, useSaveCategory } from "@/hooks/queries";
import { useIsAdmin } from "@/hooks/session";
import { formatHours, plural } from "@/lib/formatters";
import { categorySchema, type CategoryForm } from "@/lib/validation";
import { ApiError } from "@/services/api-client";
import { cn } from "@/lib/utils";
import type { Category } from "@/types/api";

const toForm = (c: Category | null): CategoryForm => ({ name: c?.name ?? "", description: c?.description ?? "", examples: c?.example_phrases.join("\n") ?? "", default_department: c?.default_department ?? "", default_action: c?.default_action ?? "", sla_hours: c?.sla_hours ?? 48 });

function CategoryEditor({ category, open, onClose }: { category: Category | null; open: boolean; onClose: () => void }) {
  const save = useSaveCategory(), departments = useDepartments(), { register, handleSubmit, reset, setError, formState: { errors, isDirty } } = useForm<CategoryForm>({ resolver: zodResolver(categorySchema), defaultValues: toForm(category) });
  const { reset: clearSave } = save;
  useEffect(() => { if (open) { reset(toForm(category)); clearSave(); } }, [open, category, reset, clearSave]);
  const submit = handleSubmit(({ examples, name, ...rest }) => {
    const shared = { ...rest, example_phrases: examples.split("\n").map((l) => l.trim()).filter(Boolean) };
    save.mutate(category ? { id: category.id, body: shared } : { id: null, body: { ...shared, name, is_active: true } }, {
      onSuccess: () => { toast.success(category ? "Category updated" : `${name} is ready. The next analyzed email can use it.`); onClose(); },
      onError: (error) => { if (error instanceof ApiError) { if (error.status === 409) setError("name", { message: error.message }); for (const [field, message] of Object.entries(error.fields)) if (field in shared || field === "name") setError(field as keyof CategoryForm, { message }); } },
    });
  });
  const e = errors;
  return (
    <Dialog variant="sheet" open={open} onOpenChange={(o) => { if (!o) onClose(); }} title={category ? `Edit ${category.name}` : "Create category"} description="New categories are matched by meaning, using the description and example phrases. No model training is needed."
      footer={<><Button onClick={onClose}>Cancel</Button><Button variant="primary" loading={save.isPending} disabled={!!category && !isDirty} onClick={() => void submit()}>{category ? "Save changes" : "Create category"}</Button></>}>
      <form noValidate className="space-y-4" onSubmit={(ev) => void submit(ev)}>
        <Field id="name" label="Name" error={e.name?.message} hint={category ? "The name is fixed because saved predictions refer to it." : undefined}><Input {...describe("name", e.name?.message, category ? "x" : undefined)} readOnly={!!category} className={category ? "bg-surface-2" : undefined} {...register("name")} /></Field>
        <Field id="description" label="Description" error={e.description?.message}><Textarea {...describe("description", e.description?.message)} rows={3} placeholder="Flight, hotel and cab bookings for employees" {...register("description")} /></Field>
        <Field id="examples" label="Example phrases" error={e.examples?.message} hint="One per line. Write them as a sender would."><Textarea {...describe("examples", e.examples?.message, "x")} rows={4} placeholder="Please book a flight to Pune for the client visit" {...register("examples")} /></Field>
        <div className="grid grid-cols-[1fr_7rem] gap-4"><Field id="dept" label="Department" error={e.default_department?.message}><Input {...describe("dept", e.default_department?.message)} list="departments" {...register("default_department")} /><datalist id="departments">{departments.map((d) => <option key={d} value={d} />)}</datalist></Field>
          <Field id="sla" label="SLA (hours)" error={e.sla_hours?.message}><Input {...describe("sla", e.sla_hours?.message)} type="number" min={1} {...register("sla_hours", { valueAsNumber: true })} /></Field></div>
        <Field id="action" label="Default action" error={e.default_action?.message}><Input {...describe("action", e.default_action?.message)} placeholder="Assign to the travel coordinator" {...register("default_action")} /></Field>
        {save.isError && !Object.keys(errors).length && <p role="alert" className="text-[13px] text-critical-ink">{errorMessage(save.error)}</p>}
        <button type="submit" className="hidden" aria-hidden tabIndex={-1} />
      </form>
    </Dialog>
  );
}

export default function CategoriesPage() {
  const admin = useIsAdmin();
  const query = useCategories(), trained = useConfusion("category").data?.labels, save = useSaveCategory(), [editing, setEditing] = useState<Category | null>(null), [open, setOpen] = useState(false), [disabling, setDisabling] = useState<Category | null>(null);
  const toggle = (c: Category, is_active: boolean) => save.mutate({ id: c.id, body: { is_active } }, { onSuccess: () => toast.success(`${c.name} ${is_active ? "enabled" : "disabled"}`), onError: (e) => toast.error(errorMessage(e)) });
  const edit = (c: Category | null) => { setEditing(c); setOpen(true); };
  return (
    <>
      <PageHeader title="Categories" description={query.data ? `${plural(query.data.filter((c) => c.is_active).length, "active category", "active categories")}. ${admin ? "Changes apply to the next email." : "Only the administrator can change them."}` : "Loading categories"} actions={admin && <Button onClick={() => edit(null)}><Plus />Create category</Button>} />
      <Card className="overflow-clip">
        {query.isPending ? <RowsSkeleton rows={8} /> : query.isError ? <ErrorState error={query.error} onRetry={() => void query.refetch()} /> : !query.data.length ? <EmptyState icon={Tags} title="No categories" action={admin && <Button onClick={() => edit(null)}>Create category</Button>} />
          : <div className="overflow-x-auto"><table className="w-full text-left text-[13px]"><thead className="text-xs text-muted"><tr className="border-b [&>th]:px-3 [&>th]:py-2.5 [&>th]:font-medium [&>th:first-child]:pl-5 [&>th:last-child]:pr-5"><th>Category</th><th className="hidden xl:table-cell">Example phrases</th><th className="hidden md:table-cell">Department</th><th className="hidden lg:table-cell">Default action</th><th className="hidden sm:table-cell">SLA</th><th className="hidden sm:table-cell">Matched by</th><th>Active</th><th><span className="sr-only">Edit</span></th></tr></thead>
            <tbody>{query.data.map((c) => (
              <tr key={c.id} className={cn("border-b align-top last:border-0 [&>td]:px-3 [&>td]:py-2 [&>td:first-child]:pl-5 [&>td:last-child]:pr-5", !c.is_active && "text-muted")}>
                <td className="max-w-80"><p className="font-medium">{c.name}</p><p className="text-xs text-muted">{c.description}</p></td>
                <td className="hidden max-w-72 text-xs text-muted xl:table-cell">{c.example_phrases[0] ? <>“{c.example_phrases[0]}”{c.example_phrases.length > 1 && <Tooltip content={<ul className="space-y-1">{c.example_phrases.map((p) => <li key={p}>{p}</li>)}</ul>}><button type="button" className="ml-1 font-medium text-primary-ink">+{c.example_phrases.length - 1} more</button></Tooltip>}</> : "None"}</td>
                <td className="hidden whitespace-nowrap md:table-cell">{c.default_department}</td><td className="hidden lg:table-cell">{c.default_action}</td><td className="tnum hidden whitespace-nowrap sm:table-cell">{formatHours(c.sla_hours)}</td>
                <td className="hidden sm:table-cell">{trained ? trained.includes(c.name) ? <span className="whitespace-nowrap text-muted">Trained classifier</span> : <span className="font-medium">Meaning</span> : "–"}</td>
                <td><Switch aria-label={`${c.name} active`} checked={c.is_active} disabled={!admin || save.isPending} onCheckedChange={(on) => (on ? toggle(c, true) : setDisabling(c))} /></td>
                <td>{admin && <Button variant="ghost" size="icon-sm" aria-label={`Edit ${c.name}`} onClick={() => edit(c)}><Pencil /></Button>}</td></tr>))}</tbody></table></div>}
      </Card>
      <CategoryEditor category={editing} open={open} onClose={() => setOpen(false)} />
      <ConfirmationDialog open={disabling !== null} onOpenChange={(o) => { if (!o) setDisabling(null); }} title={`Disable ${disabling?.name ?? "category"}?`} description="New emails will no longer be assigned to it. Emails already classified keep their category, and you can enable it again at any time." confirmLabel="Disable category" onConfirm={() => { if (disabling) toggle(disabling, false); }} />
    </>
  );
}
