# Cài đặt môi trường phát triển

Cần Node 24, npm, Docker Desktop. Docker chỉ chạy MongoDB và Redis; ba app chạy trực tiếp trên máy.

## Lần đầu

```bash
docker compose -f docker-compose.local.yml up -d
cp backend/.env.example backend/.env
cp frontend/.env.example frontend/.env
cp admin/.env.example admin/.env
(cd backend && npm install)
(cd frontend && npm install)
(cd admin && npm install)
```

Không chép đè nếu `.env` đã có. Giá trị cần đổi so với mẫu:

| File | Biến |
|---|---|
| `backend/.env` | `BC_DB_URI=mongodb://localhost:27018/vexere_booking?replicaSet=rs0`, `BC_REDIS_URL=redis://127.0.0.1:16379`, `BC_BASE_CURRENCY=VND`, `BC_DEFAULT_LANGUAGE=vi`, `BC_TIMEZONE=Asia/Ho_Chi_Minh`, `BC_WEBSITE_NAME`, các đường dẫn `BC_CDN_*`, `BC_COOKIE_SECRET` và `BC_JWT_SECRET` (tự tạo chuỗi ngẫu nhiên), `BC_SMTP_HOST`, `BC_SMTP_PORT` |
| `frontend/.env` | `VITE_BC_BASE_CURRENCY=VND`, `VITE_BC_DEFAULT_LANGUAGE=vi`, `VITE_BC_WEBSITE_NAME`, `VITE_BC_DEPOSIT_FILTER_VALUE_*`, `VITE_BC_MAP_*` |
| `admin/.env` | `VITE_BC_CURRENCY=đ`, `VITE_BC_DEFAULT_LANGUAGE=vi`, `VITE_BC_WEBSITE_NAME`, `VITE_BC_RECAPTCHA_ENABLED=false` |

## Dữ liệu mẫu

```bash
cd backend && npm run setup && npm run seed:demo-vi
```

Tạo 3 nhà cung cấp, 8 xe, 5 địa điểm và 69 đơn; tên đều có chữ "(mẫu)". Tài khoản quản trị là `BC_ADMIN_EMAIL`; tài khoản mẫu: `supplier-a@demo.test`, `customer@demo.test`. Mật khẩu mặc định nằm trong `backend/scripts/seed-demo-vi.ts`, đổi bằng biến `SEED_DEV_PASSWORD`. Chỉ dùng trên máy cá nhân.

## Chạy

```bash
cd backend && npm run dev     # http://localhost:4002
cd frontend && npm run dev    # http://localhost:3002
cd admin && npm run dev       # http://localhost:3001
```

Không có SMTP thì email không được gửi, chỉ ghi log. Đăng ký tài khoản mới cần email kích hoạt: trên máy cá nhân, đặt `BC_AUTO_VERIFY_ON_SIGNUP=true` trong `backend/.env` để tài khoản tự kích hoạt khi gửi email lỗi. Không bật cờ này ở production. Nếu cờ tắt và SMTP lỗi, backend xóa tài khoản vừa tạo nhưng trang vẫn báo thành công (hành vi gốc của BookCars).

## Kiểm tra

```bash
bash __scripts/test-backend.sh              # khoảng 3 phút, dùng DB riêng
node __scripts/smoke-booking-flow.mjs       # cần backend đang chạy; chờ vài chục giây giữa hai lần
cd packages/design-system && npm test
cd frontend && npx tsc --noEmit && npm run lint
```

Sau khi sửa TypeScript trong `packages/*`, chạy `npx tsc --build` trong package đó.
