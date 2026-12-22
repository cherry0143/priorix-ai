import { z } from "zod";

const address = /^[^\s@<>",;]+@[^\s@<>",;]+$/;
const angle = /<([^<>]+)>\s*$/;
const isAddress = (value: string) => address.test((angle.exec(value)?.[1] ?? value).trim());

export const analyzeSchema = z.object({
  sender: z.string().trim().min(1, "Enter the sender's email address").refine(isAddress, "Enter a valid email address"),
  recipients: z.string().trim().refine((v) => v.split(/[;,]/).filter((p) => p.trim()).every(isAddress), "Enter valid addresses, separated by commas"),
  subject: z.string().max(2000, "Use at most 2,000 characters"),
  body: z.string().max(50_000, "Use at most 50,000 characters"),
  receivedAt: z.string().min(1, "Choose when the email was received"),
  inReplyTo: z.string().trim().max(300),
  persist: z.boolean(),
}).refine((v) => v.subject.trim() || v.body.trim(), { path: ["body"], message: "Enter a subject or a message" });
export type AnalyzeForm = z.infer<typeof analyzeSchema>;

const credentials = { email: z.string().trim().regex(address, "Enter a valid email address"), password: z.string().min(1, "Enter your password"), repeat: z.string() };
export const loginSchema = z.object(credentials);
export const signupSchema = z.object({ ...credentials, password: z.string().min(10, "Use at least 10 characters").max(128, "Use at most 128 characters") })
  .refine((v) => v.password === v.repeat, { path: ["repeat"], message: "The passwords do not match" });
export type SignupForm = z.infer<typeof signupSchema>;

export const categorySchema = z.object({
  name: z.string().trim().min(2, "Use at least 2 characters").max(120, "Use at most 120 characters"),
  description: z.string().trim().max(2000, "Use at most 2,000 characters"),
  examples: z.string().refine((v) => v.split("\n").every((l) => !l.trim() || (l.trim().length >= 3 && l.trim().length <= 500)), "Each phrase needs 3 to 500 characters"),
  default_department: z.string().trim().min(2, "Enter a department").max(120),
  default_action: z.string().trim().min(2, "Enter a default action").max(300),
  sla_hours: z.number({ error: "Enter a number of hours" }).positive("Enter more than 0 hours").max(8760, "Use at most 8,760 hours"),
}).refine((v) => v.description || v.examples.trim(), { path: ["description"], message: "Add a description or an example phrase, so emails can be matched by meaning" });
export type CategoryForm = z.infer<typeof categorySchema>;
