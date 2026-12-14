// PROTOTYPE, throw away. Question: what should the landing page at "/" look like?
// Three structurally different variants on the existing home route, dev-only,
// switchable via ?variant=A|B|C (or ← → keys). All text is placeholder (〔…〕).
// Agreed content: product pitch for Organizers/Vendors first; 「評審請由此」 jump link;
// try-it path (評審試用攤); 評審導覽 with proposal A (with 【假設】 badges) and the
// AI & security record C inline, video D, and links 原始碼 / 工作看板 / API 文件.
import { useEffect, useState, type ReactNode } from "react";
import Wordmark from "../Wordmark";

const LINKS = [
  { label: "原始碼", href: "https://github.com/derinman/ReadyYet", note: "GitHub，README 有啟動方式與驗收步驟" },
  { label: "工作看板", href: "https://trello.com/b/e0hdmEW3", note: "開發過程的卡片紀錄（英文，保留原貌）" },
  { label: "API 文件", href: "/docs", note: "可在 Swagger 上走完整個號碼牌流程" },
];

// ---------- shared bits (small on purpose; layouts are NOT shared) ----------

function Ph({ children, lines = 1 }: { children: ReactNode; lines?: number }) {
  return (
    <div className="rounded border border-dashed border-neutral-600 bg-neutral-900/60 px-3 py-2 text-sm text-neutral-400">
      〔{children}〕
      {Array.from({ length: lines - 1 }, (_, i) => (
        <div key={i} className="mt-2 h-2 rounded bg-neutral-800" style={{ width: `${90 - i * 12}%` }} />
      ))}
    </div>
  );
}

function Assume({ children }: { children: ReactNode }) {
  return (
    <span>
      <span className="mr-1 rounded bg-amber-400/15 px-1.5 py-0.5 text-xs font-semibold text-amber-300 ring-1 ring-amber-400/40">
        假設
      </span>
      {children}
    </span>
  );
}

function VideoBox() {
  return (
    <div className="flex aspect-video w-full items-center justify-center rounded-lg border border-dashed border-neutral-600 bg-neutral-900 text-neutral-400">
      <div className="text-center">
        <div className="text-4xl">▶</div>
        <div className="mt-2 text-sm">〔成果展示影片，約 4 分鐘，無聲、字幕燒入〕</div>
      </div>
    </div>
  );
}

const TRY_STEPS = [
  "在電腦開啟「攤商畫面」，用信中的評審帳號登入「評審試用攤」",
  "按「＋」產生號碼牌，畫面出現 QR code",
  "用手機相機掃描 QR code（認領），手機打開「我的號碼牌」",
  "回到電腦按「可取餐」，幾秒內手機震動並發出聲音",
];

function Proposal({ compact = false }: { compact?: boolean }) {
  const qs: [string, ReactNode][] = [
    ["Q1 誰需要它？", <><Ph lines={3}>具體使用者、情境、目前做法與代價；區分觀察與假設</Ph><p className="mt-2 text-sm"><Assume>〔例：一個攤位尖峰每小時被問「好了沒」約 N 次〕</Assume></p></>],
    ["Q2 你的創意是什麼？", <Ph lines={3}>一句話價值；至少兩個競品／替代方式比較與連結</Ph>],
    ["Q3 如何縮小範圍？", <Ph lines={3}>一條核心流程、三項核心功能、刻意不做（點餐、付款、App）與理由</Ph>],
    ["Q4 如何進入市場？", <><Ph lines={3}>第一批主辦單位從哪來、資源、成本、風險、首月三個里程碑</Ph><p className="mt-2 text-sm"><Assume>〔例：每場市集 NT$ X〕</Assume></p></>],
    ["Q5 如何驗證有人需要？", <><Ph lines={3}>7～14 天驗證計畫：假設、方法、接觸人數、指標、門檻、失敗時怎麼調整</Ph><p className="mt-2 text-sm"><Assume>〔例：5 位攤商中至少 2 位願意繼續試用〕</Assume></p></>],
  ];
  return (
    <div className={compact ? "space-y-4" : "space-y-6"}>
      {qs.map(([q, body]) => (
        <div key={q}>
          <h4 className="mb-2 font-semibold text-neutral-100">{q}</h4>
          {body}
        </div>
      ))}
      <Ph>參考資料與公開來源</Ph>
    </div>
  );
}

function AiSecurity() {
  return (
    <div className="space-y-6">
      <div>
        <h4 className="mb-2 font-semibold">三項安全風險</h4>
        <div className="overflow-x-auto">
          <table className="w-full min-w-[32rem] text-left text-sm">
            <thead className="text-neutral-400">
              <tr>{["風險", "防護措施", "驗證方式", "實際結果"].map((h) => <th key={h} className="border-b border-neutral-800 py-2 pr-3 font-normal">{h}</th>)}</tr>
            </thead>
            <tbody className="text-neutral-500">
              {[1, 2, 3].map((n) => (
                <tr key={n}>{[0, 1, 2, 3].map((c) => <td key={c} className="border-b border-neutral-900 py-2 pr-3">〔風險 {n}〕</td>)}</tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>
      <div>
        <h4 className="mb-2 font-semibold">AI 協作</h4>
        <div className="space-y-2">
          <Ph lines={2}>AI 哪一次幫我省下最多時間？</Ph>
          <Ph lines={2}>哪一次產生錯誤、不安全或不適合的內容？</Ph>
          <Ph lines={2}>我如何發現並修正？</Ph>
          <Ph lines={2}>2～3 段代表性提示詞：需求、驗證、採納／修正／拒絕的理由</Ph>
        </div>
      </div>
    </div>
  );
}

function LinkList({ inline = false }: { inline?: boolean }) {
  return (
    <ul className={inline ? "flex flex-wrap gap-3" : "space-y-3"}>
      {LINKS.map((l) => (
        <li key={l.label}>
          <a href={l.href} className={inline ? "rounded-full border border-neutral-700 px-4 py-2 text-sm hover:bg-neutral-800" : "font-semibold underline"}>
            {l.label}
          </a>
          {!inline && <span className="ml-2 text-sm text-neutral-400">{l.note}</span>}
        </li>
      ))}
    </ul>
  );
}

// ---------- Variant A: one long story, sections in reading order ----------

function VariantA() {
  return (
    <main className="min-h-dvh bg-neutral-950 text-neutral-100">
      <div className="bg-amber-400 px-4 py-2 text-center text-sm font-semibold text-black">
        <a href="#reviewer">評審請由此 ↓</a>
      </div>
      <header className="mx-auto max-w-3xl px-6 pt-12 pb-16">
        <Wordmark size="large" />
        <p className="mt-6 text-2xl font-bold leading-snug">〔主標：不用再走回攤位問「好了沒」〕</p>
        <div className="mt-4"><Ph lines={2}>副標：一句話說明給主辦單位與攤商的價值</Ph></div>
        <div className="mt-8 flex gap-3">
          <a href="/vendor" className="rounded-lg bg-amber-400 px-5 py-3 font-semibold text-black">試用攤商畫面</a>
          <a href="#how" className="rounded-lg border border-neutral-700 px-5 py-3">怎麼運作</a>
        </div>
        <div id="video" className="mt-10"><VideoBox /></div>
      </header>

      <section id="how" className="mx-auto max-w-3xl px-6 py-12">
        <h2 className="mb-6 text-xl font-bold">怎麼運作</h2>
        <ol className="grid gap-4 sm:grid-cols-3">
          {["攤商按「＋」產生 QR code", "顧客用相機認領，不用裝 App", "好了，顧客手機震動"].map((s, i) => (
            <li key={s} className="rounded-lg border border-neutral-800 p-4">
              <div className="text-3xl font-bold text-amber-400">{i + 1}</div>
              <p className="mt-2">{s}</p>
              <div className="mt-3 h-24 rounded bg-neutral-900 text-center text-xs leading-[6rem] text-neutral-500">〔截圖〕</div>
            </li>
          ))}
        </ol>
      </section>

      <section className="mx-auto max-w-3xl px-6 py-12">
        <h2 className="mb-6 text-xl font-bold">給誰用</h2>
        <div className="grid gap-4 sm:grid-cols-3">
          {["主辦單位", "攤商", "顧客"].map((who) => (
            <div key={who} className="rounded-lg border border-neutral-800 p-4">
              <h3 className="font-semibold">{who}</h3>
              <div className="mt-2"><Ph lines={2}>{who}得到什麼</Ph></div>
            </div>
          ))}
        </div>
        <p className="mt-6 text-sm"><Assume>〔收費：主辦單位按場次付費，攤商與顧客免費；價格待驗證〕</Assume></p>
      </section>

      <section id="reviewer" className="border-t-4 border-amber-400 bg-neutral-900/40">
        <div className="mx-auto max-w-3xl px-6 py-12">
          <h2 className="text-2xl font-bold">評審導覽</h2>
          <p className="mt-2 text-neutral-400">〔一句話：應徵後端工程師；以下依繳交項目 A～D 排列〕</p>

          <h3 className="mt-10 mb-4 text-lg font-bold">親自試用（約 1 分鐘）</h3>
          <ol className="list-decimal space-y-2 pl-6">{TRY_STEPS.map((s) => <li key={s}>{s}</li>)}</ol>
          <p className="mt-3 text-sm text-neutral-400">同一網路連續輸錯密碼 5 次會被暫時鎖住，請稍候再試。</p>

          <h3 className="mt-12 mb-4 text-lg font-bold">A　產品提案</h3>
          <Proposal />

          <h3 className="mt-12 mb-4 text-lg font-bold">B　程式碼與文件</h3>
          <LinkList />

          <h3 className="mt-12 mb-4 text-lg font-bold">C　AI 使用與資安紀錄</h3>
          <AiSecurity />

          <h3 className="mt-12 mb-4 text-lg font-bold">D　成果展示</h3>
          <p>影片放在頁首，<a href="#video" className="underline">回到影片 ↑</a></p>
        </div>
      </section>
    </main>
  );
}

// ---------- Variant B: two-column, sticky table of contents ----------

const B_SECTIONS = [
  ["product", "產品"],
  ["try", "親自試用"],
  ["a", "A 產品提案"],
  ["b", "B 程式碼"],
  ["c", "C AI 與資安"],
  ["d", "D 成果展示"],
] as const;

function VariantB() {
  return (
    <main className="min-h-dvh bg-neutral-950 text-neutral-100">
      <div className="mx-auto flex max-w-6xl gap-10 px-6">
        <nav className="sticky top-0 hidden h-dvh w-56 shrink-0 flex-col py-8 md:flex">
          <Wordmark size="medium" />
          <ul className="mt-8 space-y-1 text-sm">
            {B_SECTIONS.map(([id, label], i) => (
              <li key={id}>
                {i === 1 && <div className="mt-4 mb-2 border-t border-neutral-800 pt-4 text-xs text-amber-400">評審請由此</div>}
                <a href={`#${id}`} className="block rounded px-2 py-1.5 text-neutral-300 hover:bg-neutral-800">{label}</a>
              </li>
            ))}
          </ul>
          <div className="mt-auto"><LinkList /></div>
        </nav>

        <div className="min-w-0 flex-1 py-8">
          {/* mobile: chips instead of the sidebar */}
          <div className="md:hidden">
            <Wordmark size="medium" />
            <div className="mt-4 flex gap-2 overflow-x-auto pb-2 text-sm">
              {B_SECTIONS.map(([id, label]) => (
                <a key={id} href={`#${id}`} className="shrink-0 rounded-full border border-neutral-700 px-3 py-1">{label}</a>
              ))}
            </div>
          </div>

          <section id="product" className="grid items-center gap-8 py-10 lg:grid-cols-[1fr_16rem]">
            <div>
              <p className="text-3xl font-bold leading-snug">〔主標：號碼牌，搬到顧客手機上〕</p>
              <div className="mt-4"><Ph lines={3}>給主辦單位：為什麼你的市集需要它</Ph></div>
              <dl className="mt-6 grid grid-cols-3 gap-3 text-center">
                {["不用裝 App", "不用註冊", "不碰付款"].map((f) => (
                  <div key={f} className="rounded border border-neutral-800 py-3 text-sm">{f}</div>
                ))}
              </dl>
              <p className="mt-4 text-sm"><Assume>〔主辦單位按場次付費；價格待驗證〕</Assume></p>
            </div>
            <div className="mx-auto h-96 w-48 rounded-[2rem] border-4 border-neutral-700 bg-neutral-900 p-3 text-center text-xs text-neutral-500">
              〔手機截圖：我的號碼牌，「可取餐」亮起〕
            </div>
          </section>

          <section id="try" className="scroll-mt-4 border-t border-neutral-800 py-10">
            <h2 className="text-xl font-bold">親自試用</h2>
            <ol className="mt-4 space-y-3">
              {TRY_STEPS.map((s, i) => (
                <li key={s} className="flex gap-3"><span className="flex size-7 shrink-0 items-center justify-center rounded-full bg-amber-400 text-sm font-bold text-black">{i + 1}</span><span>{s}</span></li>
              ))}
            </ol>
            <a href="/vendor" className="mt-6 inline-block rounded-lg bg-amber-400 px-5 py-3 font-semibold text-black">開啟攤商畫面</a>
          </section>

          <section id="a" className="scroll-mt-4 border-t border-neutral-800 py-10">
            <h2 className="mb-6 text-xl font-bold">A　產品提案</h2>
            <Proposal />
          </section>

          <section id="b" className="scroll-mt-4 border-t border-neutral-800 py-10">
            <h2 className="mb-6 text-xl font-bold">B　程式碼與文件</h2>
            <LinkList />
          </section>

          <section id="c" className="scroll-mt-4 border-t border-neutral-800 py-10">
            <h2 className="mb-6 text-xl font-bold">C　AI 使用與資安紀錄</h2>
            <AiSecurity />
          </section>

          <section id="d" className="scroll-mt-4 border-t border-neutral-800 py-10 pb-24">
            <h2 className="mb-6 text-xl font-bold">D　成果展示</h2>
            <VideoBox />
          </section>
        </div>
      </div>
    </main>
  );
}

// ---------- Variant C: try-first, then a collapsed reviewer dossier ----------

function Fold({ tag, title, children, open = false }: { tag: string; title: string; children: ReactNode; open?: boolean }) {
  return (
    <details open={open} className="group rounded-xl border border-neutral-800 bg-neutral-900/40">
      <summary className="flex cursor-pointer list-none items-center gap-3 p-4">
        <span className="flex size-8 items-center justify-center rounded-lg bg-neutral-800 font-bold">{tag}</span>
        <span className="font-semibold">{title}</span>
        <span className="ml-auto text-neutral-500 group-open:rotate-90">›</span>
      </summary>
      <div className="border-t border-neutral-800 p-4">{children}</div>
    </details>
  );
}

function VariantC() {
  const [step, setStep] = useState(0);
  return (
    <main className="min-h-dvh bg-neutral-950 text-neutral-100">
      <header className="flex items-center justify-between px-5 py-4">
        <Wordmark size="small" />
        <a href="#reviewer" className="rounded-full bg-amber-400 px-3 py-1 text-sm font-semibold text-black">評審請由此</a>
      </header>

      <section className="mx-auto max-w-md px-5 pt-6 text-center">
        <p className="text-3xl font-bold leading-snug">〔主標：好了，手機會告訴你〕</p>
        <div className="mt-3"><Ph>一句話：給主辦單位與攤商</Ph></div>
      </section>

      <section className="mx-auto mt-8 max-w-md px-5">
        <div className="rounded-2xl border border-neutral-800 p-5">
          <div className="flex gap-1">
            {TRY_STEPS.map((_, i) => (
              <button key={i} onClick={() => setStep(i)} className={`h-1.5 flex-1 rounded ${i <= step ? "bg-amber-400" : "bg-neutral-800"}`} aria-label={`第 ${i + 1} 步`} />
            ))}
          </div>
          <p className="mt-4 text-sm text-neutral-400">兩分鐘親自試用・第 {step + 1} / {TRY_STEPS.length} 步</p>
          <p className="mt-1 text-lg font-semibold">{TRY_STEPS[step]}</p>
          <div className="mt-4 h-56 rounded-lg bg-neutral-900 text-center text-xs leading-[14rem] text-neutral-500">〔第 {step + 1} 步的截圖〕</div>
          <div className="mt-4 flex gap-2">
            <button onClick={() => setStep((s) => Math.max(0, s - 1))} className="flex-1 rounded-lg border border-neutral-700 py-2">上一步</button>
            {step < TRY_STEPS.length - 1
              ? <button onClick={() => setStep((s) => s + 1)} className="flex-1 rounded-lg bg-amber-400 py-2 font-semibold text-black">下一步</button>
              : <a href="/vendor" className="flex-1 rounded-lg bg-amber-400 py-2 text-center font-semibold text-black">開啟攤商畫面</a>}
          </div>
        </div>
      </section>

      <section className="mx-auto mt-10 grid max-w-md grid-cols-3 gap-2 px-5 text-center text-sm">
        {["主辦單位", "攤商", "顧客"].map((who) => (
          <div key={who} className="rounded-lg border border-neutral-800 p-3"><div className="font-semibold">{who}</div><div className="mt-1 text-xs text-neutral-500">〔一句好處〕</div></div>
        ))}
      </section>
      <p className="mx-auto mt-3 max-w-md px-5 text-center text-sm"><Assume>〔主辦單位按場次付費〕</Assume></p>

      <section id="reviewer" className="mx-auto mt-16 max-w-2xl scroll-mt-4 px-5 pb-24">
        <h2 className="text-xl font-bold">評審導覽</h2>
        <p className="mt-1 text-sm text-neutral-400">〔一句話：應徵後端工程師；點開各項查看〕</p>
        <div className="mt-4"><LinkList inline /></div>
        <div className="mt-6 space-y-3">
          <Fold tag="D" title="成果展示（約 4 分鐘）" open><VideoBox /></Fold>
          <Fold tag="A" title="產品提案：Q1～Q5"><Proposal compact /></Fold>
          <Fold tag="C" title="AI 使用與資安紀錄"><AiSecurity /></Fold>
          <Fold tag="B" title="程式碼與文件"><LinkList /></Fold>
        </div>
      </section>
    </main>
  );
}

// ---------- switcher ----------

const VARIANTS: [string, string, () => ReactNode][] = [
  ["A", "長捲軸故事", VariantA],
  ["B", "雙欄目錄", VariantB],
  ["C", "試用優先＋折疊", VariantC],
];

export default function LandingPrototype({ variant }: { variant: string }) {
  const found = VARIANTS.find(([k]) => k === variant) ?? VARIANTS[0];
  const View = found[2];
  return (
    <>
      <View />
      <PrototypeSwitcher variants={VARIANTS.map(([k, n]) => [k, n])} current={found[0]} />
    </>
  );
}

function PrototypeSwitcher({ variants, current }: { variants: string[][]; current: string }) {
  const i = variants.findIndex(([k]) => k === current);
  const go = (step: number) => {
    const [next] = variants[(i + step + variants.length) % variants.length];
    const url = new URL(window.location.href);
    url.searchParams.set("variant", next);
    window.history.replaceState(null, "", url);
    window.dispatchEvent(new Event("prototype-variant"));
  };
  useEffect(() => {
    const onKey = (e: KeyboardEvent) => {
      if ((e.target as HTMLElement).closest("input, textarea, [contenteditable]")) return;
      if (e.key === "ArrowLeft") go(-1);
      if (e.key === "ArrowRight") go(1);
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  });
  return (
    <div className="fixed bottom-4 left-1/2 z-50 flex -translate-x-1/2 items-center gap-3 rounded-full bg-white px-4 py-2 text-sm font-medium text-black shadow-2xl">
      <button onClick={() => go(-1)} aria-label="上一個">←</button>
      <span>{current}（{variants[i]?.[1]}）</span>
      <button onClick={() => go(1)} aria-label="下一個">→</button>
    </div>
  );
}
