# User Stories & Use Cases - Ứng dụng Chatbot hỏi đáp tài liệu sử dụng công nghệ RAG

Tài liệu này mô tả nhu cầu người dùng và các ca sử dụng chính của kiến trúc
**Xây dựng ứng dụng Chatbot hỏi đáp tài liệu sử dụng công nghệ RAG**.

## PHẦN 1: USER STORIES (CÂU CHUYỆN NGƯỜI DÙNG)

### Nhóm 1: Người dùng tra cứu (End User - Sinh viên / Công dân)

#### US01 - Chọn lĩnh vực/kho tài liệu

> Là một **Người dùng tra cứu**, tôi muốn chọn lĩnh vực **Pháp luật hoặc Giáo dục** trước khi chat để hệ thống chỉ tìm kiếm trong kho tri thức phù hợp.

**Tiêu chí nghiệm thu**

| Given                               | When                               | Then                                                               |
| ----------------------------------- | ---------------------------------- | ------------------------------------------------------------------ |
| Người dùng mở một phiên tra cứu mới | Hệ thống hiển thị bộ chọn lĩnh vực | Người dùng nhìn thấy và chọn được kho Pháp luật hoặc Giáo dục      |
| Người dùng đã chọn một lĩnh vực     | Người dùng gửi câu hỏi             | Hệ thống áp dụng bộ lọc lĩnh vực đó cho toàn bộ quá trình truy hồi |
| Người dùng chưa chọn lĩnh vực       | Người dùng cố gửi câu hỏi          | Hệ thống yêu cầu chọn lĩnh vực trước khi tiếp tục                  |

#### US02 - Hỏi đáp streaming kèm trích dẫn

> Là một **Người dùng tra cứu**, tôi muốn đặt câu hỏi và nhận câu trả lời dạng **streaming** kèm trích dẫn số trang/điều khoản để có thể đọc ngay và kiểm chứng nguồn.

**Tiêu chí nghiệm thu**

| Given                                              | When                               | Then                                                                               |
| -------------------------------------------------- | ---------------------------------- | ---------------------------------------------------------------------------------- |
| Người dùng đã chọn lĩnh vực và nhập câu hỏi hợp lệ | Người dùng nhấn gửi                | Hệ thống bắt đầu trả về câu trả lời theo thời gian thực                            |
| Câu trả lời có bằng chứng từ tài liệu              | Hệ thống hoàn tất sinh câu trả lời | Mỗi nguồn hiển thị tên tài liệu và số trang hoặc điều/chương/khoản nếu có metadata |
| Không có bằng chứng đủ liên quan                   | Hệ thống xử lý câu hỏi             | Hệ thống thông báo không tìm thấy thông tin phù hợp và không tự suy đoán           |

#### US03 - Mở PDF và highlight nguồn

> Là một **Người dùng tra cứu**, tôi muốn nhấp vào nguồn trích dẫn để mở PDF Viewer và nhảy trực tiếp đến đoạn highlight trong tài liệu gốc để kiểm chứng câu trả lời.

**Tiêu chí nghiệm thu**

| Given                                               | When                      | Then                                                             |
| --------------------------------------------------- | ------------------------- | ---------------------------------------------------------------- |
| Câu trả lời có nguồn trích dẫn hợp lệ               | Người dùng nhấp vào nguồn | PDF Viewer mở đúng tài liệu và số trang tương ứng                |
| Metadata có text mapping hoặc tọa độ vùng trích dẫn | PDF Viewer mở             | Đoạn bằng chứng được highlight                                   |
| Không thể highlight tự động                         | Người dùng mở nguồn       | Hệ thống vẫn mở đúng trang và thông báo giới hạn định vị nếu cần |

#### US04 - Chọn chế độ mục tiêu tra cứu

> Là một **Người dùng tra cứu**, tôi muốn lựa chọn chế độ **Tra cứu chính xác, Tóm tắt quy chế hoặc Hướng dẫn thủ tục** để câu trả lời phù hợp với mục tiêu của mình.

**Tiêu chí nghiệm thu**

| Given                            | When                         | Then                                                                          |
| -------------------------------- | ---------------------------- | ----------------------------------------------------------------------------- |
| Người dùng đang chuẩn bị câu hỏi | Người dùng mở bộ chọn chế độ | Hệ thống hiển thị đủ ba chế độ tra cứu                                        |
| Người dùng chọn một chế độ       | Người dùng gửi câu hỏi       | Hệ thống truyền chế độ vào prompt và quy tắc sinh câu trả lời                 |
| Chế độ là Tra cứu chính xác      | Câu trả lời được sinh        | Hệ thống ưu tiên nội dung nguồn và trích dẫn cụ thể thay vì diễn giải mở rộng |

#### US05 - Quản lý lịch sử phiên hỏi đáp

> Là một **Người dùng tra cứu**, tôi muốn quản lý lịch sử các phiên hỏi đáp để xem lại câu hỏi, câu trả lời và nguồn đã sử dụng.

**Tiêu chí nghiệm thu**

| Given                                         | When                         | Then                                                                          |
| --------------------------------------------- | ---------------------------- | ----------------------------------------------------------------------------- |
| Người dùng đã có một hoặc nhiều phiên hỏi đáp | Người dùng mở lịch sử        | Hệ thống hiển thị danh sách phiên theo thời gian và lĩnh vực                  |
| Người dùng chọn một phiên                     | Hệ thống tải dữ liệu         | Toàn bộ câu hỏi, câu trả lời và trích dẫn của phiên được hiển thị đúng thứ tự |
| Người dùng yêu cầu xóa một phiên              | Người dùng xác nhận thao tác | Phiên được loại khỏi danh sách lịch sử theo chính sách lưu trữ                |

### Nhóm 2: Quản trị viên hệ thống (Admin)

#### US06 - Tải và ingestion tài liệu

> Là một **Quản trị viên**, tôi muốn tải lên tài liệu PDF/Word, gán tài liệu vào kho tri thức tương ứng và kích hoạt ingestion/indexing để tài liệu có thể được tra cứu.

**Tiêu chí nghiệm thu**

| Given                                 | When                                | Then                                                                                   |
| ------------------------------------- | ----------------------------------- | -------------------------------------------------------------------------------------- |
| Admin đã xác thực và chọn file hợp lệ | Admin gán lĩnh vực rồi nhấn tải lên | Hệ thống lưu tài liệu với metadata và trạng thái chờ xử lý                             |
| Tài liệu đã được tiếp nhận            | Tiến trình ingestion/indexing chạy  | Hệ thống thực hiện trích xuất, chia chunk, tạo embedding và cập nhật chỉ mục cần thiết |
| Ingestion/indexing hoàn tất           | Trạng thái chuyển sang `ready`      | Tài liệu được đưa vào phạm vi truy hồi của đúng kho tri thức                           |

#### US07 - Theo dõi chunking và embedding

> Là một **Quản trị viên**, tôi muốn xem trạng thái và log của quá trình chunking, embedding trong Vector DB để phát hiện và xử lý lỗi lập chỉ mục.

**Tiêu chí nghiệm thu**

| Given                        | When                      | Then                                                                              |
| ---------------------------- | ------------------------- | --------------------------------------------------------------------------------- |
| Một tài liệu đang được xử lý | Admin mở trang trạng thái | Hệ thống hiển thị các bước và trạng thái hiện tại của ingestion                   |
| Một bước xử lý thất bại      | Admin xem log             | Hệ thống hiển thị thông báo lỗi, tài liệu liên quan và thời điểm xảy ra           |
| Tài liệu đã hoàn tất         | Admin xem chi tiết        | Hệ thống hiển thị số chunk, trạng thái embedding và trạng thái cập nhật Vector DB |

#### US08 - Xem báo cáo câu hỏi độ tin cậy thấp

> Là một **Quản trị viên**, tôi muốn xem báo cáo các câu hỏi có độ tin cậy thấp để phát hiện vùng tri thức còn thiếu và ưu tiên bổ sung tài liệu.

**Tiêu chí nghiệm thu**

| Given                                         | When                 | Then                                                                         |
| --------------------------------------------- | -------------------- | ---------------------------------------------------------------------------- |
| Hệ thống đã ghi nhận các phiên hỏi đáp        | Admin mở báo cáo     | Hệ thống tổng hợp các câu hỏi dưới ngưỡng tin cậy theo thời gian và lĩnh vực |
| Một câu hỏi được liệt kê                      | Admin xem chi tiết   | Hệ thống hiển thị điểm tin cậy, nguồn đã truy hồi và câu trả lời tương ứng   |
| Admin lọc theo lĩnh vực hoặc khoảng thời gian | Admin áp dụng bộ lọc | Báo cáo chỉ hiển thị dữ liệu phù hợp                                         |

## PHẦN 2: USE CASES (ĐẶC TẢ CA SỬ DỤNG CHI TIẾT)

### 2.1. Actors

| Actor                             | Mô tả                                                                                        |
| --------------------------------- | -------------------------------------------------------------------------------------------- |
| **Người dùng tra cứu (End User)** | Sinh viên hoặc công dân chọn kho tài liệu, đặt câu hỏi, xem câu trả lời và kiểm chứng nguồn. |
| **Quản trị viên (Admin)**         | Quản lý tài liệu, theo dõi ingestion/indexing và giám sát chất lượng kho tri thức.           |

Các dịch vụ LLM, embedding, Re-ranking và Vector DB là các thành phần phụ trợ nội bộ của hệ thống Chatbot RAG, không phải actor trực tiếp trong phạm vi nghiệp vụ của người dùng.

### 2.2. Use Case Diagram

```mermaid
flowchart TD
    EU["Người dùng tra cứu\n(End User)"]
    AD["Quản trị viên\n(Admin)"]
    UC01["UC01 - Chọn lĩnh vực tra cứu"]
    UC02["UC02 - Hỏi đáp streaming và trích dẫn"]
    UC03["UC03 - Xem PDF và highlight nguồn"]
    UC04["UC04 - Quản lý nạp tài liệu"]
    UC05["UC05 - Quản lý lịch sử phiên hỏi đáp"]
    UC06["UC06 - Giám sát ingestion và báo cáo độ tin cậy"]

    EU --> UC01
    EU --> UC02
    EU --> UC03
    EU --> UC05
    AD --> UC04
    AD --> UC06

    UC02 -.->|include| UC01
    UC03 -.->|extend| UC02
    UC05 -.->|include| UC02
    UC06 -.->|include| UC04
```

### 2.3. Quy ước đặc tả

- **Tiền điều kiện:** điều kiện phải đúng trước khi actor khởi động ca sử dụng.
- **Hậu điều kiện:** trạng thái hệ thống sau khi ca sử dụng kết thúc thành công hoặc thất bại.
- **Luồng chính (Main Flow):** chuỗi bước thành công thông thường.
- **Luồng rẽ nhánh (Alternative Flow):** cách xử lý hợp lệ khác với luồng chính.
- **Luồng ngoại lệ (Exception):** lỗi hoặc điều kiện khiến hệ thống không thể hoàn thành luồng bình thường.

### UC01 - Chọn lĩnh vực/kho tài liệu

| Trường             | Nội dung                                                                                                               |
| ------------------ | ---------------------------------------------------------------------------------------------------------------------- |
| **Mã UC**          | UC01                                                                                                                   |
| **Tên ca sử dụng** | Chọn lĩnh vực/kho tài liệu                                                                                             |
| **Tác nhân chính** | Người dùng tra cứu                                                                                                     |
| **Tiền điều kiện** | Ứng dụng Chatbot RAG đã mở; kho Pháp luật và Giáo dục đã được cấu hình.                                                              |
| **Hậu điều kiện**  | Lĩnh vực được lưu vào session và dùng làm bộ lọc truy hồi.                                                             |
| **Luồng chính**    | 1. Mở phiên mới.<br>2. Hiển thị các lĩnh vực.<br>3. Người dùng chọn lĩnh vực.<br>4. Hệ thống kiểm tra và lưu lựa chọn. |
| **Luồng rẽ nhánh** | Người dùng đổi lĩnh vực: áp dụng bộ lọc mới cho câu hỏi kế tiếp.                                                       |
| **Luồng ngoại lệ** | Lĩnh vực không khả dụng hoặc không lưu được session: thông báo lỗi và yêu cầu xử lý lại.                               |

### UC02 - Hỏi đáp streaming và trích dẫn nguồn

| Trường             | Nội dung                                                                                                                                                |
| ------------------ | ------------------------------------------------------------------------------------------------------------------------------------------------------- |
| **Mã UC**          | UC02                                                                                                                                                    |
| **Tên ca sử dụng** | Đặt câu hỏi và nhận câu trả lời streaming kèm trích dẫn                                                                                                 |
| **Tác nhân chính** | Người dùng tra cứu                                                                                                                                      |
| **Tiền điều kiện** | Đã chọn lĩnh vực; kho có tài liệu ingestion thành công.                                                                                                 |
| **Hậu điều kiện**  | Câu trả lời, nguồn và chỉ số tin cậy được lưu vào lịch sử.                                                                                              |
| **Luồng chính**    | 1. Nhập câu hỏi.<br>2. Chạy Dense Search + BM25.<br>3. Hợp nhất và Re-ranking.<br>4. Sinh câu trả lời streaming.<br>5. Hiển thị nguồn trang/điều khoản. |
| **Luồng rẽ nhánh** | Chọn chế độ Tóm tắt hoặc Hướng dẫn: điều chỉnh cách trình bày nhưng vẫn giữ trích dẫn.                                                                  |
| **Luồng ngoại lệ** | Chưa chọn lĩnh vực, không có bằng chứng hoặc LLM timeout: thông báo và không suy đoán.                                                                  |

### UC03 - Xem trước PDF và highlight nguồn

| Trường             | Nội dung                                                                                                                       |
| ------------------ | ------------------------------------------------------------------------------------------------------------------------------ |
| **Mã UC**          | UC03                                                                                                                           |
| **Tên ca sử dụng** | Xem PDF và highlight đoạn bằng chứng                                                                                           |
| **Tác nhân chính** | Người dùng tra cứu                                                                                                             |
| **Tiền điều kiện** | UC02 có nguồn hợp lệ; người dùng có quyền xem tài liệu.                                                                        |
| **Hậu điều kiện**  | PDF mở đúng trang và highlight được đoạn bằng chứng nếu có metadata.                                                           |
| **Luồng chính**    | 1. Nhấp vào nguồn.<br>2. Kiểm tra quyền và tài liệu.<br>3. Mở PDF tại trang trích dẫn.<br>4. Tìm và highlight đoạn bằng chứng. |
| **Luồng rẽ nhánh** | Chỉ có text hoặc thiếu tọa độ: mở đúng trang và đánh dấu text nếu Viewer hỗ trợ.                                               |
| **Luồng ngoại lệ** | Tài liệu không tồn tại, không có quyền hoặc PDF lỗi: hiển thị metadata và thông báo.                                           |

### UC04 - Quản lý nạp tài liệu vào kho

| Trường             | Nội dung                                                                                                                                                                                           |
| ------------------ | -------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| **Mã UC**          | UC04                                                                                                                                                                                               |
| **Tên ca sử dụng** | Tải lên và lập chỉ mục tài liệu                                                                                                                                                                    |
| **Tác nhân chính** | Quản trị viên                                                                                                                                                                                      |
| **Tiền điều kiện** | Admin đã xác thực; file PDF/Word hợp lệ và không vượt giới hạn.                                                                                                                                    |
| **Hậu điều kiện**  | File hợp lệ có trạng thái `ready` và được lập chỉ mục; file lỗi có log.                                                                                                                            |
| **Luồng chính**    | 1. Chọn file, lĩnh vực và metadata.<br>2. Kiểm tra checksum.<br>3. Lưu trạng thái `queued`.<br>4. Trích xuất và chunking.<br>5. Tạo embedding, cập nhật BM25/Vector DB.<br>6. Chuyển sang `ready`. |
| **Luồng rẽ nhánh** | File trùng: không lập chỉ mục lại. Nạp nhiều file: xử lý theo hàng đợi và theo dõi riêng.                                                                                                          |
| **Luồng ngoại lệ** | File không hợp lệ, trích xuất lỗi hoặc DB lỗi: chuyển `failed`/retry và không công bố cho truy hồi.                                                                                                |

### UC05 - Quản lý lịch sử phiên hỏi đáp

| Trường             | Nội dung                                                                                                              |
| ------------------ | --------------------------------------------------------------------------------------------------------------------- |
| **Mã UC**          | UC05                                                                                                                  |
| **Tên ca sử dụng** | Xem lại hoặc xóa lịch sử phiên hỏi đáp                                                                                |
| **Tác nhân chính** | Người dùng tra cứu                                                                                                    |
| **Tiền điều kiện** | Người dùng đã có phiên hỏi đáp hoặc đã đăng nhập theo chính sách của hệ thống.                                        |
| **Hậu điều kiện**  | Danh sách phiên được hiển thị theo lĩnh vực/thời gian; phiên được mở lại hoặc xóa theo yêu cầu.                       |
| **Luồng chính**    | 1. Mở lịch sử.<br>2. Lọc theo lĩnh vực/thời gian.<br>3. Chọn phiên để xem lại ngữ cảnh multi-turn.<br>4. Xóa nếu cần. |
| **Luồng rẽ nhánh** | Không có phiên phù hợp: hiển thị danh sách rỗng và hướng dẫn bắt đầu phiên mới.                                       |
| **Luồng ngoại lệ** | Không tải được lịch sử hoặc xóa thất bại: thông báo lỗi và giữ nguyên dữ liệu hiện có.                                |

### UC06 - Giám sát ingestion và báo cáo độ tin cậy

| Trường             | Nội dung                                                                                                                                           |
| ------------------ | -------------------------------------------------------------------------------------------------------------------------------------------------- |
| **Mã UC**          | UC06                                                                                                                                               |
| **Tên ca sử dụng** | Theo dõi ingestion/indexing và xem báo cáo câu hỏi độ tin cậy thấp                                                                                 |
| **Tác nhân chính** | Quản trị viên                                                                                                                                      |
| **Tiền điều kiện** | Admin đã xác thực; hệ thống đã ghi nhận các tác vụ ingestion và dữ liệu hỏi đáp.                                                                   |
| **Hậu điều kiện**  | Admin xem được trạng thái/log xử lý và các vùng tri thức có câu hỏi dưới ngưỡng tin cậy.                                                           |
| **Luồng chính**    | 1. Mở màn hình giám sát.<br>2. Xem trạng thái/log chunking, embedding.<br>3. Lọc báo cáo theo miền/thời gian.<br>4. Xem chi tiết câu hỏi và nguồn. |
| **Luồng rẽ nhánh** | Không có dữ liệu trong bộ lọc: hiển thị báo cáo rỗng; tác vụ đang chạy: hiển thị trạng thái hiện tại.                                              |
| **Luồng ngoại lệ** | Log hoặc báo cáo không tải được: thông báo lỗi và cho phép thử lại.                                                                                |

### 2.4. Ma trận Actor - Use Case

| Use Case                              | End User | Admin |
| ------------------------------------- | :------: | :---: |
| UC01 - Chọn lĩnh vực/kho tài liệu     |    ✓     |       |
| UC02 - Hỏi đáp streaming và trích dẫn |    ✓     |       |
| UC03 - Xem PDF và highlight nguồn     |    ✓     |       |
| UC04 - Quản lý nạp tài liệu           |          |   ✓   |
| UC05 - Quản lý lịch sử phiên hỏi đáp  |    ✓     |       |
| UC06 - Giám sát ingestion và báo cáo  |          |   ✓   |

### 2.5. Ma trận Ánh xạ User Stories sang Use Cases (Traceability Matrix)

| User Story | Mô tả ngắn                           | Use Case liên quan |
| ---------- | ------------------------------------ | ------------------ |
| US01       | Chọn lĩnh vực/kho tài liệu           | UC01               |
| US02       | Hỏi đáp streaming và trích dẫn nguồn | UC02               |
| US03       | Mở PDF và highlight nguồn            | UC03               |
| US04       | Chọn chế độ mục tiêu tra cứu         | UC02               |
| US05       | Quản lý lịch sử phiên hỏi đáp        | UC05               |
| US06       | Tải và ingestion tài liệu            | UC04               |
| US07       | Theo dõi chunking và embedding       | UC06               |
| US08       | Xem báo cáo câu hỏi độ tin cậy thấp  | UC06               |