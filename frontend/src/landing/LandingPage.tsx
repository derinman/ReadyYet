import { useId, useState, type ReactNode } from "react";
import Wordmark from "../Wordmark";
import aiAndSecurity from "../../../docs/ai-and-security.md?raw";
import proposal from "../../../docs/proposal.md?raw";
import AssumptionBadge from "./AssumptionBadge";
import MarkdownDocument from "./MarkdownDocument";

// The page at "/": a product page for Organizers and Vendors first, then
// 評審導覽 for reviewers, with deliverables A–D. The hero runs intro, demo
// video, then 親自試用 (the reviewer's try-it steps) right above the
// 試用攤商畫面 button; there is no jump bar, but #reviewer-guide still lands on
// 評審導覽 for links from outside. Headings and button labels stay Chinese,
// body text may use Latin (RY_22).

// Each step's screenshot is the top of a still from the real app
// (`uv run --group stills stills`), downscaled to 360 px wide (RY_28).
const HOW_STEPS = [
  {
    title: "攤商按「＋」發號碼牌",
    body: "畫面上馬上出現一張 QR code。",
    shot: { src: "/screens/02-vendor-qr-code.webp", alt: "攤商畫面：評審試用攤的 1 號和它的 QR code" },
  },
  {
    title: "顧客用相機掃描認領",
    body: "不用下載 App，也不用註冊，手機上就有「我的號碼牌」。",
    shot: { src: "/screens/03-board-waiting.webp", alt: "顧客的「我的號碼牌」：評審試用攤 1 號，製作中，下面是攤位地圖" },
  },
  {
    title: "餐好了，手機叫你",
    body: "攤商按「可取餐」，幾秒內顧客的手機就會震動、響起提示音。",
    shot: { src: "/screens/06-board-ready.webp", alt: "顧客的「我的號碼牌」：評審試用攤 1 號，可取餐" },
  },
];

// Built by `uv run --group stills video` into public/video/ (gitignored), so
// the site serves it itself; no third-party player (RY_28).
const DEMO_VIDEO = "/video/readyyet-demo.mp4";

// The shared diagrams in public/diagrams/, also used by the video build (RY_22).
const FLOW_DIAGRAM = {
  src: "/diagrams/core-flow.svg",
  alt: "號碼牌流程圖：攤商按「＋」發號碼牌，畫面出現一次性 QR code；顧客用手機相機掃描認領，號碼牌出現在「我的號碼牌」；攤商按「可取餐」，顧客的手機震動、響提示音。",
};

const SECURITY_DIAGRAM = {
  src: "/diagrams/security.svg",
  alt: "四項資安風險與保護方式：偷看別人的「我的號碼牌」，靠只認手機裡的隨機憑證擋下；認領不屬於自己的號碼牌，靠 QR code 隨機、只能認領一次、亂猜限次數；攤商動到別攤的號碼牌，靠必須登入且只能動自己的號碼牌；猜攤商的密碼，靠同一網路錯 5 次就暫時鎖住。",
};

const AUDIENCES = [
  { who: "主辦單位", body: "攤位前比較不會擠成一團，走道順了，顧客逛得也舒服；付一筆費用全場攤商都能用，不必每攤自己買呼叫器。" },
  { who: "攤商", body: "不用一直停下來回答「好了沒」、喊號喊到沒聲音，也不用收牌、洗牌；一支手機或平板就能發號碼牌，現金、LINE Pay 照收。" },
  { who: "顧客", body: "點完餐就去逛，不必守在攤位前；好幾攤的號碼牌都在同一頁，好了再照地圖走回去拿。" },
];

const TRY_STEPS = [
  "用電腦打開「攤商畫面」，以信中附上的評審帳號登入「評審試用攤」。",
  "按「＋」發一張號碼牌，畫面會出現 QR code。",
  "拿手機相機掃描 QR code 認領，手機會打開「我的號碼牌」。",
  "回到電腦按「可取餐」，幾秒內手機就會震動並響起提示音。",
];

const LINKS = [
  { label: "原始碼", href: "https://github.com/derinman/ReadyYet", note: "GitHub 上的完整程式碼，README 寫了怎麼在本機跑起來、怎麼跑測試。" },
  { label: "工作看板", href: "https://trello.com/b/e0hdmEW3", note: "Trello 上從規格到實作的每張卡片。看板當初就用英文寫，是開發當下的原始紀錄，所以保留原樣。" },
  { label: "API 文件", href: "/docs", note: "Swagger 互動文件，不開前端也能把號碼牌流程從頭跑一遍。" },
];

// Each section is labelled by its own heading, so it is a named region.
function Section({ id, title, children }: { id?: string; title: string; children: ReactNode }) {
  const headingId = useId();
  return (
    <section id={id} aria-labelledby={headingId} className="mx-auto max-w-3xl scroll-mt-4 px-6 py-12">
      <h2 id={headingId} className="mb-6 text-xl font-bold">
        {title}
      </h2>
      {children}
    </section>
  );
}

/** One part of 評審導覽, headed by the deliverable letter, then its Chinese name. */
function GuidePart({ letter, title, children }: { letter: string; title: string; children: ReactNode }) {
  const headingId = useId();
  return (
    <section aria-labelledby={headingId}>
      <h3 id={headingId} className="mt-12 mb-4 text-lg font-bold">
        <span className="text-amber-400">{letter}</span> {title}
      </h3>
      {children}
    </section>
  );
}

function Diagram({ src, alt }: { src: string; alt: string }) {
  return <img src={src} alt={alt} width={1600} height={900} className="h-auto w-full rounded-lg" />;
}

/** The demo video, or a placeholder when the file is missing or can't play,
 * so the slot never shows a dead black player. */
function DemoVideo() {
  const [failed, setFailed] = useState(false);
  if (failed) {
    return (
      <div className="flex aspect-video w-full items-center justify-center rounded-lg border border-dashed border-neutral-700 bg-neutral-900 p-6 text-center text-neutral-400">
        影片還在準備中，完成後會放在這裡。
      </div>
    );
  }
  return (
    <video
      src={DEMO_VIDEO}
      controls
      preload="metadata"
      playsInline
      width={1920}
      height={1080}
      onError={() => setFailed(true)}
      className="aspect-video h-auto w-full rounded-lg bg-neutral-900"
    />
  );
}

/** The reviewer's try-it steps, right above the 試用攤商畫面 button. */
function TrySection() {
  const headingId = useId();
  return (
    <section id="try" aria-labelledby={headingId} className="mx-auto max-w-3xl scroll-mt-4 px-6 pt-10 pb-8">
      <h2 id={headingId} className="mb-4 text-xl font-bold">
        親自試用
      </h2>
      <ol className="list-decimal space-y-2 pl-6">
        {TRY_STEPS.map((step) => (
          <li key={step}>{step}</li>
        ))}
      </ol>
      <p className="mt-3 text-sm text-neutral-400">
        同一個網路連續輸錯 5 次密碼，最多要等 10 分鐘才能再登入；如果同事剛好打錯，稍等一下再試就好。
      </p>
    </section>
  );
}

export default function LandingPage() {
  return (
    <main className="min-h-dvh bg-neutral-950 text-neutral-100">
      <header className="mx-auto max-w-3xl px-6 pt-12 pb-8">
        <Wordmark size="large" />
        <p className="mt-6 text-2xl leading-snug font-bold sm:text-3xl">
          餐好了，手機會叫你
        </p>
        <p className="mt-4 leading-relaxed text-neutral-300">
          在市集裡，不必再守在攤位前、一直探頭問「好了沒」。攤商按一下「＋」就發出號碼牌，顧客用手機相機一掃就認領，不用下載 App；餐點好了，手機會震動提醒。
        </p>
      </header>

      <section id="video" aria-label="成果展示影片" className="mx-auto max-w-3xl scroll-mt-4 px-6">
        <DemoVideo />
      </section>

      <TrySection />

      <div className="mx-auto max-w-3xl px-6">
        <div className="flex flex-wrap gap-3">
          <a href="/vendor" className="rounded-lg bg-amber-400 px-5 py-3 font-semibold text-black">
            試用攤商畫面
          </a>
          <a href="#how" className="rounded-lg border border-neutral-700 px-5 py-3">
            怎麼運作
          </a>
        </div>
      </div>

      <Section id="how" title="怎麼運作">
        <Diagram {...FLOW_DIAGRAM} />
        <ol className="mt-6 grid gap-4 sm:grid-cols-3">
          {HOW_STEPS.map((step, i) => (
            <li key={step.title} className="rounded-lg border border-neutral-800 p-4">
              <div className="text-3xl font-bold text-amber-400">{i + 1}</div>
              <p className="mt-2 font-semibold">{step.title}</p>
              <p className="mt-1 text-sm text-neutral-400">{step.body}</p>
              <img
                src={step.shot.src}
                alt={step.shot.alt}
                width={360}
                height={576}
                loading="lazy"
                className="mt-3 h-auto w-full rounded-lg border border-neutral-800"
              />
            </li>
          ))}
        </ol>
      </Section>

      <Section title="給誰用">
        <div className="grid gap-4 sm:grid-cols-3">
          {AUDIENCES.map(({ who, body }) => (
            <div key={who} className="rounded-lg border border-neutral-800 p-4">
              <h3 className="font-semibold">{who}</h3>
              <p className="mt-2 text-sm leading-relaxed text-neutral-400">{body}</p>
            </div>
          ))}
        </div>
        <p className="mt-6 text-sm text-neutral-300">
          <AssumptionBadge />
          由主辦單位按場次付費，攤商和顧客完全免費。第一場免費試辦，之後每個市集日約 3,000 元、最多 30 攤；實際價格要先跟幾位主辦單位談過才定得下來。
        </p>
      </Section>

      <section id="reviewer-guide" className="scroll-mt-4 border-t-4 border-amber-400 bg-neutral-900/40">
        <div className="mx-auto max-w-3xl px-6 py-12">
          <h2 className="text-2xl font-bold">評審導覽</h2>
          <p className="mt-2 text-neutral-400">
            以下依繳交項目 A 到 D 排列。還沒試用的話，
            <a href="#try" className="underline">
              親自試用在頁面上方 ↑
            </a>
          </p>

          <GuidePart letter="A" title="產品提案">
            <MarkdownDocument source={proposal} />
          </GuidePart>

          <GuidePart letter="B" title="程式碼與文件">
            <ul className="space-y-3">
              {LINKS.map((link) => (
                <li key={link.label}>
                  <a href={link.href} className="font-semibold underline">
                    {link.label}
                  </a>
                  <span className="ml-2 text-sm text-neutral-400">{link.note}</span>
                </li>
              ))}
            </ul>
          </GuidePart>

          <GuidePart letter="C" title="AI 使用與資安紀錄">
            <Diagram {...SECURITY_DIAGRAM} />
            <MarkdownDocument source={aiAndSecurity} />
          </GuidePart>

          <GuidePart letter="D" title="成果展示">
            <p>
              影片就在頁面上方，
              <a href="#video" className="underline">
                回到影片 ↑
              </a>
            </p>
          </GuidePart>
        </div>
      </section>
    </main>
  );
}
