# Danh mục component

DS = `packages/design-system`. MUI = component MUI, giao diện lấy từ theme của DS.

## Nền tảng

| Component | Nguồn |
|---|---|
| Button, Input, Select, Checkbox, Radio, Switch, Tooltip, Dialog, Drawer | MUI |
| Autocomplete | `MultipleSelect` (có sẵn, đã sửa phím Enter) |
| DatePicker | `DatePicker`, `DateTimePicker` (có sẵn) |
| DataTable, Pagination | MUI DataGrid trong admin |
| Toast | `react-toastify` (có sẵn) |
| Alert, Badge, Card, Skeleton, EmptyState, ErrorState, PageHeader | DS |
| Tabs | Chưa có màn hình nào cần |

## Đặt xe (frontend)

| Yêu cầu | Component |
|---|---|
| BookingSearchBar, LocationSelector, DateSelector | `SearchForm`, `LocationSelectList`, `DateTimePicker` |
| FilterPanel | `FilterPanel` |
| SortMenu | Select trong `pages/Search` |
| ListingCard, ProviderCard | `ListingCard` (gồm thông tin nhà cung cấp), `SupplierList` |
| AvailabilityIndicator | Alert trong `CarDetail` và `Checkout`, dữ liệu từ `AvailabilityService` |
| ResourceSelector | `OptionSelector` (tùy chọn thêm; mỗi đơn là một xe) |
| BookingSummary, PriceBreakdown | `BookingSummary`, DS `PriceBreakdown` |
| CheckoutForm | `pages/Checkout`, `PersonFields` |
| PaymentMethod | `PaymentMethod` |
| BookingConfirmation, BookingStatus, BookingTimeline | `BookingConfirmation`, `BookingStatusBadge`, DS `Timeline` |
| Logo | DS `BrandLogo` (biểu tượng tự vẽ, tên lấy từ `VITE_BC_WEBSITE_NAME`) |

## Vận hành (admin)

| Yêu cầu | Component |
|---|---|
| DashboardHeader, SidebarNavigation | `Header` |
| KPI Cards, Revenue Summary | DS `KpiCard`, `GroupTable` |
| BookingTable | `BookingTable` (rút gọn), `BookingList` (đầy đủ) |
| Status Filters, DateRangePicker | Thanh công cụ trong `pages/Bookings`, `PeriodSelect` |
| SupplierInformation | `SupplierList`, `pages/Supplier` (có sẵn) |
| ResourceManagement | `pages/Cars`, `CreateCar`, `UpdateCar` (có sẵn) |
| ScheduleManagement | `VehicleScheduler` (có sẵn, đã dịch và đổi màu) |
| ConfirmationDialog | Dialog trong từng danh sách (có sẵn) |
