# translate: dịch phụ đề Nhật sang tiếng Việt (có nhìn khung hình để xưng hô đúng)

Tạo `<Series>-NNNN.vi.srt` nằm cạnh `.ja.srt` và giữ **nguyên thời gian** của bản tiếng Nhật.
Sau đó chạy `tools/player/build_data.py` để trình phát hiện dòng tiếng Việt.

Đã dịch Doraemon 0001–0500 (tháng 12/2026). Claude dịch trực tiếp trong phiên làm việc, không gọi API.

```
tools/translate/
  prep.py              chuẩn bị 1 tập: danh sách câu đánh số + ảnh ghép khung hình
  review_sheets.py     ảnh ghép khung hình + câu Việt, để soát lại xưng hô sau khi dịch
  apply.py             kiểm tra bản dịch rồi ghi .vi.srt
  import_edits.py      ghi các câu sửa trên web (Sổ tay → Đã sửa → Tải danh sách) vào vi.tsv
  glossary/doraemon.md bảng tên nhân vật, xưng hô, thuật ngữ (bảo bối, bánh rán…)
  batch/               công cụ cho đợt nhiều tập, có README riêng
  tests/               python3.11 -m unittest discover -s tests -v
.translate-work/<tập>/ (trong anime/, không nằm trong git)
  lines.tsv            idx <tab> giây <tab> câu Nhật  (" / " = xuống dòng)
  sheet-01.jpg …       ảnh ghép 8×5 khung hình, chụp giữa mỗi câu, có ghi #idx
  vi.tsv               bản dịch: idx <tab> câu Việt
```

## Quy trình cho mỗi tập

```bash
cd anime/tools/translate
python3.11 prep.py ../../Doraemon-SongNgu/Doraemon-0011.ja.srt      # khoảng 40 giây
```

1. Đọc `lines.tsv` và xem các ảnh `sheet-XX.jpg`.
   - Tên trong ngoặc （のび太） ở đầu câu là người nói.
   - Khung hình cho biết đang nói với ai và đang ở cảnh nào (nhà Shizuka, lớp học…).
   - Không cần xem hết mọi ảnh: xem ở chỗ đổi cảnh, hoặc khi không rõ ai đang nói.
2. Viết `vi.tsv` theo `glossary/doraemon.md`:
   - **mỗi số idx đúng một dòng**;
   - giữ dấu " / " ở chỗ đổi người nói;
   - giữ tên người nói trong ngoặc như bản Nhật: `(Mẹ) …`.
3. Kiểm tra rồi ghi file:
   ```bash
   python3.11 apply.py ../../Doraemon-SongNgu/Doraemon-0011.ja.srt
   ```
   `apply.py` không ghi gì cả nếu có một trong các lỗi sau:
   - thiếu dòng hoặc thừa dòng;
   - còn sót chữ kana;
   - **số thứ tự bị lệch**: phát hiện khi nhiều dòng liền nhau có tên người nói `（…）` hoặc ký hiệu ♬ ở bản này mà bản kia không có.
   Sau đó soát xưng hô: `python3.11 review_sheets.py Doraemon-0011`, mở **hết** các ảnh `review-NN.jpg`, sửa `vi.tsv` rồi chạy lại `apply.py`.
4. Nạp vào trình phát:
   ```bash
   cd ../player && python3.11 build_data.py ../../Doraemon-SongNgu --series Doraemon --report ../../.subsync-cache/doraemon-2005/report.json --only-vi
   ```
   Sau đó upload lại các file `.sub.json` và `Doraemon.index.json` lên Drive, chọn **Thay thế** khi Drive hỏi.

### Khi file `.ja.srt` được khớp giờ lại

```bash
python3.11 remap.py ../../Doraemon-SongNgu/Doraemon-0120.ja.srt
```

Lệnh này đánh số lại `vi.tsv` theo danh sách câu mới và in ra các câu mới cần dịch. Dịch xong thì chạy `apply.py`. Cả hai lệnh nhận nhiều file một lúc. `prep.py` tự chụp lại ảnh cho câu đã đổi giờ.

## Bài học

- **Lỗi hay gặp nhất là lệch số thứ tự.** Một câu Nhật có 2 dòng mà dịch thành 2 dòng idx riêng, thế là từ đó trở đi mọi câu đều lệch một số (tập 2 đã bị như vậy).
  Vì thế `apply.py` có thêm bước kiểm tra lệch dòng. Khi sửa, gộp 2 dòng thừa thành `câu 1 / câu 2`.
- Dòng chỉ là tiếng động như `（ドアの閉まる音）` thì dịch thành `(Tiếng đóng cửa)`. Dòng `♬～` thì giữ nguyên.
- Dấu ⚟ ⚞ (người nói ở ngoài khung hình) và ≪ ≫ thì bỏ đi. Lời độc thoại trong 《 》 thì giữ nguyên dấu.
- Câu nói dở, kết thúc bằng →, thì dịch cũng để dở và giữ dấu →. Như vậy câu tiếp theo đọc liền mạch.
- Tên nhân vật để theo âm Nhật (Shizuka, Jaian, Suneo) để khớp với tiếng trong phim.
  Muốn dùng tên kiểu Việt (Xuka, Chaien, Xêkô) thì sửa trong glossary rồi dịch lại.

## Còn để sau

- Nghĩa tiếng Việt cho từ vựng (`*.vocab.json`, trường `m`), để bảng từ trong trình phát hiện nghĩa.
- Giải thích ngữ pháp riêng cho từng câu. Hiện tại trình phát chỉ hiện giải thích chung của mẫu ngữ pháp, lấy từ `tools/player/grammar.py`.
