"use client";
import Link from "next/link";
import { useEffect, useState } from "react";
import Shell from "@/components/Shell";
import { Empty, ErrorNote } from "@/components/ui";
import { api, Exam } from "@/lib/api";

function Dashboard() {
  const [exams, setExams] = useState<Exam[] | null>(null);
  const [health, setHealth] = useState<any>(null);
  const [err, setErr] = useState("");
  useEffect(() => {
    api<Exam[]>("/api/exams").then(setExams).catch((e) => setErr(e.message));
    api("/api/health").then(setHealth).catch(() => {});
  }, []);
  return (
    <div className="space-y-6">
      <div className="flex items-end justify-between">
        <div><h1 className="text-3xl font-semibold">Exams</h1><p className="text-sm text-muted">Set up the marking scheme once, then upload scanned scripts.</p></div>
        <Link href="/exams/new" className="btn-primary">New exam</Link>
      </div>
      {health && health.ai_mode !== "llm" && (
        <p className="border-l-4 border-amber bg-hi/30 px-3 py-2 text-sm">
          Demo mode: no AI key is set on the server. Typed PDFs are read and MCQs and numerical answers are checked, but theory answers use keyword matching and always go to the review queue. Set <code>ANTHROPIC_API_KEY</code> to switch on AI marking and handwriting reading.
        </p>
      )}
      <ErrorNote msg={err} />
      <div className="sheet">
        {exams === null ? <p className="p-6 text-sm text-muted">Loading…</p> : exams.length === 0 ? (
          <Empty title="No exams yet" hint="Create an exam and add its questions and marking scheme." />
        ) : (
          <table className="w-full">
            <thead className="border-b border-graph"><tr><th className="th">Exam</th><th className="th">Course</th><th className="th">Questions</th><th className="th">Scripts</th><th className="th">Waiting for review</th></tr></thead>
            <tbody className="divide-y divide-graph">
              {exams.map((e) => (
                <tr key={e.id} className="hover:bg-desk/60">
                  <td className="td"><Link className="font-medium underline decoration-graph underline-offset-4 hover:decoration-pen" href={`/exams/${e.id}`}>{e.title}</Link></td>
                  <td className="td text-muted">{e.course_code || "-"}</td>
                  <td className="td">{e.question_count} ({e.max_marks} marks)</td>
                  <td className="td">{e.submission_count}</td>
                  <td className="td">{e.pending_reviews ? <span className="font-semibold text-pen">{e.pending_reviews}</span> : <span className="text-muted">0</span>}</td>
                </tr>
              ))}
            </tbody>
          </table>
        )}
      </div>
    </div>
  );
}
export default function Page() { return <Shell><Dashboard /></Shell>; }
