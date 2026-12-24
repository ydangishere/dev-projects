# Mở rộng nghiệp vụ (Phase 2)

Tài liệu này là đề xuất. Chưa có mục nào được triển khai.

## Đang có

Thuê xe theo ngày, tùy chọn thêm, đặt cọc, trả sau, giá theo khoảng ngày, yêu cầu hủy, chặn trùng lịch, thông báo, nhiều nhà cung cấp.

## Chưa có

- Giữ chỗ có thời hạn trước khi thanh toán.
- Hoàn tiền, phí hủy, lịch sử đổi trạng thái, nhật ký thao tác.
- Nhân viên và vai trò trong một nhà cung cấp.
- API thống kê.
- Khóa lịch xe ngoài đơn đặt.
- Tuyến, chuyến, ghế (vé xe khách).

## Rủi ro nghiệp vụ

| Rủi ro | Hiện trạng | Đề xuất |
|---|---|---|
| Đặt trùng | Trạng thái giữ xe bị chặn bằng 409. `Pending` không giữ xe, nhiều khách có thể cùng gửi yêu cầu | Thêm giữ chỗ có hạn |
| Gửi trùng | `sessionId` xử lý gửi lại tuần tự. Hai request thật sự đồng thời chưa có khóa duy nhất ở DB | Unique index trên `sessionId` |
| Lệch trạng thái thanh toán | Chưa kiểm thử được với Stripe thật | Kiểm thử bằng khóa test, đối soát webhook |
| Trạng thái không hợp lệ | API cho đổi giữa mọi trạng thái | Bảng chuyển trạng thái ở server |
| Truy cập trái phép | Đơn được kiểm tra chủ. `deleteTempBooking` và `getBookingId` không cần đăng nhập, chỉ dựa vào ID khó đoán | Yêu cầu token của phiên checkout |
| Dữ liệu checkout | Server không kiểm tra số ngày tối thiểu, giờ nhận xe, địa điểm có thuộc xe hay không | Kiểm tra ở server |
| Hủy đơn | Server không kiểm tra giờ nhận xe và trạng thái; hiện chỉ giao diện chặn | Kiểm tra ở server |

Trạng thái tham khảo cho sau này: `expired`, `refunded`, `completed`. Hiện backend không có và giao diện không hiển thị.

## Điểm mở rộng trong code

| Nhu cầu | Bắt đầu từ |
|---|---|
| Tiêu chí tìm kiếm mới | `utils/searchQuery.ts` |
| Cách tính giá mới | `bookcars-helper` và `utils/carPricing.ts` |
| Trạng thái mới | `bookcars-types`, `utils/bookingStatus.ts`, `admin/src/components/BookingStatus.tsx` |
| Thống kê ở server | Thay phần thân `BookingInsightsService.ts` |
| Loại tài nguyên khác (chuyến, ghế) | Model riêng ở backend; không nhồi vào `Car` |

## Phụ thuộc kỹ thuật

Khóa test Stripe, SMTP, quyết định về thời hạn giữ chỗ, chính sách hủy và hoàn tiền, danh sách vai trò nhân viên.

## Câu hỏi UX cần nghiên cứu

- Khách có hiểu "Chờ xử lý" nghĩa là xe chưa được giữ không?
- Gộp thông tin và checkout vào một trang có làm khách bỏ dở không?
- Nhà cung cấp xử lý đơn chủ yếu trên điện thoại hay máy tính?
- Yêu cầu hủy cần phản hồi trong bao lâu?
