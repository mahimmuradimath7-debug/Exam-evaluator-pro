"use client";
import Link from "next/link";
import { usePathname, useRouter } from "next/navigation";
import { createContext, useContext, useEffect, useState } from "react";
import { api, getToken, setToken, User } from "@/lib/api";

const Ctx = createContext<User | null>(null);
export const useUser = () => useContext(Ctx)!;

export default function Shell({ children }: { children: React.ReactNode }) {
  const router = useRouter();
  const path = usePathname();
  const [user, setUser] = useState<User | null>(null);
  const [queue, setQueue] = useState<number | null>(null);

  useEffect(() => {
    if (!getToken()) { router.replace("/login"); return; }
    api<User>("/api/auth/me").then(setUser).catch(() => router.replace("/login"));
  }, [router]);

  useEffect(() => {
    if (user) api<any[]>("/api/review-queue").then((q) => setQueue(q.length)).catch(() => {});
  }, [user, path]);

  if (!user) return <div className="p-10 text-sm text-muted">Loading…</div>;
  const link = (href: string, label: string, extra?: React.ReactNode) => {
    const on = href === "/" ? path === "/" : path.startsWith(href);
    return (
      <Link href={href} className={`flex items-center gap-2 border-b-2 px-1 py-4 text-sm ${on ? "border-pen font-semibold" : "border-transparent text-muted hover:text-ink"}`}>
        {label}{extra}
      </Link>
    );
  };
  return (
    <Ctx.Provider value={user}>
      <header className="border-b border-graph bg-sheet">
        <div className="mx-auto flex max-w-6xl items-center gap-8 px-5">
          <Link href="/" className="flex items-center gap-2 py-3">
            <span className="grid h-7 w-7 place-items-center rounded-full border-2 border-pen font-serif text-sm font-semibold text-pen" style={{ borderRadius: "52% 48% 55% 45% / 48% 54% 46% 52%" }}>A</span>
            <span className="font-serif text-xl font-semibold">Script Desk</span>
          </Link>
          <nav className="flex gap-6">
            {link("/", "Exams")}
            {link("/review", "Review queue", queue ? <span className="rounded-full bg-pen px-1.5 text-xs font-semibold text-white">{queue}</span> : null)}
          </nav>
          <div className="ml-auto flex items-center gap-3 text-sm">
            <span className="text-muted">{user.name}</span>
            <button className="btn-ghost" onClick={() => { setToken(null); router.replace("/login"); }}>Sign out</button>
          </div>
        </div>
      </header>
      <main className="mx-auto max-w-6xl px-5 py-8">{children}</main>
    </Ctx.Provider>
  );
}
