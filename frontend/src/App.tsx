import VendorScreen from "./vendor/VendorScreen";

// Routing by path, no router library: FastAPI serves index.html for every
// extensionless non-/api path, so each page is chosen here from location.pathname.
// Add a page by adding a branch (e.g. /claim/<code>, /board).
export default function App() {
  const path = window.location.pathname.replace(/\/+$/, "") || "/";
  if (path === "/vendor") return <VendorScreen />;
  return <Home />;
}

function Home() {
  return (
    <main className="min-h-dvh bg-neutral-950 p-6 text-neutral-100">
      <h1 className="text-3xl font-bold">好了沒 ReadyYet</h1>
      <ul className="mt-4 space-y-2 text-neutral-300">
        <li>
          <a className="underline" href="/vendor">Vendor 畫面</a>
        </li>
        <li>
          API 文件：<a className="underline" href="/docs">/docs</a>
        </li>
      </ul>
    </main>
  );
}
