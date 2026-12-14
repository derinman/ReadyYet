# AI 使用與資安紀錄

<!-- 網站「評審導覽」的 C 段直接顯示這份文件。改完重新 build 前端，網站就會更新。 -->

這個專案從規格、拆卡片、寫程式到寫測試，有很大一部分是 AI agent 在我的指示下完成的；每一步要做什麼由我決定，結果也都由我審查、驗證後才合併。下面的提示詞、事件與測試結果都查得到出處：git 歷史，以及 `tests/` 裡的測試；commit 訊息和分支名稱裡的 `RY_<n>` 是規格的編號，可以順著它對回每一次修改。

## 資安風險與防護

| 風險 | 防護措施 | 驗證方式 | 實際結果 |
| --- | --- | --- | --- |
| **1. 看到別的 Customer 的 Board** | Board 只認 httpOnly cookie 裡的隨機 token（至少 128 bits，資料庫只存雜湊），不認網址裡的 id。查不在自己 Board 上的 Ticket 一律回 404，存不存在都一樣，不透露任何資訊；沒有或偽造的 cookie 回 401。 | `tests/test_claims_and_board.py`：別的 Board 的 cookie 看不到這些 Ticket、不在 Board 上的 Ticket 一律 404、沒有 cookie 回 401、偽造的 cookie 回 401、cookie 只在自己的 Market 有效 | 全部通過。手動：第二支手機 Claim 另一張 Ticket 後，它的 Board 只有自己那張；查第一支手機的 Ticket 回 404 `ticket_not_found`，和查不存在的號碼回應一模一樣。 |
| **2. Claim 不屬於自己的 Ticket** | Claim code 至少 128 bits 隨機、只存雜湊、只能用一次。Claim 是一個有條件的 UPDATE，兩個 Board 同時搶只有一個成功；別的 Board 再 Claim 回 409。同一個位址猜錯 10 次後，10 分鐘內一律回 429。 | `tests/test_claims_and_board.py`：別人已經 Claim 過的回 409、兩個 Board 同時搶只有一個成功等；`tests/test_claim_limit.py` 7 個測試，包括偽造 `CF-Connecting-IP` 也躲不過限制 | 全部通過。手動：另一支手機 Claim 同一個 code → 409 `already_claimed`；原手機再 Claim → 200、沒有變化；累計 10 個不存在的 code 後 → 429 `too_many_claims`，連真的 code 也回 429。 |
| **3. Vendor 移動別的 Vendor 的 Ticket** | Vendor 的路由都要 httpOnly session cookie，沒有就 401。移動前先確認 Ticket 屬於這個 Vendor，否則 403 `not_your_ticket`；再用一個同時檢查 id、Vendor 和目前狀態的有條件 UPDATE，不允許的移動不會改到任何資料。 | `tests/test_ticket_moves.py`：Vendor B 把 Vendor A 的 Ticket 改成 ready、collected、cancelled 都回 403 且 Ticket 不變、讀取也回 403；`tests/test_vendor_auth.py`：沒有或捏造的 session 回 401 | 全部通過。手動：Vendor `chicken` 取消 `oyster` 的 Ticket → 403 `not_your_ticket`；讀取 → 403；`chicken` 的清單是空的。 |
| **4. 猜 Vendor 的密碼** | 同一個帳號從同一個位址，10 分鐘內登入失敗 5 次後，剩下的時間一律回 429 `too_many_sign_ins`，連正確的密碼也一樣，猜的人無從得知有沒有猜中。帳號錯和密碼錯回同樣的 401。密碼用 PBKDF2-SHA256（100,000 次、各自的 salt）。 | `tests/test_sign_in_limit.py` 13 個測試：第 6 次回 429、鎖住時正確密碼也回 429、下一個時段恢復、別的帳號和別的位址不受影響、已登入的 Vendor 不受影響、偽造 `CF-Connecting-IP` 躲不過 | 全部通過。手動（本機）：`oyster` 連錯 5 次 → 401；第 6 次 → 429；接著用正確密碼 → 429；加上偽造的 `CF-Connecting-IP` → 仍是 429；同一個位址登入 `chicken` → 200。上線後我自己在正式網站上連錯 5 次，果然登不進去，等過了 10 分鐘才又登入成功。 |

其他相關的保護和測試：

- 帳號錯和密碼錯回同樣的 401，不透露帳號存不存在（`test_wrong_login_and_wrong_password_get_the_same_401`）。
- 發生未預期的錯誤時回 500，回應裡沒有 stack trace，也沒有 SQL（`test_unexpected_failure_returns_500_without_internal_details`）。
- 請求紀錄只記 method、路由樣板、狀態碼和 Vendor／Board 的 id，不記 token、cookie 或 Claim code（`tests/test_logging.py`、`test_the_claim_log_names_the_board_but_never_the_code_or_token`）。

**沒有加 CSP 等安全標頭**：React 會跳脫所有輸出，網站也不顯示任何使用者提供的 HTML；Ticket 只帶號碼和狀態，沒有可以注入的文字。

2026-12-14 重跑資安表裡的這幾個測試檔：77 個測試全部通過。SQL injection 另外有測試（`tests/test_sql_injection.py`）：登入帳號填 `' OR 1=1 --` 回一般的 401，Claim code 填 `x' OR '1'='1` 回 404，資料完全沒變；所有 SQL 一律用 `?` 參數綁定（ADR 0001）。

**XSS**：網站上唯一以 HTML 顯示的，是這個 repo 自己的 Markdown 文件（產品提案和這份紀錄），內容在 build 時就打包進前端，執行時不接受任何外部輸入。攤名、號碼、狀態這些資料一律交給 React 顯示，React 會自動跳脫，所以就算攤名裡寫了 `<script>`，畫面上也只是一串文字。

**所有規則都由伺服器把關**：誰能看哪張 Ticket、誰能移動、哪些狀態可以轉換，全部由 API 檢查，不合規則就回 403 或 409。畫面上把按鈕藏起來只是為了好用，不是防護；就算有人繞過畫面直接打 API，結果也一樣。

## 代表性提示詞

我的提示詞多半很短，因為細節都寫在 Trello 卡片的規格裡；AI 先反問我一連串問題（每題附上它的建議），我逐題回答後，它才寫規格、拆卡片。下面挑兩段。我當時用英文下指令，引文只節錄重點、修掉錯字，意思沒有改。

### 提示詞一：最早的點子，把夜市的號碼牌搬上網

> For night market and music festival food vendors. In Taiwan, the vendor hands each customer a paper or plastic card with a number, then starts cooking. The customer wanders around the market and walks back to check whether the food is ready.
>
> Problems:
> 1. The cards get dirty and oily.
> 2. Customers don't know the food is ready until they go back and ask.
> 3. Existing apps only show the queue for a single shop, not for every vendor.
>
> My idea: the customer orders at vendor A and scans its QR code, then orders at vendor B and walks away. One web app shows the progress at both A and B, with a map of where the vendors are.

- **當時要解決的事**：AI 先替這次挑戰提了幾個題目，我覺得都不夠具體，就拿自己在夜市常看到的情況提了這個點子，想知道它站不站得住。
- **怎麼驗證 AI 的回答**：AI 認為這個點子比它提的都好，但也直接點出最大的風險：同一個市集要有很多攤商一起用，Board 才有意義。它同時派了一個 agent 去查有沒有人做過：台灣的 inline、Eats365、IQUEUE 都只管單一店家，國外的 Dines、me&u 雖然跨攤商，卻要攤商連點餐和付款一起換掉。每一項都附了連結，寫企畫書時又重新查證一次，LINE 的價格還因此更正。
- **結果：採用，並把範圍收小**。點子和地圖是我的；AI 指出的風險讓我決定先找能一次帶進整個市集的主辦單位，而不是一攤一攤去談。也因為國外的對手要攤商換掉整套點餐流程，ReadyYet 只取代那張油膩的號碼牌，不做點餐和付款。攤商每接一單就產生一個只能用一次的 QR code，也是在這一輪定下來的。

### 提示詞二：照規格一張卡一張卡先寫測試再實作，做完再交叉審查

> /mattpocock-skills:implement-spec RY-1

- **當時要解決的事**：把 RY_1 的 MVP 規格做出來。規格拆成 9 張卡片，每張卡由一個 agent 在自己的 worktree 裡先寫會失敗的測試、再寫程式，最後合併。
- **怎麼驗證 AI 的回答**：每張卡都要全部測試通過才合併。全部做完後，再派兩個 agent 分頭審查整個分支，一個對照 repo 的規範，一個對照規格和每張卡的驗收條件，兩份報告我都逐條讀過。
- **結果：修改後才用**。對照規格的那份審查抓到一個真正的漏洞：Claim 次數限制在本機會相信用戶端自己送來的 `CF-Connecting-IP`，每次換一個假位址就能一直猜下去。修正後，只有設定為跑在 Cloudflare 後面時才相信這個標頭，並加上測試，證明偽造的標頭躲不過限制。其他審查意見也一起修完，測試從 95 個增加到 98 個才合併。

## AI 哪一次幫我省下最多時間？

做 MVP 本身（RY_1）。規格定好、拆成 9 張卡之後，好幾個 agent 同時在各自的 worktree 裡用 TDD 實作：發號、Claim、Board、Map、Vendor 移動 Ticket、Claim 次數限制、Cloudflare D1、README。我只負責回答它們卡住的問題、讀審查報告、決定要不要合併。從第一個 commit 到審查意見全部修完，都在同一天之內，合併時有 98 個後端測試全數通過。換成我自己一個人寫，光是 999 號循環、同時發號不重號、四種狀態轉換的 409 這些邊界情況和它們的測試，就要花上好幾天。

省下的不只是打字的時間：每張卡都先寫測試，所以後來改程式時，有沒有弄壞東西，跑一次測試就知道。

## 哪一次出錯、不安全或不適合？

最嚴重的兩次都和安全有關：

1. **Claim 次數限制有辦法繞過（RY_8）**。AI 用 Cloudflare 的 `CF-Connecting-IP` 標頭來分辨不同的用戶端，但在本機或任何不經過 Cloudflare 的環境，這個標頭是用戶端自己填的，每次換一個值就等於換了一個人，次數限制形同虛設。程式裡的註解還寫著「同一個網路的顧客永遠不受影響」，實際上猜的人一旦超過次數，同一個位址的真顧客也一樣 Claim 不了，註解和行為對不上。
2. **公開的網站上，Vendor 登入沒有任何次數限制**。MVP 上線時，任何人都能對 Vendor 帳號無限次猜密碼。規格只要求防猜 Claim code，AI 照規格做，沒有主動補上登入這一塊。

## 我怎麼發現、怎麼修正？

1. **Claim 次數限制**：是 MVP 做完後那次對照規格的審查抓到的。修正方式是加一個設定 `behind_cloudflare`，只有 Cloudflare Worker 會打開它；其他情況一律用連線本身的位址。新增的測試 `test_a_made_up_cloudflare_header_does_not_escape_the_limit_locally` 證明偽造的標頭躲不過限制，那段錯誤的註解也改寫了，這個限制的取捨寫在[次數限制](https://github.com/derinman/ReadyYet/blob/main/docs/rate-limits.md)這一頁。後來做登入次數限制時，也照同樣的規則寫了同名的測試。
2. **登入次數限制**：是我拿挑戰簡報要 AI 逐條檢查初版時找出來的。修正是 RY_16：同一個帳號從同一個位址錯 5 次就鎖 10 分鐘，鎖住時連正確密碼也拒絕；和 Claim 次數限制共用同一套計數，加了 13 個測試。重新部署後，我自己在正式網站上連錯 5 次，確認真的登不進去，過了 10 分鐘才又能登入。

這兩次之後，每個規格做完都固定再派兩個 agent 審查（一個看規範、一個看規格），每一份報告我都讀過才合併；每項安全風險都要有測試和實際操作的結果，寫進上面的表格。

## 我的貢獻與 AI 的角色

**我決定的事**

- **要解決什麼問題**：夜市和市集的號碼牌又油又髒，顧客只能一直走回攤位問「好了沒」。ReadyYet 這個題目是我自己挑的。
- **範圍**：只做號碼牌，不碰點餐和付款；這次挑戰我走後端方向，所以重點放在 HTTP API 和它的規則，前端只是讓展示容易看懂。
- **評審怎麼看這份作品**：用網站首頁當入口，依繳交項目 A 到 D 排好，並準備一個評審自己的試用攤位。
- **每一個取捨**：AI 每次反問，我都逐題回答，例如登入限制要以「位址加帳號」為單位、SQL injection 測試要獨立成一張卡、網站上不放我的名字。
- **讀過每一份審查**：每份審查報告和每次合併前的結果我都讀過，也親自在正式網站上試過登入限制。

**AI agent 做的事**

大部分的程式、測試和文件，都是 AI agent 透過 Trello 卡片、用 TDD 一張一張做出來的：先寫會失敗的測試，再寫程式，最後由另外的 agent 審查。這份紀錄的初稿也是 agent 寫的，由我審閱、修改後才定稿。

**用到的工具與外部素材**

- **AI 與流程**：Claude Code（含 agent 與 skill）、Trello（規格與卡片）、GitHub。
- **主要套件**：後端 FastAPI、uvicorn、aiosqlite；前端 React、Vite、Tailwind CSS、marked、qrcode-generator；測試 pytest、Vitest、Testing Library；截圖與影片 Playwright、ffmpeg、edge-tts。
- **部署**：Cloudflare Workers 與 D1。
- **字型**：Noto Sans CJK TC／Noto Sans TC（SIL Open Font License）。
- **影片旁白**：用 edge-tts 念字幕，聲音是台灣華語的「曉臻」（`zh-TW-HsiaoChenNeural`）。
- **影片配樂**：Loyalty Freak Music 的〈Softly〉，CC0 授權（作者放棄所有著作權）；出處和授權連結記在 `video/music/SOURCE.md`。

**沒有沿用過去的作品**

這個專案從零開始，沒有沿用我過去任何個人作品的程式或內容。
