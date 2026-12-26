# batch: công cụ cho đợt nhiều tập (10–200 tập)

Dịch theo **file phụ đề gốc** thay vì theo từng tập: Whisper chưa nghe xong vẫn dịch trước được, và tập nào khớp với file đó thì chép bản dịch sang.
Các lệnh chỉ dùng cho Doraemon; đổi tên phim thì sửa chữ `Doraemon` trong file. Dữ liệu nằm ở `anime/.translate-work/` (không nằm trong git), bản sao trước khi sửa nằm ở `.translate-work/backup/`.

1. `rawshow.py 2019.02.22`: in file phụ đề gốc, có đánh số. `rawsave.py 2019.02.22 <<'E' … E`: lưu bản dịch (ngày viết trước, `--part` viết sau để chỉ sửa vài dòng). "left out" và "bad" phải trống.
2. Khi nhóm tập đã `asr`, `align`, `refine` xong: `rawto.py 0484 0485` chép bản dịch sang từng tập, rồi `fill.py 0484 0485` điền câu đã có ở tập khác và in câu còn thiếu (`M`). Điền nốt bằng `save.py 0484 --part`.
3. Quảng cáo và trò chơi: `adscan.py` in các dòng nghi ngờ. Mở khung hình để xem dòng đó có thật trong video không: có thì giữ, không thì `unad.py 0484-12,13` (số dòng trong `.ja.srt`).
4. Câu bị rơi: `lost.py 0484` in câu có trong file gốc mà không có trong tập; `putback.py 0484:259,260` trả lại (viết `259>` khi câu đó thuộc đoạn sau quảng cáo; xem giờ in ra có đúng không). Hay gặp nhất là câu cuối ngay trước quảng cáo.
5. Kiểm tự động, chạy song song được: `half.py`, `joins.py`, `dropped.py` (kèm số tập), `bump_scan.py 0484` (từ tập này trở đi), `tags.py 0484 0490`, `tags2.py 0484 0490` (từ–đến).
6. `note_fix.py 0484`: các dòng chỉ có ♬ lấy đúng như bản Nhật.
7. `review_sheets.py` (ở thư mục trên), mở hết ảnh, rồi `bash fix.sh 0484 <số ảnh> "idx<TAB>câu sửa"`: sửa và ghi vào `PROGRESS-frames.md`.
8. `cards_a.py`, `cards_b.py`: ảnh thẻ tên truyện; viết dòng `id<TAB>tên<TAB>mô tả` rồi `titles_add.py < file` để ghi vào `tools/player/titles/Doraemon.tsv`. `cover.py 0484`: đoạn dài không có phụ đề mà máy nghe thấy có người nói.
9. `verify.py 301 500`: mọi tập có đủ bản Việt, đúng số dòng, đúng giờ. **Luôn chạy trước khi dựng dữ liệu**: ngày 24/12/2026 có 7 tập đã soát xong mà thiếu file `.vi.srt`.

`show.py 0484 12-20` in cặp câu Nhật – Việt. `term.sh 空き地` tra cách dịch cũ.

Tập đã qua `unad.py` hoặc `putback.py` thì **không** `align`/`refine` lại, vì sẽ mất phần sửa tay.

`rawpre.py` điền trước các câu đã dịch ở chỗ khác, `rawmiss.py <ngày> <từ> <đến>` in câu chưa có, `inter.py` tìm câu cảm thán dịch lệch nhau.
