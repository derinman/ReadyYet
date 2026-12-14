# 資料模型

資料庫有 6 個資料表，定義在 `src/readyyet/db/sql.py`，SQLite 和 D1 用的是同一份 SQL（見 [ADR 0001](adr/0001-plain-parameterized-sql-on-sqlite-and-d1.md)）。用語照 [GLOSSARY.md](../GLOSSARY.md)。

時間一律存成 UTC 的 ISO-8601 字串。token、Claim code 和次數限制的 key 都只存 HMAC 雜湊，不存原文。

## 🗂️ 資料表

| 資料表 | 存什麼 | 主要欄位 |
| --- | --- | --- |
| `markets` | 市集（Market） | `id`、`name`、`map_picture`（地圖圖片）、`time_zone`（預設 `Asia/Taipei`）、`rollover_time`（每天換日的時間，預設 `05:00`，用來算 Market day） |
| `vendors` | 攤商（Vendor） | `id`、`market_id`、`display_name`（攤名）、`login`（UNIQUE）、`password_hash`（PBKDF2-SHA256）、`pin_x` / `pin_y`（地圖上 pin 的位置，0 到 1 的比例） |
| `boards` | 顧客的「我的號碼牌」（Board） | `id`、`market_id`、`token_hash`（UNIQUE，對應 cookie `ry_board_<market_id>`）、`created_at` |
| `tickets` | 號碼牌（Ticket） | `id`、`vendor_id`、`market_day`、`number`、`state`、`claim_code_hash`（UNIQUE）、`board_id`（還沒認領時是 NULL）、`created_at`、`updated_at` |
| `vendor_sessions` | 攤商的登入 session | `token_hash`（主鍵，對應 cookie `ry_vendor_session`）、`vendor_id`、`expires_at` |
| `failed_attempts` | Claim 次數限制和登入次數限制的失敗次數 | `key`（`claim-ip:<位址>` 或 `sign-in:<位址>:<帳號>` 的雜湊）、`window_start`（10 分鐘時段的開始）、`count`；主鍵是 (`key`, `window_start`) |

## 🔗 關聯

資料表之間都用 `REFERENCES` 外鍵連起來：

- 一個市集有多個攤商（`vendors.market_id`），一個攤商有多張號碼牌（`tickets.vendor_id`）。號碼牌沒有自己的 `market_id`，它屬於哪個市集，就看它的攤商。
- 一個市集有很多個「我的號碼牌」（`boards.market_id`）。同一位顧客在每個市集各有一個「我的號碼牌」。
- 一張號碼牌最多出現在一個「我的號碼牌」上（`tickets.board_id`）：認領之前不在任何人的「我的號碼牌」上，認領之後就只在認領的那位顧客那裡。
- 一個攤商可以有多個 session（`vendor_sessions.vendor_id`），所以同一個攤商能在好幾支手機上同時登入。
- `failed_attempts` 不連到其他資料表。

## 🛡️ 資料庫把關的規則

- **部分唯一索引 `tickets_live_number`**：在 `state IN ('waiting', 'ready')` 的號碼牌之間，(`vendor_id`, `market_day`, `number`) 不能重複。也就是說，同一個攤商在同一個 Market day，不會有兩張號碼相同、還在製作中或可取餐的號碼牌。這是同時發號時的最後一道防線：發號撞到這個索引，就換下一個號碼重試。
- **CHECK**：`tickets.state` 只能是 `waiting`、`ready`、`collected`、`cancelled`；`tickets.number` 在 1 到 999 之間；`vendors.pin_x` 和 `pin_y` 在 0 到 1 之間。
- **UNIQUE**：`tickets.claim_code_hash`（一個 Claim code 只對應一張號碼牌）、`boards.token_hash`（一個 token 只對應一個「我的號碼牌」）、`vendors.login`。

另外幾條規則不在資料表上，而是由 API 用有條件的 UPDATE 把關：哪些狀態轉換允許、號碼牌要先認領才能變成可取餐、只有它自己的攤商能移動它。這幾條的保護方式和測試，見 [AI 使用與資安紀錄](ai-and-security.md)的資安風險表。
