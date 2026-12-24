# Đánh giá repository gốc

Nguồn: `aelassas/bookcars`, phiên bản 10.0.0, commit `dbfa1c64`, giấy phép MIT.

## Dùng lại được

- Tìm xe theo địa điểm, thời gian; loại xe đã có đơn giữ chỗ.
- Checkout cho khách vãng lai và khách có tài khoản; Stripe, PayPal, trả sau, đặt cọc.
- Kiểm tra trùng lịch và tính lại giá ở server.
- Quản lý xe, địa điểm, quốc gia, nhà cung cấp, người dùng, đơn; lịch đơn.
- Xác thực bằng cookie ký, giới hạn tần suất, reCAPTCHA (tùy chọn).
- Bộ test Jest cho backend.

## Vấn đề tìm thấy

| Vấn đề | Xử lý ở Phase 1 |
|---|---|
| Trang chủ có giá và nhãn "New" bịa sẵn | Đã bỏ |
| Màu viết cứng khắp CSS | Đã chuyển sang token |
| Ô autocomplete bỏ qua phím Enter; nhiều ô nhập không gắn nhãn | Đã sửa |
| SMTP lỗi làm API trả 400 dù đã lưu | Đã sửa |
| `Pending` không giữ xe | Giữ nguyên, nói rõ trên giao diện |
| `deleteTempBooking` và `getBookingId` không yêu cầu đăng nhập | Ghi nhận, xem `business-flow-extension.md` |
| Không có API thống kê | Dashboard tính từ API danh sách đơn |
| Không có vai trò nhân viên | Màn hình Phân quyền ghi rõ chưa có |
| Trang "Pricing" của admin là nội dung tĩnh | Gắn nhãn Tham khảo |
| `/api/all-suppliers` chỉ trả nhà cung cấp có ảnh đại diện | Ghi nhận; dữ liệu mẫu có ảnh |

## File cũ không còn dùng

Không xóa trong Phase 1. Có thể xóa sau khi rà lại:

- `frontend/src/components`: `Car`, `CarList`, `CheckoutOptions`, `CheckoutStatus`, các `Car*Filter`, `SupplierFilter`, `StatusFilter`, `BookingFilter`, `BookingList`, `BookingStatus`, `LocationCarrousel`
- `frontend/src/models/CheckoutForm`, `frontend/src/assets/css/header.css`, `home.css`
- `admin/src/components/BookingFilter`
