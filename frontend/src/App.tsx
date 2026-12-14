import Logo from "./Logo";
import BoardPage from "./board/BoardPage";
import ClaimPage from "./board/ClaimPage";
import VendorScreen from "./vendor/VendorScreen";

// Routing by path, no router library: FastAPI serves index.html for every
// extensionless non-/api path, so each page is chosen here from location.pathname.
// Add a page by adding a branch.
export default function App() {
  const path = window.location.pathname.replace(/\/+$/, "") || "/";
  if (path === "/vendor") return <VendorScreen />;
  const claim = path.match(/^\/claim\/([A-Za-z0-9_-]+)$/);
  if (claim) return <ClaimPage code={claim[1]} />;
  const board = path.match(/^\/board\/(\d+)$/);
  if (board) return <BoardPage marketId={Number(board[1])} />;
  return <Home />;
}

function Home() {
  return (
    <main className="min-h-dvh bg-neutral-950 p-6 text-neutral-100">
      <h1 className="flex items-center gap-3 text-3xl font-bold">
        <Logo className="size-10" />
        好了沒
      </h1>
      <ul className="mt-4 space-y-2 text-neutral-300">
        <li>
          <a className="underline" href="/vendor">攤商畫面</a>
        </li>
        <li>
          API 文件：<a className="underline" href="/docs">/docs</a>
        </li>
      </ul>
    </main>
  );
}
