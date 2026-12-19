"use client";
import { useEffect, useState } from "react";
import { useRouter } from "next/navigation";
import { api, setToken } from "@/lib/api";
import { ErrorNote } from "@/components/ui";

export default function Login() {
  const router = useRouter();
  const [boot, setBoot] = useState<boolean | null>(null);
  const [f, setF] = useState({ name: "", email: "", password: "" });
  const [err, setErr] = useState("");
  const [busy, setBusy] = useState(false);

  useEffect(() => { api("/api/auth/status").then((s) => setBoot(s.needs_bootstrap)).catch((e) => { setBoot(false); setErr(e.message); }); }, []);

  async function submit(e: React.FormEvent) {
    e.preventDefault(); setBusy(true); setErr("");
    try {
      const r = boot
        ? await api("/api/auth/bootstrap", { body: { ...f, role: "admin" } })
        : await api("/api/auth/login", { body: { email: f.email, password: f.password } });
      setToken(r.token); router.replace("/");
    } catch (e: any) { setErr(e.message); } finally { setBusy(false); }
  }

  return (
    <div className="grid min-h-screen place-items-center px-4">
      <form onSubmit={submit} className="sheet w-full max-w-sm space-y-4 p-7">
        <h1 className="text-3xl font-semibold">Script Desk</h1>
        <p className="text-sm text-muted">{boot ? "Create the admin account for your institute. This only appears once." : "Sign in to mark scripts."}</p>
        {boot && <div><label className="label" htmlFor="n">Your name</label><input id="n" className="field" required value={f.name} onChange={(e) => setF({ ...f, name: e.target.value })} /></div>}
        <div><label className="label" htmlFor="e">Email</label><input id="e" type="email" className="field" required value={f.email} onChange={(e) => setF({ ...f, email: e.target.value })} /></div>
        <div><label className="label" htmlFor="p">Password</label><input id="p" type="password" className="field" required minLength={boot ? 8 : 1} value={f.password} onChange={(e) => setF({ ...f, password: e.target.value })} />{boot && <p className="mt-1 text-xs text-muted">At least 8 characters.</p>}</div>
        <ErrorNote msg={err} />
        <button className="btn-primary w-full" disabled={busy || boot === null}>{busy ? "Please wait…" : boot ? "Create admin account" : "Sign in"}</button>
      </form>
    </div>
  );
}
