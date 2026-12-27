# giaweb: quét giá thegioididong.com, dienmayxanh.com, topzone.vn và cellphones.com.vn

- **Tool phân tích giá:** https://dohung712.github.io/giaweb/ (file `index.html`). File giá tự nạp chỉ nằm trong trình duyệt của máy đó, không gửi lên đây. Mở link phải đăng nhập bằng tài khoản do chủ quản cấp; tên và số điện thoại nhân viên nằm trên máy chủ đăng nhập, không nằm trong kho này.
- **Giá web:** `scrape.py` lấy giá, giá niêm yết, đã bán, đánh giá, quà tặng trên ba trang TGDĐ, ĐMX, TopZone và lưu vào thư mục `data`. `p` là giá web đang hiện (gồm giá online theo khung giờ), `l` là giá niêm yết, `pt` là giá thường khi khác `p`.
- **Giá đối thủ:** `doithu.py` đọc trang danh mục CellphoneS (chậm, theo robots.txt) và ghép với hàng mình.
- **Giá và tồn siêu thị:** `data/erp.bin` đã khóa bằng mã do quản lý đặt (AES-256, HMAC). Không có mã thì không mở được. `data/erp-info.json` chỉ có thời điểm cập nhật.

Các trang TGDĐ, ĐMX không trả lời máy chủ GitHub (thử 22/12/2026), nên một điện thoại Android ở Việt Nam quét lúc 7h15 và 22h (thư mục `dien-thoai`), máy ở siêu thị dự phòng.
- `data/tgdd.json`, `data/dmx.json`, `data/tz.json`: bản mới nhất.
- `data/cps.json`: giá CellphoneS của những món ghép được. `data/cps-trang.txt`: các trang cần đọc, tự chọn lại sau 30 ngày.
- `data/ton-dn.json`: siêu thị nào ở Đà Nẵng còn hàng theo web (món từ 2 triệu, trừ đồng hồ thời trang), gồm cả quầy TopZone 351.
- `data/hist/<ngày>-<site>.json.gz`: lịch sử từng ngày (giữ 60 ngày).
- `data/index.json`: danh sách ngày có dữ liệu.
- `data/trend.json`: chủ đề và chương trình đang chạy trên trang chủ ba web của công ty, từ khóa khách tìm nhiều. `trend.py` đọc mỗi sáng sau khi quét giá.
- `data/reel.json`: đường dẫn reel công khai của page TopZone, Thế Giới Di Động, Điện Máy Xanh để tool chia sẻ lại. `nt` là nhóm trang (apple, dd, dm), `het` là ngày cuối còn dùng.

Giá web là giá công khai. Kho không chứa số liệu nhân viên hay doanh thu.

Tool `Phan-tich-gia.html` (tab 🌐 Giá web) đọc các file này qua địa chỉ
`https://raw.githubusercontent.com/dohung712/giaweb/main/data/`.

## Chạy thử trên máy
```
python scrape.py --only tgdd --limit 5
```
Chạy đủ mất khoảng 10 phút: `python scrape.py --force`. Giá đối thủ: `python doithu.py --chi-doc` rồi `python doithu.py --ghep`.

## Tỉnh/thành
Giá lấy theo mã tỉnh `PROVINCE_ID`, mặc định 1020 (Đà Nẵng). Đổi bằng biến môi trường nếu cần.
