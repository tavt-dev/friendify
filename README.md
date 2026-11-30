# Friendify - Social Network (Microservice Architecture)

## 📖 Giới thiệu

**Friendify** là nền tảng mạng xã hội được xây dựng với kiến trúc **Microservice**. Dự án này là một phần của khóa học thực tập đại học, nhằm cung cấp kinh nghiệm thực tế trong việc phát triển hệ thống phân tán có khả năng mở rộng.

## 🏗️ Kiến trúc hệ thống

| Service | Port | Mô tả |
|---------|------|-------|
| **API Gateway** | 8080 | Điểm vào chính cho tất cả requests |
| **Config Server** | 8888 | Quản lý cấu hình tập trung |
| **Identity Service** | 8081 | Đăng ký, đăng nhập, xác thực JWT |
| **Profile Service** | 8082 | Quản lý profile người dùng |
| **Notification Service** | 8083 | Thông báo qua Kafka và SendGrid |
| **Post Service** | 8084 | Quản lý bài đăng, lưu, chia sẻ |
| **File Service** | 8085 | Upload file và media (Cloudinary) |
| **Chat Service** | 8086 | Chat real-time với WebSocket |
| **Social Service** | 8087 | Kết bạn, follow, block |
| **Interaction Service** | 8088 | Comment và like |
| **Group Service** | 8089 | Quản lý nhóm, thành viên, quyền |

## 🛠️ Tech Stack

- **Backend**: Java 17, Spring Boot 3.5.5, Spring Cloud
- **Database**: MySQL, MongoDB
- **Message Queue**: Apache Kafka
- **Authentication**: JWT, OAuth2
- **APIs**: Swagger (Springdoc OpenAPI)
- **Storage**: Cloudinary (media)
- **Email**: SendGrid

## 🚀 Cài đặt

### Yêu cầu
- Java 17+, Maven 3.6+
- MySQL 8.0+, MongoDB 6.0+
- Apache Kafka 3.0+

### Chạy services

1. **Khởi động infrastructure**: MySQL, MongoDB, Kafka

2. **Khởi động services theo thứ tự**:
   ```bash
   # 1. Config Server (8888)
   # 2. API Gateway (8080)
   # 3. Identity Service (8081)
   # 4. Các service còn lại
   ```

3. **Build và chạy**:
   ```bash
   mvn clean install
   cd <service-name>
   mvn spring-boot:run
   ```

4. **Truy cập**:
   - API Gateway: `http://localhost:8080`
   - Swagger UI: `http://localhost:8080/swagger-ui.html`

## 📌 Tính năng chính

- ✅ Đăng ký/đăng nhập với JWT, xác thực email OTP
- ✅ Quản lý profile, avatar, background
- ✅ Đăng bài với hình ảnh, privacy settings
- ✅ Comment, like, share bài đăng
- ✅ Kết bạn, follow, block
- ✅ Chat real-time (1-1 và group)
- ✅ Quản lý nhóm với quyền hạn
- ✅ Thông báo qua email và Kafka

## 📂 Cấu trúc dự án

```
microservice-social-network/
├── api-gateway/          # API Gateway
├── config-server/        # Config Server
├── identity-service/     # Authentication
├── profile-service/      # User profiles
├── notification-service/ # Notifications
├── post-service/         # Posts
├── file-service/         # File uploads
├── chat-service/         # Real-time chat
├── social-service/       # Friendships
├── interaction-service/ # Comments & likes
├── group-service/        # Groups
├── shared-common/       # Shared utilities
└── shared-contacts/     # Shared contacts
```

## 👨‍💻 Tác giả

**Tạ Văn Tiến** - Dự án khóa học thực tập

## 📜 License

Dự án này được tạo cho mục đích **giáo dục** và không dùng cho mục đích thương mại.

## Build và test toàn hệ thống

Repo có Maven aggregator tại thư mục gốc. Chạy `mvn package -DskipTests` từ gốc để build cả 13 module (11 ứng dụng và 2 thư viện).

Môi trường local test riêng, yêu cầu Docker Compose, Python 3, Java 17+ và Maven:

```bash
cp .env.example .env
# Chỉ dùng giá trị mặc định trong .env.example cho local test.
docker compose -f compose.test.yaml up -d --wait
mvn -B -ntp package -DskipTests
python3 scripts/local-services.py start

# Export cấu hình cho các Spring context test.
set -a
. ./.env
set +a
mvn -B -ntp test -DargLine=-Xmx256m
python3 -m unittest discover -s tests -p '*test.py' -v
```

Script runner sao chép JAR sang `.run/` trước khi chạy, nên build lại không ghi đè JAR đang được classloader sử dụng. Log, PID và tài khoản E2E chỉ nằm trong `.run/` (được Git bỏ qua). `JWT_SIGNER_KEY` cần đồng nhất giữa các service, tối thiểu 64 byte; không dùng key test khi triển khai thật. Thay `.env` không tự cập nhật tiến trình đang chạy: stop/start để nhận cấu hình mới.

Các kết nối mặc định: MySQL 3306, MongoDB 27017 và Kafka 9094. Test tạo database và tài khoản riêng trong stack `friendify-test`. Không trỏ bộ API test này vào dữ liệu production. API prefix của gateway là `/api/v1`; Swagger của từng service có tại `http://localhost:<port>/<service>/swagger-ui.html`. Config Server chạy trước các service còn lại.

Tắt các tiến trình/container test đã tạo:

```bash
python3 scripts/local-services.py stop
docker compose -f compose.test.yaml down
```

Cloudinary (`CLOUD_NAME`, `API_KEY`, `API_SECRET`), Brevo (`BREVO_APIKEY`) và Google (`GOOGLE_CLIENT_ID`, `GOOGLE_CLIENT_SECRET`, `GOOGLE_REDIRECT_URI`) cần thông tin hợp lệ để chạy tích hợp thật. Key mẫu chỉ giúp khởi động và chạy test độc lập. Giao tiếp `/internal/**` dành cho service gọi trực tiếp; gateway từ chối các đường dẫn này. Khi triển khai cần đặt các cổng service và Config Server trong mạng nội bộ.

Chi tiết phạm vi, kết quả và giới hạn kiểm thử: [docs/TEST_REPORT.md](docs/TEST_REPORT.md).
