# Hành trình khách hàng

| Màn hình | Đường dẫn | Dữ liệu |
|---|---|---|
| Trang chủ | `/` | Địa điểm, nhà cung cấp |
| Kết quả | `/search?pickup&dropoff&from&to&...` | `POST /api/frontend-cars` |
| Chi tiết và kiểm tra còn trống | `/car?car&pickup&from&to` | API trên với tham số `car` |
| Thông tin và checkout | `/checkout?...` | `POST /api/checkout` |
| Xác nhận | `/booking-confirmation`, `/checkout-session/:id` | Đơn đã lưu |
| Đơn của tôi, chi tiết đơn | `/bookings`, `/booking?b=` | `POST /api/bookings`, `GET /api/booking` |
| Tài khoản | `/sign-in`, `/sign-up`, `/settings`, `/change-password` | API người dùng |

Bước "Thông tin đặt xe" và "Checkout" nằm chung một trang để khách thấy giá, chính sách và biểu mẫu cùng lúc.

## Xử lý tình huống

| Tình huống | Cách xử lý |
|---|---|
| Thiếu điểm nhận hoặc ngày sai | Báo lỗi tại ô nhập |
| Không có xe | Trạng thái trống, gợi ý bỏ bộ lọc |
| Xe vừa bị đặt | API trả 409; trang báo và đưa về kết quả tìm kiếm |
| Email đã có tài khoản | API trả 400; trang mời đăng nhập, giữ nguyên dữ liệu đã nhập |
| Bấm hai lần hoặc gửi lại | Nút bị khóa; server nhận ra cùng `sessionId` |
| Trả sau | Đơn "Chờ xử lý", trang nói rõ xe chưa được giữ |
| Yêu cầu hủy | Ghi yêu cầu; nhà cung cấp là bên đổi trạng thái |

## Sự kiện UX

Khai báo trong `frontend/src/utils/analytics.ts`. Chỉ gửi đi khi bật Google Analytics; môi trường dev chỉ ghi console. Chưa có số liệu nào được thu thập. Tham số không chứa dữ liệu cá nhân.

| Sự kiện | Khi nào |
|---|---|
| `search_submitted` | Gửi biểu mẫu tìm kiếm hợp lệ |
| `filter_applied` | Đổi bộ lọc |
| `listing_selected` | Mở một xe |
| `booking_started` | Bấm đặt ở trang chi tiết |
| `checkout_started` | Mở checkout |
| `payment_attempted` | Gửi checkout |
| `booking_confirmed` | Backend đã nhận đơn. Tham số `status` phân biệt đơn đã giữ xe và đơn chờ xử lý |
| `booking_cancelled` | Đã gửi yêu cầu hủy |
