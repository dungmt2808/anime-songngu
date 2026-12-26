# Shirokuma Cafe: dịch từ phụ đề Nhật

Dữ liệu nằm ở `.translate-work/sk/`, ngoài git. Chạy lệnh từ thư mục đó.

1. `prep.py`: 50 file `NN.tsv` (số, giờ, câu Nhật), giờ bắt đầu khớp theo phụ đề trong video (`ass/NN.ass`).
2. `view.py K [từ đến]` xem câu Nhật, `frame.py out.jpg K idx …` xem ai đang nói.
3. `save.py K <<'E'` với `idx<TAB>câu`: lưu và ghi cặp `.srt`. `-` bỏ câu, `idx=<TAB>…` sửa câu Nhật. Phải ra `ok`.
4. `skim.py 1 10`: xem lướt để viết mô tả tập. `remux.py`: video giữ hình, đổi tiếng sang AAC.
