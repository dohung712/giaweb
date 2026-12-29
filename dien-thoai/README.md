# Điện thoại Android tự quét giá (6h30, 7h15 và 22h)

Cần: điện thoại Android 7 trở lên, luôn cắm sạc, có Wi-Fi ở Việt Nam, múi giờ Việt Nam.

1. Cài **F-Droid** từ f-droid.org, rồi trong F-Droid cài **Termux** và **Termux:Boot**. Không dùng bản Termux trên Google Play. Mở Termux:Boot một lần.
2. Cài đặt Android → Ứng dụng → Termux và Termux:Boot → Pin → **Không hạn chế**.
3. Tạo mã GitHub tại https://github.com/settings/personal-access-tokens/new : Only select repositories → `giaweb`; Permissions → Contents → **Read and write**; chọn ngày hết hạn. Không gửi mã cho ai.
4. Mở Termux, dán lệnh sau, tới bước 3/5 thì dán mã:

```
curl -fsSL https://raw.githubusercontent.com/dohung712/giaweb/main/dien-thoai/cai-dat.sh -o cai.sh && bash cai.sh
```

Xem nhật ký: `tail -30 ~/giaweb-nhat-ky.txt`. Quét ngay: `bash ~/giaweb/dien-thoai/quet.sh`. Mã hết hạn: tạo mã mới rồi chạy lại lệnh ở bước 4.

Điện thoại chỉ đưa giá web lên. `data/may-quet.json` ghi lần quét đủ gần nhất; máy ở siêu thị đọc file này và chỉ quét thay khi điện thoại bỏ lỡ.

6h30 quét giá 5 nhà (`quet5.sh`); máy GitHub nhận giá rồi làm 20 ảnh, để ở bản phát hành `soigia-<ngày>`. Chạy tay: `bash ~/giaweb/dien-thoai/quet5.sh`.
