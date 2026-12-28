# HƯỚNG DẪN CÀI ĐẶT VÀ SỬ DỤNG ỨNG DỤNG

**Tên đề tài:** Xây dựng ứng dụng Chatbot hỏi đáp tài liệu sử dụng công nghệ RAG

Tài liệu này hướng dẫn cách tải về, cài đặt và chạy ứng dụng trên máy tính cá nhân (**Windows**, có thể áp dụng tương tự trên Linux/macOS) bằng **Docker Compose** và **Ollama** (chạy mô hình ngôn ngữ lớn 100% nội bộ, không bắt buộc API key đám mây).

---

## 1. Yêu cầu hệ thống

- **Phần mềm cần cài sẵn:**
  - [Docker Desktop](https://www.docker.com/products/docker-desktop/) *(bật sẵn, sử dụng backend WSL2 trên Windows)*
  - [Ollama](https://ollama.com/download) *(chạy trực tiếp trên máy chủ Windows/macOS/Linux)*
  - `Git` *(tùy chọn, dùng khi clone mã nguồn)*
- **Phần cứng khuyến nghị:**
  - RAM tối thiểu **16 GB** *(khuyến nghị 32 GB)*
  - GPU NVIDIA **≥ 8 GB VRAM** *(nếu không có GPU vẫn chạy được nhưng thời gian trả lời chậm hơn)*
  - Ổ cứng trống tối thiểu **20 GB** *(chứa Docker image, cache mô hình `bge-m3` / `bge-reranker-large` và mô hình Ollama)*

---

## 2. Tải mã nguồn và tạo file cấu hình `.env`

Mở **PowerShell** tại thư mục muốn lưu dự án:

```powershell
git clone <LINK_GITHUB_CUA_DU_AN>
cd do_an_tot_nghiep
copy backend\.env.example backend\.env
```

Mở file `backend\.env` và kiểm tra các dòng chính:

```env
LLM_PROVIDER=ollama
OLLAMA_BASE_URL=http://localhost:11434
OLLAMA_MODEL=qwen2.5:7b-instruct
EMBEDDING_DEVICE=cpu
RERANKER_DEVICE=cpu
AUTH_SECRET_KEY=thay_bang_chuoi_bi_mat_dai_ngau_nhien_cua_ban
```

> **Lưu ý bảo mật:**
> - **Không gửi/chia sẻ file `backend\.env` thật** (có thể chứa API key cá nhân và `AUTH_SECRET_KEY`).
> - Nếu chỉ chạy bằng **Ollama nội bộ**, để trống `GEMINI_API_KEY=` hoàn toàn bình thường.
> - Nếu muốn dùng dự phòng bằng Gemini API, đổi `LLM_PROVIDER=gemini` và điền `GEMINI_API_KEY=<key>`.

---

## 3. Cài đặt mô hình Ollama nội bộ

*(Tùy chọn — khuyên dùng nếu ổ `C:` ít dung lượng)* Đổi thư mục lưu mô hình Ollama sang ổ `D:`:

```powershell
[Environment]::SetEnvironmentVariable("OLLAMA_MODELS", "D:\ollama\models", "User")
$env:OLLAMA_MODELS = "D:\ollama\models"
```

Tải mô hình sinh câu trả lời mặc định (~`4,7 GB`):

```powershell
ollama pull qwen2.5:7b-instruct
```

*(Tùy chọn)* Nếu muốn chạy lại phần đánh giá tự động **RAGAs** độc lập:

```powershell
ollama pull llama3.1:8b
```

Đảm bảo Ollama đang chạy (nếu chưa thấy biểu tượng Ollama dưới khay hệ thống, chạy `ollama serve` trong một cửa sổ PowerShell riêng).

---

## 4. Khởi động ứng dụng bằng Docker Compose

1. Mở **Docker Desktop** và chờ trạng thái hoạt động ổn định.
2. Tại thư mục gốc `do_an_tot_nghiep`, chạy:

```powershell
docker compose up -d --build
```

*(Lần build đầu tiên sẽ tải thư viện và lưu cache mô hình `BAAI/bge-m3` & `BAAI/bge-reranker-large` vào Docker volume `hf_cache`; các lần build lại sau sẽ không phải tải lại.)*

Kiểm tra cả 3 container đều đang `Up`:

```powershell
docker ps
```

Bạn sẽ thấy 3 dịch vụ:
- `vh_rag_qdrant` — cổng `6333` / `6334`
- `ai_document_chatbot_backend` — cổng `8000`
- `ai_document_chatbot_frontend` — cổng `5173`

---

## 5. Nạp dữ liệu mẫu (nếu là bản clone mới chưa có dữ liệu)

Nếu vào giao diện chưa thấy 2 tài liệu mẫu (*Bộ luật Lao động 2019* và *Quy chế Đào tạo ĐH Phenikaa 2026*), chạy:

```powershell
docker exec -it ai_document_chatbot_backend python backend/scripts/ingest_hierarchical.py --reset
docker exec -it ai_document_chatbot_backend python backend/scripts/build_bm25_indices.py
docker compose restart backend
```

*(Nếu muốn chạy lại bộ thực nghiệm Ablation cần thêm collection `flat`: chạy thêm `python backend/scripts/ingest_naive.py --reset`.)*

---

## 6. Truy cập và tài khoản demo mặc định

- **Giao diện Web:** `http://localhost:5173`
- **Tài liệu API (Swagger):** `http://localhost:8000/docs`
- **Qdrant Dashboard:** `http://localhost:6333/dashboard`

Hệ thống tự động khởi tạo **4 tài khoản demo** khi chạy lần đầu:

| Tài khoản | Mật khẩu | Vai trò | Quyền & giao diện mặc định |
| :--- | :--- | :--- | :--- |
| `admin` | `Admin@123456` | `admin` | Tab **Hoạt động**; toàn quyền tài liệu, `staff`, `member`, xóa vĩnh viễn |
| `staff` | `123456` | `staff` | Tab **Tài liệu theo chủ đề**; thêm/sửa nhãn/xóa mềm/khôi phục PDF, quản lý `member` |
| `member1` | `123456` | `member` | **Hỏi đáp**; nhãn `HR` (xem được tài liệu nhãn `All` và `HR`) |
| `member2` | `123456` | `member` | **Hỏi đáp**; không có nhãn (chỉ xem được tài liệu nhãn `All`) |

Người dùng chưa đăng nhập sẽ sử dụng với quyền **Khách (`guest`)** — chỉ tra cứu được các tài liệu công khai gắn nhãn `All`.

---

## 7. Khởi động lại, tắt ứng dụng và xử lý lỗi thường gặp

- **Khởi động lại các lần sau:** bật Ollama + Docker Desktop rồi chạy `docker compose up -d` *(không cần `--build` nếu không sửa code)*.
- **Tắt ứng dụng:** `docker compose down` *(giữ nguyên dữ liệu Qdrant, SQLite và cache mô hình `hf_cache`)*.
- **Lỗi `Connection refused` tới `localhost:11434`:** Ollama trên máy chủ chưa bật → chạy `ollama serve` và kiểm tra `ollama list` có `qwen2.5:7b-instruct`.
- **Lỗi upload PDF dung lượng lớn:** hệ thống giới hạn tối đa **50 MB/tệp PDF** (chỉ hỗ trợ PDF có lớp văn bản, chưa hỗ trợ OCR ảnh scan).
- **Trả lời lâu ở câu hỏi đầu tiên:** bình thường do Ollama nạp mô hình vào VRAM lần đầu (những câu sau sẽ nhanh hơn nhờ `OLLAMA_KEEP_ALIVE=30m`).
