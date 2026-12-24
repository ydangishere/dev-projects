# Kiến trúc

`vexere-booking` là sản phẩm nghiên cứu độc lập, lấy cảm hứng từ Vexere và dựng trên [BookCars](https://github.com/aelassas/bookcars) (MIT). Đây không phải sản phẩm chính thức của Vexere. Phase 1 giữ nguyên framework và nghiệp vụ thuê xe của BookCars.

## Các thành phần

| Thư mục | Vai trò | Công nghệ | Cổng dev |
|---|---|---|---|
| `frontend/` | Trang khách hàng (B2C) | React 19, TypeScript, Vite, MUI 7 | 3002 |
| `admin/` | Trang quản trị và nhà cung cấp (B2B) | Như trên | 3001 |
| `backend/` | REST API | Node, Express 5, Mongoose 9 | 4002 |
| MongoDB | Dữ liệu (replica set, cần cho transaction) | Docker | 27018 |
| Redis | Giới hạn tần suất gọi API | Docker | 16379 |
| `packages/design-system` | Token, theme MUI, component dùng chung | React, CSS | |
| `packages/bookcars-types`, `bookcars-helper` | Kiểu dữ liệu và hàm dùng chung | TypeScript | |
| `mobile/` | Ứng dụng di động của BookCars | React Native | Chưa đụng tới ở Phase 1 |

## Phân lớp ở frontend và admin

```
pages/        ghép màn hình, đọc URL, gọi hook
components/   hiển thị, nhận dữ liệu qua props
services/     gọi API (nơi duy nhất dùng axios)
utils/        logic thuần: giá, tiêu chí tìm kiếm, trạng thái, định dạng, analytics
lang/         chuỗi giao diện
```

Các điểm chính:

- `frontend/src/utils/searchQuery.ts`: tiêu chí tìm kiếm và bộ lọc nằm trong URL. Tải lại trang, nút Back và chia sẻ link đều giữ trạng thái.
- `frontend/src/utils/carPricing.ts`: báo giá hiển thị. Backend tính lại giá khi checkout, giá trên trình duyệt không được tin.
- `frontend/src/services/CheckoutService.ts`: gom toàn bộ thao tác đặt đơn và phân loại lỗi (`conflict`, `accountExists`, `unknown`).
- `utils/useRequest.ts` (cả hai app): trạng thái tải, lỗi, thử lại. React Compiler đang bật, nên thân hàm tải dữ liệu phải là hàm cấp module; đọc thuộc tính trong closure khi render có thể gây lỗi.
- `admin/src/utils/bookingMetrics.ts` và `services/BookingInsightsService.ts`: tính KPI từ API danh sách đơn.

## Luồng đặt xe

```
Tìm kiếm -> Kết quả -> Chi tiết xe -> Checkout -> Xác nhận
              |            |             |
     /frontend-cars   kiểm tra xe   POST /checkout
                       còn trống    (tính lại giá, kiểm tra trùng lịch)
```

Trang xác nhận đọc đơn từ backend và hiển thị đúng trạng thái đã lưu. Đơn "thanh toán khi nhận xe" hiện là **Chờ xử lý**, không hiện là thành công.

## Thay đổi ở backend

| Thay đổi | Lý do |
|---|---|
| `sort` và `car` trong API tìm xe | Sắp xếp trên toàn bộ kết quả; kiểm tra một xe còn trống |
| Gửi lại checkout trả sau với cùng `sessionId` trả về đơn cũ | Chống đơn trùng khi bấm hai lần hoặc mất mạng |
| Lỗi gửi email thông báo chỉ ghi log | Trước đây dữ liệu đã lưu nhưng API trả 400 |
| Tạo lại kết nối SMTP sau lỗi | Trước đây một lần lỗi làm hỏng mọi lần gửi sau |
| Tiền tệ không có phần lẻ (VND) trong Stripe | Tránh nhân 100 lần số tiền |
| Tiếng Việt | |
