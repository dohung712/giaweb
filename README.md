# giaweb: quét giá thegioididong.com và dienmayxanh.com

- **Tool phân tích giá:** https://dohung712.github.io/giaweb/ (file `index.html`). File giá tự nạp chỉ nằm trong trình duyệt của máy đó, không gửi lên đây.
- **Giá web:** `scrape.py` lấy giá, giá niêm yết, đã bán, đánh giá, quà tặng trên hai trang và lưu vào thư mục `data`.
- **Giá và tồn siêu thị:** `data/erp.bin` đã khóa bằng mã do quản lý đặt (AES-256, HMAC). Không có mã thì không mở được. `data/erp-info.json` chỉ có thời điểm cập nhật.

Hai trang web không trả lời máy chủ GitHub (thử 22/12/2026), nên máy ở siêu thị tự quét lúc 7h30 và đưa thư mục `data` lên.
- `data/tgdd.json`, `data/dmx.json`: bản mới nhất.
- `data/ton-dn.json`: siêu thị nào ở Đà Nẵng còn hàng theo web (món từ 2 triệu, trừ đồng hồ thời trang).
- `data/hist/<ngày>-<site>.json.gz`: lịch sử từng ngày (giữ 60 ngày).
- `data/index.json`: danh sách ngày có dữ liệu.

Giá web là giá công khai. Kho không chứa số liệu nhân viên hay doanh thu.

Tool `Phan-tich-gia.html` (tab 🌐 Giá web) đọc các file này qua địa chỉ
`https://raw.githubusercontent.com/dohung712/giaweb/main/data/`.

## Chạy thử trên máy
```
python scrape.py --only tgdd --limit 5
```
Chạy đủ cả hai trang mất khoảng 15 phút: `python scrape.py --force`.

## Tỉnh/thành
Giá lấy theo mã tỉnh `PROVINCE_ID`, mặc định 1020 (Đà Nẵng). Đổi bằng biến môi trường nếu cần.
