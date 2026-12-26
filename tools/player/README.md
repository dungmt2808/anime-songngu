# Song Ngữ: trình phát anime song ngữ Nhật–Việt

Đây là một trang web, dùng được trên cả máy tính và điện thoại. Video lấy từ **Google Drive của cậu**, hoặc từ chính máy tính này.

Tính năng:
- **Xem:** phụ đề Nhật có furigana và tiếng Việt (khi có `.vi.srt`), bấm vào từ để mở bảng từ, bấm vào câu để tua, nút dừng sau mỗi câu, chỉnh tốc độ. Phụ đề TV hay xuống dòng giữa câu: app nối lại thành một dòng, chỉ giữ chỗ xuống dòng khi câu đã hết hoặc đổi người nói (`joinRows` trong `app.js`; file phụ đề không đổi).
- **Chỉnh phụ đề sớm/muộn** bằng nút `−` `+` hoặc phím `[` `]`, mỗi lần 0.5 giây. Mỗi tập lưu một độ lệch riêng.
- **Nghĩa dưới từng từ:** bấm nút **Nghĩa** (phím `G`, hoặc nút *Nghĩa* trên thanh nhỏ khi xoay ngang điện thoại). Furigana nằm trên, nghĩa tiếng Việt ngắn nằm dưới từng từ.
  - Mẫu ngữ pháp được gạch tím. Bấm vào để xem nghĩa và giải thích.
  - Hai kiểu hiện ngữ pháp, chọn ở **⚙ → Nghĩa dưới từng từ → Ngữ pháp**: *Bong bóng* (mặc định: chỉ gạch chân tím, bấm vào thì bong bóng hiện nghĩa) hoặc *Nhãn dưới câu* (nghĩa luôn hiện).
  - Chọn cấp ở **⚙ → Nghĩa dưới từng từ**. Ví dụ chọn N4 thì từ và ngữ pháp N5 được ẩn, chỉ hiện từ N4 trở lên và từ không có trong danh sách JLPT. Tên riêng và câu cảm thán không có nghĩa ở dưới.
- **Phân tích:** câu đang nói được tách thành từng từ (cách đọc, từ loại, dạng chia). Có thêm các mẫu ngữ pháp tìm tự động (96 mẫu văn nói từ N5 đến N2, xem `grammar.py`), kèm giải thích tiếng Việt và số câu trong cả bộ có mẫu đó.
- **Học (trang Học, hoặc nút *Học từ* trong thẻ của tập):** học từ và ngữ pháp của một tập trước khi xem.
  - *Lướt*: mỗi trang 12 ô, chạm những gì chưa biết. Ô không chạm được tính là đã biết. Từ đã từng tra được đánh dấu sẵn. Mỗi từ chỉ lướt một lần cho cả bộ phim.
  - *Học thẻ*: mỗi lượt 10 từ và 2 mẫu ngữ pháp chưa biết, thứ lặp lại nhiều trong tập và gặp ở nhiều tập đứng trước. Thẻ có câu trong phim và nút *Xem cảnh này*. Phím: `Space` lật, `1` quên, `2` nhớ, `3` đã thuộc.
  - Lật thẻ thì máy đọc từ (giọng tiếng Nhật của máy, tắt được ở ⚙ → *Đọc từ khi lật thẻ*), cảnh phim của ví dụ hiện sẵn. *Nghe từ*: phím R. *Nghe ví dụ*: phím V hoặc bấm vào cảnh phim. Bảng từ cũng có nút loa.
  - Bấm nhầm thì *Hoàn tác* (phím Z). Lướt đủ 10 từ chưa biết thì web nhắc học luôn, không cần lướt hết. Trên máy tính lướt trang bằng ← →.
  - *Ôn*: thẻ quay lại sau 1, 3, 7, 16, 35, 90 ngày. Quên thì học lại từ đầu. Số thẻ đến hạn hiện cạnh chữ *Học*. Ngày mới bắt đầu lúc 4 giờ sáng.
  - Khi xem phim ở chế độ Nghĩa: từ đã biết không hiện nghĩa, từ đang học có màu vàng. Đổi bằng nút *Đã thuộc* trong bảng từ, thẻ ngữ pháp hoặc bong bóng.
  - Từ chỉ có trong một tập, hoặc không có trong danh sách JLPT, chỉ được đưa vào khi tập đó nói từ 4 lần trở lên, hoặc khi đã bấm ☆.
  - Ngoài từng tập còn có bộ *N5* đến *N1* và *Từ đã lưu*. Bộ nào cũng xuất được sang Anki.
- **Âm Hán Việt:** từ viết bằng chữ Hán có thêm âm Hán Việt (勉強 = MIỄN CƯỠNG) trong bảng từ, tab Phân tích, Sổ tay, thẻ học và cột cuối của file Anki. Dữ liệu ở `tools/player/meanings/hanviet.tsv`: mỗi chữ một âm chính, thêm dòng riêng cho từ đọc khác (音楽 = âm nhạc).
- **Sổ tay:**
  - *Đã lưu*: những từ cậu bấm ☆;
  - *Đã tra*: tự lưu mọi từ cậu đã bấm vào;
  - *Câu*: những câu cậu bấm ♡. Bấm vào thì mở đúng câu đó, kể cả khi phụ đề của tập đã được khớp lại.

  Nút **Học thẻ** đưa các từ đã lưu sang trang Học.

  Mỗi danh sách xuất được ra **Anki** (`.txt`, có câu ví dụ, furigana kiểu Anki và từ được in đậm) hoặc **CSV**. Có thêm nút xuất **toàn bộ từ trong phần đã xem** để nhập vào Anki một lần.
- **Chép chính tả:** nghe một câu, gõ lại (hiragana hoặc kanji), rồi web chấm điểm và tô đỏ chữ sai. Câu trong danh sách bị làm mờ để không lộ đáp án.
- **Shadowing:** nghe mẫu, ghi âm giọng mình, rồi nghe lại hoặc so sánh với bản gốc. Lúc ghi âm phim tự dừng để không lẫn tiếng. Có chế độ tự chạy cả tập; bấm sang câu khác thì chạy tiếp từ câu đó.
- **Sửa phụ đề Việt:** bấm bút chì cạnh phụ đề (phím `E`), sửa rồi bấm **Lưu**. File trên Drive giữ nguyên, câu sửa được lưu riêng và đồng bộ giữa các máy.
  - Xem lại và quay về bản gốc: **Sổ tay → Đã sửa**.
  - Muốn ghi hẳn vào file phụ đề: bấm **Tải danh sách**, rồi chạy `tools/translate/import_edits.py <file>`, `apply.py`, `build_data.py`. Khi file mới lên Drive, web tự bỏ các câu sửa đã trùng.
- **Đồng bộ qua Google Drive:** sổ tay, câu đã sửa, độ lệch phụ đề và chỗ đang xem nằm trong một file ẩn trong Drive của cậu (thư mục app-data), nên máy tính và điện thoại dùng chung.

```
tools/player/
  collect_upload.py  gom mọi file cần upload vào một thư mục
  build_data.py   tạo dữ liệu cho web (tách từ, furigana, từ vựng) từ các file .ja.srt
  serve.py        máy chủ nhỏ để xem ngay trên máy tính / qua Wi-Fi
  web/            mã của trang web (không chứa phim hay phụ đề)
    config.js     ← dán Google Client ID vào đây
```

## 1. Tạo dữ liệu (sau mỗi lần chạy subsync hoặc khi có thêm `.vi.srt`)

```bash
cd anime/tools/player
python3.11 -m pip install --user fugashi unidic-lite     # một lần
python3.11 build_data.py ../../Doraemon-SongNgu --series Doraemon --report ../../.subsync-cache/doraemon-2005/report.json --only-vi
```

Lệnh này ghi thêm vào **chính thư mục phim** các file sau:
- `Doraemon-0002.sub.json`, `Doraemon-0003.sub.json`, ... (mỗi tập một file);
- `Doraemon.index.json` (danh sách tập);
- `Doraemon.vocab.json` (từ vựng của cả bộ).

Chạy mất khoảng 6 giây cho 95 tập.

Trang chủ có phim đang xem dở, hàng *Xem tiếp* gộp mọi phim, rồi *Chọn phim*. Phim xem gần nhất đứng trước. Trang của từng phim (`#phim/Doraemon`) có đủ các tập, chia theo số tập, và các nhóm *Chưa xem*, *Đã xem*, *Ít thoại*, *Tập dài*. Ô tìm kiếm tìm trong mọi phim.

Thêm phim mới: tên hiện trên web khai trong `titles/series.tsv`. Thêm `movie` ở cột ba cho phim điện ảnh: mỗi file là một phim, không đánh số tập. Chạy `build_thumbs.py` trước `build_data.py` để có ảnh bìa trong `*.index.json`.

Trang chủ dùng thêm hai thứ (thiếu cũng chạy được, chỉ không có tên và ảnh):

- **Tên và mô tả tập**: `titles/<Series>.tsv` (`id<TAB>tên<TAB>mô tả`), `build_data.py` tự gộp vào `*.index.json`.
- **Ảnh tập**: `python3.11 build_thumbs.py ../../Doraemon-SongNgu --series Doraemon` tạo `Doraemon.thumbs.json` từ video. Tập đã có ảnh thì giữ nguyên, nên xoá video trên máy rồi vẫn chạy lại được. Đổi ảnh một tập: thêm `--at 0005=822` (giây).

Video của torrent *Doraemon (2005) [JAPAN]* bị hỏng sẵn một đoạn (byte 50-51 MiB của mỗi file, tải lại cũng thế), Chrome phát tới đó là dừng hẳn. Có tập mới thì chạy lệnh này trước `build_data.py`:

```bash
python3.11 find_broken.py ../../Doraemon-SongNgu --series Doraemon
```

Lệnh ghi các đoạn hỏng vào `titles/Doraemon.broken.tsv` (`id<TAB>từ giây<TAB>đến giây`), `build_data.py` gộp vào `*.index.json` (`skip`), web tự nhảy qua. Tập không còn video trên máy thì giữ nguyên dòng cũ.

## 2. Xem ngay trên máy tính

```bash
python3.11 serve.py ../../Doraemon-SongNgu
```

Rồi mở http://localhost:8765. Có nhiều bộ phim thì liệt kê thêm thư mục: `serve.py ../../Doraemon-SongNgu ../../Maruko-SongNgu`.

Muốn xem trên điện thoại ở nhà, khỏi cần Drive: thêm `--lan`, rồi mở địa chỉ mà lệnh in ra trên điện thoại (dùng chung Wi-Fi). Cách này cần máy tính đang bật.

## 3. Kết nối Google Drive (làm một lần)

### 3a. Đưa phim lên Drive

Upload **cả thư mục** `Doraemon-SongNgu`, gồm video `.mp4`, các file `.sub.json`, `Doraemon.index.json` và `Doraemon.vocab.json`. File `.ja.srt` up lên cũng được, nhưng web không cần.

- Cách dễ: mở drive.google.com rồi kéo thả thư mục vào. Thư mục nặng 46 GB, nên để máy chạy qua đêm.
- Cách chắc hơn cho dung lượng lớn: dùng `rclone`, vì nó tự tải lại phần bị lỗi mạng.
  ```bash
  sudo apt install rclone
  rclone config                 # tạo remote tên "gdrive", loại "drive", đăng nhập bằng tài khoản 5TB
  rclone copy ../../Doraemon-SongNgu gdrive:SongNgu/Doraemon -P --exclude "*.srt"
  ```

Đổi tên file trên Drive là web không tìm thấy, nên giữ nguyên tên.
`build_data.py` bỏ các ký hiệu của đài (`→ ⚞ ⚟ ≫ ≪`) khỏi chữ hiện trên web. File `.srt` và `vi.tsv` vẫn giữ nguyên.

`--only-vi` bỏ qua các tập chưa có `.vi.srt`, để web không hiện tập chưa dịch và chưa upload.

**Gom file cần upload vào một thư mục** (chạy trong `tools/player`, sau `build_data.py`):

```bash
python3.11 collect_upload.py ../../Doraemon-SongNgu ../../Upload-Drive --series Doraemon
```

`Upload-Drive/` chỉ chứa video và dữ liệu mới hoặc đã đổi so với đợt trước. Khi đợt trước đã lên Drive hết, thêm `--new` để dọn thư mục rồi gom đợt mới. Video trong đó là hard link: không tốn thêm ổ cứng, xoá đi không mất bản gốc.

Khi chạy lại `build_data.py` (thêm vietsub, thêm nghĩa từ) thì chỉ cần upload lại các file `.json`, không phải upload lại video:
```bash
rclone copy ../../Doraemon-SongNgu gdrive:SongNgu/Doraemon -P --include "*.json"
```
rclone ghi đè file cùng tên. Nếu upload bằng trình duyệt thì chọn **Thay thế tệp hiện có** (Replace). Lỡ chọn giữ cả hai thì web vẫn dùng bản mới nhất, nhưng nên xóa bản cũ cho gọn.
Không cần chia sẻ công khai: web đọc bằng quyền của chính cậu sau khi đăng nhập.

### 3b. Tạo Google Client ID (miễn phí, khoảng 10 phút)

1. Vào https://console.cloud.google.com/, đăng nhập **đúng tài khoản Drive 5TB**, rồi tạo project mới (ví dụ tên `SongNgu`).
2. Vào **APIs & Services → Library**, tìm **Google Drive API** và bấm **Enable**.
3. Vào **Google Auth Platform**, hay còn gọi là **OAuth consent screen**:
   - App name `SongNgu`, chọn email của cậu, Audience chọn **External**.
   - Ở mục **Audience → Test users**, thêm chính Gmail của cậu.
   - Ở mục **Data access → Add scopes**, chọn `.../auth/drive.readonly` (đọc phim) và `.../auth/drive.appdata` (file ẩn để đồng bộ sổ tay).
4. Vào **Clients → Create client**, loại **Web application**. Ở **Authorized JavaScript origins**, thêm:
   - `http://localhost:8765` để xem trên máy tính;
   - địa chỉ web ở bước 3c, ví dụ `https://<tên-github>.github.io`.
5. Copy **Client ID** (có dạng `xxxx.apps.googleusercontent.com`) và dán vào `web/config.js`:
   ```js
   googleClientId: 'xxxx.apps.googleusercontent.com',
   ```
   Client ID không phải mật khẩu, nên để trong code là bình thường.

Lần đầu đăng nhập, Google sẽ báo *"Google hasn't verified this app"*. App này là của cậu, nên chọn **Continue**.
Cảnh báo này chỉ hiện ở lần cấp quyền đầu tiên. Mỗi lần đăng nhập Google cho dùng 1 giờ; đóng rồi mở lại app trong giờ đó thì không phải đăng nhập. Hết giờ thì web vẫn mở thẳng vào trang chủ bằng bản lưu trên máy: xem danh sách tập, học thẻ, sổ tay đều dùng được, kể cả khi không có mạng (câu ví dụ thì chỉ có ở những tập đã từng mở trên máy đó). Bấm xem một tập thì cửa sổ Google hiện ngay ở lần bấm đó (không phải chọn lại quyền), xong là phim chạy. Nút **Nối Google để đồng bộ** ở trang chủ lấy về chỗ đang xem và sổ tay từ máy khác. Khi đang xem mà sắp hết giờ, góc trên video hiện nút **Gia hạn Google**: bấm vào thì video chạy tiếp, không bị dừng.

### 3c. Đưa web lên mạng để dùng trên điện thoại

Chỉ cần đưa thư mục `web/` lên mạng. Thư mục này không chứa phim hay phụ đề, vì những thứ đó nằm trong Drive của cậu. Có hai cách, đều miễn phí:
- **GitHub Pages (đã chuẩn bị sẵn):** thư mục `anime/` có sẵn `.gitignore` (chỉ đưa code lên, không đưa phim, phụ đề hay file làm việc) và workflow `.github/workflows/pages.yml`.
  1. Tạo repo trên GitHub (nên để **Private** nếu không muốn ai xem code), rồi push thư mục `anime/` lên nhánh `main`.
  2. Vào **Settings → Pages → Source**, chọn **GitHub Actions**.
  3. Mỗi lần push thay đổi trong `tools/player/web/`, GitHub tự deploy lại. Web có địa chỉ `https://<tên-github>.github.io/<repo>/`.

  Repo private vẫn dùng được GitHub Pages với tài khoản GitHub Pro; tài khoản miễn phí thì repo phải là Public. Code không chứa gì bí mật: Client ID là thông tin công khai, phim và phụ đề nằm trong Drive của cậu.
- **Cloudflare Pages / Netlify:** kéo thả thư mục `web/` vào là xong.

Nhớ thêm địa chỉ này vào *Authorized JavaScript origins* ở bước 3b. Chỉ thêm phần gốc, không có đường dẫn: `https://<tên-github>.github.io`.

Mở web trên điện thoại, vào **⚙ → Nguồn video → Google Drive**, rồi bấm **Đăng nhập Google**.

Tuỳ chọn: điền `driveFolderId` trong `config.js` bằng ID thư mục phim (phần cuối URL của thư mục trên Drive). Web sẽ chỉ tìm file trong thư mục đó.

## Test

```bash
node --experimental-websocket --test tools/player/tests/
```
Chạy từ thư mục `anime/`. Cần Node 20 trở lên, `python3`, và Chrome hoặc Chromium (không có Chrome thì phần end-to-end tự bỏ qua). Không cần cài gói npm nào.

- `tests/unit.test.mjs`: nạp thẳng các file trong `web/` vào Node với một DOM giả, kiểm tra:
  - đồng bộ sổ tay (bản mới hơn thắng, xóa cũng được đồng bộ);
  - tìm câu theo thời gian, có tính độ lệch phụ đề;
  - furigana kiểu Anki, xuất Anki/CSV;
  - chấm chép chính tả;
  - phần Drive (API giả lập): phân trang, file trùng tên, id cũ, token hết hạn, lưu sổ tay, mở web khi hết phiên Google hoặc mất mạng;
  - service worker stream video (Range, `bytes=-N`, lỗi từ Drive).
  - chế độ Nghĩa: nghĩa ngắn, lọc theo cấp, không hai mẫu ngữ pháp trên cùng một từ.
- `tests/test_build_data.py` (chạy trong `tools/player`: `python3.11 -m unittest discover -s tests`): bỏ ký hiệu của đài, cấp JLPT của từ, các mẫu ngữ pháp và vị trí của chúng trong câu.
- `tests/e2e.test.mjs`: chạy `serve.py` với bộ phim mẫu `tests/fixture/` (2 tập vài giây, dữ liệu tạo bằng `build_data.py`), mở Chrome headless rồi kiểm tra:
  - phụ đề hai thứ tiếng theo thời gian video, nút lệch phụ đề;
  - text track dùng khi phóng to riêng video;
  - thẻ từ có nghĩa, lưu vào sổ tay, xuất Anki;
  - tab Phân tích, chép chính tả, đổi tập bằng `#tập` trên URL;
  - chế độ Nghĩa: nghĩa và ngữ pháp theo cấp, thẻ ngữ pháp, vừa màn hình điện thoại, xoay ngang, tablet và máy tính;
  - mở web khi hết phiên Google, thu âm không lẫn tiếng phim, nút Back của Android đóng thẻ đang mở;
  - phát video, giao diện điện thoại, không có lỗi trong console.

Trên GitHub, workflow `.github/workflows/pages.yml` chạy các test này mỗi lần push. Test hỏng thì không deploy lên Pages.
Muốn tạo lại bộ phim mẫu: sửa các file `.srt` trong `tests/fixture/` rồi chạy `python3.11 tools/player/build_data.py tools/player/tests/fixture --series Demo`.

## Cách web phát video riêng tư từ Drive

Thẻ `<video>` không gửi kèm được mã đăng nhập, nên web dùng một service worker (`sw.js`) làm trung gian:
1. Video trỏ tới `gdrive/<id>`.
2. `sw.js` chặn yêu cầu đó và gọi Drive API kèm mã đăng nhập, giữ nguyên Range, nhờ vậy tua được.
3. `sw.js` trả dữ liệu về cho video.

Mã đăng nhập không rời khỏi trình duyệt.

## Ghi chú / lỗi có thể gặp

- **iPhone:** nút toàn màn hình của iPhone chỉ phóng to video, phụ đề của web không hiện được ở chế độ đó. Hãy **xoay ngang điện thoại**: web tự phóng video ra cả màn hình và đặt phụ đề đè lên hình.
- **iPhone không có tiếng:** video Doraemon dùng âm thanh mp3. Nếu Safari không phát được, chuyển âm thanh sang AAC. Lệnh dưới nhanh vì không nén lại hình:
  ```bash
  ffmpeg -i in.mp4 -c:v copy -c:a aac -b:a 160k -movflags +faststart out.mp4
  ```
  Tuỳ chọn `+faststart` còn giúp video trên Drive bắt đầu phát nhanh hơn.
- Tách từ dùng UniDic (`fugashi`). Đôi khi nó tách tên riêng hơi lạ, ví dụ `のび太` hay `ドラえも～ん`.
- Trang Học dùng thêm hai trường do `build_data.py` tạo: `e` trong `*.vocab.json` (số tập có từ đó) và `ex` của mỗi mẫu ngữ pháp trong `*.index.json` (câu ví dụ).
- Nghĩa tiếng Việt của từ nằm ở `tools/player/meanings/vi.tsv` (dạng `lemma|reading<TAB>nghĩa`). `build_data.py` gộp file này vào `*.vocab.json` (trường `m`) mỗi lần build, nên build lại không mất nghĩa. Hiện có khoảng 10.500 từ: hầu hết từ xuất hiện ≥ 5 lần, cộng các từ N3–N1 và từ ngoài danh sách JLPT để chế độ *Nghĩa* có chữ dưới từ khó. Từ chưa có nghĩa vẫn bấm được để mở Mazii. Muốn thêm nghĩa: thêm dòng vào file TSV rồi build lại. Nghĩa đầu tiên (trước dấu phẩy hoặc chấm phẩy) là chữ hiện dưới từ, nên viết nghĩa hay dùng nhất lên đầu.
- Bảng từ hiện **trọng âm** (vạch trên là giọng cao, vạch dọc là chỗ giọng xuống) và **mẹo nhớ từng chữ Hán**. Trọng âm nằm ở `meanings/pitch.tsv` (80.000 cách đọc), `build_data.py` gộp vào `*.vocab.json` (trường `pa`: số phách trước chỗ xuống giọng, 0 = không xuống; `pb`: của dạng hay nói khi khác dạng gốc, như みんな của みな). Mẹo nhớ nằm ở `web/kanji.json` (2.689 chữ). Cả hai do `import_jpvi.py` lấy từ addon Anki `jpvi_dict.ankiaddon`, chỉ cần chạy lại khi có addon mới. Nguồn: Kanjium và từ điển JPVI, giấy phép CC BY-SA 4.0 (web ghi nguồn ở cuối bảng ⚙).
- Cấp JLPT của từ lấy từ `tools/player/meanings/jlpt.tsv` (8.047 từ). File này lấy từ [open-anki-jlpt-decks](https://github.com/jamsinclair/open-anki-jlpt-decks) (giấy phép MIT), dựa trên danh sách của Jonathan Waller ([tanos.co.uk](http://www.tanos.co.uk/jlpt/)). `build_data.py` ghi cấp vào `*.vocab.json` (trường `lv`: 5 = N5 … 1 = N1). Từ trong phụ đề được so theo cách viết và cách đọc, nên 終る/終わる hay お前/御前 vẫn khớp.
