# 好了沒 ReadyYet

在夜市、音樂祭美食區或市集，Customer 點餐後拿到一張油膩的號碼牌，只能走回攤位問「好了沒」。ReadyYet 把號碼牌換成 Ticket：Vendor 在手機按「+」產生一次性的 QR code，Customer 用手機相機掃描（Claim），不用裝 App、不用註冊。之後 Customer 的 Board 會在同一頁顯示他在這個 Market 裡所有 Vendor 的 Ticket（攤名、號碼、狀態）與一張 Map；Vendor 標記「可取餐」後，Board 在幾秒內顯示，並震動、發出聲音。ReadyYet 不碰餐點與付款，Vendor 照常收現金、LINE Pay。

**線上展示**：<https://readyyet.yiminman.com>。網站首頁 `/` 就是評審的入口：上半部是給主辦單位和攤商看的產品介紹，介紹文字下面緊接著示範影片和「親自試用」的步驟，再來才是「試用攤商畫面」按鈕；往下是「評審導覽」，依繳交項目 A 到 D 排好（A 產品提案、B 程式碼與文件、C AI 使用與資安紀錄、D 成果展示影片）。要直接連到評審導覽，網址加上 `#reviewer-guide` 即可。攤商畫面在 [/vendor](https://readyyet.yiminman.com/vendor)，API 文件在 [/docs](https://readyyet.yiminman.com/docs)。

評審有一個自己的試用攤位「評審試用攤」（login `reviewer`），密碼附在繳交信裡；5 個示範攤商的密碼請向作者索取。

本 MVP 的評分重點是後端：一組 HTTP API（在 Swagger 上操作完整的 Ticket 流程並強制所有規則）。前端是同一個 React App 裡的幾個頁面：首頁（產品介紹與評審導覽）、攤商畫面、顧客認領號碼牌的頁面，以及顧客的「我的號碼牌」。用語見 [GLOSSARY.md](GLOSSARY.md)；資料存取的決策見 [docs/adr/](docs/adr/)。

## 需求

- [uv](https://docs.astral.sh/uv/)（會自動安裝 Python 3.12 以上）
- Node.js 20 以上與 npm（建置前端）
- 不需要任何付費服務或帳號；本機用 SQLite。

## 指令

| 做什麼 | 指令 |
| --- | --- |
| 建立示範資料（會清空並重建資料庫） | `uv run seed` |
| 啟動（先建置前端，再於同一個網址提供 API 與前端） | `uv run serve` |
| 執行後端測試 | `uv run pytest` |
| 執行前端測試（先在 `frontend/` 執行 `npm install`） | `cd frontend && npm test` |
| 從真的 App 截出影片用的畫面（見「影片用的截圖」） | `uv run --group stills stills` |
| 用截圖、圖表和字幕檔建置示範影片（見「示範影片」） | `uv run --group stills video` |
| 存下三種旁白聲音的 10 秒試聽檔（見「旁白」） | `uv run --group stills voice-samples` |

第一次請先 `uv run seed` 再 `uv run serve`（沒有資料庫時 `serve` 會提示先 seed）。啟動後：

- 前端：<http://127.0.0.1:8000/>（Vendor 畫面 `/vendor`；Claim 頁 `/claim/<code>`；Board `/board/<market_id>`）
- Swagger：<http://127.0.0.1:8000/docs>

`uv run seed` 會建立一個示範 Market（「寧夏夜市（示範）」，id 1，Asia/Taipei、每天 05:00 換日、一張 Map 圖）、5 個示範 Vendor，以及給評審試用的第 6 個 Vendor「評審試用攤」（login `reviewer`），每個 Vendor 都有自己的登入帳號和 Map 上的位置。評審用自己的攤位試用，不會動到示範攤位的資料；評審看完後，也可以單獨重設或停用這個帳號。

密碼都不會存在 repo 裡。有設定環境變數 `READYYET_DEMO_PASSWORD` 時，5 個示範 Vendor 都用這組密碼；「評審試用攤」則另外看 `READYYET_REVIEWER_PASSWORD`，不會沿用示範密碼。沒設定的那一組，每次 seed 都會隨機產生並印在終端機上；有設定的只印出變數名稱，不印密碼本身。例如兩個都沒設定時：

```
Seeded ./readyyet.db: Market 1, 6 Vendors
  阿婆蚵仔煎     login: oyster      password: <隨機>
  夜市雞排      login: chicken     password: <隨機>
  古早味豆花     login: douhua      password: <隨機>
  炭烤香腸      login: sausage     password: <隨機>
  珍珠奶茶      login: bubbletea   password: <隨機>
  評審試用攤     login: reviewer    password: <隨機>
```

### 環境變數

| 變數 | 預設 | 用途 |
| --- | --- | --- |
| `READYYET_DB_PATH` | `./readyyet.db` | SQLite 檔案位置 |
| `READYYET_SECRET_KEY` | 每次啟動隨機產生 | Vendor session token、Board token、Claim code 雜湊用的金鑰（部署時必填；未設定時，重新啟動後 Vendor 要重新登入） |
| `READYYET_SECURE_COOKIES` | `0` | 設為 `1` 時 cookie（Vendor session cookie `ry_vendor_session`、Board cookie `ry_board_<market_id>`）加上 Secure。部署在 HTTPS 時設為 `1`；不看請求是 http 或 https |
| `READYYET_BEHIND_CLOUDFLARE` | `0` | 設為 `1` 表示所有請求都經過 Cloudflare：Claim 次數限制與登入次數限制改用 Cloudflare 的 `CF-Connecting-IP` header 當用戶端位址。Worker 一律開啟；本機請保持 `0`，否則任何人都能自己送這個 header 繞過限制 |
| `READYYET_DEMO_PASSWORD` | 無 | seed 時 5 個示範 Vendor 共用的示範密碼 |
| `READYYET_REVIEWER_PASSWORD` | 無 | seed 時「評審試用攤」（login `reviewer`）的密碼，跟示範密碼分開；未設定時隨機產生並印出 |
| `READYYET_HOST` / `READYYET_PORT` | `127.0.0.1` / `8000` | 啟動位址 |
| `READYYET_SKIP_BUILD` | 無 | 設為 `1` 時 `uv run serve` 不重新建置前端 |

### 測試結果

`uv run pytest`（2026-12-14 在本機執行）：**171 passed**，約 20 秒。

`npm test`（在 `frontend/`，2026-12-14 在本機執行）：**58 passed**，不到 1 秒（Vitest + happy-dom）。

測試有兩個接縫。後端是 HTTP API：pytest 對 FastAPI app 送真正的 HTTP 請求，每個測試用一個新的、已 seed 的 SQLite，只檢查用戶端看得到的東西（狀態碼、回應內容、cookie），不查資料表、不呼叫內部函式。測試檔在 `tests/`，涵蓋：完整流程、號碼分配（從 1 開始、999 之後回到 1、跳過還在用的號碼、05:00 換日、00:30 仍算前一個 Market day、同時發號不重複、999 個號碼都在用時回 409）、所有不允許的狀態轉換回 409 且 Ticket 不變、四項安全風險（見下方）、Claim 次數限制、登入次數限制、錯誤格式與 422、log 不含祕密、Swagger 與 OpenAPI，以及「評審試用攤」（本機 seed 與 D1 seed 各跑一次：用設定的或印出的密碼登入、發號並走完流程、Map 上有它的 pin、動別人的 Ticket 回 403、密碼不出現在 log），以及影片截圖的固定檔名與缺圖檢查（`tests/test_stills.py`，不開瀏覽器），還有示範影片依旁白計算的時間（含字幕檔的 `# 秒數: N`）、旁白快取的鍵、背景音樂的混音設定、幕的順序、字型選擇、材料與成品（含音軌）檢查（`tests/test_video_build.py`，不需要 ffmpeg）。

前端是整個 App：`frontend/src/test/renderApp.tsx` 在某個網址 render 整個 App（和瀏覽器載入 `index.html` 後一樣），只把 `fetch` 換成預先設定的 API 回應，從畫面上看得到的文字與角色檢查結果，不測個別元件。測試檔在 `frontend/src/` 下的 `*.test.tsx`，涵蓋：首頁（各區塊的順序、「親自試用」獨立在評審導覽之外、評審導覽連回親自試用、`#reviewer-guide` 跳到評審導覽、各個連結、影片區塊用一般的 `<video>` 播放網站自己的 `/video/readyyet-demo.mp4`，影片載入失敗時改顯示中文提示、「怎麼運作」三個步驟各有一張截圖、從 `docs/proposal.md` 與 `docs/ai-and-security.md` 顯示的產品提案與 AI 使用與資安紀錄（標題、風險表、【假設】顯示成「假設」標籤），以及標題、按鈕與連結文字不用英文；內文可以出現英文）、Claim 頁的各種失敗訊息、Board、Vendor 畫面，以及這些畫面上沒有英文。

## 影片用的截圖

示範影片裡的 App 畫面，都是用一個指令從真的 App 截下來的，所以畫面永遠跟目前的介面一致，每跑一次也等於把正常流程和錯誤流程在真的瀏覽器裡走過一遍。這個指令不屬於 `pytest` 或 `npm test`，因為它需要瀏覽器和一個執行中的伺服器。

第一次執行前先裝好 Chromium（只要一次）：

```sh
uv run --group stills playwright install chromium
```

之後每次截圖：

```sh
uv run --group stills stills            # 存到 stills/
uv run --group stills stills <資料夾>    # 存到別的資料夾
```

需要：uv、Node.js 20 以上與 npm（會先建置前端），以及上面裝好的 Chromium（[Playwright](https://playwright.dev/python/)，放在 `pyproject.toml` 的 `stills` dependency group，平常 `uv run pytest` 不會安裝它）。畫面要顯示中文，系統需要有中文字型（例如 Noto Sans CJK）。

它會自己做完這些事，不碰線上網站：

1. 在暫存資料夾建立一個新的 SQLite，執行 `seed`。示範 Vendor 與「評審試用攤」的密碼都是這次執行隨機產生的，只透過環境變數 `READYYET_DEMO_PASSWORD`、`READYYET_REVIEWER_PASSWORD` 交給 seed 和瀏覽器，不會印出來，也不會寫進任何檔案；這次執行會用自己的值蓋過你環境裡設定的這兩個變數。
2. 在 `127.0.0.1` 的一個空閒 port 執行 `serve`（先建置前端）。
3. 用 Chromium 模擬手機畫面（Pixel 7，412×839，2.625 倍，截圖為 1082×2202 像素），以 `reviewer` 登入「評審試用攤」，走完整個流程並存下編號截圖。Vendor 一個分頁、Customer 另一個分頁，各有自己的 cookie，就像兩支手機。
4. 結束後關掉伺服器、刪掉暫存資料庫，並確認每張截圖都在。

每一步都會先等畫面上出現預期的內容（最多 15 秒，因為 Board 每 5 秒才更新一次）才截圖；等不到就立刻停下，以非 0 結束，並印出是哪一張截圖、等的是什麼，例如 `FAILED: step 03-board-waiting.png: expected 評審試用攤's Ticket 1 as 製作中, but it did not appear.`，後面附上當時畫面的結構。每次執行前會先刪掉資料夾裡舊的 `.png`，所以失敗時不會留下上一次的截圖混在一起。

輸出資料夾 `stills/` 已加進 `.gitignore`。檔名固定，影片建置（RY_28）就靠這些檔名找畫面，改名時兩邊要一起改：

| 檔名 | 畫面 |
| --- | --- |
| `01-vendor-sign-in.png` | 攤商登入畫面，已填好帳號 `reviewer`（密碼遮住） |
| `02-vendor-qr-code.png` | 按「+」後，「評審試用攤」畫面上的 1 號和它的一次性 QR code |
| `03-board-waiting.png` | 顧客認領 1 號之後的「我的號碼牌」：評審試用攤 1 號「製作中」，下面是攤位地圖 |
| `04-vendor-ready-refused.png` | 錯誤流程：2 號還沒有人認領，攤商就按了「可取餐」，看到「2 號無法變更：只有已被顧客認領、還在製作中的號碼牌才能標為可取餐。未認領的請喊號。」，2 號標示「未認領（需喊號）」 |
| `05-vendor-ready-after-claim.png` | 怎麼補救：另一位顧客認領 2 號之後，攤商再按一次「可取餐」，出現「完成：2 號已標為可取餐」 |
| `06-board-ready.png` | 攤商把 1 號標為可取餐後，第一位顧客的「我的號碼牌」：1 號「可取餐」 |
| `07-board-collected.png` | 攤商標為已取餐後，「我的號碼牌」上展開「已取餐或已取消（1）」：1 號「已取餐」 |

檔名清單在 `src/readyyet/video/stills.py` 的 `STILLS`，`missing_stills()` 可以列出資料夾裡缺了哪幾張；`tests/test_stills.py` 鎖住這份清單。

## 示範影片

首頁最上方播放的示範影片（繳交項目 D）是用指令建置出來的，不是剪輯軟體剪的。影片有台灣華語的旁白，由 edge-tts 一句一句念出來，念的就是畫面上那句字幕，底下墊著一首很小聲的背景音樂（見「背景音樂」）。字幕也照樣燒進畫面，所以關掉聲音，或下載下來用別的播放器打開，都看得到字幕。要修改字幕或換畫面，改完重跑指令就好，旁白會跟著重念，不必重新剪片。

重新建置（先截圖，再建影片）：

```sh
uv run --group stills stills   # 從真的 App 截出 7 張畫面，存到 stills/（見上一節）
uv run --group stills video    # 用截圖、圖表和字幕檔建置影片
```

`video` 也可以指定截圖所在的資料夾：`uv run --group stills video <資料夾>`。

需要：

- 上一節的截圖，以及截圖需要的一切（uv、Node.js 與 npm、`playwright install chromium` 裝好的 Chromium）。`video` 本身不需要另外啟動伺服器，`stills` 會自己 seed 一個暫存資料庫、自己啟動 App。
- [ffmpeg](https://ffmpeg.org/) 與 ffprobe，要有 libx264、libass 與 AAC 編碼（Ubuntu 的 `apt install ffmpeg` 就有）。
- [edge-tts](https://github.com/rany2/edge-tts)：用微軟的台灣華語語音念旁白，不用帳號也不用 API key。它跟 Playwright 一樣放在 `stills` dependency group，`uv run --group stills` 會自動安裝。第一次建置要連網，之後字幕沒改的句子都從快取拿，不必連網（見「旁白」）。
- 字型 Noto Sans CJK TC 或 Noto Sans TC，兩套都可以（Ubuntu：`apt install fonts-noto-cjk` 會裝 Noto Sans CJK TC；Google Fonts 下載的是 Noto Sans TC）。兩套都有時用 Noto Sans CJK TC。字幕、字卡與圖表裡的中文都用找到的這套字型；兩套都找不到時指令會直接停下。

它會做這些事：

1. 檢查材料：每一幕要用的截圖、`frontend/public/diagrams/` 的兩張圖（首頁也用同樣這兩張）、每一幕的字幕檔，以及 `video/music/` 裡的背景音樂。少了任何一個就停下，並列出缺了什麼。
2. 念旁白：每句字幕交給 edge-tts 念一次，存進快取；快取裡已經有的句子就不再連網。有任何一句念不出來，指令就停下，並說出是哪一句、在哪個字幕檔，絕不會用靜音代替。
3. 計算時間：每句字幕停留的時間，是那句旁白的長度再加 0.3 秒停頓，一幕的長度就是這些加起來；這一幕的幾張畫面再依序平分這些字幕。字幕檔用 `# 秒數: N` 指定了秒數的幕，見下方「字幕檔的寫法」。
4. 用 Chromium 把每個畫面排成 1920×1080：手機截圖是直的，所以放在畫面中間、等比例縮小，不會變形；圖表與字卡也一樣大小。
5. 把每句旁白放在它那句字幕出現的時間點，接成一條音軌，再把 `video/music/` 的背景音樂墊在底下（見「背景音樂」）；接著用 ffmpeg 把字幕（白字黑邊，用上面找到的字型）燒進畫面，輸出 1080p、H.264、帶一條 AAC 音軌的 mp4。
6. 檢查成品：超過 25 MiB（Cloudflare Workers 單一靜態檔案的上限）、短於 3 分鐘或長於 5 分鐘、或不是剛好一條音軌，就以非 0 結束並說明原因，也不會複製到前端。
7. 通過檢查後，存成 `video/build/readyyet-demo.mp4`，並複製一份到 `frontend/public/video/readyyet-demo.mp4`。之後 `npm run build`（`uv run serve` 也會先建置前端）就會把它放進 `frontend/dist/`，首頁在 `/video/readyyet-demo.mp4` 播放。這兩個檔案都在 `.gitignore` 裡，repo 只存做法，不存影片。

2026-12-14 在本機建置的結果（定稿字幕，曉臻、語速 +13%，背景音樂 Softly）：7 幕、32 句字幕，長 185.7 秒（3 分 5.7 秒），5.5 MiB，ffprobe 看到一個 1920×1080 的 H.264 影像串流和一條 AAC 音軌（立體聲、48 kHz）。旁白的響度是 -19.0 LUFS，音樂壓到比旁白低 19 dB；混進音樂後整條音軌仍是 -19.0 LUFS，聽起來還是以旁白為主。字幕沒改時再建一次，完全不用連網。

**字幕檔**在 `video/narration/`，一幕一個檔案，依序是：

| 檔案 | 內容 | 畫面 |
| --- | --- | --- |
| `01-problem.txt` | 問題：市集裡只能一直回攤位問「好了沒」 | 字卡 |
| `02-flow-diagram.txt` | 流程：發號碼牌、掃描認領、可取餐 | `core-flow.svg` |
| `03-happy-path.txt` | 正常流程 | 截圖 01、02、03、06、07 |
| `04-error-path.txt` | 錯誤流程：還沒認領就按可取餐，以及怎麼補救 | 截圖 04、05 |
| `05-design-choice.txt` | 最有價值的設計：顧客不用 App、不用帳號；每條規則都由伺服器把關 | 截圖 03、字卡 |
| `06-security-diagram.txt` | 四項安全風險 | `security.svg` |
| `07-next-steps.txt` | 還沒解決的事與下一步 | 字卡 |

字幕檔的寫法：

- 一行就是一句字幕；空行不算。一句字幕超過 28 個字時，會在接近中間的標點後面自動換成兩行，所以一句最好不要超過兩行的長度（大約 50 個字）。
- 以 `#` 開頭的行是備註，不會出現在影片裡，也不算時間。
- 一幕有幾張畫面，字幕就至少要有幾句，畫面依序平分字幕；例如錯誤流程有 2 張截圖、4 句字幕，每張截圖配 2 句。
- 旁白念的就是字幕本身，沒有另外的念稿。哪一句念起來怪，就改那句字幕的寫法。
- 改了字幕，那一幕的長度會跟著旁白改變。想讓某一幕停留久一點，就在那一幕的字幕檔裡加一行 `# 秒數: 20`（冒號全形、半形都可以，也可以寫小數）。這一行跟其他 `#` 備註一樣不會出現在影片裡；旁白念完後多出來的時間，依比例分給這一幕的每一句。秒數比這一幕的旁白還短時，指令會停下，說出是哪個檔案、旁白需要幾秒，不會把旁白切掉；`秒數` 後面不是數字時，指令也會在開始建置前停下並指出是哪個檔案。
- 舊的算法（每 5 個字 1 秒，再加 1.5 秒）只用在沒有旁白的幕；現在每一幕都有旁白，所以建置時用不到。
- 幕的順序、每一幕用哪些畫面、字卡上的文字，都在 `src/readyyet/video/build.py` 的 `SCENES` 裡。
- 改完字幕記得重跑上面兩個指令，確認總長度仍在 3 到 5 分鐘之間。

`tests/test_video_build.py` 測試不需要 ffmpeg、瀏覽器和網路的部分：每一幕的時間怎麼依旁白計算（每句加 0.3 秒、`# 秒數: N` 比旁白短時停下、比旁白長時依比例拉長），沒有旁白的幕改用舊算法（每 5 個字 1 秒再加 1.5 秒，其他幕照樣依旁白計時）、一幕只有部分字句有旁白時停下，旁白快取的鍵會隨字句、聲音、語速改變，背景音樂的混音設定（比旁白低 19 dB、淡入 2 秒、淡出 3 秒、曲子比影片短時重複播放，以及資料夾裡沒有或有兩首曲子時停下），用哪一套字型、幕的順序與每一幕用到的畫面、缺材料時的訊息，以及成品的大小、長度、音軌檢查。edge-tts、實際的畫面、混音和編碼不在 `pytest` 裡，每次建置時，指令會用 ffprobe 自己檢查成品。

### 旁白

- **聲音**：預設是曉臻（`zh-TW-HsiaoChenNeural`），語速 `+13%`，讓整部影片落在 3 分 5 秒左右。要換聲音或語速，改 `src/readyyet/video/voice.py` 的 `VOICE` 或 `RATE`，再重跑 `uv run --group stills video`。台灣華語的其他聲音有曉雨（`zh-TW-HsiaoYuNeural`）和雲哲（`zh-TW-YunJheNeural`）。
- **試聽**：`uv run --group stills voice-samples` 會用同一段字幕（第一幕的前三句），把曉臻、曉雨、雲哲各存成一個 10 秒的 mp3，放在 `video/voice-samples/`，聽過再決定用哪一個。
- **快取**：每句旁白存在 `video/voice-cache/`，檔名由字句、聲音和語速算出來，三樣任何一樣改了，就是另一個檔案。所以只有改過的句子要重新連網，換回原本的聲音也不必重念。快取和試聽檔都在 `.gitignore` 裡；刪掉快取也沒關係，下次建置會重新念（要連網）。edge-tts 是非官方的服務，哪天停了，只要快取還在，同樣的字幕照樣建得出同樣的影片。

### 背景音樂

- **曲子**：`video/music/track.ogg`，Loyalty Freak Music 的〈Softly〉，CC0 授權（作者放棄所有著作權，公開影片可以直接用，不必標示作者）。出處、授權連結和另外三首候選曲，都記在旁邊的 `video/music/SOURCE.md`。
- **混音**：音樂比旁白小 19 dB（建置時用 ffmpeg 量兩邊的響度再算出音量，換曲子也不必調），開頭 2 秒淡入、最後 3 秒淡出；曲子比影片短就從頭重複播放。旁白出現時音樂不會再壓低，全程同一個音量。
- **換曲子**：換掉 `video/music/` 裡唯一的那個曲子檔（新檔取名為 `track.<副檔名>`，例如 `track.mp3`），再更新 `video/music/SOURCE.md` 裡的曲名、作者、出處與授權，就這兩件事。之後重跑 `uv run --group stills video`，不必改程式。資料夾裡只能有一個 `track.*`；一首都沒有或有兩首時，指令會在開始建置前停下。

## 用 Swagger 走完整個 Ticket 流程

說明：下面的步驟我沒有實際在 Swagger UI 上點過，而是用 curl 對同樣的 endpoint 送出同樣的請求驗證（結果見「驗收流程」）。Swagger 頁面本身只確認過 `/docs` 回 200、列出全部 13 個操作。

Vendor 的 session 與 Customer 的 Board 都放在 httpOnly cookie 裡，Swagger 與 API 在同一個網址，所以在 Swagger 呼叫登入或 Claim 後，瀏覽器會自動帶上 cookie，不用手動貼 token。兩種 cookie 名稱不同，可以在同一個分頁裡同時扮演 Vendor 和 Customer；要扮演第二個 Customer 或第二個 Vendor，請開無痕視窗。

1. `uv run seed`，記下印出的密碼；`uv run serve`；打開 <http://127.0.0.1:8000/docs>。
2. **Vendor 登入**：`POST /api/vendor/sign-in`，body `{"login": "oyster", "password": "<密碼>"}` → 200 `{"id": 1, "display_name": "阿婆蚵仔煎"}`。
3. **發 Ticket**：`POST /api/vendor/tickets`（不用 body）→ 201，回應裡的 `claim_url` 是 `/claim/<code>`，複製 `<code>`。
4. **Claim**（扮演 Customer）：`POST /api/claims`，body `{"code": "<code>"}` → 200 `{"market_id": 1, "ticket_id": 1}`，並設定 Board cookie。
5. **看 Board**：`GET /api/markets/1/board` → Ticket 是 `waiting`，附 Vendor 名稱與 Map 上的 pin。
6. **標記可取餐**：`POST /api/vendor/tickets/1/ready` → 200，`state` 是 `ready`；再 `GET /api/markets/1/board` 看到 `ready`。
7. **標記已取餐**：`POST /api/vendor/tickets/1/collected` → 200，`state` 是 `collected`。
8. 其他：`GET /api/vendor/tickets`（今天還在用的 Ticket，可用 `?state=waiting|ready` 篩選）、`GET /api/vendor/tickets/{id}`、`POST /api/vendor/tickets/{id}/cancelled`、`GET /api/markets/{market_id}/board/tickets/{ticket_id}`、`POST /api/vendor/sign-out`、`GET /api/health`。

每個操作的輸入、輸出與所有錯誤回應都寫在 OpenAPI schema 裡（`/openapi.json`），Swagger 上看得到。錯誤一律是同一個格式：

```json
{"code": "move_not_allowed", "message": "Only a Waiting Ticket that a Customer has Claimed can be marked Ready.", "field": null}
```

`code` 是穩定的機器可讀代碼；`message` 是給人看的說明（API 用英文，前端會依 `code` 顯示中文）；驗證錯誤的 `field` 指出哪個欄位。回應不含 stack trace、SQL、token 或密碼雜湊。

## 驗收流程

以下「實際結果」是 2026-12-13 在本機 `uv run seed` + `uv run serve` 後，用 curl 送出請求所看到的回應（token 與 Claim code 以 `<...>` 代替）。對應的畫面文字取自前端原始碼。

### 正常流程：發號 → Claim → 可取餐 → 已取餐

| # | 步驟 | 預期結果 | 實際結果 |
| --- | --- | --- | --- |
| 1 | Vendor `oyster` 登入（前端 `/vendor`） | 200，設定 httpOnly、SameSite=Lax 的 `ry_vendor_session` cookie | 200 `{"id":1,"display_name":"阿婆蚵仔煎"}`；cookie jar 中 `ry_vendor_session` 標記 HttpOnly |
| 2 | 按「+」發 Ticket | 201，號碼 1、`waiting`、未 Claim，附一次性 Claim URL | 201 `{"id":1,"number":1,"state":"waiting","claimed":false,...,"claim_url":"/claim/<code>"}` |
| 3 | Customer 掃 QR code（`POST /api/claims`） | 200，第一次 Claim 建立 Board 與 cookie `ry_board_1` | 200 `{"market_id":1,"ticket_id":1}`；cookie `ry_board_1` 標記 HttpOnly |
| 4 | Vendor 的清單 | 這張 Ticket 顯示已被 Claim | 200 `[{"id":1,"number":1,"state":"waiting","claimed":true,...}]` |
| 5 | Customer 看 Board | 顯示攤名、號碼、狀態與 Map pin | 200 `{"market_id":1,"tickets":[{"id":1,"number":1,"state":"waiting","vendor_id":1,"vendor_name":"阿婆蚵仔煎"}],"map":{"picture":"/map-demo.svg","pins":[{"vendor_id":1,"vendor_name":"阿婆蚵仔煎","x":0.2,"y":0.3}]}}` |
| 6 | Vendor 按「可取餐」 | 200，`ready`；Board 下一次更新（每 5 秒）顯示 `ready`，前端震動並發聲 | 200 `{"id":1,...,"state":"ready","claimed":true,...}`；Board 回 `"state":"ready"` |
| 7 | Vendor 按「已取餐」 | 200，`collected`，離開 Vendor 的清單 | 200 `{"id":1,...,"state":"collected",...}` |

自動化測試：`tests/test_ticket_moves.py::test_full_flow_issue_claim_ready_on_the_board_then_collected`（通過）。

### 錯誤流程：Ticket 還沒被 Claim 就標記可取餐

Customer 沒掃 QR code 時，系統無法通知他，所以 Vendor 必須喊號。

| # | 步驟 | 預期結果 | 實際結果 |
| --- | --- | --- | --- |
| 1 | Vendor 登入並發一張 Ticket，不 Claim | 201，`waiting`、`claimed:false` | 201 `{"id":1,"number":1,"state":"waiting","claimed":false,...}` |
| 2 | Vendor 按「可取餐」（`POST /api/vendor/tickets/1/ready`） | 409 `move_not_allowed`；前端顯示「只有已被 Customer 認領、還在等待中的 Ticket 才能標為可取餐。未認領的請喊號。」 | 409 `{"code":"move_not_allowed","message":"Only a Waiting Ticket that a Customer has Claimed can be marked Ready.","field":null}` |
| 3 | 再查這張 Ticket | 不變：仍是 `waiting`、未 Claim | `GET /api/vendor/tickets` 回 `[{"id":1,"number":1,"state":"waiting","claimed":false,...}]` |

同一類的拒絕我也實際試過：已取餐的 Ticket 再按可取餐 → 409 `move_not_allowed`，之後 `GET /api/vendor/tickets/1` 仍是 `collected`。自動化測試：`tests/test_ticket_moves.py::test_every_other_move_returns_409_and_leaves_the_ticket_unchanged`（10 種不允許的轉換，含未 Claim 就可取餐，全部通過）。

其他錯誤的實際回應：

| 情況 | 實際回應 |
| --- | --- |
| 錯的密碼 / 不存在的帳號 | 兩者都是 401 `{"code":"invalid_credentials","message":"Login or password is wrong.","field":null}` |
| 沒登入就發 Ticket | 401 `not_signed_in` |
| 不存在的 Ticket | 404 `ticket_not_found` |
| 不存在的 Claim code | 404 `unknown_code`（前端：「無法辨識這個 QR code。請向攤商確認。」） |
| 沒有 Board cookie 就看 Board | 401 `no_board` |
| Claim body 少了 `code` | 422 `{"code":"validation_error","message":"code: Field required","field":"code"}` |

## 資料模型

6 個資料表，定義在 `src/readyyet/db/sql.py`（SQLite 與 D1 共用同一份 SQL）。時間都是 UTC ISO-8601 字串；token、Claim code 與限制次數的 key 都只存 HMAC 雜湊。

| 資料表 | 是什麼 | 主要欄位 |
| --- | --- | --- |
| `markets` | Market | `id`、`name`、`map_picture`（Map 圖）、`time_zone`（預設 `Asia/Taipei`）、`rollover_time`（每天換日的時間，預設 `05:00`，用來算 Market day） |
| `vendors` | Vendor | `id`、`market_id`、`display_name`（攤名）、`login`（UNIQUE）、`password_hash`（PBKDF2-SHA256）、`pin_x` / `pin_y`（Map 上 pin 的位置，0 到 1 的比例） |
| `boards` | Customer 的 Board | `id`、`market_id`、`token_hash`（UNIQUE，對應 cookie `ry_board_<market_id>`）、`created_at` |
| `tickets` | Ticket | `id`、`vendor_id`、`market_day`、`number`、`state`、`claim_code_hash`（UNIQUE）、`board_id`（未 Claim 時為 NULL）、`created_at`、`updated_at` |
| `vendor_sessions` | Vendor 的登入 session | `token_hash`（主鍵，對應 cookie `ry_vendor_session`）、`vendor_id`、`expires_at` |
| `failed_attempts` | Claim 次數限制與登入次數限制的失敗次數 | `key`（`claim-ip:<位址>` 或 `sign-in:<位址>:<帳號>` 的雜湊）、`window_start`（10 分鐘時段的開始）、`count`；主鍵是 (`key`, `window_start`) |

**關聯**（都是 `REFERENCES` 外鍵）：

- Market 1–N Vendor（`vendors.market_id`），Vendor 1–N Ticket（`tickets.vendor_id`）。Ticket 沒有自己的 `market_id`，它的 Market 就是它的 Vendor 的 Market。
- Board N–1 Market（`boards.market_id`）：一個 Customer 在每個 Market 各有一個 Board。
- Ticket N–0..1 Board（`tickets.board_id`）：Claim 之前沒有 Board，Claim 之後屬於剛好一個 Board。
- Vendor 1–N session（`vendor_sessions.vendor_id`）：同一個 Vendor 可以在多支手機上同時登入。
- `failed_attempts` 不連到其他資料表。

**由資料庫強制的規則**：

- 部分唯一索引 `tickets_live_number`：(`vendor_id`, `market_day`, `number`) 在 `state IN ('waiting', 'ready')` 的 Ticket 之間唯一，也就是同一個 Vendor 在同一個 Market day 不會有兩張號碼相同、還在 Waiting 或 Ready 的 Ticket。這是同時發號時的最後防線：發號撞到這個索引就換下一個號碼重試。
- CHECK：`tickets.state` 只能是 `waiting`、`ready`、`collected`、`cancelled`；`tickets.number` 在 1 到 999 之間；`vendors.pin_x` 與 `pin_y` 在 0 到 1 之間。
- UNIQUE：`tickets.claim_code_hash`（每個 Claim code 只對應一張 Ticket）、`boards.token_hash`（每個 Board token 只對應一個 Board）、`vendors.login`。

哪些狀態轉換允許、Ticket 只能在 Claim 之後變成 Ready、只有自己的 Vendor 能移動它，這些規則在 API 裡用有條件的 UPDATE 強制（見「四項安全風險」），不是資料表的 constraint。

## 四項安全風險

| 風險 | 保護方式 | 怎麼測 | 結果 |
| --- | --- | --- | --- |
| **1. 看到別的 Customer 的 Board** | Board 只認 httpOnly cookie `ry_board_<market_id>` 裡的 token（至少 128 bits 隨機、資料庫只存雜湊），不認網址裡的 id。Board 只列出被這個 Board Claim 的 Ticket；查詢不在這個 Board 上的單一 Ticket 一律回 404（不回 403），不透露它存不存在。沒有或偽造的 cookie 回 401。每個 Market 各自一個 cookie。 | `tests/test_claims_and_board.py`：`test_security_another_boards_cookie_never_sees_these_tickets`、`test_security_a_ticket_not_on_the_board_is_404_whether_or_not_it_exists`、`test_the_board_returns_401_without_a_board_cookie`、`test_a_forged_board_cookie_returns_401`、`test_a_board_cookie_works_only_in_its_own_market` | 全部通過。手動：第二支手機 Claim 另一張 Ticket 後，它的 Board 只有自己那張；查第一支手機的 Ticket 1 回 404 `ticket_not_found`，與查不存在的 99999 回應完全相同。 |
| **2. Claim 不屬於自己的 Ticket** | Claim code 至少 128 bits 隨機、資料庫只存雜湊、只能用一次：Claim 是一個有條件的 UPDATE（`board_id IS NULL AND state='waiting'`），兩個 Board 同時搶只有一個成功。別的 Board 再 Claim 回 409；同一個 Board 重複 Claim 回 200 且不變。猜 code 有次數限制（見下方「Claim 次數限制」）。 | `tests/test_claims_and_board.py`：`test_a_ticket_claimed_by_another_board_returns_409`、`test_a_stranger_with_their_own_board_cannot_take_a_claimed_ticket`、`test_claiming_a_ticket_already_on_this_board_succeeds_and_changes_nothing`、`test_an_unknown_code_returns_404`、`test_two_boards_racing_for_one_ticket_only_one_wins`；`tests/test_claim_limit.py`：`test_going_past_the_limit_returns_429_in_the_error_shape` 等 7 個 | 全部通過。手動：同一個 code 由另一支手機 Claim → 409 `already_claimed`；原手機重複 Claim → 200 不變；不存在的 code → 404 `unknown_code`；同一位址累計 10 個不存在的 code 後 → 429 `too_many_claims`，連真的 code 也回 429。 |
| **3. Vendor 移動別的 Vendor 的 Ticket** | Vendor 路由都需要 httpOnly session cookie（token 只存 HMAC 雜湊，24 小時到期），沒有就 401。移動 Ticket 時先確認 Ticket 屬於這個 Vendor（否則 403 `not_your_ticket`），再用一個同時檢查 id、Vendor 與目前狀態的有條件 UPDATE；被拒絕的移動不改任何資料。清單只列出自己的 Ticket。 | `tests/test_ticket_moves.py`：`test_vendor_b_moving_vendor_as_ticket_gets_403_and_it_stays_unchanged`（ready、collected、cancelled 三種）、`test_vendor_b_reading_vendor_as_ticket_gets_403`、`test_ticket_routes_need_a_vendor_session`；`tests/test_vendor_auth.py`：`test_vendor_routes_return_401_without_a_session`、`test_vendor_routes_return_401_with_a_made_up_session` | 全部通過。手動：Vendor `chicken` 取消 `oyster` 的 Ticket → 403 `not_your_ticket`；讀取它 → 403；`chicken` 的清單 → `[]`。 |
| **4. 猜 Vendor 的密碼** | 同一個帳號從同一個用戶端位址在 10 分鐘的固定時段內登入失敗 5 次後，該時段剩下的時間裡，這個帳號從這個位址的所有登入都回 429 `too_many_sign_ins`，連正確的密碼也一樣，所以猜的人無法得知是否猜中。先檢查次數再驗證密碼，被擋下的嘗試不跑 PBKDF2。已登入的 Vendor 的 session 不受影響。錯的帳號與錯的密碼仍回同樣的 401（見下方「登入次數限制」）。 | `tests/test_sign_in_limit.py`：`test_the_sixth_wrong_password_gets_429_in_the_error_shape`、`test_while_over_the_limit_the_right_password_also_gets_429`、`test_the_right_password_still_signs_in_up_to_the_limit`、`test_successful_sign_ins_do_not_count`、`test_sign_in_is_allowed_again_in_the_next_window`、`test_another_login_from_the_same_address_is_unaffected`、`test_the_same_login_from_another_address_is_unaffected`、`test_a_signed_in_vendor_keeps_their_session`、`test_a_made_up_cloudflare_header_does_not_escape_the_limit_locally`、`test_behind_cloudflare_the_limit_is_per_cf_connecting_ip` 等 13 個 | 全部通過。手動（2026-12-14，本機 `uv run seed` + `uv run serve`，curl）：`oyster` 連續 5 個錯的密碼 → 401 `invalid_credentials`；第 6 次錯的密碼 → 429 `too_many_sign_ins`；接著用正確的密碼 → 429；正確的密碼加上偽造的 `CF-Connecting-IP: 198.51.100.20` → 仍是 429；同一個位址登入 `chicken` → 200。請求紀錄只有 `POST /api/vendor/sign-in 401`、`429` 與 `200 vendor:2`，沒有密碼。 |

其他相關保護與測試：錯的帳號與錯的密碼回同樣的 401，不透露帳號是否存在（`test_wrong_login_and_wrong_password_get_the_same_401`）；未預期的錯誤回 500 且不含 stack trace 或 SQL（`test_unexpected_failure_returns_500_without_internal_details`）；請求紀錄只記 method、route 樣板、status 與 Vendor / Board id，不記 token、cookie、Claim code（`tests/test_logging.py`、`test_the_claim_log_names_the_board_but_never_the_code_or_token`）；所有 SQL 都用 `?` 參數綁定（ADR 0001）；密碼用 PBKDF2-SHA256（100,000 次、每組密碼各自的 salt）。

SQL injection 有測試（`tests/test_sql_injection.py`）：登入帳號填 `' OR 1=1 --`（即使配上真的密碼）回一般的 401 `invalid_credentials`，之後真的 Vendor 照常登入（`test_an_injection_login_gets_the_ordinary_401_and_the_real_vendor_still_signs_in`）；Claim code 填 `x' OR '1'='1` 回 404 `unknown_code`，Vendor 的 Ticket 仍是 Waiting、沒有被 Claim（`test_an_injection_claim_code_gets_404_and_leaves_the_vendors_tickets_waiting`）。

沒有加 CSP 等安全標頭：React 會跳脫所有輸出、不呈現任何使用者提供的 HTML，而且 Ticket 只帶號碼與狀態，沒有可注入的文字。

### Claim 次數限制

為了防止有人猜 Claim code：同一個用戶端位址在 10 分鐘的固定時段內送出 10 個不存在的 Claim code 後，該時段剩下的時間裡，這個位址的所有 Claim 都回 429（`too_many_claims`），Claim 頁會顯示「嘗試太多次了」。

- **只計算不存在的 code**：成功的 Claim、重複 Claim 自己的 Ticket、已被別人 Claim 的 Ticket 都不算，所以很多 Customer 共用同一個位址（電信 NAT、市集 Wi-Fi）正常 Claim 時不會用掉次數。
- **超過之後連正確的 code 也回 429**，直到這個 10 分鐘時段結束。這是刻意的：如果正確的 code 仍放行，猜的人就能一直猜下去（每猜中一次就知道 code 是真的）。代價是：共用同一個位址的 Customer 中若有人在猜，其他人在該時段剩下的時間裡也會被擋，只能請 Vendor 喊號或稍後再 Claim。
- **檢查與計數不是同一個步驟**（不是原子操作）：先讀目前次數、Claim 失敗後再記一次，大量同時送出時可能略超過 10 次。
- **位址**：只有在 `READYYET_BEHIND_CLOUDFLARE=1`（Worker 一律開啟）時才採用 Cloudflare 的 `CF-Connecting-IP` header（Cloudflare 會覆寫用戶端自己送的值）；否則用連線來源位址，用戶端自己送的 `CF-Connecting-IP` 一律忽略，所以本機偽造這個 header 也繞不過限制（`test_a_made_up_cloudflare_header_does_not_escape_the_limit_locally`）。資料庫只存位址的雜湊。
- 次數存在 `failed_attempts` 資料表，所以在 D1 上也能用，不需要其他服務。

（10 次 / 10 分鐘是自訂的門檻，沒有實際流量資料支持：假設。）

### 登入次數限制

為了防止有人猜 Vendor 的密碼：同一個帳號從同一個用戶端位址在 10 分鐘的固定時段內登入失敗（401 `invalid_credentials`）5 次後，該時段剩下的時間裡，這個帳號從這個位址的所有登入都回 429（`too_many_sign_ins`），Vendor 登入畫面會顯示「嘗試太多次了，請 10 分鐘後再試，或聯絡主辦單位。」。

- **只計算失敗的登入**：成功的登入不算，也不會把次數歸零，所以 Vendor 在油膩的手機上打錯幾次密碼不會被擋。
- **超過之後連正確的密碼也回 429**，直到這個 10 分鐘時段結束，否則猜的人就能從回應得知猜中了。檢查在驗證密碼之前，被擋下的嘗試不跑 PBKDF2。已經登入的 Vendor 繼續用原本的 session。
- **以「位址 + 帳號」為單位**：帳號照登入時查詢的樣子使用。只用帳號的話，任何人都能在市集進行中把某個 Vendor 鎖在外面；只用位址的話，市集 Wi-Fi 上一支手機打錯就會擋住那裡所有的 Vendor。代價是：從很多個位址分散猜同一個帳號時，每個位址各自只被限制 5 次，整體只是被放慢，沒有被擋住。
- **位址**與 Claim 次數限制相同：只有在 Cloudflare 後面才採用 `CF-Connecting-IP`，本機偽造這個 header 繞不過限制。資料庫只存「位址 + 帳號」的雜湊。
- 與 Claim 次數限制共用同一套失敗次數機制與 `failed_attempts` 資料表；檢查與計數同樣不是原子操作，大量同時送出時可能略超過 5 次。

（5 次 / 10 分鐘是自訂的門檻，沒有實際流量資料支持：假設。）

## 哪些是真的、哪些是 seed 或模擬、哪些刻意不做

**真的（實際執行的程式）**

- 完整的 HTTP API 與它的規則：Vendor 登入 / 登出與 session、發號（每個 Vendor 每個 Market day 從 1 開始、999 之後回到 1、跳過還在用的號碼、同時發號不重複、部分唯一索引作為最後防線）、狀態轉換、Claim、Board、Map 資料、Claim 次數限制、登入次數限制、統一錯誤格式、請求紀錄。
- SQLite 資料庫（純參數化 SQL，無 ORM；同一份 SQL 供 D1 使用）。
- 兩個前端頁面（React + TypeScript + Vite + Tailwind CSS）：Vendor 畫面（登入、畫面底部的「+」發號與 QR code、每 5 秒自動更新的清單與可取餐 / 已取餐 / 取消、操作成功提示、連線中斷提示）與 Board（Claim 頁、每 5 秒更新、可取餐排最上面、已結束的收起來、震動與提示音、Map、離線提示）。

**seed 或模擬**

- Market、Organizer 的設定、Vendor 與帳號、Map 圖與 pin 位置：全部由 `uv run seed` 建立，Market「寧夏夜市（示範）」、5 個示範攤位與「評審試用攤」都是虛構的示範資料，Map 是一張示範用的 SVG（`/map-demo.svg`），不是真實夜市的配置。
- 測試中的時間由可手動設定的時鐘控制（例如模擬 00:30、05:00 換日）。
- 本機沒有 Cloudflare，Claim 次數限制與登入次數限制用連線來源位址代替 `CF-Connecting-IP`。
- 前端的自動化測試只 stub 網路（見「測試結果」），沒有在真的瀏覽器裡跑，也沒有在實體手機上確認過（含 Map、震動與提示音）。

**刻意不做（spec 的 Out of Scope）**

- 推播（web push、LINE 訊息、簡訊）：iPhone 的 web push 需要先加到主畫面，LINE 推播訊息會用到付費額度。Board 改為每 5 秒向伺服器查詢。
- 點餐、菜單、品項與付款：Ticket 只有號碼與狀態，Vendor 照常收現金、LINE Pay。
- 任何 Organizer 畫面（建立 Market、新增 Vendor、上傳 Map、報表）：由 seed 代替。
- Customer 帳號與找回遺失的 Ticket：手機遺失或清掉瀏覽器時，退回 Vendor 喊號（可能的後續：選用 LINE 登入）。
- 可取餐或未 Claim 的 Ticket 自動過期。
- 產品內的任何 AI 功能。
- 3D 地圖或 GPS：Map 是一張 2D 圖加 pin。
- 一個 Organizer 多個 Market、數據分析、繁體中文以外的介面語言、離線優先。

## 下一步

這個 MVP 還沒處理、接下來要做的限制：

- **推播通知**：Board 現在每 5 秒向伺服器查詢，手機鎖屏或切到別的 App 時 Customer 不會被通知；之後評估 web push（iPhone 需先加到主畫面）或 LINE 訊息。
- **Ticket 自動過期**：沒被 Claim、或可取餐後一直沒取的 Ticket 現在會一直留著，也一直佔著號碼；之後在一段時間或換日後自動結束它們。
- **Organizer 畫面**：建立 Market、新增 Vendor、上傳 Map、解除被鎖住的 Vendor，現在都只能靠 seed。
- **實體手機確認**：前端只在 happy-dom 裡自動化測試過，還沒在真的手機上確認 Claim、Map、震動與提示音。
- **跨位址的次數限制**：登入次數限制以「位址 + 帳號」為單位，從很多個位址分散猜同一個帳號時只會被放慢；之後加上以帳號為單位、跨所有位址的限制（同時要避免讓別人能把 Vendor 鎖在外面）。

## Cloudflare 部署（D1）

同一個 FastAPI app 也能跑在 Cloudflare Python Workers + D1（免費方案）。只有 `/api/*`、`/docs`、`/openapi.json` 會進到 Python；前端（`frontend/dist`）由 Workers Static Assets 直接提供，其他路徑（例如 `/claim/<code>`、`/board`）回 `index.html`。

- `src/worker.py`：Worker 進入點（`wrangler.jsonc` 的 `main`）。
- `src/readyyet/worker_app.py`：第一個請求時從 `env` 取得 D1 binding（`env.DB`）、Worker secret `READYYET_SECRET_KEY` 與 `READYYET_SECURE_COOKIES`（與本機 app 的環境變數同名），並開啟 `behind_cloudflare`（Claim 次數限制與登入次數限制採用 `CF-Connecting-IP`）。
- `src/readyyet/db/d1.py`：D1 adapter，實作與 SQLite 相同的 `Database` 介面，執行 `db/sql.py` 的同一份參數化 SQL（ADR 0001）；D1 的「UNIQUE constraint failed」錯誤轉成 `UniqueViolation`。
- 密碼：Workers 的 Pyodide 沒有 `hashlib.pbkdf2_hmac`，所以 `passwords.py` 在那裡改用 WebCrypto（`crypto.subtle`），同樣是 PBKDF2-SHA256、100,000 次，算出的位元組相同，兩邊的雜湊可以互通。
- Seed：D1 在 Worker 外沒有 driver，所以 `uv run seed-d1` 把同一份 seed 寫成 SQL 檔（預設 `seed-d1.sql`，已 gitignore），再用 `wrangler d1 execute --file` 執行。檔案會先刪除並重建所有資料表。
- Secret 不放在程式碼或 repo：部署時用 `wrangler secret put`，本機用 `.dev.vars`（已 gitignore）。

### 本機執行（`wrangler dev` + 本機 D1）

需要 uv 與 Node.js（`npx`）。不需要 Cloudflare 帳號。

```sh
(cd frontend && npm ci && npm run build)          # 產生 frontend/dist
printf 'READYYET_SECRET_KEY=%s\nREADYYET_SECURE_COOKIES=0\n' "$(python3 -c 'import secrets; print(secrets.token_urlsafe(32))')" > .dev.vars
READYYET_DEMO_PASSWORD=<示範密碼> READYYET_REVIEWER_PASSWORD=<評審密碼> uv run seed-d1   # 沒設定的會隨機產生並印出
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
| 4 | Vendor 登入 | `POST /api/vendor/sign-in`（正確密碼，`-c v.jar`） | 200 `{"id":1,"display_name":"阿婆蚵仔煎"}`；`Set-Cookie: ry_vendor_session=…; HttpOnly; Max-Age=86400; Path=/; SameSite=lax`（`.dev.vars` 設定不加 Secure，所以沒有 Secure；當時的變數名稱是 `COOKIE_SECURE`，之後改名為 `READYYET_SECURE_COOKIES`） |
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

### 部署到 Cloudflare

已部署在 <https://readyyet.yiminman.com>（2026-12-14）。`wrangler.jsonc` 已填入這個 D1 的 `database_id`，並用 `routes` 把 Worker 掛在自訂網域 `readyyet.yiminman.com`（Cloudflare 自動建立 DNS 紀錄與憑證，該網域須在同一個 Cloudflare 帳號）。部署到自己的帳號時，換掉 `database_id` 與 `routes`。

```sh
npx wrangler login
npx wrangler d1 create readyyet          # 把印出的 database_id 填進 wrangler.jsonc 的 DB binding
python3 -c 'import secrets;print(secrets.token_urlsafe(32))' | uvx --from workers-py pywrangler secret put READYYET_SECRET_KEY
READYYET_DEMO_PASSWORD=<示範密碼> READYYET_REVIEWER_PASSWORD=<評審密碼> uv run seed-d1
uvx --from workers-py pywrangler d1 execute readyyet --remote --file seed-d1.sql
uv run --group stills stills && uv run --group stills video   # 示範影片，見「示範影片」
(cd frontend && npm ci && npm run build)
uvx --from workers-py pywrangler deploy
```

**更新已存在的 D1：** 舊版的次數資料表叫 `claim_attempts`，這一版改名為 `failed_attempts`。已經 seed 過舊版的 D1，要在部署這一版之前先改名，否則 Claim 與登入都會回 500：

```sh
uvx --from workers-py pywrangler d1 execute readyyet --remote --command "ALTER TABLE claim_attempts RENAME TO failed_attempts;"
```

（重新 seed 也可以，seed 會刪掉舊的 `claim_attempts`，但會清空所有資料。）

部署後對 <https://readyyet.yiminman.com> 跑了一次冒煙測試（2026-12-14），結果全部符合預期：首頁與 `/docs` 回 200；錯誤密碼 401 `invalid_credentials`；正確密碼 200，cookie 帶 `Secure`；發出第 1 號 Ticket；未 Claim 就標可取餐 409 `move_not_allowed`；Claim 成功；另一個 Board 再 Claim 同一張 409 `already_claimed`；標可取餐後 Board 顯示「阿婆蚵仔煎 1 號 ready」與 1 個 Map 圖釘；標已取餐 200；沒有 Board cookie 讀 Board 401 `no_board`。

加上登入次數限制後重新部署（2026-12-14，Worker 版本 `cdedb1be`）：先用上面那行 `ALTER TABLE` 把遠端 D1 的 `claim_attempts` 改名為 `failed_attempts`（沒有重新 seed，Market、Vendor 與 Ticket 資料不變），再部署。冒煙測試：`/api/vendor/sign-in` 在 OpenAPI 列出 429；對 `oyster` 連續 5 次錯誤密碼都回 401 `invalid_credentials`，第 6 次回 429 `too_many_sign_ins`；同一個位址用 `chicken` 登入錯誤密碼仍回一般的 401（不受影響）；作者在 Vendor 畫面上確認被鎖住時無法登入，10 分鐘時段結束後同一帳號可正常登入。

`wrangler.jsonc` 的 `vars` 已設定 `READYYET_SECURE_COOKIES=1`，部署後 cookie 都帶 Secure（自訂網域與 `*.workers.dev` 都是 HTTPS）。

免費方案的限制：每個請求 10 ms CPU（D1 與網路等待不算；密碼雜湊走 WebCrypto 原生實作），每天 100,000 個請求。Board 每 5 秒更新一次，一個開著的 Board 每小時約 720 個請求，所以每天約可撐 140 個 Board 小時（假設：只算 Board 的更新請求，不含 Vendor 畫面每 5 秒的更新與其他操作；未實測），示範用足夠。實際部署後的 CPU 用量尚未量測。

## 專案結構（給開發者）

```
src/readyyet/
  app.py         create_app()：掛上 router、錯誤處理、請求紀錄、前端
  config.py      Settings：從環境變數讀設定
  cli.py         `uv run serve`、`uv run seed` 與 `uv run seed-d1`
  errors.py      唯一的錯誤格式 ErrorResponse {code, message, field} 與 ApiError
  logging.py     請求紀錄：只記 method、route 樣板、status（不記 token、cookie、路徑參數）；route_template() 也供 errors.py 使用
  frontend.py    提供 frontend/dist 的檔案，其他非 /api 路徑回 index.html
  deps.py        FastAPI dependency（StoreDep / get_store、get_clock：取得現在時間，測試可替換）
  ticket_rules.py Ticket 規則（純函式、無 I/O）：Market day、號碼分配、狀態轉換表
  auth.py        Vendor 登入、session cookie、CurrentVendor、token 雜湊
  claims.py      Claim 與它建立的 Board：Board token 與 cookie、CurrentBoard
  claim_limit.py Claim 次數限制（見上方「Claim 次數限制」）
  sign_in_limit.py 登入次數限制（見上方「登入次數限制」）
  worker_app.py  Cloudflare Python Worker 版的 app：從 env 取得 D1 binding 與設定
  routers/       每個功能一個 APIRouter，前綴 /api
  db/
    sql.py       所有 SQL 都在這裡（SQLite 與 D1 共用同一份）
    database.py  非同步的 Database 介面（adapter 要實作的方法）與共用的 UniqueViolation 轉換
    sqlite.py    SQLite adapter
    d1.py        Cloudflare D1 adapter（Worker 上使用）
    sql_file.py  把 seed 寫成給 D1 執行的 SQL 檔（ADR 0001 的例外，見該 ADR）
    store.py     Store：API 需要的資料操作，用 sql.py 的語句組成
  seed.py        示範資料
  passwords.py   PBKDF2-SHA256 密碼雜湊
  video/stills.py `uv run --group stills stills`：用 Playwright 從真的 App 截出影片用的畫面
  video/build.py  `uv run --group stills video`：用截圖、圖表和字幕檔建置示範影片（見「示範影片」）
  video/music.py  背景音樂：找出 video/music/ 裡的曲子，算出音量、淡入淡出與重複次數
src/worker.py    Cloudflare Worker 進入點（wrangler.jsonc 的 main）
frontend/        React + TypeScript + Vite + Tailwind CSS
  public/diagrams/  共用的 SVG 圖：core-flow.svg（號碼牌流程）、security.svg（四項安全風險），首頁與展示影片都用這兩張
  public/screens/   「怎麼運作」的三張截圖（從 stills/ 裁切、縮小成 360 像素寬的 WebP）
  public/video/     建置好的示範影片（gitignored，由 `uv run --group stills video` 放進來）
video/narration/ 示範影片每一幕的字幕檔
video/music/     示範影片的背景音樂（track.ogg）與它的出處、授權（SOURCE.md）
tests/           pytest：對 app 送 HTTP 請求，每個測試一個新的、已 seed 的 SQLite
```

前端開發時可另開 `cd frontend && npm run dev`，Vite 會把 `/api` 轉給執行中的 `uv run serve`。

- 新增功能：在 `routers/` 加一個 `APIRouter(prefix="/api/...")`，在 `app.py` 用 `app.include_router()` 掛上；錯誤一律 `raise ApiError(status, code, message)`，並用 `responses=error_responses(401, 404, ...)` 寫進 OpenAPI。
- 新增查詢：SQL 寫在 `db/sql.py`，值一律用 `?` 參數綁定，再在 `Store` 加一個方法。router 不直接寫 SQL。
- 測試：fixture `client`（`httpx.AsyncClient`）與 `seeded`（示範 Vendor 的 `login` / `password`）見 `tests/conftest.py`；`new_client()` 給另一支手機（自己的 cookie）。測試只看狀態碼、回應內容與 cookie。
- 時間：fixture `clock` 透過 `app.dependency_overrides[get_clock]` 換成可手動設定的時鐘（預設 2026-12-12 19:00 台北時間），例如 `clock.set_local("2026-12-13 00:30")`。
- 號碼分配不用 transaction（D1 不支援）：先算出下一個號碼再 INSERT，若撞到部分唯一索引 `tickets_live_number` 就重算再試。
