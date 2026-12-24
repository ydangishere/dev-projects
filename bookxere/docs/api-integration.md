# Tích hợp API

Địa chỉ dev: `http://localhost:4002`. Backend nhận biết app gọi qua header `Origin`; cookie của admin và khách tách riêng.

| API | Dùng ở | Ghi chú |
|---|---|---|
| `POST /api/frontend-cars/:page/:size` | Kết quả, chi tiết | Thêm `sort` (`CarSort`) và `car`; `car` sai định dạng bị từ chối |
| `GET /api/all-suppliers` | Trang chủ, tìm kiếm | Chỉ trả nhà cung cấp có ảnh |
| `POST /api/checkout` | Checkout | Xem bên dưới |
| `POST /api/create-checkout-session` và nhóm Stripe, PayPal | Thanh toán | Chỉ dùng khi có khóa |
| `POST /api/bookings/:page/:size/:language` | Đơn của tôi, admin | Nhà cung cấp chỉ nhận đơn của mình |
| `GET /api/booking/:id/:language` | Chi tiết | Kiểm tra chủ đơn |
| `POST /api/cancel-booking/:id` | Hủy | Ghi `cancelRequest`, không đổi trạng thái |
| `POST /api/update-booking-status` | Admin | 409 khi trùng lịch |

## Checkout

- Server tính lại giá; giá gửi sai bị thay bằng giá đúng (đơn trả sau).
- `sessionId` là khóa chống trùng cho đơn trả sau.
- 409: xe đã có đơn giữ chỗ. 400: email đã có tài khoản. 429: gọi quá nhanh.
- Giới hạn mặc định: 10 lượt, hồi 1 lượt mỗi 2 giây cho mỗi IP.

## Thanh toán

Chưa có khóa Stripe/PayPal nên Phase 1 chỉ chạy "trả sau". Các lựa chọn thanh toán online chỉ hiện khi đã cấu hình cổng. PayPal không hỗ trợ VND. Khóa bí mật chỉ đặt trong `backend/.env`; biến `VITE_*` lộ ra trình duyệt.
