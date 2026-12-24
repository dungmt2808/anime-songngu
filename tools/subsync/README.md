# subsync: khớp phụ đề Nhật với video anime đã cắt quảng cáo

Công cụ này lấy phụ đề tiếng Nhật ghi từ bản phát sóng TV, căn lại cho khớp với video đã cắt quảng cáo, rồi xuất ra cặp file:

```
Doraemon-SongNgu/
  Doraemon-0002.mp4      ← hard link tới video gốc, không tốn thêm dung lượng
  Doraemon-0002.ja.srt   ← phụ đề đã căn khớp
```

Đã chạy cho Doraemon (2005) đến tập 0500. Tập nào không có phụ đề trong kho thì ghi trong báo cáo. Xem bảng chi tiết trong `.subsync-cache/doraemon-2005/report.md`.

---

## 1. Cài đặt (một lần)

```bash
python3.11 -m pip install --user -r tools/subsync/requirements.txt
```

Cần thêm `ffmpeg` và `ffprobe`. Lần chạy Whisper đầu tiên sẽ tự tải model `base` (~150 MB) từ HuggingFace.

> Lưu ý: dùng **python3.11**. `python3` mặc định của máy là bản 3.10 và không có các gói này.

## 2. Quy trình cho một bộ phim

Mọi lệnh chạy trong thư mục `anime/tools/subsync`.

### Bước 0: viết file config

Copy một file mẫu trong `configs/` (`TEMPLATE-maruko.json`, `TEMPLATE-shin.json`) rồi sửa các trường sau:

| Trường | Ý nghĩa |
|---|---|
| `video_dir`, `video_glob` | Thư mục video và mẫu tên file (`*.mp4`, `*.mkv`) |
| `video_id_regex` | Regex lấy **số tập** từ tên video. Nhóm `( )` đầu tiên là số tập. |
| `sub_dir`, `sub_extensions` | Thư mục kho phụ đề; hỗ trợ `.srt` và `.ass` |
| `sub_include_regex` | Lọc những file nào trong kho được dùng làm ứng viên |
| `output_dir`, `output_name` | Nơi xuất file và cách đặt tên, ví dụ `"Maruko-{id}"` |
| `video_output` | `hardlink` (mặc định), `symlink`, `copy` hoặc `none` |
| `work_dir` | Thư mục cache: kết quả Whisper và báo cáo |
| `overrides` | Ép một tập dùng một phụ đề cụ thể: `{"0039": "ten_file.srt"}`; tập đặc biệt có mỗi phần một file thì ghi cả danh sách `["phan1.srt", "phan2.srt"]`; chỉ lấy một truyện trong file thì ghi `{"file": "x.srt", "from_s": 0, "to_s": 600}` (giây, theo giờ của chính file đó); `null` để bỏ qua tập đó |

Đường dẫn tương đối được tính từ thư mục chứa file config.

**Không cần biết trước tập nào ứng với phụ đề nào.** Công cụ tự dò trong cả kho dựa vào lời thoại.

### Bước 1: nhận dạng giọng nói (chậm, chạy một lần)

```bash
python3.11 -m subsync configs/doraemon-2005.json asr
```

- Whisper chỉ nghe các đoạn 20 giây, cách nhau 90 giây (khoảng 22% thời lượng). Như vậy là đủ mốc mà vẫn nhanh.
- Tốc độ khoảng **1 tập 23 phút mỗi phút**, với 2 tiến trình × 6 luồng trên Core 7 150U. 101 tập Doraemon mất khoảng 1 giờ 40 phút.
- CPU sẽ báo 100%, nhưng tiến trình chạy ở `nice 15`, nên vẫn dùng máy bình thường được.
- Kết quả lưu ở `work_dir/asr/<id>.json`. Nếu dừng giữa chừng thì chạy lại lệnh; những tập đã xong sẽ được bỏ qua.
- Muốn chạy thử vài tập: thêm `--only 0002 0003`.

### Bước 2: khớp, căn chỉnh, xuất file (nhanh, chạy lại bao nhiêu lần cũng được)

```bash
python3.11 -m subsync configs/doraemon-2005.json align
```

Tập đã xoá video vẫn khớp lại được, vì chỉ cần bản nghe trong `work_dir/asr`. Khi hai nguồn phụ đề tốt ngang nhau, tập nào giữ file của tập đó, để bản dịch không bị đổi câu chữ.

Lệnh in ra từng tập và ghi báo cáo vào `work_dir/report.md` / `report.json`.

Có thể gộp hai bước: `... all`.

### Bước 3: đọc báo cáo

| status | Ý nghĩa | Việc cần làm |
|---|---|---|
| `ok` | Khớp tốt | Không cần làm gì |
| `CHECK` | Có phụ đề nhưng mốc hơi lệch (inlier < 0.6), mất > 5% số dòng, có đoạn dài hơn 40% video không có mốc nào xác nhận, hoặc có từ 3 mốc liền nhau cùng nói phụ đề sớm (hay cùng nói trễ) hơn 1,7 giây (`off` trong `report.json`) | Chạy `refine` cho tập đó, rồi xem lại báo cáo |
| `no subtitle found` | Kho không có phụ đề cho tập này | Tải thêm phụ đề vào `sub_dir` rồi chạy lại `align` |

### Bước 4: nghe lại chỗ nghi ngờ (`refine`)

```bash
python3.11 -m subsync configs/doraemon-2005.json refine --only 0108 0114
```

- Bước 1 chỉ nghe 20 giây trong mỗi 90 giây, nên dễ bỏ sót chỗ video bị cắt 3–5 giây (thường nằm ở vài phút đầu mỗi truyện). Lúc đó lời chạy sớm hoặc trễ 3–5 giây.
- `refine` nghe thêm 160 giây đầu của mỗi đoạn và mọi đoạn dài hơn 100 giây chưa có mốc xác nhận, rồi khớp lại. Mỗi tập mất khoảng 1–2 phút.
- Cần có `report.json` từ bước `align`. Tập đã `refine` rồi sẽ được bỏ qua. Tập đã xoá video thì không nghe lại được, lệnh in ra số tập.
- Tập đã dịch: chạy lại `apply.py` để bản tiếng Việt lấy giờ mới. Chạy `tools/translate/remap.py` trước, phòng khi số dòng tiếng Nhật thay đổi.

Ý nghĩa các cột: `inlier` là tỉ lệ mốc khớp trong ±1.5 giây, `median err` là sai số trung vị (giây), `segments` là độ lệch của từng đoạn (giây).

## 3. Cách hoạt động

1. **Lấy mốc bằng Whisper.** Mỗi câu Whisper nghe được được đổi sang hiragana. Việc này dùng pykakasi, bỏ dấu ゛゜, đổi kana nhỏ thành kana lớn, và bỏ tên người nói trong ngoặc （のび太）. Sau đó câu được so với từng dòng phụ đề bằng tập bigram ký tự. Nhờ vậy `トラエモン` (Whisper nghe sai) vẫn khớp với `ドラえもん`.
   Một mốc gồm: (dòng phụ đề i, độ lệch = thời điểm trong phụ đề − thời điểm trong video).
2. **Chọn phụ đề.**
   - Lọc nhanh: chọn 10 file trong kho có nhiều bigram chung nhất với toàn bộ lời Whisper nghe được.
   - Đếm số mốc tốt (độ giống ≥ 0.75) cho từng file. Dưới 8 mốc tốt nghĩa là không có phụ đề; file đúng thường có 15–56 mốc.
   - Kho thường có cùng một tập từ nhiều nguồn (theo ngày, shincaps, NanakoRaws). Công cụ căn thử tất cả và chọn bản khớp chặt nhất. Bản cần ít đoạn hơn được ưu tiên, vì có bản bị trôi đồng hồ.
3. **Tìm các đoạn lệch.** Dùng quy hoạch động trên các mốc để tìm độ lệch hằng số theo từng đoạn, có phạt mỗi khi mở đoạn mới. Mốc sai (outlier) chỉ bị tính tối đa 3 giây.
4. **Đặt điểm cắt.** Nếu video cắt đi D giây quảng cáo thì điểm cắt phải rơi vào một khoảng trống phụ đề dài ít nhất D giây. Công cụ chọn khoảng trống mâu thuẫn ít mốc nhất.
5. **Xuất file.** Các dòng được sắp theo thời gian *trong video*, vì có video đảo thứ tự hai truyện so với bản phát sóng. Dòng nằm ngoài video bị bỏ; dòng chồng lên đoạn khác cũng bị bỏ, vì đó là phụ đề của quảng cáo.

## 4. Bài học (để khỏi đi lại đường cũ)

- **Chỉ dùng VAD (phát hiện có/không có tiếng nói) thì không được.** Đã thử webrtcvad (nhạc nền làm nó báo ~70% khung hình là "có thoại"), Silero VAD và cross-correlation. Lời thoại trong anime quá dày, và phụ đề TV được làm tròn theo giây, nên phụ đề nào đặt vào đâu cũng có vẻ khớp. Cách đó **không chọn được đúng phụ đề** và căn lệch vài giây.
  Mốc văn bản từ Whisper giải quyết được cả hai việc.
- **Số tập trong tên video ≠ số tập trong tên phụ đề.** Bộ video Doraemon đếm cả tập đặc biệt, nên từ tập 12 trở đi `Broadcast 0084` ứng với `Doraemon_(2007.03.16)` chứ không phải shincaps 084. Đừng ghép theo số tập.
- **Video có thể đảo thứ tự truyện** (story B trước story A), nên độ lệch có thể *giảm*. Bước xuất file vì thế sắp theo thời gian video.
- **Cùng một tập có nhiều nguồn phụ đề với độ trôi khác nhau.** Nên so độ khớp trước khi chọn.
- Thư mục tên `[JAPAN]` có ngoặc vuông, mà `glob` hiểu ngoặc vuông là ký tự đại diện, nên phải dùng `glob.escape`.
- Python hệ thống: `pykakasi` cần `wrapt`/`deprecated` mới hơn bản của Ubuntu (đã ghi trong requirements). Pytest của hệ thống lỗi với 3.11, nên test dùng `unittest`.

- **Video chỉ bị cắt bớt, nên độ lệch chỉ tăng.** Whisper hay nghe trễ các tiếng kêu ngắn ("うわー！"), trông như độ lệch giảm vài giây. `fit_segments` phạt nặng bước lùi từ 1,5 đến 60 giây (`BACK`). Bước lùi lớn hơn là đổi thứ tự truyện, vẫn cho phép.
  Ngoại lệ: tập 0224 dài thêm 5 giây ở mỗi đoạn quảng cáo, nên độ lệch giảm theo bậc (21 → 16 → 11 → 6 → 1). Bước lùi nhỏ được chấp nhận khi nó giải thích thêm được ít nhất 20% số mốc (`STEPS_GAIN`).
- **Mốc của một cặp dòng tính giờ theo dòng đầu, nên dòng đầu phải được nghe thấy.** Trước 23/12/2026, câu ngắn như "え？" đứng trước câu nghe được đã giành mất mốc, làm 43 tập lệch 1–5 giây ở vài đoạn mà báo cáo vẫn `ok`. Nay dòng đầu phải trùng ít nhất một nửa (`FIRST_HEARD`).
- **Muốn kiểm tra giờ mà không dựa vào Whisper:** so mốc phụ đề với độ to của tiếng (lọc 300–3000 Hz, trừ trung bình 20 giây) trên khoảng 40–200 dòng, dịch từ −6 đến +6 giây. Đỉnh nằm ở 0 là đúng giờ. Cách này không chọn được phụ đề (xem trên), nhưng khi đã biết đúng file thì đo được độ lệch tới khoảng 0,3 giây. Phải đọc tiếng bằng `asr.read_audio`.
- **Sau một chỗ cắt ngắn (≤ 10 giây), câu trước có thể còn hiện khi câu sau đã bắt đầu.** `build` rút ngắn câu trước, không bỏ câu sau.
- **Gói âm thanh hỏng làm đồng hồ chạy thiếu.** 219/279 video Doraemon có vài gói âm thanh hỏng. ffmpeg bỏ qua chúng, nên lời sau chỗ hỏng bị tính sớm 1–7 giây, trong khi báo cáo vẫn `ok` (các mốc vẫn khớp với nhau). `read_audio` nay đặt từng đoạn tiếng vào đúng giờ ghi trong file. Đừng dùng `aresample=async` của ffmpeg: gặp gói hỏng mang tần số khác (0014, 0120, 0142, 0228, 0260) nó khởi động lại và chèn thêm vài phút im lặng.
  Bản nghe cũ hơn 22/12/2026 thì sửa bằng lệnh dưới đây, không phải chạy lại Whisper, rồi chạy `align`, `remap.py` và `apply.py`:
  ```bash
  python3.11 -m subsync configs/doraemon-2005.json clock --only 0111 0128
  ```
  Dấu hiệu: khung hình (`prep.py`) trễ hơn lời khoảng một câu; hai lần nhảy độ lệch trong một tập mà chỉ có một đoạn quảng cáo.
- **Phụ đề của quảng cáo lọt vào tập phim.** Lời dẫn quảng cáo, trò chơi bấm nút d, phần giới thiệu phim khác nằm sát giờ của lời thoại nên có lúc còn sót, và câu thật cuối cùng trước quảng cáo có lúc bị bỏ theo (`drop_bumpers`). Một số video lại giữ nguyên các phần này. Vì thế phải xem khung hình rồi mới bỏ hoặc giữ: xem `tools/translate/batch/README.md`, bước 3 và 4.
- **Tập đặc biệt 2–3 tiếng** có thể lẫn phim khác (Shin) hoặc ghép từ nhiều file. Ghi `overrides` với `from_s`/`to_s` để chỉ lấy phần Doraemon; vài file trong kho có giờ bị dồn vào một chỗ (thường là bản `_alt`), khi đó dùng bản kia.
- **Không khớp lại tập đã sửa tay** (`unad.py`, `putback.py`): phần sửa sẽ mất.
- Khớp lại một tập đã dịch có thể thêm hoặc bớt câu: chạy `tools/translate/remap.py` rồi `apply.py`.

## 5. Test

```bash
cd tools/subsync
python3.11 -m unittest discover -s tests -v
```

- Test tổng hợp, không cần dữ liệu: chuẩn hoá kana, tìm 2 đoạn lệch quanh quảng cáo, đặt điểm cắt đúng khoảng trống, video đảo thứ tự truyện, bỏ dòng ngoài video, ghép câu Whisper với dòng phụ đề, đọc config.
- Test hồi quy trên dữ liệu thật Doraemon: tập 0002, 0084 và 0039, dùng cache Whisper nên không phải chạy lại. Tự bỏ qua nếu không có cache.

Sau khi sửa code, chạy test trước rồi mới chạy `align` toàn bộ.

## 6. Việc để sau

- **Dịch sang tiếng Việt** (`*.vi.srt`). Với mỗi câu, chụp khung hình tại thời điểm đó (`ffmpeg -ss <t> -frames:v 1`) để biết ai đang nói với ai, rồi chọn đại từ xưng hô cho đúng (tớ/cậu, mẹ/con, anh/em...).
- **Trích từ vựng và ngữ pháp** theo từng tập.
