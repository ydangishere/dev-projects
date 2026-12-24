# Bản demo tĩnh (GitHub Pages)

- Trang khách: https://ydangishere.github.io/dev-projects/bookxere/
- Trang quản trị: https://ydangishere.github.io/dev-projects/bookxere/admin/
- Form đăng nhập điền sẵn tài khoản mẫu, và nhận mọi email, mật khẩu (email lạ sẽ vào tài khoản mẫu). Tài khoản mẫu, mật khẩu `demo1234`: `customer@demo.test`, `supplier-a@demo.test`, `admin@demo.test`

## Demo này là gì

GitHub Pages chỉ phục vụ file tĩnh nên demo **không có backend**. Khi build với `VITE_DEMO=true`, axios dùng `packages/demo-api` để trả lời ngay trong trình duyệt, bằng dữ liệu mẫu hư cấu giống `backend/scripts/seed-demo-vi.ts`. Thay đổi của người xem nằm trong `localStorage` (khóa `bookxere-demo`), hai trang dùng chung, tự làm mới sau 7 ngày hoặc khi bấm "Làm mới dữ liệu". Mật khẩu không được lưu.

Demo **không chứng minh** backend hoạt động: không có giữ chỗ phía server, thanh toán, email hay phân quyền thật. Tải file (avatar, bằng lái, hợp đồng), liên hệ, đổi mật khẩu và thanh toán trực tuyến trả về lỗi 501. Ảnh xe mới tạo được thay bằng ảnh mẫu.

Build thường không chứa mã demo.

## Build và đưa lên

```bash
bash __scripts/build-demo.sh   # kết quả: .local/demo-site/bookxere
```

Cấu hình nằm ở `frontend/.env.demo` và `admin/.env.demo` (không có khóa bí mật). Nội dung thư mục kết quả được chép vào `bookxere/` của nhánh `gh-pages`.
