import { fmt } from "@/lib/api";

/** The memorable bit: the awarded mark, circled in red pen like on a real script. */
export function Mark({ value, max, small }: { value: number; max: number; small?: boolean }) {
  const s = small ? "h-12 w-12 text-lg" : "h-[72px] w-[72px] text-3xl";
  return (
    <div className="inline-flex flex-col items-center">
      <div className={`grid place-items-center border-2 border-pen font-serif font-semibold text-pen ${s}`}
        style={{ borderRadius: "52% 48% 55% 45% / 48% 54% 46% 52%", transform: "rotate(-4deg)" }}>
        {fmt(value)}
      </div>
      <div className="mt-1 text-xs text-muted">out of {fmt(max)}</div>
    </div>
  );
}

const STATUS: Record<string, [string, string]> = {
  queued: ["bg-muted", "Queued"], processing: ["bg-amber", "Reading and marking"],
  graded: ["bg-tick", "Marked"], needs_review: ["bg-pen", "Needs your review"], failed: ["bg-pen", "Failed"],
  auto_accepted: ["bg-tick", "Auto-accepted"], pending_review: ["bg-pen", "Needs review"], reviewed: ["bg-tick", "Reviewed"],
};
export function Status({ value }: { value: string }) {
  const [c, t] = STATUS[value] || ["bg-muted", value];
  return <span className="inline-flex items-center gap-1.5 text-xs"><span className={`h-2 w-2 ${c}`} />{t}</span>;
}

export function Conf({ value }: { value: number }) {
  const p = Math.round(value * 100);
  const c = value >= 0.8 ? "bg-tick" : value >= 0.5 ? "bg-amber" : "bg-pen";
  return (
    <span className="inline-flex items-center gap-2 text-xs text-muted" title="How sure the system is about this mark">
      <span className="h-1.5 w-16 bg-graph"><span className={`block h-full ${c}`} style={{ width: `${p}%` }} /></span>{p}%
    </span>
  );
}

export function ErrorNote({ msg }: { msg: string }) {
  return msg ? <p role="alert" className="border-l-4 border-pen bg-pen/5 px-3 py-2 text-sm text-pen">{msg}</p> : null;
}

export function Empty({ title, hint }: { title: string; hint?: string }) {
  return <div className="px-6 py-12 text-center"><p className="font-serif text-lg">{title}</p>{hint && <p className="mt-1 text-sm text-muted">{hint}</p>}</div>;
}
