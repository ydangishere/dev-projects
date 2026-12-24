# Design system

Package `packages/design-system`, dùng chung cho `frontend` và `admin`. Đây là bộ giao diện độc lập lấy cảm hứng từ Vexere, **không phải** design system chính thức. Không dùng logo hay tài sản thương hiệu của Vexere.

## Cấu trúc

| File | Nội dung |
|---|---|
| `src/tokens.json` | Nguồn token |
| `src/styles/tokens.css` | Biến CSS; test đảm bảo khớp `tokens.json` |
| `src/theme.ts` | Theme MUI dựng từ token |
| `src/components/index.tsx` | Component dùng chung |

## Token chính

| Nhóm | Giá trị |
|---|---|
| Thương hiệu | `#0D347D`, `#FFD333` |
| Hành động | `#2469D3`, hover `#1C56AF`, nhấn `#17468F` |
| Trạng thái | thành công `#0A6A49`, lỗi `#9B1D2B`, cảnh báo `#8C5C03` |
| Chữ | `#15233B`, phụ `#617085` |
| Font | Be Vietnam Pro, Inter, Noto Sans |
| Khoảng cách | 4, 8, 12, 16, 24, 32, 40, 48, 64 px |
| Bo góc | 8 (nút, ô nhập), 12 (thẻ), 16 (hộp thoại) px |

Hai màu thương hiệu lấy từ nguồn công khai của bên thứ ba. Các giá trị còn lại là đề xuất của dự án.

## Quy tắc

- Không viết mã màu trong component hoặc CSS mới; dùng `var(--color-...)`.
- Không dùng màu vàng cho chữ nhỏ trên nền trắng.
- Trạng thái luôn có chữ và biểu tượng, không chỉ có màu.
- Giá theo dạng `420.000đ`; giá cuối và chính sách nằm trước nút đặt.
- Thêm token: sửa `tokens.json` và `tokens.css`, rồi chạy `npm test` trong package.

## Màu trạng thái đơn

| Trạng thái backend | Nhãn | Tông |
|---|---|---|
| `void` | Chưa hoàn tất | Trung tính |
| `pending` | Chờ xử lý | Cảnh báo |
| `deposit` | Đặt cọc | Thông tin |
| `paid`, `paidInFull`, `reserved` | Đã thanh toán, Đã thanh toán đủ, Đã giữ xe | Thành công |
| `cancelled` | Đã hủy | Lỗi |

## Còn lại

Bốn mã màu viết cứng: `frontend` `BookingList.tsx` (không còn dùng), `SimpleBackdrop.tsx` ở hai app, và một dòng chú thích trong `MonthTable.tsx` của admin.
