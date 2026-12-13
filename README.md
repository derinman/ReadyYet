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
