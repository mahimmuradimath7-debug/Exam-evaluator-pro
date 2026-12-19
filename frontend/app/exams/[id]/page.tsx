"use client";
import Link from "next/link";
import { useParams, useRouter } from "next/navigation";
import { useCallback, useEffect, useRef, useState } from "react";
import Shell, { useUser } from "@/components/Shell";
import { Empty, ErrorNote, Status } from "@/components/ui";
import { api, Exam, fmt, Submission } from "@/lib/api";

type Tab = "scripts" | "scheme" | "results";

function Scripts({ exam }: { exam: Exam }) {
  const [subs, setSubs] = useState<Submission[] | null>(null);
  const [err, setErr] = useState("");
  const [progress, setProgress] = useState("");
  const input = useRef<HTMLInputElement>(null);

  const load = useCallback(() => api<Submission[]>(`/api/exams/${exam.id}/submissions`).then(setSubs).catch((e) => setErr(e.message)), [exam.id]);
  useEffect(() => { load(); }, [load]);
  const busy = subs?.some((s) => s.status === "queued" || s.status === "processing");
  useEffect(() => { if (!busy) return; const t = setInterval(load, 3000); return () => clearInterval(t); }, [busy, load]);

  async function upload(files: FileList | null) {
    if (!files?.length) return;
    setErr("");
    let i = 0;
    for (const f of Array.from(files)) {
      i++; setProgress(`Uploading ${i} of ${files.length}: ${f.name}`);
      const roll = f.name.replace(/\.[^.]+$/, "");
      const form = new FormData();
      form.append("roll_no", roll); form.append("file", f);
      try { await api(`/api/exams/${exam.id}/submissions`, { form }); } catch (e: any) { setErr(`${f.name}: ${e.message}`); }
    }
    setProgress(""); if (input.current) input.current.value = ""; load();
  }

  async function remove(s: Submission) {
    if (!confirm(`Delete the script for ${s.roll_no}? Its marks will be lost.`)) return;
    try { await api(`/api/submissions/${s.id}`, { method: "DELETE" }); load(); } catch (e: any) { setErr(e.message); }
  }

  return (
    <div className="space-y-5">
      <div className="sheet p-5">
        <label className="label" htmlFor="files">Upload scanned scripts</label>
        <input id="files" ref={input} type="file" multiple accept=".pdf,.png,.jpg,.jpeg" className="field" onChange={(e) => upload(e.target.files)} />
        <p className="mt-2 text-xs text-muted">One PDF per student. Name each file with the roll number, for example <code>21EC001.pdf</code>. Scripts are read and marked in the background.</p>
        {progress && <p className="mt-2 text-sm">{progress}</p>}
      </div>
      <ErrorNote msg={err} />
      <div className="sheet overflow-x-auto">
        {subs === null ? <p className="p-6 text-sm text-muted">Loading…</p> : subs.length === 0 ? <Empty title="No scripts yet" hint="Upload scanned answer sheets above." /> : (
          <table className="w-full">
            <thead className="border-b border-graph"><tr><th className="th">Roll no.</th><th className="th">Status</th><th className="th">Marks</th><th className="th">To review</th><th className="th" /></tr></thead>
            <tbody className="divide-y divide-graph">
              {subs.map((s) => (
                <tr key={s.id} className="hover:bg-desk/60">
                  <td className="td"><Link className="font-medium underline decoration-graph underline-offset-4 hover:decoration-pen" href={`/submissions/${s.id}`}>{s.roll_no}</Link></td>
                  <td className="td"><Status value={s.status} />{s.error && <p className="mt-1 max-w-xs text-xs text-pen">{s.error}</p>}</td>
                  <td className="td">{["graded", "needs_review"].includes(s.status) ? <>{fmt(s.total)} / {fmt(s.max)}{!s.final && <span className="ml-1 text-xs text-muted">provisional</span>}</> : <span className="text-muted">-</span>}</td>
                  <td className="td">{s.pending ? <span className="font-semibold text-pen">{s.pending}</span> : <span className="text-muted">0</span>}</td>
                  <td className="td text-right"><button className="text-xs text-muted underline hover:text-pen" onClick={() => remove(s)}>Delete</button></td>
                </tr>
              ))}
            </tbody>
          </table>
        )}
      </div>
    </div>
  );
}

function Scheme({ exam }: { exam: Exam }) {
  const hasChoices = exam.questions!.some((q) => q.choice_group);
  return (
    <div className="space-y-4">
      {hasChoices && (
        <p className="border-l-4 border-ink bg-desk/70 px-3 py-2 text-sm text-muted">
          Module OR-choice groups are enabled: within each group, only the highest-scoring option counts toward the paper total ({fmt(exam.max_marks)} marks).
        </p>
      )}
      {exam.questions!.map((q) => (
        <div key={q.id} className="sheet border-l-4 border-l-ink p-5">
          <div className="flex justify-between">
            <h3 className="text-lg font-semibold">
              Question {q.number}
              {q.choice_group && <span className="ml-2 rounded border border-graph bg-desk px-2 py-0.5 text-xs font-normal text-muted">{q.choice_group} · Opt {q.choice_option || q.number}</span>}
            </h3>
            <span className="text-sm text-muted">{q.qtype}, {fmt(q.max_marks)} marks</span>
          </div>
          {q.prompt && <p className="mt-1 text-sm">{q.prompt}</p>}
          {q.qtype === "mcq" ? <p className="mt-2 text-sm">Correct option: <b>{q.mcq_key}</b></p> : (
            <ul className="mt-3 divide-y divide-graph border-t border-graph text-sm">
              {q.rubric.map((r) => <li key={r.id} className="flex justify-between py-1.5"><span>{r.description}</span><span className="text-muted">{fmt(r.marks)}</span></li>)}
            </ul>
          )}
        </div>
      ))}
    </div>
  );
}

function Results({ exam }: { exam: Exam }) {
  const [a, setA] = useState<any>(null);
  const [sim, setSim] = useState<any[] | null>(null);
  const [err, setErr] = useState("");
  useEffect(() => { api(`/api/exams/${exam.id}/analytics`).then(setA).catch((e) => setErr(e.message)); }, [exam.id]);

  async function download() {
    try {
      const blob = await api<Blob>(`/api/exams/${exam.id}/export.csv`, { raw: true });
      const u = URL.createObjectURL(blob); const l = document.createElement("a");
      l.href = u; l.download = `${exam.title}-marks.csv`; l.click(); URL.revokeObjectURL(u);
    } catch (e: any) { setErr(e.message); }
  }
  if (!a) return <><ErrorNote msg={err} /><p className="text-sm text-muted">Loading…</p></>;
  if (!a.submissions) return <Empty title="No marked scripts yet" hint="Results appear once scripts have been uploaded and read." />;
  const peak = Math.max(1, ...a.distribution.map((d: any) => d.count));
  return (
    <div className="space-y-6">
      <ErrorNote msg={err} />
      <div className="flex flex-wrap items-center gap-6">
        <Stat label="Scripts" v={a.submissions} /><Stat label="Average mark" v={`${a.mean} / ${fmt(a.max_marks)}`} /><Stat label="Median" v={a.median} />
        <Stat label="Waiting for review" v={a.pending_reviews} /><Stat label="Sent to a teacher" v={a.review_rate_pct == null ? "-" : `${a.review_rate_pct}%`} />
        <button className="btn-primary ml-auto" onClick={download}>Download marks (CSV)</button>
      </div>
      {a.pending_reviews > 0 && <p className="border-l-4 border-amber bg-hi/30 px-3 py-2 text-sm">Totals include provisional AI marks for {a.pending_reviews} answer(s) still waiting for a teacher. <Link href="/review" className="underline">Open the review queue</Link>.</p>}

      <section className="sheet p-5">
        <h2 className="mb-4 text-lg font-semibold">Marks distribution</h2>
        <div className="flex h-40 items-end gap-2">
          {a.distribution.map((d: any) => (
            <div key={d.label} className="flex flex-1 flex-col items-center justify-end gap-1">
              <span className="text-xs text-muted">{d.count || ""}</span>
              <div className="w-full bg-ink" style={{ height: `${(d.count / peak) * 100}%`, minHeight: d.count ? 4 : 0 }} />
              <span className="text-[10px] text-muted">{d.label.replace("%", "")}</span>
            </div>
          ))}
        </div>
        <p className="mt-2 text-xs text-muted">Percent of total marks.</p>
      </section>

      <section className="sheet overflow-x-auto">
        <h2 className="px-5 pt-5 text-lg font-semibold">By question</h2>
        <table className="mt-2 w-full">
          <thead className="border-b border-graph"><tr><th className="th">Question</th><th className="th">Type</th><th className="th">Average</th><th className="th">Needed a teacher</th><th className="th">AI vs teacher gap</th></tr></thead>
          <tbody className="divide-y divide-graph">
            {a.per_question.map((q: any) => (
              <tr key={q.number}><td className="td">Q{q.number}</td><td className="td text-muted">{q.type}</td><td className="td">{q.avg_pct ?? "-"}%</td><td className="td">{q.review_rate ?? "-"}%</td><td className="td">{q.mae_pct == null ? <span className="text-muted">no reviews yet</span> : `${q.mae_pct}% of marks`}</td></tr>
            ))}
          </tbody>
        </table>
      </section>

      <section className="sheet p-5">
        <h2 className="text-lg font-semibold">How well the AI agrees with teachers</h2>
        {a.agreement ? (
          <div className="mt-3 flex flex-wrap gap-8">
            <Stat label="Answers compared" v={a.agreement.n} /><Stat label="Average gap" v={`${a.agreement.mae_pct}% of marks`} />
            <Stat label="Exact agreement" v={`${a.agreement.exact_match_pct}%`} /><Stat label="AI marked higher" v={`${a.agreement.false_high_pct}%`} />
          </div>
        ) : <p className="mt-2 text-sm text-muted">Appears after teachers confirm or change some AI marks.</p>}
        {a.agreement && <p className="mt-3 text-xs text-muted">{a.agreement.note}</p>}
      </section>

      <section className="sheet p-5">
        <div className="flex items-center justify-between"><h2 className="text-lg font-semibold">Answers that look copied</h2>
          <button className="btn-ghost" onClick={() => api<any[]>(`/api/exams/${exam.id}/similarity`).then(setSim).catch((e) => setErr(e.message))}>Check for copying</button></div>
        {sim && (sim.length === 0 ? <p className="mt-3 text-sm text-muted">No pairs of near-identical answers found.</p> : (
          <ul className="mt-3 divide-y divide-graph text-sm">
            {sim.map((p, i) => <li key={i} className="flex justify-between py-2"><span>Q{p.question}: <Link className="underline" href={`/submissions/${p.a.submission_id}`}>{p.a.roll_no}</Link> and <Link className="underline" href={`/submissions/${p.b.submission_id}`}>{p.b.roll_no}</Link></span><span className="font-semibold text-pen">{Math.round(p.score * 100)}% similar</span></li>)}
          </ul>
        ))}
        <p className="mt-3 text-xs text-muted">Similarity is a prompt to look, not proof of copying.</p>
      </section>
    </div>
  );
}
const Stat = ({ label, v }: { label: string; v: React.ReactNode }) => <div><div className="font-serif text-2xl font-semibold">{v}</div><div className="text-xs text-muted">{label}</div></div>;

function ExamPage() {
  const { id } = useParams<{ id: string }>();
  const router = useRouter();
  const user = useUser();
  const [exam, setExam] = useState<Exam | null>(null);
  const [tab, setTab] = useState<Tab>("scripts");
  const [err, setErr] = useState("");
  useEffect(() => { api<Exam>(`/api/exams/${id}`).then(setExam).catch((e) => setErr(e.message)); }, [id]);
  if (!exam) return err ? <ErrorNote msg={err} /> : <p className="text-sm text-muted">Loading…</p>;
  const tabs: [Tab, string][] = [["scripts", "Scripts"], ["scheme", "Marking scheme"], ["results", "Results"]];
  return (
    <div className="space-y-6">
      <div className="flex items-start justify-between">
        <div><h1 className="text-3xl font-semibold">{exam.title}</h1><p className="text-sm text-muted">{[exam.course_code, exam.exam_date, `${fmt(exam.max_marks)} marks`].filter(Boolean).join(", ")}</p></div>
        <div className="flex items-center gap-2">
          {exam.submission_count === 0 && <Link href={`/exams/new?edit=${exam.id}`} className="btn-ghost">Edit scheme</Link>}
          {user.role === "admin" && <button className="btn-danger" onClick={async () => { if (confirm("Delete this exam and every script and mark in it?")) { await api(`/api/exams/${exam.id}`, { method: "DELETE" }); router.replace("/"); } }}>Delete exam</button>}
        </div>
      </div>
      <div role="tablist" className="flex gap-6 border-b border-graph">
        {tabs.map(([k, label]) => <button key={k} role="tab" aria-selected={tab === k} onClick={() => setTab(k)} className={`border-b-2 px-1 py-2.5 text-sm ${tab === k ? "border-pen font-semibold" : "border-transparent text-muted hover:text-ink"}`}>{label}</button>)}
      </div>
      {tab === "scripts" && <Scripts exam={exam} />}
      {tab === "scheme" && <Scheme exam={exam} />}
      {tab === "results" && <Results exam={exam} />}
    </div>
  );
}
export default function Page() { return <Shell><ExamPage /></Shell>; }
