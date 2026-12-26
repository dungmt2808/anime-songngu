# Haikyuu!!: từ phụ đề Việt có sẵn đến bản song ngữ

Dữ liệu (`map.json`, `map2.json`, phụ đề tiếng Anh tách ra) nằm ở `.translate-work/hk/`, ngoài git. Chạy lệnh từ thư mục đó.

**TV 0001–0085:** `hkfit.py`, `stats.py` khớp giờ → `prep.py`, `merge.py` ghép câu Nhật với bản Việt có sẵn → `view.py K` xem → `fix.py K <<E` sửa. `norm.py` thống nhất tên, `tagsvi.py` đổi tên người nói. Đừng chạy lại `fix.py` cho 1–85: sau đó đã sửa thẳng trong `.vi.srt`.

**OAD, OVA, phim 0086–0094** (0090 không có phụ đề Nhật nên bỏ):
1. `extras.py` viết `map2.json`; `xfit.py` kiểm độ lệch giờ.
2. `xprep.py K` tạo bản nháp: câu nào đã có ở TV thì lấy lại. Chỉ chạy một lần.
3. `xview.py K [từ đến]` in các câu còn lại; `xfix.py K <<'E'` với `idx<TAB>câu` để sửa. Tên người nói tự thêm theo dòng Nhật. Phải ra `ok []`.
4. `retag.py K` sau khi thêm tên mới vào `tagsvi.py`.

`transcode.py`, `transcode2.py`: video 720p H.264, tiếng Nhật (khoảng 4 phút một tập).
