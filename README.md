# giaweb: quét giá thegioididong.com và dienmayxanh.com

- **Tool phân tích giá:** https://dohung712.github.io/giaweb/ (file `index.html`). File giá bạn nạp chỉ nằm trong trình duyệt của máy đó, không gửi lên đây.
- **Giá web:** `scrape.py` lấy giá, giá niêm yết, đã bán, đánh giá, quà tặng trên hai trang và lưu vào thư mục `data`.

Hai trang web không trả lời máy chủ GitHub (thử 22/12/2026), nên phải chạy `scrape.py` trên máy ở Việt Nam rồi đưa thư mục `data` lên.
- `data/tgdd.json`, `data/dmx.json`: bản mới nhất.
- `data/hist/<ngày>-<site>.json.gz`: lịch sử từng ngày (giữ 60 ngày).
- `data/index.json`: danh sách ngày có dữ liệu.

Dữ liệu là giá công khai trên web. Kho không chứa số liệu nhân viên hay doanh thu.

Tool `Phan-tich-gia.html` (tab 🌐 Giá web) đọc các file này qua địa chỉ
`https://raw.githubusercontent.com/dohung712/giaweb/main/data/`.

## Chạy thử trên máy
```
python scrape.py --only tgdd --limit 5
```
Chạy đủ cả hai trang mất khoảng 4 phút: `python scrape.py --force`.

## Tỉnh/thành
Giá lấy theo mã tỉnh `PROVINCE_ID` (mặc định 1027, mã web đang dùng khi chưa chọn tỉnh). Đổi bằng biến môi trường nếu cần.
