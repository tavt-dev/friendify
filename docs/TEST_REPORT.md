# Friendify: báo cáo rà soát và kiểm thử FE/BE

Ngày kiểm tra: **2026-12-01**, múi giờ Asia/Bangkok.

## Kết quả đã chạy

| Kiểm tra | Kết quả |
| --- | --- |
| Build Maven toàn bộ 13 module | PASS |
| Test Maven | 89 test khác nhau, 0 failure/error/skip |
| Integration API qua gateway và kiểm tra trực tiếp service | 15 kịch bản PASS; 237 HTTP request trên 133 mẫu method/path, gồm cả ca bị từ chối |
| FE Vitest | 28/28 PASS |
| FE production build | PASS |
| Đối chiếu FE với OpenAPI runtime của 9 service nghiệp vụ | 127 khai báo đường dẫn khớp |
| Chromium E2E trên dev server | 20/20 PASS |
| Chromium trên production build qua Vite preview | 7/7 PASS |

Maven được chạy full reactor trước, sau đó chạy lại riêng interaction-service và các thư viện phụ thuộc khi sửa bổ sung JSON 401. Tổng 89 test lấy từ báo cáo Surefire của từng module. Lần rà soát bổ sung đã build/test lại chat-service (12 test) và interaction-service (8 test), cùng các thư viện phụ thuộc; đều PASS. Đối chiếu OpenAPI xác minh đường dẫn được khai báo; không phải phép chứng minh mọi tổ hợp HTTP method, payload và phân quyền của mỗi đường dẫn.

Môi trường thực tế: OpenJDK 21, Maven 3.9.12, Node 26.13.1; MySQL 8.4, MongoDB 7.0 và Kafka 3.9.1 trong stack Docker Compose riêng `friendify-test`. Cả 11 ứng dụng Spring Boot đã chạy local. Không dùng database production. Tài khoản test dùng miền `example.invalid`; OTP được lấy từ MySQL test để kiểm tra nghiệp vụ, không chứng minh email được giao tới hộp thư thật.

## Các luồng được kiểm chứng

- Đăng ký, tài khoản chưa xác minh bị chặn, OTP kích hoạt, đăng nhập; quên/đặt lại/đổi mật khẩu, refresh và revoke token, logout.
- JWT giả bị từ chối trực tiếp tại cả 9 service; unit test kiểm chữ ký, issuer, hạn sử dụng, subject và expiration bắt buộc. API từ chối token của tài khoản bị khóa.
- Profile hiện tại, tra cứu/tìm kiếm/cập nhật profile; ID identity không bị ghi đè bởi ID profile. Sửa profile qua giao diện và tải lại trang xác minh dữ liệu đã lưu.
- Admin đọc/sửa/khóa/mở tài khoản, CRUD role/permission; người dùng thường bị chặn các API và trang admin.
- Tạo/sửa/xóa bài, lưu/bỏ lưu, chia sẻ và số lượt; PUBLIC/PRIVATE; danh sách profile không lộ bài riêng tư. Tạo bài multipart, sửa và xóa bài riêng tư trên giao diện thật.
- Like/unlike bài và bình luận, bình luận/reply/sửa/xóa, kiểm tra quyền sở hữu. Người không có quyền xem bài riêng tư bị chặn đọc bình luận, lưu hoặc like bài.
- Xóa bài phát Kafka event và xóa bình luận, like bài và like bình luận trong MySQL; test xác nhận dữ liệu đã được dọn.
- Gửi/hủy/chấp nhận/từ chối kết bạn, danh sách/bạn chung/gợi ý, follow/unfollow, block/unblock, tìm kiếm và thống kê.
- Tạo/sửa/xóa nhóm, gia nhập/rời nhóm, thêm/xóa/thay quyền thành viên, duyệt/hủy yêu cầu. Người đã rời nhóm riêng tư có thể xin gia nhập lại; người ngoài không xem được bài nhóm qua ID trực tiếp.
- Chat REST: conversation, participant/admin, tin nhắn, sửa/xóa, phân trang, read receipt và unread count; kiểm tra quyền thành viên/chủ tin nhắn.
- STOMP/SockJS gửi, nhận và lưu tin nhắn qua gateway trong Chromium. Unit test chặn subscribe vào conversation không tham gia, wildcard topic và gửi trực tiếp vào broker; xóa SecurityContext sau xử lý message.
- Kafka notification → MongoDB → API: danh sách, unread count, đánh dấu một/tất cả đã đọc và chống đọc thông báo của người khác. Unit test xác nhận lỗi email không làm mất thông báo trong app.
- Các trang profile, friends, groups, saved, settings, search, chat; login, route bảo vệ, admin denial và viewport mobile. Login, lưu profile và route bảo vệ còn được kiểm tra trên bản production build.
- Google OAuth: redirect khởi tạo, cookie session có đường dẫn đúng qua gateway và callback khi hủy đăng nhập. Không thực hiện đăng nhập thành công vào Google thật.

## Các lỗi đã sửa

1. Thiếu Maven aggregator và cấu hình repackage sai cho hai thư viện `shared-*`; Springdoc 2.3 không tương thích với Spring Boot 3.5 làm OpenAPI lỗi runtime. Đổi sang 2.8.9 theo [bảng tương thích Springdoc](https://springdoc.org/v2/#what-is-the-compatibility-matrix-of-springdoc-openapi-with-spring-boot).
2. Decoder JWT chỉ parse, chưa kiểm chữ ký/thời gian/issuer. Chuẩn hóa xác thực HS512 và kiểm trạng thái tài khoản khi introspect tại gateway.
3. Các API `/internal/**` bị lộ qua gateway; bổ sung endpoint batch profile và thống kê interaction có xác thực cho FE. API gửi email được giữ phía service, chặn tại gateway.
4. Định tuyến WebSocket, đường dẫn SockJS, HTTP handshake và cookie session OAuth qua gateway chưa đồng bộ; bộ lọc mặc định gateway đặt sai nhánh cấu hình.
5. AuthContext FE dùng token giả và luôn coi là đã đăng nhập; thiếu guard tập trung và xử lý 401. Logout giờ revoke token và ngắt WebSocket.
6. Lệch endpoint gợi ý/hủy lời mời, payload cấp admin chat, enum upload, trường `secureUrl`, ID profile/identity, adapter saved/settings và route reset password cũ.
7. Đổi mật khẩu FE tự trim mật khẩu và thử lại nhiều payload/method; sửa theo DTO thật, giữ nguyên giá trị người dùng nhập.
8. Admin sửa user thiếu password/roles có thể lỗi hoặc ghi đè dữ liệu; bổ sung cập nhật từng phần và `isActive` để mở tài khoản.
9. Query bài viết người khác dùng nhầm ID để lọc PRIVATE; bổ sung kiểm tra xem/lưu/tương tác với bài riêng tư và bài nhóm. Sửa thông tin tác giả của bài đã lưu.
10. Cập nhật chỉ quyền riêng tư bị coi là bài trống; xử lý caption/ảnh sau cập nhật chính xác. Upload ảnh lỗi không còn báo thành công hoặc để lại bài mới dở dang.
11. Chat bỏ qua loại conversation được gửi lên; callback tin nhắn/typing FE bị gọi hai lần; transport reconnect tái sử dụng socket cũ và có thể còn reconnect sau disconnect.
12. Nhóm riêng tư không cho xin gia nhập lại; xử lý lại request đã được duyệt/từ chối, vẫn chặn request PENDING trùng.
13. Phản hồi 401 bị sai encoding tiếng Việt; interaction-service còn có ObjectMapper chưa khởi tạo. Chuẩn hóa JSON UTF-8.
14. Thiếu producer sự kiện xóa bài và transaction dọn interaction; thêm contract event dùng chung và cleanup cả like bình luận.
15. Thông báo trong app phụ thuộc thành công của email; tách hai nhánh xử lý.
16. Bổ sung validation trường bắt buộc/mật khẩu và SecureRandom cho OTP; bỏ log mật khẩu admin.
17. Preview FE thiếu API proxy; tài liệu FE vẫn mô tả mock-only. Cập nhật cách chạy/test và cấu hình môi trường mẫu.

## Rà soát bổ sung: chat và xóa bình luận

- Sửa kết nối STOMP bị ngắt mỗi lần danh sách chat thay đổi; trang chat và hộp chat chia sẻ kết nối nhưng mỗi nơi giữ callback riêng. Reconnect phục hồi các đăng ký, logout hủy cả kết nối đang chờ.
- Lịch sử tải chậm gộp lại các sự kiện realtime phát sinh trong lúc chờ, giữ tin mới, sửa/xóa và tin đang gửi. Ca chat có chủ động giữ phản hồi lịch sử cũ; luồng hai phiên cũng đã chạy lặp lại 3 lần PASS.
- Xác định tin nhắn của mình bằng ID người gửi, thay đúng một tin nhắn tạm khi có xác nhận; không xóa nhầm các lượt gửi liên tiếp. Sửa/xóa tin và gửi qua REST đều phát sự kiện realtime cho FE.
- API conversation trả nội dung/thời gian tin gần nhất và sắp xếp danh sách theo hoạt động. Nhóm cùng thành viên vẫn tạo độc lập; DIRECT tái sử dụng đúng cuộc trò chuyện và tương thích khóa dữ liệu cũ.
- Admin cuối cùng rời nhóm sẽ chuyển quyền cho thành viên còn lại. Xóa conversation hoặc tin nhắn dọn cả message/read receipt liên quan.
- Đánh dấu đã đọc tất cả tin nhận trong trang vừa tải, thay vì tối đa 10; không gọi API đánh dấu tin do chính mình gửi.
- Xóa bình luận cha dọn mọi cấp trả lời và like của chúng; API regression kiểm tra trực tiếp MySQL. Dọn dữ liệu chat được kiểm tra trực tiếp MongoDB.
- Logo Header và trang quên mật khẩu dùng import asset để hoạt động trong bản production.

Bộ API bổ sung kiểm tra nhóm độc lập/DIRECT, preview sau sửa/xóa, kế thừa admin và dọn dữ liệu. E2E chat dùng hai phiên đăng nhập thật: gửi liên tiếp, phân biệt người gửi, sửa/xóa qua REST, reload, unread với 12 tin nhận, rồi điều hướng sang hộp chat ở trang chủ để gửi/nhận tiếp. Bản production chạy lại 7 luồng đăng nhập, reset password, profile và chat; xác nhận logo tải được.

## Giới hạn còn lại

- **Chưa xác nhận upload thành công lên Cloudinary thật, gửi/nhận email Brevo thật, hoặc đăng nhập Google thành công** vì repo chưa có thông tin dịch vụ hợp lệ. Upload đã có unit test mock nhà cung cấp cho thành công/lỗi/validation; luồng OTP kiểm chứng qua database test. OAuth chỉ kiểm tra redirect/session/cancel callback.
- Chưa làm load test, kiểm thử nhiều instance, mạng lỗi kéo dài, kiểm toán bảo mật đầy đủ hoặc mọi ràng buộc đầu vào. Không suy ra mức bao phủ 100% từ số lượng test.
- Post chỉ có PUBLIC/PRIVATE; bỏ lựa chọn FRIENDS không được BE hỗ trợ. API tự xóa tài khoản và các nhóm cài đặt privacy/notification độc lập chưa tồn tại; adapter báo chưa hỗ trợ thay vì gọi URL undefined.
- Production build còn cảnh báo chunk JavaScript lớn hơn 500 kB; build vẫn thành công.
- Các cổng service và Config Server cần mạng nội bộ khi triển khai. STOMP xác thực khi CONNECT; đây không phải xác nhận đã triển khai thu hồi mọi kết nối đang mở trong môi trường phân tán.

## Chạy lại

Xem README của hai repo. Bộ API test nằm ở `tests/api_smoke_test.py`; unit test BE trong từng module; FE có `npm test`, `npm run test:contract`, `npm run test:e2e`.

Log chi tiết và thông tin test nhạy cảm nằm trong `.run/`, `target/surefire-reports/`, hoặc thư mục kết quả Playwright được Git bỏ qua. Không commit token, mật khẩu thật, dependency cache, JAR hoặc database test.
