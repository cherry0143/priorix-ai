import examples from "./examples.json";

/** Example inputs only. Nothing here says what the backend should answer. */
export interface Example { label: string; sender: string; recipients: string; subject: string; body: string }
export const EXAMPLES: Example[] = examples;
