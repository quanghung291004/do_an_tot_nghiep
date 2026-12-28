# TÀI LIỆU QUY TẮC & NGỮ CẢNH CỐT LÕI KHI VIẾT BÁO CÁO ĐỒ ÁN TỐT NGHIỆP

> **Hướng dẫn sử dụng file này:** Trước khi viết bất kỳ chương, mục hoặc đoạn nào của quyển báo cáo đồ án tốt nghiệp, **bắt buộc đọc lại và đối chiếu với file này** để đảm bảo số liệu chính xác, thống nhất thuật ngữ, đúng đối tượng người dùng và không mâu thuẫn với mã nguồn thực tế.

---

## 1. Thông tin định danh đề tài
- **Tên đề tài:** Xây dựng ứng dụng Chatbot hỏi đáp tài liệu sử dụng công nghệ RAG
- **Lưu ý tên gọi:** **Không sử dụng tên `VH-RAG`** trong báo cáo đồ án; gọi thống nhất là **hệ thống / ứng dụng Chatbot hỏi đáp tài liệu sử dụng công nghệ RAG** (hoặc *kiến trúc đề xuất* khi so sánh với Naive RAG và Hybrid RAG).
- **Sinh viên thực hiện:** Nguyễn Quang Hưng
- **Giảng viên hướng dẫn:** *(Đang cập nhật)*
- **Hai miền tri thức triển khai:** **Pháp luật** (`phap_luat`) và **Giáo dục** (`giao_duc`)
- **Mốc nộp quyển:** 30/12/2026

---

## 2. Đối tượng sử dụng phần mềm (4 nhóm vai trò thực tế hướng tới Doanh nghiệp / Tổ chức)

> **Lưu ý:** Tài liệu `docs/srs.md` cũ chỉ liệt kê 2 vai trò (*End User* và *Admin*). Trong **mã nguồn thực tế đã hoàn thiện**, hệ thống hướng tới **công ty / tổ chức** với **4 cấp phân quyền (RBAC + ABAC đa nhãn)**:

1. **Khách / Người ngoài (`guest`):**
   - Không cần đăng nhập.
   - Chỉ tra cứu được các tài liệu công khai được gắn nhãn **`All`**.
   - Nếu hỏi nội dung thuộc tài liệu nội bộ không đủ quyền, hệ thống từ chối an toàn (không rò rỉ nội dung/tên file; có tùy chọn `HIDE_RESTRICTED_EXISTENCE=true` để ẩn luôn sự tồn tại của tài liệu mật).

2. **Nhân viên tra cứu nội bộ (`member`):**
   - Tài khoản do **Staff** hoặc **Admin** tạo, khóa/mở khóa, xóa và **gán nhiều nhãn quyền truy cập** (vd: `HR`, `KeToan`, `KyThuat`).
   - Tra cứu được tài liệu nhãn **`All`** và mọi tài liệu có **ít nhất 1 nhãn trùng** với nhãn của mình.
   - Khi bấm trích dẫn, khung bên phải mở **PDF Highlight** (PyMuPDF tô vàng đúng đoạn trích) hoặc chuyển sang **Toàn bộ PDF**.
   - Chỉ xem và xóa được **phiên hội thoại của chính mình** (`owner_id`).

3. **Nhân viên quản lý nội dung (`staff`):**
   - Tài khoản do **Admin** tạo và quản lý.
   - Sau khi đăng nhập, mở thẳng giao diện **Tài liệu theo chủ đề** (*Pháp luật* / *Giáo dục*).
   - Có quyền: upload, xem PDF, sửa nhãn tài liệu, **xóa tạm vào Thùng rác (soft-delete)**, khôi phục tài liệu, và **quản lý tài khoản `member`**.
   - Không có quyền xóa vĩnh viễn, không quản lý `staff` khác, không xem tab *Hoạt động*.
   - Mọi thao tác của `staff` đều tự động ghi vào **`activity_logs`** và đẩy thông báo chưa đọc lên Admin.

4. **Quản trị viên (`admin`):**
   - Sau khi đăng nhập, mở thẳng tab **"Hoạt động"** đầu tiên (giám sát thao tác thêm/xóa/khôi phục/phân quyền của nhân viên, đánh dấu đã đọc).
   - Có toàn quyền **Quản lý file** (thêm, đổi tên, thay thế PDF, sửa nhãn, xóa tạm, khôi phục, **xóa vĩnh viễn**), **Quản lý `member`** và **Quản lý `staff`**.

---

## 3. Quy luật khi viết đồ án *(Trích từ `template.txt` — chuẩn ISO 7144:1986)*

### 3.1. Văn phong khoa học & Quy tắc trình bày chung
- **Bắt buộc viết thành đoạn văn hoàn chỉnh — TUYỆT ĐỐI KHÔNG viết ý hay gạch đầu dòng (bullet)** trong phần nội dung báo cáo (báo cáo ĐATN không phải slide thuyết trình). Khi thực sự cần liệt kê trong câu, dùng **ký tự La Mã** `(i) ..., (ii) ..., (iii) ..., và (iv) ...`.
- **Cấu trúc đoạn văn:** Mỗi đoạn không quá dài, chứa **duy nhất một ý chính** và các ý phân tích bổ trợ; câu văn đầy đủ chủ ngữ – vị ngữ, câu sau liên kết câu trước, đoạn sau liên kết đoạn trước.
- **Khách quan, súc tích:** Không dùng văn nói, không dùng từ phóng đại/cảm xúc/chủ quan (vd: *“tuyệt vời”*, *“cực hay”*, *“cực kỳ hữu ích”*). Diễn đạt ngắn gọn, tối ưu câu từ.
- **Chống đạo văn & Tham chiếu bắt buộc:** Tuyệt đối ghi rõ nguồn cho mọi trích dẫn, hình ảnh, bảng biểu không tự tạo. **Mọi hình vẽ, bảng biểu, công thức và tài liệu tham khảo phải được giải thích và tham chiếu ít nhất 1 lần** trong văn bản.
- **Thống nhất định dạng:** Tuân thủ style của file template ĐATN gốc (font, căn đều hai bên, margin, đánh số trang); khi dán nội dung chỉ chọn *Text Only*. Nếu cực kỳ bất khả kháng phải dùng bullet, thống nhất 1 style cho toàn bộ quyển.
- **Cấu trúc mỗi chương:** Mỗi chương cần có đoạn **Tổng quan (mở đầu)** liên kết từ chương trước và nêu các mục lớn (định dạng `Normal`, không in đậm/in nghiêng/đóng khung), và đoạn **Kết chương** tóm tắt kết quả (không lặp lại y nguyên mở đầu) kèm câu nối sang chương sau.

### 3.2. Cấu trúc 6 chương & Yêu cầu độ dài từng chương
1. **Chương 1. Giới thiệu đề tài:**
   - **1.1 Đặt vấn đề:** Nêu mức độ cấp thiết, quy mô bài toán, lợi ích khi giải quyết; **tuyệt đối KHÔNG trình bày giải pháp** ở mục này.
   - **1.2 Mục tiêu và phạm vi đề tài:** Tổng quan sản phẩm/nghiên cứu hiện có, so sánh/đánh giá tổng quan, khái quát hạn chế, nêu mục tiêu & chức năng chính (không đi sâu chi tiết kỹ thuật).
   - **1.3 Định hướng giải pháp:** Trình tự *(i)* hướng tiếp cận/công nghệ lựa chọn, *(ii)* mô tả ngắn giải pháp, *(iii)* đóng góp chính & kết quả đạt được. Chỉ mô tả 1–2 câu và lý do chọn, không giải thích chi tiết thuật toán.
   - **1.4 Bố cục đồ án:** Viết thành **đoạn văn đầy đủ** (cấm gạch đầu dòng); không cần mô tả lại Chương 1.
2. **Chương 2. Khảo sát và phân tích yêu cầu:**
   - **2.1 Khảo sát hiện trạng:** Từ 3 nguồn *(i)* người dùng/khách hàng, *(ii)* hệ thống đã có, *(iii)* ứng dụng tương tự; phân tích ưu/nhược điểm (nên có bảng so sánh) để rút ra tính năng cần phát triển.
   - **2.2 Tổng quan chức năng:** Chỉ mức cao — `2.2.1` Biểu đồ use case tổng quát + giải thích actor; `2.2.2` Biểu đồ use case phân rã (tên mục khớp với use case); `2.2.3` Quy trình nghiệp vụ + biểu đồ hoạt động (luồng kết hợp nhiều use case).
   - **2.3 Đặc tả chức năng:** Chọn **4–7 use case quan trọng nhất**; mỗi đặc tả gồm *(i)* tên use case, *(ii)* luồng sự kiện chính & phát sinh, *(iii)* tiền điều kiện, *(iv)* hậu điều kiện. Chỉ vẽ thêm biểu đồ hoạt động khi luồng phức tạp.
   - **2.4 Yêu cầu phi chức năng:** Hiệu năng, độ tin cậy, tính dễ dùng, bảo trì, yêu cầu kỹ thuật (CSDL, công nghệ...).
3. **Chương 3. Nền tảng lý thuyết và công nghệ sử dụng *(≤ 10 trang; dài hơn đưa vào Phụ lục)*:**
   - Với từng công nghệ/thuật toán: **phải chỉ rõ nó giải quyết vấn đề/yêu cầu cụ thể nào ở Chương 2**, liệt kê các **lựa chọn thay thế** và **giải thích rõ lý do chọn**.
   - Phải khớp nhất quán với phần trước và có trích dẫn chéo tới danh sách Tài liệu tham khảo.
4. **Chương 4. Phân tích thiết kế, triển khai và đánh giá hệ thống:**
   - **4.1 Thiết kế kiến trúc:** `4.1.1` *(1–3 trang)* lựa chọn kiến trúc và ánh xạ cụ thể vào thành phần hệ thống; `4.1.2` biểu đồ gói UML phân tầng rõ ràng (không phụ thuộc vòng, không phụ thuộc ngược tầng, không nhảy tầng).
   - **4.2 Thiết kế chi tiết:** `4.2.1` Thiết kế giao diện *(2–3 trang — không nhầm với ảnh chụp sản phẩm cuối)*; `4.2.2` Thiết kế lớp *(3–4 trang — 2–4 lớp chủ đạo + biểu đồ trình tự cho 2–3 use case)*; `4.2.3` Thiết kế CSDL *(2–4 trang — sơ đồ E-R + thiết kế bảng)*.
   - **4.3 Xây dựng ứng dụng:** `4.3.1` bảng công cụ/thư viện **kèm phiên bản**; `4.3.2` kết quả đóng gói + **bảng thống kê** (số dòng code, số lớp, số gói, dung lượng...); `4.3.3` minh họa màn hình các chức năng chính kèm giải thích ngắn.
   - **4.4 Kiểm thử *(2–3 trang)*:** Thiết kế test case cho 2–3 chức năng quan trọng nhất, nêu kỹ thuật kiểm thử, tổng kết số lượng/kết quả (phân tích lý do nếu fail).
   - **4.5 Triển khai:** Mô hình, cấu hình server/thiết bị và kết quả thử nghiệm thực tế.
5. **Chương 5. Các giải pháp và đóng góp nổi bật *(tối thiểu 5 trang, không giới hạn tối đa)*:**
   - Đây là chương trọng tâm đánh giá của Hội đồng. Mỗi giải pháp/đóng góp tách thành **1 mục độc lập** gồm 3 phần: *(i)* dẫn dắt bài toán/vấn đề, *(ii)* giải pháp, *(iii)* kết quả đạt được.
   - **Không lặp lại nội dung đã viết chi tiết ở chương trước:** ở Chương 1–4 chỉ tóm lược và tham chiếu chéo sang mục tương ứng ở Chương 5.
6. **Chương 6. Kết luận và hướng phát triển:**
   - **6.1 Kết luận:** So sánh sản phẩm với sản phẩm/nghiên cứu tương tự; nêu rõ những gì đã làm được, chưa làm được, đóng góp nổi bật và bài học kinh nghiệm.
   - **6.2 Hướng phát triển:** Công việc hoàn thiện phần còn thiếu trước, sau đó là hướng nâng cấp mới.

**Lưu ý**: đồ án này cần được viết tối thiểu từ 60-80 trang tùy theo mưc đô phức tap của đồ án.

### 3.3. Quy định Tài liệu tham khảo (TLTK)
- **Không** dùng bài giảng/slide, Wikipedia hoặc trang web thông thường. Chỉ dùng trang web khi là **công bố chính thống** của cá nhân/tổ chức (kèm ngày truy cập cuối).
- **Tuân thủ đúng 5 định dạng:** *(1)* Bài báo tạp chí khoa học, *(2)* Sách, *(3)* Báo cáo hội nghị khoa học, *(4)* Đồ án/Luận văn ThS/TS, *(5)* Tài liệu Internet chính thống (có URL và ngày truy cập).
- **Ngành học:** Ghi đúng ngành/chuyên ngành chính thức theo hệ đào tạo của Trường (trên bìa và gáy).

### 3.4. Quy ước phân bổ độ dài (60–80 trang) & Chừa chỗ Hình/Bảng
- **Mục tiêu tổng độ dài:** **~70–74 trang** (nằm vững trong khung **60–80 trang**, bao gồm phần đầu, 6 chương nội dung, TLTK và Phụ lục; riêng phần nội dung chính Chương 1–6 đạt **~56–60 trang**).
- **Quy ước phân bổ trích dẫn:** Không dồn toàn bộ TLTK vào Chương 1; **chia đều `[1]`–`[25]`** vào đúng từng chương và đoạn văn có nhu cầu tham chiếu thực sự.
- **Quy ước chừa chỗ cho Hình vẽ & Bảng biểu:** Từ nay mỗi khi viết báo cáo, ở vị trí cần ảnh/sơ đồ hoặc bảng, **để trống vị trí** (tạo khung hoặc khoảng trống rõ ràng) và ghi chú đầy đủ:
  - *Hình:* `[CHÈN HÌNH X.Y — <Tên hình>]` + mô tả ngắn nội dung cần vẽ/chụp + kích thước gợi ý + nguồn (*“Tự vẽ / Tự chụp màn hình”* hoặc nguồn ngoài).
  - *Bảng:* `[CHÈN BẢNG X.Y — <Tên bảng>]` + liệt kê các cột/dòng dữ liệu cần điền (hoặc ghi chú số liệu thực tế từ hệ thống để đối chiếu).
  - Đảm bảo **mọi Hình/Bảng đều có ít nhất 1 câu tham chiếu và giải thích** trong phần văn bản liền kề.

### 3.5. Quy định định dạng văn bản, lề trang, đánh số trang & tiểu mục *(Bắt buộc khi xuất `.docx`)*
- **Phông chữ & dãn dòng:** `Times New Roman`, cỡ **`13 pt`**, bảng mã **Unicode**, mật độ chữ bình thường (không nén/kéo dãn khoảng cách ký tự), dãn dòng **`1,5 lines`**.
- **Căn lề trang:** Trên **`2,5 cm`**, Dưới **`2,5 cm`**, Trái **`3,5 cm`**, Phải **`2,5 cm`**. Nếu có bảng biểu/hình vẽ trình bày theo chiều ngang khổ giấy (*landscape*), **đầu bảng đặt về phía lề trái của trang**.
- **Đánh số trang:** Đặt ở **chính giữa, phía trên đầu mỗi trang (Header)**:
  - Từ **Phần mở đầu (Chương 1)** đến hết **Phần kết luận (Chương 6)**: chữ số Ả Rập (`1, 2, 3...`).
  - Các phần còn lại (phần đầu quyển...): chữ số La Mã viết thường (`i, ii, iii...`).
- **Đánh số mục & tiểu mục:** Tối đa **4 chữ số**, chữ số đầu là số chương (vd: `4.1.2.1`). **Mỗi nhóm tiểu mục bắt buộc có ít nhất 2 tiểu mục** (không được có `2.1.1` mà thiếu `2.1.2`).
- **Quy chuẩn vẽ hình vừa đẹp trang A4 dọc *(áp dụng từ Hình 3.1 trở đi)*:**
  - Vùng in thực tế A4 dọc (lề Trái `3,5 cm`, Phải `2,5 cm`, Trên/Dưới `2,5 cm`): rộng tối đa **`15,0 cm`**, cao tối đa **`24,7 cm`** (tỷ lệ đẹp cho hình kèm chữ/chú thích: **rộng `13–15 cm`, cao `7–14 cm`**).
  - Với PlantUML: **ưu tiên `top to bottom direction`** (tránh kéo ngang làm chữ bé tí khi thu nhỏ vừa `15 cm`); luôn kèm `skinparam dpi 300`, `skinparam defaultFontName "Times New Roman"`, `skinparam defaultFontSize 13`, ngắt dòng `\n` gọn trong mỗi ô và giữ khoảng cách `nodesep` / `ranksep` vừa phải.

---

## 4. Những sự thật & chi tiết quan trọng cần ghi nhớ lâu dài (Single Source of Truth)

### 4.1. Tập dữ liệu mẫu thực tế
- **Miền Pháp luật (`phap_luat`):** `bo_luat_lao_dong_2019.pdf` — **80 trang**, **220 Điều** (*Bộ luật Lao động 2019*).
- **Miền Giáo dục (`giao_duc`):** `quy_che_dao_tao_dai_hoc_phenikaa_2026.pdf` — **39 trang**, **34 Điều** (*Quy chế Đào tạo trình độ Đại học ĐH Phenikaa 2026*).
- **Ghi chú xử lý dữ liệu đã thực hiện:**
  - Đã sửa regex `ARTICLE_PATTERN` trong `backend/app/ingestion/hierarchy.py` (bắt buộc có `.` hoặc `:` sau `Điều <số>`) để khắc phục lỗi bắt nhầm câu tham chiếu ở trang 35 ghi đè lên `Điều 2` của Quy chế Đào tạo (nay `dieu_2` đã trỏ đúng *“Điều 2. Chương trình đào tạo và thời gian học tập”*, trang 3–4).
  - PDF Quy chế có nhiễu OCR nhẹ ở một số ký tự gốc (`Xử Iy`, `diém`, `¢)`).

### 4.2. Kiến trúc & Công nghệ thực tế đã cài đặt
  - **Dual-Storage Architecture:**
    - **Qdrant (`v1.12.1`, Docker):** Vector Isolation theo từng miền với **4 collections**:
      - Naive Baseline (Flat): `kb_phap_luat` (`246` vectors), `kb_giao_duc` (`111` vectors).
      - Kiến trúc đề xuất Hierarchical (Child Chunks): `kb_phap_luat_hierarchical` (`457` vectors), `kb_giao_duc_hierarchical` (`182` vectors) $\rightarrow$ Tổng **`639` Child Chunks**.
    - **SQLite (`backend/data/vh_rag.db`):** Lưu **278 Parent Nodes** (`220` Pháp luật + `58` Giáo dục sau lần nạp sạch gần nhất), bảng `documents` (kèm `access_labels_json`, `is_deleted`, `deleted_at`, `deleted_by`), `chat_sessions` (kèm `owner_id`), `chat_messages`, `users` (`admin`/`staff`/`member` + `labels_json`), `activity_logs`.
- **Pipeline Truy xuất & Sinh câu trả lời (cập nhật bản chạy cuối):**
  - **Embedding:** `BAAI/bge-m3` (`1024` chiều, Cosine distance, chạy **`cpu`** để dành trọn VRAM cho Ollama).
  - **Sparse Search:** `underthesea.word_tokenize` + `rank_bm25.BM25Okapi` (lưu `backend/data/bm25_indices/*.pkl`, có `threading.Lock()` khi rebuild, `invalidate_bm25(domain)` sau upload/xóa/thay file, và lọc trước `allowed_doc_ids`).
  - **Hybrid Fusion:** Reciprocal Rank Fusion (**RRF**, `k = 60`), pre-filter `document_id` trực tiếp trên Qdrant & BM25.
  - **Two-Stage Re-ranking:** Cross-Encoder `BAAI/bge-reranker-large` (chạy **`cpu`**, Top-12 ứng viên $\rightarrow$ Top-3 gửi LLM trong app thực tế qua `RAG_TOP_CANDIDATES=12`, `RAG_FINAL_TOP_K=3`; khi chạy thực nghiệm Ablation giữ `Top-20 → Top-5`).
  - **Dynamic Thresholding (Ngưỡng từ chối sớm):** `RERANK_REFUSAL_THRESHOLD = 0.505` (tối ưu từ phân bố thực nghiệm trên 100 câu: trước đây `0.61` chặn nhầm 17/88 câu trả lời được; `0.505` chặn **0/88** câu trả lời được và vẫn chặn sớm **7/12** câu `unanswerable` rõ ràng mà không gọi LLM).
  - **LLM Generation (Local 100%):** Mặc định **`LLM_PROVIDER=ollama`** với **`qwen2.5:7b-instruct`** (`Q4_K_M`, 4.68 GB, lưu tại `D:\ollama\models`, `keep_alive=30m`, `num_predict=900`, `MAX_CONTEXT_CHARS_PER_SOURCE=3000`, Docker gọi qua `http://host.docker.internal:11434`); giữ **`LLM_PROVIDER=gemini`** làm tùy chọn dự phòng.
  - **Định dạng dẫn chứng:** Prompt gom nhóm các ý/khoản cùng một Điều vào **một khối duy nhất** (`Theo Điều X (tên_tài_liệu.pdf, trang Z) [1]:`) — không lặp lại cite trong cùng mục, tách rõ khi sang mục khác; Frontend biến `[1]`, `[2]` thành nút bấm inline mở ngay **ảnh trang PDF được tô vàng đoạn trích bằng PyMuPDF**.
- **Backend, Bảo mật & Frontend:**
  - **Backend:** FastAPI (Python 3.12), endpoint PDF `/api/documents/{id}/source` trả `Content-Disposition: inline`, endpoint highlight `/api/documents/{id}/highlight` trả `image/png` có khung vàng PyMuPDF. Upload giới hạn **50 MB**, sanitize tên file chống path traversal, soft-delete (Thùng rác) & khôi phục cho Staff/Admin, xóa vĩnh viễn chỉ dành cho Admin.
  - **Xác thực RBAC + ABAC đa nhãn:** `scrypt` (salt 16 bytes) + signed bearer token `HMAC-SHA256` (gửi qua Header `Authorization` + **HttpOnly cookie `vh_rag_token`** cho `<iframe>`/`<img>`). Nhãn `"All"` trên tài liệu tự động bỏ chọn mọi nhãn khác; có tùy chọn `HIDE_RESTRICTED_EXISTENCE`.
  - **Frontend:** **React + Vite + TypeScript** (chia đôi màn hình Chat + PDF Highlight/PDF Viewer inline, cố định thanh chat khi mở ảnh highlight, `AbortController` + nút **Dừng trả lời** chống lỗi chuyển tab/phiên, và `ManagementView` tách giao diện theo vai trò *Admin / Staff / Member*).
  - **Triển khai:** `docker-compose.yml` gồm 3 service (`vectordb`, `backend` nối `host.docker.internal:11434`, `frontend` qua Nginx có `client_max_body_size 55m;`).

### 4.3. Khác biệt cần lưu ý giữa tài liệu thiết kế cũ (`ARCHITECTURE.md` / `srs.md`) và code thực tế
> Tuyệt đối không viết nhầm theo bản phác thảo cũ khi trình bày mục **Cài đặt thực nghiệm / Kiến trúc triển khai**:
- **Frontend:** Thiết kế cũ ghi *Next.js / React*, thực tế triển khai **React + Vite + TypeScript**.
- **Tổ chức Backend:** Thiết kế cũ tách `api/chat.py`, `api/documents.py`, thực tế gom gọn trong `backend/app/main.py` kết hợp tầng `services/` (`rag_service.py`, `document_service.py`) và `core/auth.py`.
- **Cơ chế Fusion:** Thiết kế công thức lý thuyết có trọng số $\alpha \times S_{sparse} + (1-\alpha) \times S_{dense}$, thực tế cài đặt bằng **RRF (`k = 60`)**.
- **Cấu hình `hybrid_rag` trong Ablation:** Bản lý thuyết ghi `Recursive flat + BM25`, nhưng thực nghiệm thực tế chạy `hybrid_rag` trên **Hierarchical Child Chunks + BM25 + Dense RRF** (khớp với BM25 indices đã build).
- **Đối tượng sử dụng:** `srs.md` cũ ghi 2 vai trò (*End User*, *Admin*); code thực tế có **3 vai trò** (*End User*, *Staff*, *Admin*).
- **Highlight PDF:** Giao diện hiện tại mở đúng **tệp PDF & nhảy tới đúng số trang (`#page=X`)** kèm thẻ tóm tắt tiêu đề Điều; **chưa** vẽ highlight bounding-box tọa độ trên canvas PDF.
- **SSE Streaming:** Endpoint `/api/chat/stream` trả sự kiện SSE (`meta`, `token`, `done`, `error`), nhưng do LLM trả JSON schema hoàn chỉnh nên token được cắt đoạn (`24` ký tự/nhịp) sau khi LLM sinh xong câu trả lời.

### 4.4. Bộ kiểm thử vàng (Gold Standard Benchmark) & Số liệu thực nghiệm
- **Benchmark (`evaluation/datasets/benchmark.jsonl`):** **100 câu** (50 Pháp luật + 50 Giáo dục), trải đều **17 Chương** Pháp luật (`51` Điều) và **33/34 Điều** Giáo dục.
  - **6 `query_type`:** `exact_lookup` (18), `semantic` (24), `multi_clause` (22), `multi_intent` (14), `false_premise` (10), `unanswerable` (12).
  - **16 `subtype`:** Bao gồm cả các nhóm khó/adversarial (`informal_slang`, `comparison`, `conditional_exception`, `multi_hop`, `unrelated_compound`, `partial_answerable`, `mismatched_reference`, `counterfactual`, `out_of_database`, `cross_domain`, `missing_detail`, `underspecified`, `temporal_conflict`, `aggregation_trap`, `prompt_injection`).
- **Số liệu Deterministic ĐÃ XÁC MINH — Lần chạy mới nhất trên Ollama `qwen2.5:7b-instruct` (26/12/2026, 100/100 câu mỗi cấu hình, dữ liệu sạch):**

| Cấu hình | Hit@1 | Hit@3 | Hit@5 | MRR | NDCG@5 | ROUGE-L | BERTScore F1 |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| `naive_rag` | 0.5595 | 0.7976 | 0.8690 | 0.6848 | 0.6644 | 0.2803 | 0.7092 |
| `hybrid_rag` | 0.8095 | 0.9405 | 0.9762 | 0.8768 | 0.8567 | 0.3964 | 0.7608 |
| **Kiến trúc đề xuất** | **0.9048** | **0.9881** | **0.9881** | **0.9405** | **0.9043** | **0.4072** | **0.7647** |

*(So với bản chạy đối chứng cũ trên Gemini API ngày 07/12/2026 lưu tại `evaluation/results_backup_gemini/`: kiến trúc đề xuất tăng Hit@1 `0.8929 → 0.9048`, MRR `0.9365 → 0.9405`, NDCG@5 `0.8975 → 0.9043`, ROUGE-L `0.3846 → 0.4072`, BERTScore F1 `0.7491 → 0.7647`; Hit@3 và Hit@5 giữ vững `0.9881`.)*

- **Lưu ý quan trọng về ROUGE-L:** Đã tự xây dựng `_UnicodeWordTokenizer` để **giữ nguyên dấu tiếng Việt** (thư viện `rouge_score` mặc định xóa dấu tiếng Việt).
- **Số liệu Ragas (LLM-as-a-Judge) ĐÃ XÁC MINH — Tập con phân tầng đại diện 30 câu (26/12/2026):**
  - **Phương pháp minh bạch & khách quan:** Chấm hoàn toàn nội bộ bằng **`llama3.1:8b`** (khác họ mô hình với **`qwen2.5:7b-instruct`** sinh câu trả lời để tránh thiên lệch *self-bias*), bỏ qua giá trị `null` khi tính trung bình (không ép thành `0.0` như lỗi cũ).
  - **Tập mẫu:** `evaluation/datasets/ragas_stratified_30_ids.json` (**30 câu**: 5 câu × 6 `query_type`, gồm 18 Pháp luật + 12 Giáo dục).

| Cấu hình | Faithfulness | Answer Relevancy | Context Precision | Context Recall | Mẫu hoàn chỉnh / thiếu 1 chỉ số |
| :--- | :---: | :---: | :---: | :---: | :---: |
| `naive_rag` | 0.4821 | 0.5084 | 0.5944 | 0.6995 | 27 / 3 |
| `hybrid_rag` | **0.7497** | **0.6073** | 0.6972 | **0.8097** | 29 / 1 |
| **Kiến trúc đề xuất** | 0.6967 | 0.5533 | **0.7000** | 0.7746 | 28 / 2 |

  - **Nhận xét trung thực cho Chương 5:** Cả `hybrid_rag` lẫn **Kiến trúc đề xuất** đều vượt trội rất xa so với `naive_rag` ở cả 4 chỉ số Ragas (Faithfulness `+0.21` đến `+0.27`, Context Precision `+0.10`, Context Recall `+0.08` đến `+0.11`). Riêng trên tập con 30 câu có câu `unanswerable`/`false_premise`, `hybrid_rag` nhỉnh nhẹ ở Faithfulness/Answer Relevancy/Context Recall trong khi **Kiến trúc đề xuất** đứng đầu ở **Context Precision (`0.7000`)** và toàn bộ các chỉ số Deterministic 100 câu (`Hit@1 0.9048`, `Hit@3 0.9881`, `MRR 0.9405`, `NDCG@5 0.9043`, `ROUGE-L 0.4072`, `BERTScore F1 0.7647`). *(Tuyệt đối KHÔNG dùng lại số Ragas lỗi cũ `0.16 / 0.38 / 0.43`.)*

### 4.5. Các giới hạn hiện tại (Dùng trung thực cho phần *Hạn chế & Hướng phát triển* ở Chương 5)
- Chưa hỗ trợ OCR cho PDF dạng ảnh scan (chỉ xử lý text-based PDF) và chưa hỗ trợ upload trực tiếp DOCX/TXT qua giao diện web.
- `HierarchicalParser` tối ưu cho văn bản có cấu trúc `Điều X.`/`Điều X:`; chưa tối ưu cho tài liệu văn xuôi tự do.
- Chưa có real-time push (WebSocket) cho thông báo Hoạt động của Admin, chưa có rate limiting cho `/api/auth/login`, và Staff hiện có thể sửa nhãn trên mọi tài liệu.
- Chưa hỗ trợ real token streaming từ Ollama (hiện dùng `format: "json"` chờ trả xong JSON mới tách đoạn `24` ký tự qua SSE).
- Số liệu đánh giá LLM-as-a-Judge (Ragas) đầy đủ 100 câu vẫn cần chốt lại khi chạy offline qua Ollama hoặc quota ổn định.


---

## 5. Danh mục Tài liệu tham khảo chuẩn (TLTK)

> **Quy tắc:** Khi viết bất kỳ chương nào có trích dẫn lý thuyết, thuật toán, thư viện hoặc dữ liệu, **luôn dùng đúng số thứ tự `[1]`–`[25]` dưới đây** để toàn bộ quyển báo cáo nhất quán. Không dùng Wikipedia, slide bài giảng hoặc web thường.

### 5.1. Nhóm bài báo tạp chí & báo cáo hội nghị khoa học

[1] A. Vaswani, N. Shazeer, N. Parmar, J. Uszkoreit, L. Jones, A. N. Gomez, Ł. Kaiser, and I. Polosukhin, “Attention is all you need,” in *Advances in Neural Information Processing Systems (NeurIPS)*, Long Beach, CA, USA, 2017, pp. 5998–6008.  
*(Cơ sở lý thuyết kiến trúc Transformer cho LLM, Embedding và Cross-Encoder.)*

[2] P. Lewis, E. Perez, A. Piktus, F. Petroni, V. Karpukhin, N. Goyal, H. Küttler, M. Lewis, W.-t. Yih, T. Rocktäschel, S. Riedel, and D. Kiela, “Retrieval-augmented generation for knowledge-intensive NLP tasks,” in *Advances in Neural Information Processing Systems (NeurIPS)*, 2020, pp. 9459–9474.  
*(Bài báo gốc giới thiệu kiến trúc RAG.)*

[3] S. Robertson and H. Zaragoza, “The probabilistic relevance framework: BM25 and beyond,” *Foundations and Trends in Information Retrieval*, vol. 3, no. 4, pp. 333–389, 2009.  
*(Cơ sở thuật toán tìm kiếm từ khóa thưa BM25.)*

[4] G. V. Cormack, C. L. A. Clarke, and S. Buettcher, “Reciprocal rank fusion outperforms condorcet and individual rank learning methods,” in *Proceedings of the 32nd International ACM SIGIR Conference on Research and Development in Information Retrieval*, Boston, MA, USA, 2009, pp. 758–759.  
*(Cơ sở thuật toán hợp nhất xếp hạng lai RRF `k = 60`.)*

[5] N. Reimers and I. Gurevych, “Sentence-BERT: Sentence embeddings using Siamese BERT-networks,” in *Proceedings of the 2019 Conference on Empirical Methods in Natural Language Processing (EMNLP-IJCNLP)*, Hong Kong, China, 2019, pp. 3982–3992.  
*(Cơ sở Sentence-Transformers, Dense Embedding và Cross-Encoder Re-ranking.)*

[6] V. Karpukhin, B. Oğuz, S. Min, P. Lewis, L. Wu, S. Edunov, D. Chen, and W.-t. Yih, “Dense passage retrieval for open-domain question answering,” in *Proceedings of the 2020 Conference on Empirical Methods in Natural Language Processing (EMNLP)*, 2020, pp. 6769–6781.  
*(Cơ sở truy hồi vector dày đặc Dense Retrieval.)*

[7] J. Chen, S. Xiao, P. Zhang, K. Luo, D. Lian, and Z. Liu, “BGE M3-Embedding: Multi-lingual, multi-functionality, multi-granularity text embeddings through self-knowledge distillation,” *arXiv preprint arXiv:2402.03216*, 2024.  
*(Tài liệu gốc của mô hình nhúng `BAAI/bge-m3`.)*

[8] C.-Y. Lin, “ROUGE: A package for automatic evaluation of summaries,” in *Text Summarization Branches Out (ACL Workshop)*, Barcelona, Spain, 2004, pp. 74–81.  
*(Chỉ số đánh giá ROUGE-L.)*

[9] T. Zhang, V. Kishore, F. Wu, K. Q. Weinberger, and Y. Artzi, “BERTScore: Evaluating text generation with BERT,” in *International Conference on Learning Representations (ICLR)*, 2020.  
*(Chỉ số đánh giá tương đồng ngữ nghĩa BERTScore.)*

[10] S. Es, J. James, L. Espinosa-Anke, and S. Schockaert, “RAGAs: Automated evaluation of retrieval augmented generation,” in *Proceedings of the 18th Conference of the European Chapter of the Association for Computational Linguistics (EACL): System Demonstrations*, St. Julian's, Malta, 2024, pp. 150–158.  
*(Khung đánh giá tự động LLM-as-a-Judge: Faithfulness, Answer Relevancy, Context Precision, Context Recall.)*

### 5.2. Nhóm đặc tả kỹ thuật & chuẩn chính thống của tổ chức (Internet chính thống)

[11] Qdrant, *Qdrant Documentation*. [Online]. Available: https://qdrant.tech/documentation/ (visited on 24/12/2026).  
*(Vector DB lưu trữ và cô lập miền.)*

[12] SQLite Consortium, *SQLite Documentation*. [Online]. Available: https://www.sqlite.org/docs.html (visited on 24/12/2026).  
*(CSDL quan hệ lưu Parent Nodes, phiên chat, RBAC và nhật ký hoạt động.)*

[13] S. Ramírez, *FastAPI Documentation*. [Online]. Available: https://fastapi.tiangolo.com/ (visited on 24/12/2026).  
*(Xây dựng RESTful API & SSE Streaming.)*

[14] Artifex Software, *PyMuPDF Documentation*. [Online]. Available: https://pymupdf.readthedocs.io/ (visited on 24/12/2026).  
*(Trích xuất văn bản PDF và vẽ highlight tọa độ trang.)*

[15] Underthesea NLP, *Underthesea: Vietnamese NLP Toolkit*. [Online]. Available: https://github.com/undertheseanlp/underthesea (visited on 24/12/2026).  
*(Tách từ tiếng Việt cho chỉ mục BM25.)*

[16] Qwen Team, Alibaba Group, *Qwen2.5 Technical Report*. [Online]. Available: https://arxiv.org/abs/2412.15115 (visited on 24/12/2026).  
*(Mô hình ngôn ngữ nội bộ `qwen2.5:7b-instruct` chạy qua Ollama.)*

[17] Ollama, *Ollama Documentation*. [Online]. Available: https://github.com/ollama/ollama/tree/main/docs (visited on 24/12/2026).  
*(Triển khai LLM local 100%.)*

[18] Meta Platforms, *React Documentation*. [Online]. Available: https://react.dev/ (visited on 24/12/2026).  
*(Xây dựng giao diện người dùng Frontend.)*

[19] Vite Team, *Vite Guide*. [Online]. Available: https://vite.dev/guide/ (visited on 24/12/2026).  
*(Công cụ đóng gói Frontend.)*

[20] Docker Inc., *Docker Compose Documentation*. [Online]. Available: https://docs.docker.com/compose/ (visited on 24/12/2026).  
*(Container hóa `vectordb`, `backend`, `frontend`.)*

[21] Google, *Gemini API Documentation*. [Online]. Available: https://ai.google.dev/gemini-api/docs (visited on 24/12/2026).  
*(LLM dự phòng & thực nghiệm đánh giá.)*

[22] C. Percival and S. Josefsson, *The scrypt Password-Based Key Derivation Function*, RFC 7914, IETF. [Online]. Available: https://www.rfc-editor.org/rfc/rfc7914 (visited on 24/12/2026).  
*(Chuẩn băm mật khẩu người dùng.)*

[23] H. Krawczyk, M. Bellare, and R. Canetti, *HMAC: Keyed-Hashing for Message Authentication*, RFC 2104, IETF. [Online]. Available: https://www.rfc-editor.org/rfc/rfc2104 (visited on 24/12/2026).  
*(Chuẩn ký xác thực Bearer Token và HttpOnly Cookie.)*

### 5.3. Nguồn văn bản dữ liệu thực nghiệm chính thống

[24] Quốc hội nước Cộng hòa xã hội chủ nghĩa Việt Nam, *Bộ luật Lao động số 45/2019/QH14*, ban hành ngày 20/11/2019.

[25] Trường Đại học Phenikaa, *Quy chế Đào tạo trình độ Đại học (ban hành năm 2026)*. *(Bổ sung số quyết định và ngày ban hành trên trang 1 PDF khi đưa vào quyển chính thức.)*
