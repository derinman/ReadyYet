// PROTOTYPE, throw away. Question: what should the 好了沒 logo look like?
// Four logo variants on the existing home route "/", switchable via ?variant=A|B|C|D.
// Each variant is shown where the logo will really live: tab icon (favicon), the home
// heading, the Customer's Board heading and the Vendor screen heading.
import { useEffect, useState, type ReactNode } from "react";

type Logo = { key: string; name: string; Mark: (p: { size: number }) => ReactNode; wordmark: boolean };

// A: a 號碼牌 (the plastic number card) with punched notches, a check inside.
function TicketMark({ size }: { size: number }) {
  return (
    <svg width={size} height={size} viewBox="0 0 64 64" aria-hidden>
      <path
        d="M8 14h48v12a6 6 0 0 0 0 12v12H8V38a6 6 0 0 0 0-12z"
        fill="#facc15"
      />
      <path d="M22 32l7 7 13-14" stroke="#0a0a0a" strokeWidth="6" fill="none" strokeLinecap="round" strokeLinejoin="round" />
    </svg>
  );
}

// B: a speech bubble, the Vendor calling out "好了沒？" / the Customer asking it.
function BubbleMark({ size }: { size: number }) {
  return (
    <svg width={size} height={size} viewBox="0 0 64 64" aria-hidden>
      <path d="M8 10h48a4 4 0 0 1 4 4v28a4 4 0 0 1-4 4H28l-12 10v-10H8a4 4 0 0 1-4-4V14a4 4 0 0 1 4-4z" fill="#34d399" />
      <text x="32" y="36" textAnchor="middle" fontSize="22" fontWeight="900" fill="#052e16">好了</text>
    </svg>
  );
}

// C: a bell with ring waves, the ready alert a Customer hears.
function BellMark({ size }: { size: number }) {
  return (
    <svg width={size} height={size} viewBox="0 0 64 64" aria-hidden>
      <circle cx="32" cy="32" r="30" fill="#f97316" />
      <path d="M32 14a12 12 0 0 0-12 12v10l-4 6h32l-4-6V26a12 12 0 0 0-12-12z" fill="#fff7ed" />
      <circle cx="32" cy="47" r="4" fill="#fff7ed" />
      <path d="M12 20a24 24 0 0 0 0 20M52 20a24 24 0 0 1 0 20" stroke="#fff7ed" strokeWidth="3" fill="none" strokeLinecap="round" />
    </svg>
  );
}

// D: a red 印章 seal stamped on the order, the three characters set vertically.
function SealMark({ size }: { size: number }) {
  return (
    <svg width={size} height={size} viewBox="0 0 64 64" aria-hidden>
      <rect x="4" y="4" width="56" height="56" rx="10" fill="#dc2626" transform="rotate(-6 32 32)" />
      <rect x="10" y="10" width="44" height="44" rx="6" fill="none" stroke="#fef2f2" strokeWidth="2.5" transform="rotate(-6 32 32)" />
      <g transform="rotate(-6 32 32)" fill="#fef2f2" fontWeight="900" textAnchor="middle">
        <text x="23" y="30" fontSize="17">好</text>
        <text x="23" y="49" fontSize="17">了</text>
        <text x="42" y="40" fontSize="19">沒</text>
      </g>
    </svg>
  );
}

const LOGOS: Logo[] = [
  { key: "A", name: "號碼牌", Mark: TicketMark, wordmark: true },
  { key: "B", name: "對話框", Mark: BubbleMark, wordmark: true },
  { key: "C", name: "提示鈴", Mark: BellMark, wordmark: true },
  { key: "D", name: "印章", Mark: SealMark, wordmark: false },
];

function Brand({ logo, size, text }: { logo: Logo; size: number; text: string }) {
  return (
    <span className="inline-flex items-center gap-2">
      <logo.Mark size={size} />
      {logo.wordmark && <span className={text}>好了沒</span>}
    </span>
  );
}

export default function LogoPrototype({ variant }: { variant: string }) {
  const logo = LOGOS.find((l) => l.key === variant) ?? LOGOS[0];
  return (
    <main className="min-h-dvh bg-neutral-950 p-6 pb-24 text-neutral-100">
      <p className="mb-6 text-xs text-neutral-500">PROTOTYPE：logo 變體 {logo.key}（{logo.name}）</p>

      <section className="mb-8">
        <h2 className="mb-2 text-sm text-neutral-400">分頁圖示</h2>
        <div className="flex items-end gap-4">
          <div className="flex items-center gap-2 rounded-t-lg bg-neutral-800 px-3 py-2 text-sm">
            <logo.Mark size={16} /> 好了沒
          </div>
          <logo.Mark size={32} />
          <logo.Mark size={64} />
          <logo.Mark size={128} />
        </div>
      </section>

      <section className="mb-8 rounded-lg border border-neutral-800 p-6">
        <h2 className="mb-3 text-sm text-neutral-400">首頁</h2>
        <h1 className="text-3xl font-bold"><Brand logo={logo} size={40} text="text-3xl font-bold" /></h1>
        <ul className="mt-4 space-y-2 text-neutral-300">
          <li><a className="underline" href="/vendor">攤商畫面</a></li>
          <li>API 文件：<a className="underline" href="/docs">/docs</a></li>
        </ul>
      </section>

      <div className="grid gap-6 md:grid-cols-2">
        <section className="rounded-lg border border-neutral-800 p-4">
          <h2 className="mb-3 text-sm text-neutral-400">顧客：認領中</h2>
          <h1 className="text-2xl font-bold"><Brand logo={logo} size={32} text="text-2xl font-bold" /></h1>
          <p className="mt-2 text-neutral-300">正在認領號碼牌…</p>
        </section>
        <section className="rounded-lg border border-neutral-800 p-4">
          <h2 className="mb-3 text-sm text-neutral-400">攤商畫面</h2>
          <div className="flex items-center justify-between">
            <Brand logo={logo} size={28} text="text-lg font-bold" />
            <button className="rounded border border-neutral-700 px-3 py-1 text-sm">登出</button>
          </div>
          <h1 className="mt-4 text-2xl font-bold">攤商登入</h1>
        </section>
      </div>

      <PrototypeSwitcher variants={LOGOS.map((l) => [l.key, l.name])} current={logo.key} />
    </main>
  );
}

function PrototypeSwitcher({ variants, current }: { variants: string[][]; current: string }) {
  const [, rerender] = useState(0);
  const i = variants.findIndex(([k]) => k === current);
  const go = (step: number) => {
    const [next] = variants[(i + step + variants.length) % variants.length];
    const url = new URL(window.location.href);
    url.searchParams.set("variant", next);
    window.history.replaceState(null, "", url);
    rerender((n) => n + 1);
    window.dispatchEvent(new Event("prototype-variant"));
  };
  useEffect(() => {
    const onKey = (e: KeyboardEvent) => {
      const t = e.target as HTMLElement;
      if (t.closest("input, textarea, [contenteditable]")) return;
      if (e.key === "ArrowLeft") go(-1);
      if (e.key === "ArrowRight") go(1);
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  });
  return (
    <div className="fixed bottom-4 left-1/2 flex -translate-x-1/2 items-center gap-3 rounded-full bg-white px-4 py-2 text-sm font-medium text-black shadow-2xl">
      <button onClick={() => go(-1)} aria-label="上一個">←</button>
      <span>{current}（{variants[i]?.[1]}）</span>
      <button onClick={() => go(1)} aria-label="下一個">→</button>
    </div>
  );
}
