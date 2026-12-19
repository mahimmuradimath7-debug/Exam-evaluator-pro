"use client";
import { useRouter, useSearchParams } from "next/navigation";
import { Suspense, useEffect, useState } from "react";
import Shell from "@/components/Shell";
import { ErrorNote } from "@/components/ui";
import { api, Exam, fmt, Question, RubricItem } from "@/lib/api";

type RDraft = { description: string; marks: number; kind: RubricItem["kind"]; keywords: string };
type QDraft = {
  number: string; qtype: Question["qtype"]; max_marks: number; choice_group: string; choice_option: string;
  prompt: string; model_answer: string; mcq_key: string; rubric: RDraft[];
  fa: { value: string; tolerance_pct: number; unit: string };
};

const TYPE_LABEL: Record<Question["qtype"], string> = {
  mcq: "Multiple choice", numerical: "Numerical", theory: "Theory / derivation", coding: "Programming", diagram: "Diagram",
};
const KIND_LABEL: Record<RubricItem["kind"], string> = {
  concept: "Concept", step: "Working step", final_answer: "Final answer (checked by rule)", unit: "Unit (checked by rule)",
};

const blank = (n: number): QDraft => ({
  number: String(n), qtype: "theory", max_marks: 5, choice_group: "", choice_option: "", prompt: "", model_answer: "", mcq_key: "A",
  rubric: [{ description: "", marks: 5, kind: "concept", keywords: "" }], fa: { value: "", tolerance_pct: 1, unit: "" },
});

const SAMPLE: QDraft[] = [
  { number: "1", qtype: "mcq", max_marks: 1, choice_group: "", choice_option: "", prompt: "Which region of a BJT is used when it acts as a closed switch?", model_answer: "", mcq_key: "C", rubric: [], fa: { value: "", tolerance_pct: 1, unit: "" } },
  { number: "2", qtype: "numerical", max_marks: 5, choice_group: "", choice_option: "", prompt: "A 5 V source drives a 400 ohm resistor. Find the current.", model_answer: "I = V/R = 5/400 = 12.5 mA", mcq_key: "A",
    rubric: [{ description: "Applies Ohm's law I = V/R", marks: 2, kind: "step", keywords: "V/R, ohm" }, { description: "Final value 12.5", marks: 2, kind: "final_answer", keywords: "" }, { description: "Unit mA", marks: 1, kind: "unit", keywords: "" }],
    fa: { value: "12.5", tolerance_pct: 1, unit: "mA" } },
  { number: "3", qtype: "theory", max_marks: 4, choice_group: "", choice_option: "", prompt: "Explain how a BJT works as a switch.", model_answer: "Cut-off: both junctions reverse biased, switch OFF. Saturation: both junctions forward biased, switch ON.", mcq_key: "A",
    rubric: [{ description: "Cut-off region: junctions reverse biased, switch OFF", marks: 2, kind: "concept", keywords: "cut-off, reverse biased" }, { description: "Saturation region: junctions forward biased, switch ON", marks: 2, kind: "concept", keywords: "saturation, forward biased" }],
    fa: { value: "", tolerance_pct: 1, unit: "" } },
];

function vtuModule(m: number): QDraft[] {
  const q1 = String(2 * m - 1);
  const q2 = String(2 * m);
  return ([
    [q1, "a", 10, `Module ${m} (${q1}a) core concept & explanation`],
    [q1, "b", 10, `Module ${m} (${q1}b) derivation / application`],
    [q2, "a", 10, `Module ${m} (${q2}a) alternative concept`],
    [q2, "b", 10, `Module ${m} (${q2}b) alternative problem / steps`],
  ] as const).map(([opt, sub, marks, desc]) => ({
    number: `${opt}${sub}`, qtype: "theory", max_marks: marks, choice_group: `M${m}`, choice_option: opt,
    prompt: `${desc}`, model_answer: "", mcq_key: "A",
    rubric: [
      { description: "Key definitions / setup", marks: 4, kind: "concept", keywords: "" },
      { description: "Complete explanation / steps", marks: 6, kind: "step", keywords: "" },
    ],
    fa: { value: "", tolerance_pct: 1, unit: "" },
  }));
}

function vtuSample(): QDraft[] {
  return [1, 2, 3, 4, 5].flatMap(vtuModule);
}

function optionKey(q: QDraft): string {
  if (q.choice_option.trim()) return q.choice_option.trim();
  const match = q.number.trim().match(/^\d+/);
  return match ? match[0] : q.number.trim();
}

function paperTotal(qs: QDraft[]): number {
  let total = 0;
  const groups: Record<string, Record<string, number>> = {};
  for (const q of qs) {
    const grp = q.choice_group.trim();
    const m = Number(q.max_marks || 0);
    if (!grp) total += m;
    else {
      groups[grp] = groups[grp] || {};
      const opt = optionKey(q);
      groups[grp][opt] = (groups[grp][opt] || 0) + m;
    }
  }
  for (const opts of Object.values(groups)) total += Math.max(0, ...Object.values(opts));
  return total;
}

function Builder() {
  const router = useRouter();
  const params = useSearchParams();
  const editId = params.get("edit");
  const [title, setTitle] = useState("");
  const [course, setCourse] = useState("");
  const [date, setDate] = useState("");
  const [qs, setQs] = useState<QDraft[]>([blank(1)]);
  const [err, setErr] = useState("");
  const [busy, setBusy] = useState(false);

  useEffect(() => {
    if (!editId) return;
    api<Exam>(`/api/exams/${editId}`).then((ex) => {
      setTitle(ex.title);
      setCourse(ex.course_code);
      setDate(ex.exam_date);
      if (ex.questions?.length) {
        setQs(ex.questions.map((q) => ({
          number: q.number, qtype: q.qtype, max_marks: q.max_marks,
          choice_group: q.choice_group || "", choice_option: q.choice_option || "",
          prompt: q.prompt, model_answer: q.model_answer, mcq_key: q.mcq_key || "A",
          rubric: q.rubric.map((r) => ({ description: r.description, marks: r.marks, kind: r.kind, keywords: (r.keywords || []).join(", ") })),
          fa: { value: q.final_answer ? String(q.final_answer.value) : "", tolerance_pct: q.final_answer?.tolerance_pct ?? 1, unit: q.final_answer?.unit || "" },
        })));
      }
    }).catch((e) => setErr(e.message));
  }, [editId]);

  const setQ = (i: number, patch: Partial<QDraft>) => setQs(qs.map((q, j) => (j === i ? { ...q, ...patch } : q)));
  const setR = (i: number, k: number, patch: Partial<RDraft>) => setQ(i, { rubric: qs[i].rubric.map((r, j) => (j === k ? { ...r, ...patch } : r)) });

  function changeType(i: number, t: Question["qtype"]) {
    const q = qs[i];
    let rubric = q.rubric;
    if (t === "numerical" && !rubric.some((r) => r.kind === "final_answer"))
      rubric = [{ description: "Correct method / formula", marks: Math.max(q.max_marks - 3, 1), kind: "step", keywords: "" }, { description: "Correct final value", marks: 2, kind: "final_answer", keywords: "" }, { description: "Correct unit", marks: 1, kind: "unit", keywords: "" }];
    if (t !== "mcq" && rubric.length === 0) rubric = [{ description: "", marks: q.max_marks, kind: "concept", keywords: "" }];
    setQ(i, { qtype: t, rubric });
  }

  async function save(e: React.FormEvent) {
    e.preventDefault(); setErr(""); setBusy(true);
    try {
      const questions = qs.map((q) => ({
        number: q.number.trim(), qtype: q.qtype, max_marks: Number(q.max_marks),
        choice_group: q.choice_group.trim(), choice_option: q.choice_option.trim(),
        prompt: q.prompt, model_answer: q.model_answer,
        mcq_key: q.qtype === "mcq" ? q.mcq_key : null,
        rubric: q.qtype === "mcq" ? [] : q.rubric.map((r, k) => ({ id: `r${k + 1}`, description: r.description, marks: Number(r.marks), kind: r.kind, keywords: r.keywords.split(",").map((s) => s.trim()).filter(Boolean) })),
        final_answer: q.qtype === "numerical" ? { value: Number(q.fa.value), tolerance_pct: Number(q.fa.tolerance_pct), unit: q.fa.unit } : null,
      }));
      const ex = await api(editId ? `/api/exams/${editId}` : "/api/exams", {
        method: editId ? "PUT" : "POST",
        body: { title, course_code: course, exam_date: date, questions },
      });
      router.push(`/exams/${ex.id}`);
    } catch (e: any) { setErr(e.message); setBusy(false); }
  }

  const total = paperTotal(qs);
  const nextMod = new Set(qs.map((q) => q.choice_group.trim()).filter(Boolean)).size + 1;
  return (
    <form onSubmit={save} className="space-y-6">
      <div className="flex flex-wrap items-end justify-between gap-3">
        <div><h1 className="text-3xl font-semibold">{editId ? "Edit exam" : "New exam"}</h1><p className="text-sm text-muted">The marking scheme is what the AI marks against. The clearer it is, the more accurate the marks.</p></div>
        <div className="flex flex-wrap gap-2">
          <button type="button" className="btn-ghost" onClick={() => { setTitle("Basic Electronics, Mid-semester"); setCourse("EC101"); setQs(SAMPLE); }}>Fill with a sample exam</button>
          <button type="button" className="btn-ghost" onClick={() => { setTitle("VTU Semester Exam (5 Modules)"); setCourse("21EC51"); setQs(vtuSample()); }}>Fill VTU 5-module paper</button>
        </div>
      </div>
      <div className="sheet grid gap-4 p-5 sm:grid-cols-3">
        <div className="sm:col-span-2"><label className="label" htmlFor="t">Exam title</label><input id="t" className="field" required value={title} onChange={(e) => setTitle(e.target.value)} /></div>
        <div><label className="label" htmlFor="c">Course code</label><input id="c" className="field" value={course} onChange={(e) => setCourse(e.target.value)} /></div>
        <div><label className="label" htmlFor="d">Exam date</label><input id="d" type="date" className="field" value={date} onChange={(e) => setDate(e.target.value)} /></div>
      </div>

      {qs.map((q, i) => {
        const sum = q.rubric.reduce((s, r) => s + Number(r.marks || 0), 0);
        const mismatch = q.qtype !== "mcq" && Math.abs(sum - Number(q.max_marks)) > 0.01;
        return (
          <fieldset key={i} className="sheet space-y-4 border-l-4 border-l-ink p-5">
            <legend className="sr-only">Question {q.number}</legend>
            <div className="grid gap-4 sm:grid-cols-6">
              <div><label className="label">Number</label><input className="field" required value={q.number} onChange={(e) => setQ(i, { number: e.target.value })} placeholder="2a" /></div>
              <div className="sm:col-span-2"><label className="label">Type</label>
                <select className="field" value={q.qtype} onChange={(e) => changeType(i, e.target.value as Question["qtype"])}>
                  {Object.entries(TYPE_LABEL).map(([k, v]) => <option key={k} value={k}>{v}</option>)}
                </select></div>
              <div><label className="label">Marks</label><input type="number" min={0.25} step={0.25} className="field" required value={q.max_marks} onChange={(e) => setQ(i, { max_marks: Number(e.target.value) })} /></div>
              {q.qtype === "mcq" && <div><label className="label">Correct option</label><select className="field" value={q.mcq_key} onChange={(e) => setQ(i, { mcq_key: e.target.value })}>{["A", "B", "C", "D"].map((o) => <option key={o}>{o}</option>)}</select></div>}
              <div className="flex items-end justify-end sm:col-start-6">{qs.length > 1 && <button type="button" className="btn-danger" onClick={() => setQs(qs.filter((_, j) => j !== i))}>Remove</button>}</div>
            </div>
            <div className="grid gap-4 sm:grid-cols-4">
              <div><label className="label">Module / OR group (optional)</label><input className="field" value={q.choice_group} onChange={(e) => setQ(i, { choice_group: e.target.value })} placeholder="e.g. M1" /></div>
              <div><label className="label">OR option (optional)</label><input className="field" value={q.choice_option} onChange={(e) => setQ(i, { choice_option: e.target.value })} placeholder="e.g. 1 or 2" disabled={!q.choice_group.trim()} /></div>
            </div>
            <div><label className="label">Question</label><textarea className="field" rows={2} value={q.prompt} onChange={(e) => setQ(i, { prompt: e.target.value })} /></div>

            {q.qtype !== "mcq" && (
              <>
                <div><label className="label">Model answer</label><textarea className="field" rows={3} value={q.model_answer} onChange={(e) => setQ(i, { model_answer: e.target.value })} placeholder="What a full-marks answer says" /></div>
                {q.qtype === "numerical" && (
                  <div className="grid gap-4 sm:grid-cols-3">
                    <div><label className="label">Correct final value</label><input type="number" step="any" className="field" required value={q.fa.value} onChange={(e) => setQ(i, { fa: { ...q.fa, value: e.target.value } })} /></div>
                    <div><label className="label">Accepted error (%)</label><input type="number" step="any" min={0} className="field" value={q.fa.tolerance_pct} onChange={(e) => setQ(i, { fa: { ...q.fa, tolerance_pct: Number(e.target.value) } })} /></div>
                    <div><label className="label">Unit</label><input className="field" value={q.fa.unit} onChange={(e) => setQ(i, { fa: { ...q.fa, unit: e.target.value } })} placeholder="mA" /></div>
                  </div>
                )}
                <div>
                  <div className="mb-2 flex items-center justify-between">
                    <span className="label !mb-0">Marking scheme</span>
                    <span className={`text-sm ${mismatch ? "font-semibold text-pen" : "text-muted"}`}>{fmt(sum)} of {fmt(Number(q.max_marks))} marks allocated</span>
                  </div>
                  <div className="space-y-2">
                    {q.rubric.map((r, k) => (
                      <div key={k} className="grid gap-2 sm:grid-cols-12">
                        <input aria-label="What earns these marks" className="field sm:col-span-5" placeholder="What earns these marks" required value={r.description} onChange={(e) => setR(i, k, { description: e.target.value })} />
                        <input aria-label="Marks" type="number" min={0.25} step={0.25} className="field sm:col-span-1" required value={r.marks} onChange={(e) => setR(i, k, { marks: Number(e.target.value) })} />
                        <select aria-label="Point type" className="field sm:col-span-3" value={r.kind} onChange={(e) => setR(i, k, { kind: e.target.value as RubricItem["kind"] })}>
                          {Object.entries(KIND_LABEL).filter(([kk]) => q.qtype === "numerical" || (kk !== "final_answer" && kk !== "unit")).map(([kk, v]) => <option key={kk} value={kk}>{v}</option>)}
                        </select>
                        <input aria-label="Keywords" className="field sm:col-span-2" placeholder="Keywords, optional" value={r.keywords} onChange={(e) => setR(i, k, { keywords: e.target.value })} />
                        <button type="button" aria-label="Remove point" className="btn-ghost sm:col-span-1" disabled={q.rubric.length === 1} onClick={() => setQ(i, { rubric: q.rubric.filter((_, j) => j !== k) })}>×</button>
                      </div>
                    ))}
                  </div>
                  <button type="button" className="btn-ghost mt-2" onClick={() => setQ(i, { rubric: [...q.rubric, { description: "", marks: 1, kind: q.qtype === "numerical" ? "step" : "concept", keywords: "" }] })}>Add a point</button>
                  <p className="mt-2 text-xs text-muted">Keywords are only used when no AI key is set. Diagram answers are always sent to a teacher.</p>
                </div>
              </>
            )}
          </fieldset>
        );
      })}

      <div className="flex flex-wrap items-center gap-3">
        <button type="button" className="btn-ghost" onClick={() => setQs([...qs, blank(qs.length + 1)])}>Add a question</button>
        <button type="button" className="btn-ghost" onClick={() => setQs([...qs, ...vtuModule(nextMod)])}>Add VTU 20-mark module</button>
        <span className={`text-sm ${Math.abs(total - 100) < 0.01 ? "font-semibold text-tick" : "text-muted"}`}>
          Paper total: {fmt(total)} / 100 marks
        </span>
        <div className="ml-auto flex items-center gap-3"><button className="btn-primary" disabled={busy}>{busy ? "Saving…" : "Save exam"}</button></div>
      </div>
      <ErrorNote msg={err} />
    </form>
  );
}
export default function Page() { return <Shell><Suspense fallback={<p className="text-sm text-muted">Loading…</p>}><Builder /></Suspense></Shell>; }
