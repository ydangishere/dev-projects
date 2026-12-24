# Quy trình quản trị và nhà cung cấp

## Module

| Module | Đường dẫn | Tình trạng |
|---|---|---|
| Tổng quan | `/` | Chạy bằng dữ liệu thật |
| Đơn đặt xe | `/bookings` | Chạy; tìm, lọc qua URL, phân trang, đổi trạng thái, xóa |
| Lịch xe | `/scheduler` | Chạy (có sẵn). Xem đơn theo lịch; chưa có khóa lịch xe |
| Xe, địa điểm, quốc gia | `/cars`, `/locations`, `/countries` | Chạy (có sẵn) |
| Giá | Trong biểu mẫu xe | Chạy (có sẵn): giá ngày, giảm giá, giá theo khoảng ngày |
| Khách hàng | `/users` | Chạy (có sẵn) |
| Báo cáo | `/reports` | Chạy; tính ở trình duyệt |
| Phân quyền | `/staff` | **Chưa có** tài khoản nhân viên; trang chỉ hiển thị quyền đang áp dụng |
| Gói dịch vụ | `/pricing` | **Tham khảo**, nội dung tĩnh |
| Cài đặt | `/settings` | Chạy (có sẵn) |

## Cách tính số liệu

- Kỳ báo cáo lọc theo **ngày nhận xe**.
- "Đơn đã xác nhận" gồm Đặt cọc, Đã giữ xe, Đã thanh toán, Đã thanh toán đủ.
- "Giá trị đã xác nhận" là tổng giá các đơn đó, **không phải tiền đã thu**.
- Trình duyệt tải tối đa 1000 đơn mỗi kỳ; vượt quá thì trang báo số liệu chưa đủ.

## Quyền

| Thao tác | Quản trị viên | Nhà cung cấp | Khách |
|---|---|---|---|
| Xem, xử lý đơn | Tất cả | Của mình | Không |
| Yêu cầu hủy đơn | Tất cả | Của mình | Của mình |
| Tạo, sửa, xóa xe | Tất cả | Của mình | Không |
| Sửa địa điểm, quốc gia | Tất cả | Của mình | Không |
| Xóa nhà cung cấp, đổi cài đặt hệ thống, tài khoản ngân hàng | Có | Không | Không |

Quyền được kiểm tra ở backend, giao diện chỉ ẩn bớt nút.

## Xử lý đơn

1. Đơn trả sau vào hàng "Đơn chờ xác nhận" ở trang Tổng quan.
2. Nhà cung cấp đổi sang "Đã giữ xe". Nếu xe đã có đơn khác giữ trong thời gian đó, API trả 409 và trạng thái không đổi.
3. Yêu cầu hủy hiện ở hàng "Yêu cầu hủy"; nhà cung cấp đổi sang "Đã hủy".
