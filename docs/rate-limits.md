# 次數限制

好了沒有兩道次數限制：一道擋猜 Claim code，一道擋猜攤商密碼。兩道共用同一套失敗次數機制，次數都記在 `failed_attempts` 資料表（見[資料模型](data-model.md)），所以在 D1 上也能用，不需要其他服務。

## 🎫 Claim 次數限制

同一個用戶端位址在 10 分鐘的固定時段內，送出 10 個不存在的 Claim code 之後，這個時段剩下的時間裡，這個位址的所有 Claim 都回 429（`too_many_claims`）。認領頁會顯示「嘗試太多次了」。

這樣取捨：

- **只算不存在的 code**：認領成功、重複認領自己的號碼牌、號碼牌已經有人認領，都不算次數。很多顧客共用同一個位址（電信 NAT、市集 Wi-Fi）時，正常認領不會用掉次數。
- **超過之後，連正確的 code 也回 429**，直到這個 10 分鐘時段結束。這是刻意的：如果正確的 code 照樣放行，猜的人每猜中一次就知道 code 是真的，可以一直猜下去。
- **代價**：共用同一個位址的顧客裡只要有人在猜，其他人在這個時段剩下的時間也一樣認領不了，只能請攤商喊號，或稍後再認領。
- **先查再記，不是原子操作**：先讀目前的次數，認領失敗後再記一次。大量同時送出時，次數可能略超過 10 次。
- **位址怎麼取**：只有 `READYYET_BEHIND_CLOUDFLARE=1`（Worker 一律開啟）時，才採用 Cloudflare 的 `CF-Connecting-IP` header，Cloudflare 會覆寫用戶端自己送的值。其他情況一律用連線的來源位址，用戶端自己送的 `CF-Connecting-IP` 直接忽略，所以在本機偽造這個 header 也繞不過限制（`test_a_made_up_cloudflare_header_does_not_escape_the_limit_locally`）。
- 資料庫只存位址的雜湊。

【假設】10 次、10 分鐘是自訂的門檻，沒有實際流量的資料支持。

## 🔑 登入次數限制

同一個帳號從同一個用戶端位址，在 10 分鐘的固定時段內登入失敗（401 `invalid_credentials`）5 次之後，這個時段剩下的時間裡，這個帳號從這個位址的所有登入都回 429（`too_many_sign_ins`）。攤商登入畫面會顯示「嘗試太多次了，請 10 分鐘後再試，或聯絡主辦單位。」

這樣取捨：

- **只算失敗的登入**：登入成功不算，也不會把次數歸零。攤商在油膩的手機上打錯幾次密碼，不會因此就登不進去。
- **超過之後，連正確的密碼也回 429**，直到這個 10 分鐘時段結束，不然猜的人看回應就知道猜中了。次數的檢查在驗證密碼之前，擋下來的嘗試不跑 PBKDF2。
- **已經登入的攤商不受影響**，繼續用原本的 session。
- **以「位址 + 帳號」為單位**，帳號照登入時查詢的樣子使用。只看帳號的話，任何人都能在市集開張時把某個攤商鎖在外面；只看位址的話，市集 Wi-Fi 上一支手機打錯，那裡所有的攤商都登不進去。
- **代價**：從很多個位址分散猜同一個帳號時，每個位址各自只限 5 次，整體只是變慢，擋不住。之後的做法寫在 [README](../README.md) 的「下一步」。
- **先查再記，不是原子操作**，和 Claim 次數限制一樣。大量同時送出時，次數可能略超過 5 次。
- **位址怎麼取**和 Claim 次數限制相同：只有在 Cloudflare 後面才採用 `CF-Connecting-IP`，在本機偽造這個 header 繞不過限制。資料庫只存「位址 + 帳號」的雜湊。

【假設】5 次、10 分鐘是自訂的門檻，沒有實際流量的資料支持。

## 🧪 測試

- Claim 次數限制：`tests/test_claim_limit.py`，例如 `test_going_past_the_limit_returns_429_in_the_error_shape`。
- 登入次數限制：`tests/test_sign_in_limit.py`，例如 `test_while_over_the_limit_the_right_password_also_gets_429`、`test_the_same_login_from_another_address_is_unaffected`、`test_behind_cloudflare_the_limit_is_per_cf_connecting_ip`。
