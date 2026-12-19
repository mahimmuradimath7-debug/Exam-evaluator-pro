"use client";
import Link from "next/link";
import { useEffect, useState } from "react";
import Shell from "@/components/Shell";
import { Conf, Empty, ErrorNote } from "@/components/ui";
import { api, flagText, fmt, QueueRow } from "@/lib/api";

function Queue() {
  const [rows, setRows] = useState<QueueRow[] | null>(null);
  const [err, setErr] = useState("");
  useEffect(() => { api<QueueRow[]>("/api/review-queue").then(setRows).catch((e) => setErr(e.message)); }, []);
  return (
    <div className="space-y-6">
      <div><h1 className="text-3xl font-semibold">Review queue</h1><p className="text-sm text-muted">Answers the system is least sure about come first. Marks stay provisional until you confirm them.</p></div>
      <ErrorNote msg={err} />
      <div className="sheet overflow-x-auto">
        {rows === null ? <p className="p-6 text-sm text-muted">Loading…</p> : rows.length === 0 ? (
          <Empty title="Nothing to review" hint="Every marked answer has been confirmed or was accepted automatically." />
        ) : (
          <table className="w-full">
            <thead className="border-b border-graph"><tr><th className="th">Student</th><th className="th">Exam</th><th className="th">Question</th><th className="th">AI marks</th><th className="th">Confidence</th><th className="th">Why it needs you</th></tr></thead>
            <tbody className="divide-y divide-graph">
              {rows.map((r) => (
                <tr key={r.grade_id} className="hover:bg-desk/60">
                  <td className="td"><Link className="font-medium underline decoration-graph underline-offset-4 hover:decoration-pen" href={`/submissions/${r.submission_id}#q${r.question}`}>{r.roll_no}</Link></td>
                  <td className="td text-muted">{r.exam_title}</td>
                  <td className="td">Q{r.question}</td>
                  <td className="td">{fmt(r.ai_marks)} / {fmt(r.max_marks)}</td>
                  <td className="td"><Conf value={r.ai_conf} /></td>
                  <td className="td max-w-xs text-xs text-muted">{r.flags.length ? flagText(r.flags[0]) : "Confidence is below the review threshold."}</td>
                </tr>
              ))}
            </tbody>
          </table>
        )}
      </div>
    </div>
  );
}
export default function Page() { return <Shell><Queue /></Shell>; }
