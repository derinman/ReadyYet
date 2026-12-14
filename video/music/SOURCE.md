# 示範影片的背景音樂：出處與授權

建置影片時，`uv run --group stills video` 會把這個資料夾裡唯一的 `track.<副檔名>` 墊在旁白底下（比旁白小 19 dB，開頭 2 秒淡入、最後 3 秒淡出，比影片短就重複播放）。

## 目前用的曲子：`track.ogg`

| 項目 | 內容 |
| --- | --- |
| 曲名 | Softly（專輯 *Melodies With a Beat* 第 6 首） |
| 作者 | Loyalty Freak Music |
| 出處 | https://commons.wikimedia.org/wiki/File:Loyalty_Freak_Music_-_06_-_Softly.ogg （原始出處：https://freemusicarchive.org/music/Loyalty_Freak_Music/MELODIES_WITH_A_BEAT/Loyalty_Freak_Music_-_MELODIES_WITH_A_BEAT_-_06_Softly ） |
| 授權 | CC0 1.0 公眾領域貢獻宣告：https://creativecommons.org/publicdomain/zero/1.0/deed.zh-hant |
| 檔案 | Ogg Vorbis，立體聲 44.1 kHz，4 分 21.6 秒，未經修改；SHA-256 `6fea22d33d59b8e27f13d19e2b2a8069275e1784b8e989cedc79cb952937e5d9` |

CC0 代表作者放棄了這首曲子的所有著作權，可以複製、修改、散布，商業用途也行，不必取得同意，也不必標示作者。這裡還是記下作者和出處，方便查證。授權是 2026-12-14 從 Wikimedia Commons 的檔案頁面和 CC0 授權頁面確認的。

## 其他候選曲

都是 CC0、在 Wikimedia Commons 上，授權同樣在 2026-12-14 確認過。

| 曲名 | 作者 | 長度 | 出處 |
| --- | --- | --- | --- |
| Lofi music 001 | Luisalvaz | 2:46（會重複播放） | https://commons.wikimedia.org/wiki/File:Lofi_music_001.wav |
| In the restaurant（專輯 *The Girl with the Baseball Bat* 第 3 首） | Komiku | 2:30（會重複播放） | https://commons.wikimedia.org/wiki/File:Komiku_-_03_-_In_the_restaurant.ogg |
| Work（專輯 *Melodies With a Beat* 第 13 首） | Loyalty Freak Music | 2:25（會重複播放） | https://commons.wikimedia.org/wiki/File:Loyalty_Freak_Music_-_13_-_Work.ogg |

## 怎麼換曲子

1. 下載新的曲子，取名為 `track.<原本的副檔名>`（例如 `track.mp3`），換掉這個資料夾裡原本的 `track.ogg`。資料夾裡只能有一個 `track.*`，有兩個時建置會停下來。
2. 更新上面「目前用的曲子」這張表。
3. 重跑 `uv run --group stills video`。音量會依新曲子的響度自動調整，不必改程式。
