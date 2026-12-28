# Software Requirements Specification (SRS)

## Mục lục

- [1. Tổng quan](#1-tổng-quan)
	- [1.1. Tên hệ thống](#11-tên-hệ-thống)
	- [1.2. Mục tiêu](#12-mục-tiêu)
	- [1.3. Phạm vi](#13-phạm-vi)
	- [1.4. Đối tượng sử dụng](#14-đối-tượng-sử-dụng)
- [2. Yêu cầu chức năng](#2-yêu-cầu-chức-năng)
	- [FR-01. Quản lý kho tài liệu](#fr-01-quản-lý-kho-tài-liệu)
	- [FR-02. Ingestion phân cấp](#fr-02-ingestion-phân-cấp)
	- [FR-03. Chọn miền tra cứu](#fr-03-chọn-miền-tra-cứu)
	- [FR-04. Dynamic Hybrid Search](#fr-04-dynamic-hybrid-search)
	- [FR-05. Re-ranking và lọc nhiễu](#fr-05-re-ranking-và-lọc-nhiễu)
	- [FR-06. Sinh câu trả lời kháng ảo giác](#fr-06-sinh-câu-trả-lời-kháng-ảo-giác)
	- [FR-07. Streaming câu trả lời và trích dẫn](#fr-07-streaming-câu-trả-lời-và-trích-dẫn)
	- [FR-08. Đánh giá và quan sát](#fr-08-đánh-giá-và-quan-sát)
	- [FR-09. Quản lý phiên và lịch sử hội thoại](#fr-09-quản-lý-phiên-và-lịch-sử-hội-thoại)
- [3. Yêu cầu phi chức năng](#3-yêu-cầu-phi-chức-năng)
	- [NFR-01. Hiệu năng và latency](#nfr-01-hiệu-năng-và-latency)
	- [NFR-02. Độ chính xác và khả năng đo lường](#nfr-02-độ-chính-xác-và-khả-năng-đo-lường)
	- [NFR-03. Bảo mật và riêng tư dữ liệu](#nfr-03-bảo-mật-và-riêng-tư-dữ-liệu)
	- [NFR-04. Tính tin cậy và khả năng phục hồi](#nfr-04-tính-tin-cậy-và-khả-năng-phục-hồi)
	- [NFR-05. Khả năng mở rộng và bảo trì](#nfr-05-khả-năng-mở-rộng-và-bảo-trì)
	- [NFR-06. Khả năng sử dụng](#nfr-06-khả-năng-sử-dụng)
- [4. Quy tắc nghiệp vụ và tiêu chí chấp nhận cấp hệ thống](#4-quy-tắc-nghiệp-vụ-và-tiêu-chí-chấp-nhận-cấp-hệ-thống)
- [5. Ngoài phạm vi phiên bản đầu](#5-ngoài-phạm-vi-phiên-bản-đầu)
- [6. Giả định và phụ thuộc](#6-giả-định-và-phụ-thuộc)

## 1. Tổng quan

### 1.1. Tên hệ thống

**Ứng dụng Chatbot hỏi đáp tài liệu sử dụng công nghệ RAG** là hệ thống chatbot hỏi đáp tài liệu đa miền tiếng Việt, tập trung ban đầu vào hai miền **Pháp luật** và **Giáo dục**.

### 1.2. Mục tiêu

Hệ thống cho phép người dùng tìm kiếm và hỏi đáp trên kho tài liệu tiếng Việt. Hệ thống kết hợp truy hồi từ khóa BM25, truy hồi vector Dense, lọc kết quả bằng mô hình Re-ranking và sinh câu trả lời có trích dẫn đến tài liệu, số trang hoặc điều khoản tương ứng.

Mục tiêu học thuật của đề tài là đánh giá có kiểm soát sự khác biệt giữa Naive RAG, Hybrid RAG và **kiến trúc đề xuất** thông qua các chỉ số truy hồi, sinh văn bản và LLM-as-a-Judge.

### 1.3. Phạm vi

- Hỗ trợ kho tài liệu thuộc miền Pháp luật và Giáo dục.
- Cho phép mở rộng thêm miền mới thông qua metadata và cấu hình, không thay đổi lõi truy hồi.
- Hỗ trợ tài liệu PDF là định dạng đầu vào chính trong giai đoạn đầu; các định dạng khác có thể bổ sung sau.
- Hệ thống cung cấp câu trả lời dựa trên bằng chứng đã truy hồi, không thay thế tư vấn pháp lý hoặc quyết định chuyên môn của con người.

### 1.4. Đối tượng sử dụng

- **Người dùng tra cứu (End User):** chọn miền, đặt câu hỏi, xem câu trả lời và kiểm tra nguồn.
- **Quản trị viên (Admin):** quản lý tài liệu, theo dõi trạng thái ingestion và duy trì kho tri thức.

## 2. Yêu cầu chức năng

### FR-01. Quản lý kho tài liệu

- Admin có thể tải lên, xem danh sách, xem metadata và xóa tài liệu.
- Metadata tối thiểu gồm: tên tài liệu, miền, phiên bản, ngày nạp và trạng thái xử lý.
- Hệ thống chống lập chỉ mục trùng tài liệu theo mã định danh hoặc checksum.

### FR-02. Ingestion phân cấp

- Hệ thống đọc PDF và giữ lại cấu trúc tài liệu như tiêu đề, chương, mục, điều, khoản, trang và thứ tự nội dung khi có thể.
- Bộ chia đoạn tạo quan hệ cha-con giữa các nút cấu trúc và các đoạn văn bản dùng cho truy hồi.
- Mỗi đoạn được lưu cùng metadata nguồn để phục vụ trích dẫn và tái lập thực nghiệm.
- Hệ thống báo trạng thái theo các bước: tiếp nhận, phân tích, chia đoạn, tạo embedding, lập chỉ mục và hoàn tất/thất bại.

### FR-03. Chọn miền tra cứu

- Người dùng chọn miền Pháp luật hoặc Giáo dục trước khi hỏi.
- Hệ thống chỉ truy hồi trong miền được chọn, trừ khi người dùng chủ động chọn chế độ đa miền trong phiên bản mở rộng.

### FR-04. Dynamic Hybrid Search

- Hệ thống thực hiện truy hồi Dense bằng embedding và truy hồi Sparse bằng BM25.
- Bộ điều phối điều chỉnh trọng số hoặc số lượng kết quả của hai nhánh theo loại câu hỏi, tín hiệu truy hồi và miền dữ liệu.
- Kết quả được hợp nhất, loại trùng và giữ metadata nguồn.

### FR-05. Re-ranking và lọc nhiễu

- Hệ thống chấm điểm lại các đoạn ứng viên bằng mô hình Re-ranking.
- Các đoạn có điểm thấp, không liên quan hoặc không thuộc miền đã chọn bị loại trước khi gửi vào bước sinh.
- Số lượng đoạn cuối cùng phải nằm trong giới hạn cấu hình để kiểm soát context window và latency.

### FR-06. Sinh câu trả lời kháng ảo giác

- Mô hình sinh chỉ được sử dụng context đã được truy hồi làm bằng chứng chính.
- Khi không đủ bằng chứng, hệ thống phải trả lời rõ rằng chưa tìm thấy thông tin phù hợp thay vì tự suy đoán.
- Câu trả lời phải phân biệt thông tin có trong nguồn với phần diễn giải của mô hình.

### FR-07. Streaming câu trả lời và trích dẫn

- Hệ thống gửi câu trả lời theo dạng streaming qua SSE hoặc cơ chế tương đương.
- Kết quả cuối cùng bao gồm danh sách nguồn: tên tài liệu, số trang và điều/chương/khoản nếu metadata có sẵn.
- Người dùng có thể chọn nguồn để mở bản xem trước tài liệu và định vị đoạn trích.

### FR-08. Đánh giá và quan sát

- Hệ thống lưu các thành phần cần thiết để tái lập truy vấn: câu hỏi, miền, cấu hình truy hồi, nguồn được chọn và thời gian xử lý.
- Hỗ trợ đánh giá tầng truy hồi bằng Hit Rate@K, MRR và NDCG@K.
- Hỗ trợ đánh giá tầng sinh bằng ROUGE-L, BERTScore và các chỉ số Ragas/DeepEval như Faithfulness, Answer Relevance, Context Precision và Context Recall.

### FR-09. Quản lý phiên và lịch sử hội thoại

- Hệ thống duy trì ngữ cảnh hỏi đáp nhiều lượt (multi-turn) trong một phiên.
- Hệ thống lưu danh sách phiên theo lĩnh vực và thời gian, kèm câu hỏi, câu trả lời và nguồn trích dẫn.
- Người dùng có thể xem lại hoặc xóa lịch sử các phiên theo chính sách lưu trữ.

## 3. Yêu cầu phi chức năng

### NFR-01. Hiệu năng và latency

- Với kho dữ liệu thử nghiệm và cấu hình chuẩn, thời gian phản hồi token đầu tiên cần được đo và báo cáo riêng với tổng thời gian hoàn tất.
- Mục tiêu ban đầu: thời gian phản hồi token đầu tiên không quá 3 giây khi các dịch vụ phụ trợ đã sẵn sàng; mục tiêu này được hiệu chỉnh sau benchmark.
- Truy hồi và Re-ranking phải có timeout, giới hạn top-k và cơ chế ghi nhận lỗi.

### NFR-02. Độ chính xác và khả năng đo lường

- Mọi kết luận hiệu năng phải dựa trên bộ benchmark cố định, có câu hỏi, đáp án chuẩn và context chuẩn.
- Thực nghiệm phải tách rõ các cấu hình: Naive RAG, Hybrid Search và kiến trúc đề xuất (Hierarchical + Hybrid + Re-ranking).
- Kết quả cần lưu cấu hình mô hình, phiên bản dữ liệu và seed khi phù hợp để có thể tái lập.

### NFR-03. Bảo mật và riêng tư dữ liệu

- Chỉ Admin được phép thực hiện thao tác nạp, xóa hoặc thay đổi trạng thái tài liệu.
- API phải xác thực và phân quyền; dữ liệu tải lên không được hiển thị cho người dùng ngoài phạm vi được cấp quyền.
- Không ghi log nội dung nhạy cảm nếu không cần thiết; secret và khóa API phải nằm trong biến môi trường hoặc secret manager.
- Tài liệu và metadata phải được kiểm tra loại file, kích thước và tên trước khi xử lý.

### NFR-04. Tính tin cậy và khả năng phục hồi

- Lỗi ở một tài liệu không được làm dừng toàn bộ batch ingestion.
- Các tác vụ dài phải có trạng thái, log lỗi và khả năng retry có kiểm soát.
- Câu trả lời phải thông báo rõ khi nguồn dữ liệu hoặc mô hình không khả dụng.

### NFR-05. Khả năng mở rộng và bảo trì

- Backend, frontend, vector store, sparse index và mô hình sinh phải tách thành các module có API rõ ràng.
- Metadata phải hỗ trợ nhiều miền và nhiều phiên bản tài liệu.
- Cấu hình mô hình, top-k, trọng số hybrid và ngưỡng Re-ranking phải externalized, không hard-code trong logic nghiệp vụ.

### NFR-06. Khả năng sử dụng

- Giao diện hiển thị rõ miền đang chọn, trạng thái streaming, câu trả lời và nguồn trích dẫn.
- Người dùng có thể xem bản PDF và highlight đoạn bằng chứng mà không rời khỏi phiên hỏi đáp.
- Thông báo lỗi và trạng thái xử lý phải bằng tiếng Việt, ngắn gọn và có hướng xử lý.

## 4. Quy tắc nghiệp vụ và tiêu chí chấp nhận cấp hệ thống

- Không trả lời khẳng định khi không có đoạn bằng chứng đạt ngưỡng liên quan.
- Mỗi câu trả lời thành công phải có ít nhất một trích dẫn hợp lệ hoặc thông báo rõ lý do không thể trích dẫn.
- Một tài liệu chỉ được đưa vào truy hồi sau khi ingestion hoàn tất.
- Truy vấn thuộc miền nào phải được kiểm tra để không trộn nguồn khác miền ngoài cấu hình cho phép.
- Các chỉ số và latency phải được xuất thành dữ liệu có thể dùng cho bảng/biểu đồ trong Chương 4.

## 5. Ngoài phạm vi phiên bản đầu

- Tự động đưa ra tư vấn pháp lý có giá trị ràng buộc.
- Fine-tuning mô hình ngôn ngữ lớn trên dữ liệu riêng.
- OCR hoàn hảo cho mọi tài liệu scan và mọi bố cục PDF.
- Phân quyền doanh nghiệp nhiều cấp hoặc triển khai production đa vùng.

## 6. Giả định và phụ thuộc

- Có mô hình embedding tiếng Việt/đa ngôn ngữ và mô hình Re-ranking phù hợp.
- Có vector database và sparse index đáp ứng môi trường thực nghiệm.
- Bộ tài liệu được cấp quyền sử dụng và được gắn nhãn miền, phiên bản, thông tin trang.
- Chi phí và hạn mức của mô hình sinh/LLM-as-a-Judge được theo dõi riêng trong thực nghiệm.
