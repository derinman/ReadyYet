# 好了沒 ReadyYet

好了沒把夜市攤位的紙號碼牌換成手機上的號碼牌：攤商按「+」發號，顧客用相機掃 QR code 認領，餐點好了「我的號碼牌」就會震動、響鈴。線上展示在 [readyyet.yiminman.com](https://readyyet.yiminman.com)，攤商畫面在 [/vendor](https://readyyet.yiminman.com/vendor)，API 文件在 [/docs](https://readyyet.yiminman.com/docs)。

## 🚀 快速開始

需要：

- uv，會自動裝好 Python 3.12 以上。
- Node.js 20 以上與 npm，用來建置前端。
- 不需要任何付費服務或帳號，本機用 SQLite。

| 做什麼 | 指令 |
| --- | --- |
| 建立示範資料（會清空並重建資料庫，沒設定的密碼隨機產生並印出） | `uv run seed` |
| 啟動：先建置前端，再在 `http://127.0.0.1:8000` 提供前端與 API | `uv run serve` |
| 跑後端測試 | `uv run pytest` |
| 跑前端測試（第一次先 `npm ci`） | `cd frontend && npm test` |
| 在已經 seed 過的 D1 加上「評審試用攤」，或重設它的密碼 | `READYYET_REVIEWER_PASSWORD=<評審密碼> uv run seed-reviewer > reviewer.sql` |
| 從真的 App 截出影片用的畫面 | `uv run --group stills stills`，見[示範影片怎麼做](docs/video.md) |
| 用截圖、圖表和字幕檔建出示範影片 | `uv run --group stills video`，見[示範影片怎麼做](docs/video.md) |

第一次先 `uv run seed` 再 `uv run serve`，Swagger 在 `/docs`。

`seed-reviewer` 只印出 SQL，不刪資料表，也不動其他攤商和號碼牌。印出的 `reviewer.sql` 已經加進 gitignore，再交給 wrangler 執行；之後再跑一次，就是換密碼：

```sh
uvx --from workers-py pywrangler d1 execute readyyet --remote --file reviewer.sql
```

重建示範影片要先截圖，另外需要 ffmpeg、Playwright 的 Chromium、edge-tts 和中文字型。`stills` 會自己 seed 一個暫存資料庫、自己啟動 App，不碰線上網站。完整的做法和需求寫在[示範影片怎麼做](docs/video.md)。

本機跑起來只需要知道這四個環境變數，其他的見部署文件：

| 變數 | 預設 | 用途 |
| --- | --- | --- |
| `READYYET_DB_PATH` | `./readyyet.db` | SQLite 檔案的位置 |
| `READYYET_SECRET_KEY` | 每次啟動隨機產生 | session、Board token 和 Claim code 雜湊用的金鑰；沒設定的話，重新啟動後攤商要重新登入 |
| `READYYET_DEMO_PASSWORD` | 無 | seed 時 5 個示範攤商共用的密碼；沒設定就隨機產生並印出 |
| `READYYET_REVIEWER_PASSWORD` | 無 | 「評審試用攤」（login `reviewer`）的密碼，和示範密碼分開；`seed-reviewer` 沒有它就不執行 |

## 🧪 測試

- `uv run pytest`：**189 passed**（2026-12-14，本機）
- `npm test`（在 `frontend/`）：**60 passed**（2026-12-14，本機）

兩邊的測試都從使用者碰得到的地方下手：後端對 app 送真正的 HTTP 請求，前端在某個網址 render 整個 App，只換掉 `fetch`。

## ✅ 驗收流程

下面的實際結果，是 2026-12-13 在本機 `uv run seed` + `uv run serve` 之後用 curl 送請求看到的回應，只列狀態碼和重要的欄位。

### 正常流程：發號 → 認領 → 可取餐 → 已取餐

| # | 步驟 | 預期結果 | 實際結果 |
| --- | --- | --- | --- |
| 1 | 攤商 `oyster` 在 `/vendor` 登入 | 200，設定 httpOnly、SameSite=Lax 的 `ry_vendor_session` cookie | 200，`display_name: 阿婆蚵仔煎`，cookie 標了 HttpOnly |
| 2 | 按「+」發號 | 201，1 號、`waiting`、還沒人認領，附一次性的認領網址 | 201，`number: 1`、`state: waiting`、`claimed: false`、`claim_url: /claim/<code>` |
| 3 | 顧客掃 QR code（`POST /api/claims`） | 200，第一次認領時建立「我的號碼牌」和 cookie `ry_board_1` | 200，`market_id: 1`、`ticket_id: 1`，cookie 標了 HttpOnly |
| 4 | 看攤商的清單 | 這張號碼牌顯示已被認領 | 200，1 號 `claimed: true` |
| 5 | 顧客看「我的號碼牌」 | 攤名、號碼、狀態和地圖上的位置 | 200，1 號 `waiting`、`vendor_name: 阿婆蚵仔煎`，地圖上有它的 pin |
| 6 | 攤商按「可取餐」 | 200，`ready`；「我的號碼牌」下一次更新（每 5 秒）就看得到，手機震動、響鈴 | 200，`state: ready`；「我的號碼牌」也回 `ready` |
| 7 | 攤商按「已取餐」 | 200，`collected`，從攤商的清單裡消失 | 200，`state: collected` |

自動化測試：`tests/test_ticket_moves.py::test_full_flow_issue_claim_ready_on_the_board_then_collected`。

### 錯誤流程：號碼牌還沒人認領，就按「可取餐」

顧客沒掃 QR code，系統就沒辦法通知他，所以攤商得自己喊號。

| # | 步驟 | 預期結果 | 實際結果 |
| --- | --- | --- | --- |
| 1 | 攤商登入、發一張號碼牌，沒有人認領 | 201，`waiting`、`claimed: false` | 201，`number: 1`、`state: waiting`、`claimed: false` |
| 2 | 攤商按「可取餐」（`POST /api/vendor/tickets/1/ready`） | 409 `move_not_allowed`；畫面顯示「只有已被顧客認領、還在製作中的號碼牌才能標為可取餐。未認領的請喊號。」 | 409，`code: move_not_allowed` |
| 3 | 再查這張號碼牌 | 沒有變，還是 `waiting`、沒人認領 | 200，1 號 `state: waiting`、`claimed: false` |

已取餐的號碼牌再按「可取餐」也一樣回 409，狀態不變。自動化測試：`tests/test_ticket_moves.py::test_every_other_move_returns_409_and_leaves_the_ticket_unchanged`，涵蓋 10 種不允許的轉換。

### 其他錯誤的實際回應

| 情況 | 實際回應 |
| --- | --- |
| 密碼錯了，或帳號不存在 | 兩種都是 401 `invalid_credentials`，不透露帳號存不存在 |
| 沒登入就發號 | 401 `not_signed_in` |
| 號碼牌不存在 | 404 `ticket_not_found` |
| Claim code 不存在 | 404 `unknown_code`；畫面顯示「無法辨識這個 QR code。請向攤商確認。」 |
| 沒有「我的號碼牌」的 cookie 就去看 | 401 `no_board` |
| 認領時 body 少了 `code` | 422 `validation_error`，`field: code` |

四項資安風險怎麼防、怎麼測，寫在 AI 使用與資安紀錄的資安表裡，連結在最後的「更多文件」。

## 🔍 哪些是真的、哪些是模擬、哪些不做

**真的在跑的程式**

- 完整的 HTTP API 和它的規則：攤商登入與 session、發號（每天從 1 開始、999 之後回到 1、跳過還在用的號碼、同時發號不重複）、狀態轉換、認領、「我的號碼牌」、地圖資料、兩道次數限制、統一的錯誤格式、請求紀錄。
- SQLite 資料庫，純參數化 SQL、不用 ORM；同一份 SQL 也跑在 Cloudflare D1 上。
- 前端（React + TypeScript + Vite + Tailwind CSS）：攤商畫面、認領頁和「我的號碼牌」。

**seed 或模擬的**

- 市集「寧夏夜市（示範）」、5 個示範攤商、「評審試用攤」、地圖和 pin 的位置，全是 seed 建出來的虛構資料。地圖是一張示範用的 SVG，不是真的夜市配置。
- 主辦單位該做的設定，也由 seed 代替。
- 測試裡的時間由一個可以手動設定的時鐘控制，用來模擬 00:30、05:00 換日。
- 本機沒有 Cloudflare，次數限制改看連線的來源位址，不看 `CF-Connecting-IP`。
- 前端測試只換掉網路，沒有在真的瀏覽器或實體手機上跑過，地圖、震動和響鈴也一樣。

**刻意不做**（理由寫在[產品提案的 Q3](docs/proposal.md#q3-如何縮小範圍)）

- 推播通知（網頁推播、LINE 訊息、簡訊）
- 點餐、菜單和付款
- 主辦單位的後台
- 顧客帳號，以及找回遺失的號碼牌
- 號碼牌自動過期
- 產品裡的 AI 功能
- 3D 地圖或 GPS
- 一個主辦單位管多個市集、數據分析、中文以外的介面、離線優先

## 🚧 下一步

- **推播通知**：「我的號碼牌」現在每 5 秒問一次伺服器，手機鎖屏或切到別的 App 時，顧客收不到通知。之後評估網頁推播（iPhone 要先加到主畫面）或 LINE 訊息。
- **號碼牌自動過期**：沒人認領、或可取餐後一直沒來拿的號碼牌會一直留著，也一直佔著號碼。之後在一段時間後或換日時自動結束它們。
- **主辦單位畫面**：建立市集、新增攤商、上傳地圖、解鎖被鎖住的攤商，現在都只能靠 seed。
- **實體手機確認**：前端只在 happy-dom 裡自動測過，認領、地圖、震動和響鈴還沒在真的手機上確認。
- **跨位址的次數限制**：登入次數限制以「位址 + 帳號」為單位，有人從很多位址分散猜同一個帳號時，只會被放慢。之後要加上跨所有位址、以帳號為單位的限制，又不能讓別人藉此把攤商鎖在外面。

## 📚 更多文件

- [線上展示](https://readyyet.yiminman.com)
- [示範影片怎麼做](docs/video.md)：截圖、建置影片、旁白和背景音樂
- [部署到 Cloudflare（D1）](docs/deploy.md)：本機的 `wrangler dev`、煙霧測試、部署步驟和完整的環境變數表
- [資料模型](docs/data-model.md)：資料表、關聯，以及由資料庫把關的規則
- [次數限制](docs/rate-limits.md)：Claim 和登入兩道限制的取捨
- [AI 使用與資安紀錄](docs/ai-and-security.md)：四項資安風險的資安表
- [產品提案](docs/proposal.md)
- [ADR 0001：SQLite 與 D1 共用純參數化 SQL](docs/adr/0001-plain-parameterized-sql-on-sqlite-and-d1.md)
- [用語表](GLOSSARY.md)
- [uv](https://docs.astral.sh/uv/)
