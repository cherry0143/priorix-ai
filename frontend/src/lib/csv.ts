export const REQUIRED_COLUMNS = ["sender", "subject", "body", "received_at"] as const;
export const OPTIONAL_COLUMNS = ["recipients", "message_id", "in_reply_to", "references"] as const;
export const MAX_CSV_BYTES = 10 * 1024 * 1024; // backend default PRIORIX_MAX_UPLOAD_BYTES

/** RFC 4180 parser: quoted fields, escaped quotes and line breaks inside quotes. */
export function parseCsv(text: string, maxRows = Infinity): string[][] {
  const rows: string[][] = [];
  let row: string[] = [], field = "", quoted = false;
  const source = text.replace(/^\uFEFF/, "");
  const endRow = () => { row.push(field); field = ""; if (row.length > 1 || row[0] !== "") rows.push(row); row = []; };
  for (let i = 0; i < source.length && rows.length < maxRows; i++) {
    const c = source[i];
    if (quoted) {
      if (c === '"' && source[i + 1] === '"') { field += '"'; i++; }
      else if (c === '"') quoted = false;
      else field += c;
    } else if (c === '"' && field === "") quoted = true;
    else if (c === ",") { row.push(field); field = ""; }
    else if (c === "\n") endRow();
    else if (c !== "\r") field += c;
  }
  if (rows.length < maxRows && (field || row.length)) endRow();
  return rows;
}

export interface CsvPreview { columns: string[]; missing: string[]; ignored: string[]; sample: Record<string, string>[]; rowCount: number }
export function previewCsv(text: string): CsvPreview {
  const [header = [], ...rows] = parseCsv(text);
  const columns = header.map((h) => h.trim().toLowerCase());
  const known: readonly string[] = [...REQUIRED_COLUMNS, ...OPTIONAL_COLUMNS];
  return {
    columns, missing: REQUIRED_COLUMNS.filter((c) => !columns.includes(c)), ignored: columns.filter((c) => c && !known.includes(c)), rowCount: rows.length,
    sample: rows.slice(0, 5).map((r) => Object.fromEntries(columns.map((c, i) => [c, r[i] ?? ""]))),
  };
}
/** Reason a file cannot be uploaded, or null. */
export function fileProblem(file: { name: string; size: number }): string | null {
  if (!/\.csv$/i.test(file.name)) return "Choose a file that ends in .csv";
  if (file.size === 0) return "This file is empty";
  if (file.size > MAX_CSV_BYTES) return "This file is larger than the 10 MB limit";
  return null;
}
