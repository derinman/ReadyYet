import BoardPage from "./board/BoardPage";
import ClaimPage from "./board/ClaimPage";
import LandingPage from "./landing/LandingPage";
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
  return <LandingPage />;
}
