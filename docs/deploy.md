# 部署到 Cloudflare（D1）

同一個 FastAPI app 也能跑在 Cloudflare Python Workers + D1 上，用的是免費方案。只有 `/api/*`、`/docs`、`/openapi.json` 會進到 Python；前端（`frontend/dist`）由 Workers Static Assets 直接提供，其他路徑（例如 `/claim/<code>`、`/board`）一律回 `index.html`。

## 🧩 怎麼接起來

- `src/worker.py`：Worker 的進入點（`wrangler.jsonc` 的 `main`）。
- `src/readyyet/worker_app.py`：第一個請求進來時，從 `env` 取得 D1 binding（`env.DB`）、Worker secret `READYYET_SECRET_KEY` 和 `READYYET_SECURE_COOKIES`（和本機 app 的環境變數同名），並打開 `behind_cloudflare`，讓 Claim 次數限制和登入次數限制改用 `CF-Connecting-IP`（見[次數限制](rate-limits.md)）。
- `src/readyyet/db/d1.py`：D1 adapter，實作和 SQLite 相同的 `Database` 介面，執行 `db/sql.py` 裡同一份參數化 SQL（見 [ADR 0001](adr/0001-plain-parameterized-sql-on-sqlite-and-d1.md)）。D1 回的「UNIQUE constraint failed」會轉成 `UniqueViolation`。
- **密碼**：Workers 的 Pyodide 沒有 `hashlib.pbkdf2_hmac`，所以 `passwords.py` 在那裡改用 WebCrypto（`crypto.subtle`）。一樣是 PBKDF2-SHA256、100,000 次，算出來的位元組相同，兩邊的雜湊可以互通。
- **Seed**：D1 在 Worker 外面沒有 driver，所以 `uv run seed-d1` 把同一份 seed 寫成 SQL 檔（預設 `seed-d1.sql`，已加進 gitignore），再用 `wrangler d1 execute --file` 執行。這個檔案會先刪掉、再重建所有資料表。
- **Secret** 不放在程式碼或 repo 裡：部署時用 `wrangler secret put`，本機用 `.dev.vars`（已加進 gitignore）。

## ⚙️ 環境變數

| 變數 | 預設 | 用途 |
| --- | --- | --- |
| `READYYET_DB_PATH` | `./readyyet.db` | SQLite 檔案的位置 |
| `READYYET_SECRET_KEY` | 每次啟動隨機產生 | Vendor session token、Board token、Claim code 雜湊用的金鑰。部署時必填；沒設定的話，重新啟動後攤商要重新登入 |
| `READYYET_SECURE_COOKIES` | `0` | 設成 `1` 時，cookie（Vendor session cookie `ry_vendor_session`、Board cookie `ry_board_<market_id>`）會加上 Secure。部署在 HTTPS 上時設成 `1`；它不看請求是 http 還是 https |
| `READYYET_BEHIND_CLOUDFLARE` | `0` | 設成 `1` 表示所有請求都經過 Cloudflare：Claim 次數限制和登入次數限制改用 Cloudflare 的 `CF-Connecting-IP` header 當用戶端位址。Worker 一律開啟；本機請保持 `0`，否則任何人都能自己送這個 header 繞過限制 |
| `READYYET_DEMO_PASSWORD` | 無 | seed 時 5 個示範攤商共用的密碼 |
| `READYYET_REVIEWER_PASSWORD` | 無 | seed 時「評審試用攤」（login `reviewer`）的密碼，和示範密碼分開；沒設定時隨機產生並印出 |
| `READYYET_HOST` / `READYYET_PORT` | `127.0.0.1` / `8000` | 啟動的位址 |
| `READYYET_SKIP_BUILD` | 無 | 設成 `1` 時，`uv run serve` 不重新建置前端 |

## 💻 在本機跑（`wrangler dev` + 本機 D1）

需要 uv 和 Node.js（`npx`），不需要 Cloudflare 帳號。

```sh
(cd frontend && npm ci && npm run build)          # 產生 frontend/dist
printf 'READYYET_SECRET_KEY=%s\nREADYYET_SECURE_COOKIES=0\n' "$(python3 -c 'import secrets; print(secrets.token_urlsafe(32))')" > .dev.vars
READYYET_DEMO_PASSWORD=<示範密碼> READYYET_REVIEWER_PASSWORD=<評審密碼> uv run seed-d1   # 沒設定的會隨機產生並印出
uvx --from workers-py pywrangler d1 execute readyyet --local --file seed-d1.sql
uvx --from workers-py pywrangler dev               # http://localhost:8787
```

本機的 D1 存在 `.wrangler/state`，重新啟動後資料還在。要從頭來過，就再跑一次 `d1 execute ... --file seed-d1.sql`。

## 🔥 煙霧測試結果（2026-12-13，wrangler 4.173.1、pywrangler 1.17.10，本機 D1）

用 curl 對 `http://localhost:8787` 送請求，攤商和顧客各用一個 cookie jar（`v.jar`、`c.jar`）。示範密碼用 `READYYET_DEMO_PASSWORD` 設定。

| # | 步驟 | 指令（摘要） | 實際結果 |
| --- | --- | --- | --- |
| 1 | 健康檢查 | `GET /api/health` | 200 `{"status":"ok"}` |
| 2 | 前端與文件路由 | `GET /`、`/docs`、`/openapi.json`、`/claim/abc` | 200 HTML、200 HTML（Swagger）、200 JSON、200 HTML（SPA） |
| 3 | 錯誤密碼 | `POST /api/vendor/sign-in` `{"login":"oyster","password":"wrong"}` | 401 `invalid_credentials` |
| 4 | 攤商登入 | `POST /api/vendor/sign-in`（正確密碼，`-c v.jar`） | 200 `{"id":1,"display_name":"阿婆蚵仔煎"}`；`Set-Cookie: ry_vendor_session=…; HttpOnly; Max-Age=86400; Path=/; SameSite=lax`（`.dev.vars` 設定不加 Secure，所以沒有 Secure；當時的變數名稱是 `COOKIE_SECURE`，之後改名為 `READYYET_SECURE_COOKIES`） |
| 5 | 發號碼牌（兩張） | `POST /api/vendor/tickets` ×2 | 201，號碼 1 和 2，`state: waiting`、`claimed: false`，附 `claim_url` |
| 6 | **不允許的移動** | `POST /api/vendor/tickets/2/ready`（2 號還沒有人認領） | **409** `move_not_allowed`「Only a Waiting Ticket that a Customer has Claimed can be marked Ready.」 |
| 7 | 顧客認領 1 號 | `POST /api/claims` `{"code":"<claim_url 的 code>"}`（`-c c.jar`） | 200 `{"market_id":1,"ticket_id":1}`，設定 `ry_board_1` cookie |
| 8 | 看「我的號碼牌」 | `GET /api/markets/1/board` | 200，1 號 `waiting`（阿婆蚵仔煎），地圖上有這個攤商的 pin |
| 9 | 標為可取餐 | `POST /api/vendor/tickets/1/ready` | 200 `state: ready`、`claimed: true` |
| 10 | 「我的號碼牌」顯示可取餐 | `GET /api/markets/1/board` | 1 號 `ready` |
| 11 | 標為已取餐 | `POST /api/vendor/tickets/1/collected` | 200 `state: collected` |
| 12 | 「我的號碼牌」顯示已取餐 | `GET /api/markets/1/board` | 1 號 `collected` |
| 13 | 沒有 Board cookie | `GET /api/markets/1/board`（不帶 cookie） | 401 `no_board` |
| 14 | 不存在的 Claim code | `POST /api/claims` `{"code":"nope"}` | 404 `unknown_code` |
| 15 | 同時發 6 張號碼牌 | 6 個並行的 `POST /api/vendor/tickets` | 全部 201，號碼 3–8 不重複 |

全部符合預期。`wrangler dev` 的終端機每個請求印一行 `readyyet.request METHOD ROUTE STATUS [vendor:id]`，不含 token 或 Claim code。

## 🚀 部署

已經部署在 <https://readyyet.yiminman.com>（2026-12-14）。`wrangler.jsonc` 已經填好這個 D1 的 `database_id`，並用 `routes` 把 Worker 掛在自訂網域 `readyyet.yiminman.com` 上；Cloudflare 會自動建立 DNS 紀錄和憑證，前提是這個網域在同一個 Cloudflare 帳號裡。部署到自己的帳號時，換掉 `database_id` 和 `routes`。

```sh
npx wrangler login
npx wrangler d1 create readyyet          # 把印出的 database_id 填進 wrangler.jsonc 的 DB binding
python3 -c 'import secrets;print(secrets.token_urlsafe(32))' | uvx --from workers-py pywrangler secret put READYYET_SECRET_KEY
READYYET_DEMO_PASSWORD=<示範密碼> READYYET_REVIEWER_PASSWORD=<評審密碼> uv run seed-d1
uvx --from workers-py pywrangler d1 execute readyyet --remote --file seed-d1.sql
uv run --group stills stills && uv run --group stills video   # 示範影片，見 docs/video.md
(cd frontend && npm ci && npm run build)
uvx --from workers-py pywrangler deploy
```

`wrangler.jsonc` 的 `vars` 已經設定 `READYYET_SECURE_COOKIES=1`，部署後 cookie 都帶 Secure（自訂網域和 `*.workers.dev` 都是 HTTPS）。示範影片的做法見[示範影片怎麼做](video.md)。

**更新已經存在的 D1**：舊版的次數資料表叫 `claim_attempts`，這一版改名為 `failed_attempts`。已經 seed 過舊版的 D1，要在部署這一版之前先改名，不然 Claim 和登入都會回 500：

```sh
uvx --from workers-py pywrangler d1 execute readyyet --remote --command "ALTER TABLE claim_attempts RENAME TO failed_attempts;"
```

重新 seed 也可以，seed 會刪掉舊的 `claim_attempts`，但所有資料也會跟著清空。

## ✅ 線上的煙霧測試

部署後對 <https://readyyet.yiminman.com> 跑了一次煙霧測試（2026-12-14），結果全部符合預期：

- 首頁和 `/docs` 回 200。
- 錯誤密碼回 401 `invalid_credentials`；正確密碼回 200，cookie 帶 `Secure`。
- 發出第 1 號號碼牌；還沒認領就標可取餐，回 409 `move_not_allowed`。
- 認領成功；另一個 Board 再認領同一張，回 409 `already_claimed`。
- 標為可取餐後，「我的號碼牌」顯示「阿婆蚵仔煎 1 號 ready」和 1 個地圖圖釘；標為已取餐回 200。
- 沒有 Board cookie 讀「我的號碼牌」，回 401 `no_board`。

加上登入次數限制後重新部署（2026-12-14，Worker 版本 `cdedb1be`）。部署前先用上面那行 `ALTER TABLE`，把遠端 D1 的 `claim_attempts` 改名為 `failed_attempts`，沒有重新 seed，市集、攤商和號碼牌的資料都沒動。煙霧測試的結果：

- `/api/vendor/sign-in` 在 OpenAPI 裡列出 429。
- 對 `oyster` 連續 5 次錯誤密碼都回 401 `invalid_credentials`，第 6 次回 429 `too_many_sign_ins`。
- 同一個位址用 `chicken` 登入、密碼打錯，仍回一般的 401，不受影響。
- 作者在攤商畫面上確認，鎖住時登不進去，10 分鐘時段結束後同一個帳號可以正常登入。

## 💰 免費方案的限制

免費方案每個請求有 10 ms CPU（等 D1 和網路的時間不算；密碼雜湊走 WebCrypto 的原生實作），每天 100,000 個請求。

「我的號碼牌」每 5 秒更新一次，一個開著的 Board 每小時大約 720 個請求，所以每天大約撐得住 140 個 Board 小時，示範用足夠。【假設】這只算 Board 的更新請求，不含攤商畫面每 5 秒的更新和其他操作，也還沒實測。

實際部署後的 CPU 用量還沒量過。
