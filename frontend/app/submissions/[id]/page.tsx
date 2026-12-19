"use client";
import Link from "next/link";
import { useParams } from "next/navigation";
import { useCallback, useEffect, useState } from "react";
import Shell from "@/components/Shell";
import { Conf, ErrorNote, Mark, Status } from "@/components/ui";
import { Answer, api, flagText, fmt, Submission } from "@/lib/api";

function Highlighted({ text, quotes }: { text: string; quotes: string[] }) {
  const qs = quotes.filter((q) => q && q.trim().length > 3);
  if (!qs.length || !text) return <>{text || <span className="text-muted">(nothing found)</span>}</>;
  const re = new RegExp("(" + qs.map((q) => q.trim().replace(/[.*+?^${}()|[\]\\]/g, "\\$&")).join("|") + ")", "gi");
  return <>{text.split(re).map((p, i) => (i % 2 ? <mark key={i} className="bg-hi px-0.5">{p}</mark> : <span key={i}>{p}</span>))}</>;
}

function AnswerCard({ a, onChanged }: { a: Answer; onChanged: () => void }) {
  const g = a.grade;
  const q = a.question;
  const [marks, setMarks] = useState(String(g ? g.final_marks : 0));
  const [reason, setReason] = useState(g?.override_reason || "");
  const [editing, setEditing] = useState(false);
  const [text, setText] = useState(a.ocr_text);
  const [busy, setBusy] = useState(false);
  const [err, setErr] = useState("");
  useEffect(() => { setMarks(String(g ? g.final_marks : 0)); setReason(g?.override_reason || ""); setText(a.ocr_text); }, [a, g]);
  if (!g) return null;

  const run = async (fn: () => Promise<unknown>) => { setBusy(true); setErr(""); try { await fn(); setEditing(false); onChanged(); } catch (e: any) { setErr(e.message); } finally { setBusy(false); } };
  const m = Number(marks);
  const invalid = marks === "" || Number.isNaN(m) || m < 0 || m > q.max_marks;
  const changed = Math.abs(m - g.ai_marks) > 1e-9;
  const quotes = g.breakdown.filter((b) => b.awarded > 0 && b.verified && b.source === "llm").map((b) => b.evidence);

  return (
    <section id={`q${q.number}`} className={`sheet scroll-mt-4 border-l-4 p-5 ${g.status === "pending_review" ? "border-l-pen" : "border-l-tick"}`}>
      <div className="flex items-start justify-between gap-4">
        <div className="min-w-0">
          <h2 className="text-xl font-semibold">
            Question {q.number}
            {q.choice_group && (
              <span className={`ml-2 rounded border px-2 py-0.5 text-xs font-normal ${a.counted === false ? "border-amber bg-hi/30 text-ink" : "border-graph bg-desk text-muted"}`}>
                {q.choice_group}{a.counted === false ? " · Extra (not counted)" : " · Counted"}
              </span>
            )}
          </h2>
          {q.prompt && <p className="mt-1 text-sm text-muted">{q.prompt}</p>}
          <div className="mt-2 flex flex-wrap items-center gap-4"><Status value={g.status} /><Conf value={g.ai_conf} /></div>
        </div>
        <Mark value={g.final_marks} max={q.max_marks} />
      </div>

      {g.flags.filter((f) => f !== "handwriting_ocr").length > 0 && (
        <ul className="mt-4 space-y-1 border-l-4 border-amber bg-hi/30 px-3 py-2 text-sm">
          {g.flags.filter((f) => f !== "handwriting_ocr").map((f) => <li key={f}>{flagText(f)}</li>)}
        </ul>
      )}

      <div className="mt-4">
        <div className="mb-1 flex items-center justify-between">
          <span className="label !mb-0">What the student wrote{a.edited ? " (corrected by a teacher)" : ""}</span>
          <button className="text-xs underline hover:text-pen" onClick={() => setEditing(!editing)}>{editing ? "Cancel" : "Fix transcription"}</button>
        </div>
        {editing ? (
          <>
            <textarea className="field font-mono" rows={7} value={text} onChange={(e) => setText(e.target.value)} />
            <button className="btn-primary mt-2" disabled={busy} onClick={() => run(() => api(`/api/answers/${a.id}/ocr-text`, { method: "PUT", body: { text } }))}>Save text and mark again</button>
            <p className="mt-1 text-xs text-muted">The AI re-marks the corrected text. Any marks you confirmed for this answer are replaced.</p>
          </>
        ) : (
          <p className="max-h-64 overflow-auto whitespace-pre-wrap border border-graph bg-desk/50 p-3 text-sm leading-relaxed"><Highlighted text={a.ocr_text} quotes={quotes} /></p>
        )}
      </div>

      {g.breakdown.length > 0 && (
        <table className="mt-4 w-full text-sm">
          <thead><tr className="border-b border-graph"><th className="th pl-0">Marking point</th><th className="th">Awarded</th><th className="th">Why</th></tr></thead>
          <tbody className="divide-y divide-graph">
            {g.breakdown.map((b) => (
              <tr key={b.id} className="align-top">
                <td className="py-2 pr-3">{b.description}</td>
                <td className={`py-2 pr-3 font-semibold ${b.awarded === b.max ? "text-tick" : b.awarded === 0 ? "text-pen" : "text-amber"}`}>{fmt(b.awarded)} / {fmt(b.max)}</td>
                <td className="py-2 text-xs text-muted">{b.reason}{b.evidence && b.source === "llm" && <span className="block italic">&ldquo;{b.evidence}&rdquo;{!b.verified && " (not found in script)"}</span>}</td>
              </tr>
            ))}
          </tbody>
        </table>
      )}

      <div className="mt-5 flex flex-wrap items-end gap-3 border-t border-graph pt-4">
        <div><label className="label" htmlFor={`m${a.id}`}>Your marks</label><input id={`m${a.id}`} type="number" step={0.25} min={0} max={q.max_marks} className="field w-28" value={marks} onChange={(e) => setMarks(e.target.value)} /></div>
        {changed && <div className="min-w-[14rem] flex-1"><label className="label" htmlFor={`r${a.id}`}>Reason for changing the AI&apos;s {fmt(g.ai_marks)}</label><input id={`r${a.id}`} className="field" value={reason} onChange={(e) => setReason(e.target.value)} /></div>}
        <button className="btn-primary" disabled={busy || invalid || (changed && !reason.trim())}
          onClick={() => run(() => changed ? api(`/api/grades/${g.id}/override`, { body: { marks: m, reason } }) : api(`/api/grades/${g.id}/accept`, { method: "POST" }))}>
          {changed ? "Save my marks" : g.status === "reviewed" ? "Confirmed" : "Confirm marks"}
        </button>
      </div>
      {invalid && <p className="mt-2 text-xs text-pen">Enter marks between 0 and {fmt(q.max_marks)}.</p>}
      <div className="mt-2"><ErrorNote msg={err} /></div>
    </section>
  );
}

function Review() {
  const { id } = useParams<{ id: string }>();
  const [sub, setSub] = useState<Submission | null>(null);
  const [scan, setScan] = useState("");
  const [err, setErr] = useState("");

  const load = useCallback(() => api<Submission>(`/api/submissions/${id}`).then(setSub).catch((e) => setErr(e.message)), [id]);
  useEffect(() => { load(); }, [load]);
  const busy = sub?.status === "queued" || sub?.status === "processing";
  useEffect(() => { if (!busy) return; const t = setInterval(load, 2500); return () => clearInterval(t); }, [busy, load]);

  useEffect(() => {
    let url = "";
    api<Blob>(`/api/submissions/${id}/file`, { raw: true }).then((b) => { url = URL.createObjectURL(b); setScan(url); }).catch(() => {});
    return () => { if (url) URL.revokeObjectURL(url); };
  }, [id]);
  useEffect(() => { if (sub?.answers && location.hash) document.getElementById(location.hash.slice(1))?.scrollIntoView(); }, [sub?.answers?.length]);

  if (!sub) return err ? <ErrorNote msg={err} /> : <p className="text-sm text-muted">Loading…</p>;
  return (
    <div className="space-y-5">
      <Link href={`/exams/${sub.exam_id}`} className="text-sm text-muted underline">Back to {sub.exam_title}</Link>
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div><h1 className="text-3xl font-semibold">{sub.roll_no}{sub.student_name && <span className="text-muted"> {sub.student_name}</span>}</h1>
          <div className="mt-1 flex items-center gap-4"><Status value={sub.status} />
            <span className="text-sm text-muted">{sub.final ? "All answers confirmed" : `${sub.pending} answer(s) still need your confirmation. Total is provisional.`}</span></div></div>
        <div className="flex items-center gap-4">
          <button className="btn-ghost" onClick={async () => { if (confirm("Mark this whole script again? Marks you have already confirmed will be replaced.")) { await api(`/api/submissions/${sub.id}/regrade`, { method: "POST" }).catch((e) => setErr(e.message)); load(); } }}>Mark again</button>
          <Mark value={sub.total} max={sub.max} />
        </div>
      </div>
      {sub.error && <ErrorNote msg={`Marking failed: ${sub.error}`} />}
      <ErrorNote msg={err} />
      {busy && <p className="text-sm text-muted">Reading and marking this script. This page updates by itself.</p>}

      <div className="grid gap-5 lg:grid-cols-[minmax(0,5fr)_minmax(0,6fr)]">
        <aside className="sheet h-[70vh] lg:sticky lg:top-4 lg:h-[calc(100vh-2rem)]">
          {scan ? <iframe title={`Scanned script for ${sub.roll_no}`} src={scan} className="h-full w-full" /> : <p className="p-6 text-sm text-muted">Loading scan…</p>}
        </aside>
        <div className="space-y-5">{sub.answers?.map((a) => <AnswerCard key={a.id} a={a} onChanged={load} />)}</div>
      </div>
    </div>
  );
}
export default function Page() { return <Shell><Review /></Shell>; }
