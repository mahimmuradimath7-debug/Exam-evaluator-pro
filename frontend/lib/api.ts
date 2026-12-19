export const API = process.env.NEXT_PUBLIC_API_URL || "http://localhost:8000";

export type Role = "admin" | "examiner";
export interface User { id: number; email: string; name: string; role: Role }
export interface RubricItem { id: string; description: string; marks: number; kind: "concept" | "step" | "final_answer" | "unit"; keywords: string[] }
export interface Question {
  id: number; number: string; qtype: "mcq" | "numerical" | "theory" | "coding" | "diagram";
  max_marks: number; choice_group?: string; choice_option?: string; prompt: string; model_answer: string; rubric: RubricItem[];
  final_answer: { value: number; tolerance_pct: number; unit: string } | null; mcq_key: string | null;
}
export interface Exam {
  id: number; title: string; course_code: string; exam_date: string; max_marks: number;
  question_count: number; submission_count: number; pending_reviews: number; questions?: Question[];
}
export interface BreakdownItem { id: string; description: string; max: number; awarded: number; evidence: string; reason: string; source: string; verified: boolean }
export interface Grade {
  id: number; ai_marks: number; ai_conf: number; breakdown: BreakdownItem[]; flags: string[]; reason: string;
  teacher_marks: number | null; final_marks: number; override_reason: string;
  status: "auto_accepted" | "pending_review" | "reviewed"; model_version: string;
}
export interface Answer { id: number; question: Question; ocr_text: string; ocr_conf: number; edited: boolean; counted?: boolean; grade: Grade | null }
export interface Submission {
  id: number; exam_id: number; exam_title: string; roll_no: string; student_name: string;
  status: "queued" | "processing" | "graded" | "needs_review" | "failed"; error: string;
  total: number; max: number; pending: number; final: boolean; original_name: string; answers?: Answer[];
}
export interface QueueRow {
  grade_id: number; submission_id: number; roll_no: string; exam_id: number; exam_title: string;
  question: string; ai_marks: number; max_marks: number; ai_conf: number; flags: string[];
}

export const getToken = () => (typeof window === "undefined" ? null : localStorage.getItem("token"));
export const setToken = (t: string | null) => (t ? localStorage.setItem("token", t) : localStorage.removeItem("token"));

function errorText(body: any, status: number): string {
  const d = body?.detail;
  if (typeof d === "string") return d;
  if (Array.isArray(d)) return d.map((e) => String(e.msg || "").replace(/^Value error, /, "")).join(". ");
  return `Request failed (${status})`;
}

export async function api<T = any>(path: string, opts: { method?: string; body?: unknown; form?: FormData; raw?: boolean } = {}): Promise<T> {
  const headers: Record<string, string> = {};
  const t = getToken();
  if (t) headers.Authorization = `Bearer ${t}`;
  let body: BodyInit | undefined;
  if (opts.form) body = opts.form;
  else if (opts.body !== undefined) { headers["Content-Type"] = "application/json"; body = JSON.stringify(opts.body); }
  let res: Response;
  try {
    res = await fetch(`${API}${path}`, { method: opts.method || (body ? "POST" : "GET"), headers, body });
  } catch {
    throw new Error(`Cannot reach the server at ${API}. Check that the backend is running.`);
  }
  if (res.status === 401 && !path.startsWith("/api/auth/")) {
    setToken(null);
    if (typeof window !== "undefined") window.location.href = "/login";
  }
  if (!res.ok) {
    let j: any = null;
    try { j = await res.json(); } catch {}
    throw new Error(errorText(j, res.status));
  }
  return (opts.raw ? await res.blob() : await res.json()) as T;
}

export const pct = (n: number, d: number) => (d ? Math.round((n / d) * 100) : 0);
export const fmt = (n: number) => (Number.isInteger(n) ? String(n) : n.toFixed(2).replace(/0$/, ""));

export const FLAG_TEXT: Record<string, string> = {
  low_ocr_confidence: "The handwriting was hard to read. Check the transcription before trusting these marks.",
  no_answer_found: "No answer was found for this question. It may be unattempted, or the question number was not detected.",
  injection_attempt: "The answer contains instructions aimed at the grader. Mark it by hand.",
  heuristic_mode: "Demo mode: marked by keyword match only because no AI key is set.",
  heuristic_final_answer: "The final answer was read by pattern matching, not by the AI.",
  unit_missing: "The unit is missing from the final answer.",
  diagram_needs_human: "Diagrams always need a teacher's check.",
  mcq_choice_unclear: "The chosen option was not clear.",
  llm_failed: "The AI did not respond, so keyword matching was used instead.",
  single_run_only: "Only one AI run succeeded, so consistency could not be checked.",
  ocr_failed: "Text could not be read from this page.",
  no_ocr_available: "This page is a scan and no AI key is set, so no text could be read.",
  illegible_regions: "Some words were illegible.",
  handwriting_ocr: "Transcribed from handwriting.",
};
export function flagText(f: string): string {
  if (f.startsWith("evidence_unverified:")) return `The AI quoted text that is not in the script for rubric point "${f.split(":")[1]}". Those marks were withheld.`;
  return FLAG_TEXT[f] || f;
}
