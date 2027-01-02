# Điện thoại Android tự quét giá

Cách cài: https://dohung712.github.io/giaweb/dien-thoai/

- 6h30 quét giá 5 nhà (`quet5.sh`); chưa có giá hôm nay thì 7h00, 7h30, 8h15, 9h15 thử lại.
- 7h15 và 22h quét giá cho trang giaweb (`quet.sh`).
- 9h30 và 10h30: laptop chưa làm 20 ảnh thì nhờ máy GitHub làm theo giá web (`quet5.sh anh`).
- Ghi lên kho bằng khóa SSH riêng của điện thoại (deploy key, `~/.ssh/giaweb`). Thu quyền: xóa khóa ở Settings → Deploy keys của kho.
- Xem nhật ký: `tail -30 ~/giaweb-nhat-ky.txt`. Quét ngay: `bash ~/giaweb/dien-thoai/quet5.sh lai`. Cài lại: `bash cai.sh`.
- Chỉ đưa giá web lên. `data/may-quet.json` ghi lần quét đủ gần nhất; laptop đọc file này và chỉ quét thay khi điện thoại bỏ lỡ.
