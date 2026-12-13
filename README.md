# 好了沒 ReadyYet

一個 Market 裡所有 Vendor 的 Ticket，都顯示在 Customer 的同一個 Board 上。用語見 [GLOSSARY.md](GLOSSARY.md)。

## 需求

- [uv](https://docs.astral.sh/uv/)（會自動安裝 Python 3.12）
- Node.js 20 以上與 npm（建置前端）

## 指令

| 做什麼 | 指令 |
| --- | --- |
| 建立示範資料（會清空並重建資料庫） | `uv run seed` |
| 啟動（先建置前端，再於同一個網址提供 API 與前端） | `uv run serve` |
| 執行測試 | `uv run pytest` |

啟動後：

- 前端：<http://127.0.0.1:8000/>
- Swagger：<http://127.0.0.1:8000/docs>

`uv run seed` 會建立一個示範 Market（Asia/Taipei、每天 05:00 換日、一張 Map 圖）與 5 個 Vendor（含登入帳號與 Map 上的位置）。示範密碼不會存在 repo 裡：若有設定環境變數 `READYYET_DEMO_PASSWORD`，所有 Vendor 都用這組密碼；否則每次 seed 隨機產生並印在終端機上。

### 環境變數

| 變數 | 預設 | 用途 |
| --- | --- | --- |
| `READYYET_DB_PATH` | `./readyyet.db` | SQLite 檔案位置 |
| `READYYET_SECRET_KEY` | 每次啟動隨機產生 | Vendor session token 雜湊用的金鑰（部署時必填；未設定時，重新啟動後 Vendor 要重新登入） |
| `READYYET_SECURE_COOKIES` | `0` | 設為 `1` 時 cookie（如 Vendor session cookie `ry_vendor_session`）加上 Secure。部署在 HTTPS 時設為 `1`；不看請求是 http 或 https |
| `READYYET_DEMO_PASSWORD` | 無 | seed 時所有 Vendor 共用的示範密碼 |
| `READYYET_HOST` / `READYYET_PORT` | `127.0.0.1` / `8000` | 啟動位址 |
| `READYYET_SKIP_BUILD` | 無 | 設為 `1` 時 `uv run serve` 不重新建置前端 |

### Claim 次數限制

為了防止有人猜 Claim code：同一個用戶端位址在 10 分鐘的固定時段內送出 10 個不存在的 Claim code 後，該時段剩下的時間裡，這個位址的所有 Claim 都回 429（`too_many_claims`），Claim 頁會顯示「嘗試太多次了」。只計算不存在的 code，所以很多 Customer 共用同一個位址（電信 NAT、市集 Wi-Fi）正常 Claim 時不會被擋。位址取自 Cloudflare 的 `CF-Connecting-IP` header（本機執行時改用連線來源位址；本機沒有 Cloudflare，這個 header 可被偽造），資料庫只存它的雜湊。次數存在 `claim_attempts` 資料表，所以在 D1 上也能用，不需要其他服務。

前端開發時可另開 `cd frontend && npm run dev`，Vite 會把 `/api` 轉給執行中的 `uv run serve`。

## 專案結構（給開發者）

```
src/readyyet/
  app.py         create_app()：掛上 router、錯誤處理、請求紀錄、前端
  config.py      Settings：從環境變數讀設定
  errors.py      唯一的錯誤格式 ErrorResponse {code, message, field} 與 ApiError
  logging.py     請求紀錄：只記 method、route 樣板、status（不記 token、cookie、路徑參數）
  frontend.py    提供 frontend/dist 的檔案，其他非 /api 路徑回 index.html
  deps.py        FastAPI dependency（get_store、get_clock：取得現在時間，測試可替換）
  ticket_rules.py Ticket 規則（純函式、無 I/O）：Market day、號碼分配、狀態轉換表
  auth.py        Vendor 登入、session cookie、CurrentVendor
  claim_limit.py Claim 次數限制（見上方「Claim 次數限制」）
  routers/       每個功能一個 APIRouter，前綴 /api
  db/
    sql.py       所有 SQL 都在這裡（SQLite 與 D1 共用同一份）
    database.py  非同步的 Database 介面（adapter 要實作的方法）
    sqlite.py    SQLite adapter
    store.py     Store：API 需要的資料操作，用 sql.py 的語句組成
  seed.py        示範資料
  passwords.py   PBKDF2-SHA256 密碼雜湊
frontend/        React + TypeScript + Vite + Tailwind CSS
tests/           pytest：對 app 送 HTTP 請求，每個測試一個新的、已 seed 的 SQLite
```

- 新增功能：在 `routers/` 加一個 `APIRouter(prefix="/api/...")`，在 `app.py` 用 `app.include_router()` 掛上；錯誤一律 `raise ApiError(status, code, message)`，並用 `responses=error_responses(401, 404, ...)` 寫進 OpenAPI。
- 新增查詢：SQL 寫在 `db/sql.py`，值一律用 `?` 參數綁定，再在 `Store` 加一個方法。router 不直接寫 SQL。
- 測試：fixture `client`（`httpx.AsyncClient`）與 `seeded`（示範 Vendor 的 `login` / `password`）見 `tests/conftest.py`。測試只看狀態碼、回應內容與 cookie。
- 時間：fixture `clock` 透過 `app.dependency_overrides[get_clock]` 換成可手動設定的時鐘（預設 2026-12-12 19:00 台北時間），例如 `clock.set_local("2026-12-13 00:30")`。
- 號碼分配不用 transaction（D1 不支援）：先算出下一個號碼再 INSERT，若撞到部分唯一索引 `tickets_live_number` 就重算再試。

## Cloudflare 部署（D1）

同一個 FastAPI app 也能跑在 Cloudflare Python Workers + D1（免費方案）。只有 `/api/*`、`/docs`、`/openapi.json` 會進到 Python；前端（`frontend/dist`）由 Workers Static Assets 直接提供，其他路徑（例如 `/claim/<code>`、`/board`）回 `index.html`。

- `src/worker.py`：Worker 進入點（`wrangler.jsonc` 的 `main`）。
- `src/readyyet/worker_app.py`：第一個請求時從 `env` 取得 D1 binding（`env.DB`）、Worker secret `SESSION_KEY` 與 `COOKIE_SECURE`。
- `src/readyyet/db/d1.py`：D1 adapter，實作與 SQLite 相同的 `Database` 介面，執行 `db/sql.py` 的同一份參數化 SQL（ADR 0001）；D1 的「UNIQUE constraint failed」錯誤轉成 `UniqueViolation`。
- 密碼：Workers 的 Pyodide 沒有 `hashlib.pbkdf2_hmac`，所以 `passwords.py` 在那裡改用 WebCrypto（`crypto.subtle`），同樣是 PBKDF2-SHA256、100,000 次，算出的位元組相同，兩邊的雜湊可以互通。
- Seed：D1 在 Worker 外沒有 driver，所以 `uv run seed-d1` 把同一份 seed 寫成 SQL 檔（預設 `seed-d1.sql`，已 gitignore），再用 `wrangler d1 execute --file` 執行。檔案會先刪除並重建所有資料表。
- Secret 不放在程式碼或 repo：部署時用 `wrangler secret put`，本機用 `.dev.vars`（已 gitignore）。

### 本機執行（`wrangler dev` + 本機 D1）

需要 uv 與 Node.js（`npx`）。不需要 Cloudflare 帳號。

```sh
(cd frontend && npm ci && npm run build)          # 產生 frontend/dist
printf 'SESSION_KEY=%s\nCOOKIE_SECURE=0\n' "$(python3 -c 'import secrets; print(secrets.token_urlsafe(32))')" > .dev.vars
READYYET_DEMO_PASSWORD=<示範密碼> uv run seed-d1   # 不設定時會隨機產生並印出密碼
uvx --from workers-py pywrangler d1 execute readyyet --local --file seed-d1.sql
uvx --from workers-py pywrangler dev               # http://localhost:8787
```

本機 D1 存在 `.wrangler/state`，重新啟動後資料還在；要重來就再跑一次 `d1 execute ... --file seed-d1.sql`。

### 煙霧測試結果（2026-12-13，wrangler 4.173.1、pywrangler 1.17.10，本機 D1）

用 curl 對 `http://localhost:8787` 執行，Vendor 與 Customer 各用一個 cookie jar（`v.jar`、`c.jar`）。示範密碼以 `READYYET_DEMO_PASSWORD` 設定。

| # | 步驟 | 指令（摘要） | 實際結果 |
| --- | --- | --- | --- |
| 1 | 健康檢查 | `GET /api/health` | 200 `{"status":"ok"}` |
| 2 | 前端與文件路由 | `GET /`、`/docs`、`/openapi.json`、`/claim/abc` | 200 HTML、200 HTML（Swagger）、200 JSON、200 HTML（SPA） |
| 3 | 錯誤密碼 | `POST /api/vendor/sign-in` `{"login":"oyster","password":"wrong"}` | 401 `invalid_credentials` |
| 4 | Vendor 登入 | `POST /api/vendor/sign-in`（正確密碼，`-c v.jar`） | 200 `{"id":1,"display_name":"阿婆蚵仔煎"}`；`Set-Cookie: ry_vendor_session=…; HttpOnly; Max-Age=86400; Path=/; SameSite=lax`（`COOKIE_SECURE=0`，所以沒有 Secure） |
| 5 | 發 Ticket（兩張） | `POST /api/vendor/tickets` ×2 | 201，號碼 1 與 2，`state: waiting`、`claimed: false`，附 `claim_url` |
| 6 | **被拒絕的移動** | `POST /api/vendor/tickets/2/ready`（2 號尚未被 Claim） | **409** `move_not_allowed`「Only a Waiting Ticket that a Customer has Claimed can be marked Ready.」 |
| 7 | Customer Claim 1 號 | `POST /api/claims` `{"code":"<claim_url 的 code>"}`（`-c c.jar`） | 200 `{"market_id":1,"ticket_id":1}`，設定 `ry_board_1` cookie |
| 8 | 看 Board | `GET /api/markets/1/board` | 200，1 號 `waiting`（阿婆蚵仔煎），Map 有該 Vendor 的 pin |
| 9 | 標記可取餐 | `POST /api/vendor/tickets/1/ready` | 200 `state: ready`、`claimed: true` |
| 10 | Board 顯示 Ready | `GET /api/markets/1/board` | 1 號 `ready` |
| 11 | 標記已取餐 | `POST /api/vendor/tickets/1/collected` | 200 `state: collected` |
| 12 | Board 顯示 Collected | `GET /api/markets/1/board` | 1 號 `collected` |
| 13 | 沒有 Board cookie | `GET /api/markets/1/board`（不帶 cookie） | 401 `no_board` |
| 14 | 不存在的 Claim code | `POST /api/claims` `{"code":"nope"}` | 404 `unknown_code` |
| 15 | 同時發 6 張 Ticket | 6 個並行的 `POST /api/vendor/tickets` | 全部 201，號碼 3–8 不重複 |

全部符合預期。`wrangler dev` 的終端機每個請求印一行 `readyyet.request METHOD ROUTE STATUS [vendor:id]`，不含 token 或 Claim code。

### 部署到 Cloudflare（尚未執行，需要你的帳號）

```sh
npx wrangler login
npx wrangler d1 create readyyet          # 把印出的 database_id 貼到 wrangler.jsonc
uvx --from workers-py pywrangler secret put SESSION_KEY    # 貼上一組隨機字串
READYYET_DEMO_PASSWORD=<示範密碼> uv run seed-d1
uvx --from workers-py pywrangler d1 execute readyyet --remote --file seed-d1.sql
(cd frontend && npm ci && npm run build)
uvx --from workers-py pywrangler deploy  # 網址為 https://readyyet.<你的子網域>.workers.dev
```

`wrangler.jsonc` 的 `vars` 已設定 `COOKIE_SECURE=1`，部署後 cookie 都帶 Secure（`*.workers.dev` 是 HTTPS）。

免費方案的限制：每個請求 10 ms CPU（D1 與網路等待不算；密碼雜湊走 WebCrypto 原生實作），每天 100,000 個請求。Board 每 5 秒更新一次，一個開著的 Board 每小時約 720 個請求，所以每天約可撐 140 個 Board 小時，示範用足夠。實際部署後的 CPU 用量尚未量測。
