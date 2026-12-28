# RAG System Architecture

**“Xây dựng hệ thống AI Chatbot hỏi đáp tài liệu sử dụng công nghệ RAG”** là đề tài kiến trúc chatbot hỏi đáp tài liệu tiếng Việt đa miền, tập trung ban đầu vào hai miền **Pháp luật** và **Giáo dục**. Tài liệu này là cơ sở kỹ thuật để triển khai mã nguồn và là nội dung nền cho Chương 3 của luận văn.

## Mục lục

- [RAG System Architecture](#rag-system-architecture)
  - [Mục lục](#mục-lục)
  - [1. Tổng quan kiến trúc hệ thống](#1-tổng-quan-kiến-trúc-hệ-thống)
    - [1.1. Mục tiêu kiến trúc](#11-mục-tiêu-kiến-trúc)
    - [1.2. Sơ đồ kiến trúc tổng thể 4 tầng](#12-sơ-đồ-kiến-trúc-tổng-thể-4-tầng)
    - [1.3. Năm nguyên tắc thiết kế cốt lõi](#13-năm-nguyên-tắc-thiết-kế-cốt-lõi)
  - [2. Thiết kế chi tiết 5 phân hệ cốt lõi](#2-thiết-kế-chi-tiết-5-phân-hệ-cốt-lõi)
    - [2.1. Ingestion và phân đoạn phân cấp (Hierarchical Parser)](#21-ingestion-và-phân-đoạn-phân-cấp-hierarchical-parser)
      - [Chiến lược Small-to-Big (Parent-Child)](#chiến-lược-small-to-big-parent-child)
    - [2.2. Lưu trữ dữ liệu và cô lập vector (Dual-Storage Architecture)](#22-lưu-trữ-dữ-liệu-và-cô-lập-vector-dual-storage-architecture)
      - [Quyết định kiến trúc lựa chọn Vector Database (ADR - Architectural Decision Record)](#quyết-định-kiến-trúc-lựa-chọn-vector-database-adr---architectural-decision-record)
      - [Cấu hình phân lập miền (Vector Isolation) trong Qdrant](#cấu-hình-phân-lập-miền-vector-isolation-trong-qdrant)
    - [2.3. Tìm kiếm lai thích ứng (Adaptive Hybrid Search)](#23-tìm-kiếm-lai-thích-ứng-adaptive-hybrid-search)
    - [2.4. Tái xếp hạng và lọc nhiễu động (Re-ranking \& Dynamic Thresholding)](#24-tái-xếp-hạng-và-lọc-nhiễu-động-re-ranking--dynamic-thresholding)
    - [2.5. Sinh ngôn ngữ và kháng ảo giác (Generation \& Citation Engine)](#25-sinh-ngôn-ngữ-và-kháng-ảo-giác-generation--citation-engine)
  - [3. Sơ đồ tuần tự luồng dữ liệu](#3-sơ-đồ-tuần-tự-luồng-dữ-liệu)
    - [3.1. Luồng ingestion và lập chỉ mục tài liệu](#31-luồng-ingestion-và-lập-chỉ-mục-tài-liệu)
    - [3.2. Luồng hỏi đáp thời gian thực](#32-luồng-hỏi-đáp-thời-gian-thực)
    - [3.3. Luồng kiểm chứng nguồn trên PDF](#33-luồng-kiểm-chứng-nguồn-trên-pdf)
  - [4. Thiết kế cơ sở dữ liệu và Data Contracts](#4-thiết-kế-cơ-sở-dữ-liệu-và-data-contracts)
    - [4.1. Vector DB payload schema](#41-vector-db-payload-schema)
    - [4.2. Cơ sở dữ liệu quan hệ và ERD rút gọn](#42-cơ-sở-dữ-liệu-quan-hệ-và-erd-rút-gọn)
    - [4.3. API Data Contract: `/api/chat/stream`](#43-api-data-contract-apichatstream)
    - [4.4. API Data Contract: `/api/documents/upload`](#44-api-data-contract-apidocumentsupload)
  - [5. Phân hệ đánh giá thực nghiệm](#5-phân-hệ-đánh-giá-thực-nghiệm)
    - [5.1. Cấu trúc module](#51-cấu-trúc-module)
    - [5.2. Bộ chỉ số](#52-bộ-chỉ-số)
    - [5.3. Ma trận Ablation Study](#53-ma-trận-ablation-study)
  - [6. Kiến trúc triển khai và cấu trúc mã nguồn](#6-kiến-trúc-triển-khai-và-cấu-trúc-mã-nguồn)
    - [6.1. Container hóa](#61-container-hóa)
    - [6.2. Cấu trúc cây mã nguồn chuẩn hóa](#62-cấu-trúc-cây-mã-nguồn-chuẩn-hóa)
    - [6.3. Quy ước vận hành và mở rộng](#63-quy-ước-vận-hành-và-mở-rộng)

## 1. Tổng quan kiến trúc hệ thống

### 1.1. Mục tiêu kiến trúc

Hệ thống AI Chatbot hỏi đáp tài liệu sử dụng công nghệ RAG kết hợp **Hierarchical Chunking**, **Hybrid Search**, **Re-ranking** và **Grounded Generation**. Luồng xử lý được tách thành các tầng độc lập để có thể thay thế mô hình, vector database hoặc giao diện mà không làm thay đổi toàn bộ hệ thống.

Kiến trúc hỗ trợ hai luồng chính:

- **Document-to-Index:** Admin tải tài liệu, hệ thống phân tích cấu trúc, tạo chunk con/cha, embedding và chỉ mục sparse/dense.
- **Query-to-Answer:** Người dùng chọn miền, gửi câu hỏi, hệ thống định tuyến ý định, truy hồi lai, tái xếp hạng, kiểm tra ngưỡng an toàn và sinh câu trả lời streaming kèm nguồn.

### 1.2. Sơ đồ kiến trúc tổng thể 4 tầng

```mermaid
flowchart TD
    subgraph L1["Tầng 1 - Presentation Layer"]
        WEB[Next.js / React Web App]
        CHAT[Chat Interface]
        VIEWER[Split-screen PDF Viewer<br/>Page + Text Highlight]
        WEB --- CHAT
        WEB --- VIEWER
    end

    subgraph L2["Tầng 2 - Service Orchestration"]
        API[FastAPI Async API Gateway]
        SSE[SSE Streaming]
        SESSION[Session Manager]
        ROUTER[Query Intent Router]
        API --- SSE
        API --- SESSION
        API --- ROUTER
    end

    subgraph L3["Tầng 3 - Core RAG Engine"]
        ING[Hierarchical Ingestion]
        HYBRID[Adaptive Hybrid Search]
        RERANK[Re-ranking + Dynamic Threshold]
        GUARD[Prompt Grounding + Guardrail]
        CITE[Citation Engine]
        ING --> HYBRID
        HYBRID --> RERANK
        RERANK --> GUARD
        GUARD --> CITE
    end

    subgraph L4["Tầng 4 - Data and AI Infrastructure"]
        QDRANT[(Qdrant Vector DB)]
        SQL[(SQLite / PostgreSQL)]
        EMB[BGE-M3 Embedding]
        CE[Cross-Encoder<br/>bge-reranker-large]
        LLM[Large Language Model]
    end

    WEB <--> API
    ROUTER --> HYBRID
    API --> ING
    HYBRID <--> QDRANT
    ING --> QDRANT
    ING --> SQL
    HYBRID --> EMB
    RERANK --> CE
    GUARD --> LLM
    CITE --> SQL
    CITE --> SSE
```

### 1.3. Năm nguyên tắc thiết kế cốt lõi

1. **Phân tách độc lập và module hóa cao (Loose Coupling & High Cohesion):** mỗi phân hệ có trách nhiệm rõ ràng và giao tiếp qua interface/schema ổn định.
2. **Phân vùng và cô lập dữ liệu vector (Vector Isolation):** mỗi miền sử dụng collection Qdrant riêng, ngăn truy hồi nhầm miền và hỗ trợ đánh giá độc lập.
3. **Kiến trúc đa miền cắm-rút (Pluggable Multi-Domain Architecture):** domain mới được thêm bằng cấu hình, metadata và collection mà không sửa lõi truy hồi.
4. **Kháng ảo giác từ trong thiết kế (Anti-Hallucination by Design):** chỉ sinh khi context đạt ngưỡng an toàn; nếu không đủ bằng chứng thì từ chối có kiểm soát.
5. **Khả năng truy vết và tái lập thực nghiệm (Traceability & Reproducibility):** lưu version dữ liệu, cấu hình truy hồi, nguồn, điểm số và thời gian xử lý cho mỗi truy vấn.

## 2. Thiết kế chi tiết 5 phân hệ cốt lõi

### 2.1. Ingestion và phân đoạn phân cấp (Hierarchical Parser)

Phân hệ tiếp nhận PDF/Word, trích xuất nội dung theo trang và khôi phục cấu trúc cây tiếng Việt theo quan hệ:

`Tài liệu -> Chương -> Mục -> Điều -> Khoản -> Điểm -> Đoạn văn`

Mỗi node cấu trúc có `node_id`, `parent_id`, loại node, vị trí trang, nội dung và quan hệ với các node con. Parser phải giữ metadata bố cục khi có thể để phục vụ trích dẫn và highlight.

#### Chiến lược Small-to-Big (Parent-Child)

- **Child Chunk:** khoảng 200 tokens, chứa đơn vị nội dung nhỏ và có độ nhạy cao cho truy hồi.
- **Parent Context:** khoảng 1.000-1.500 tokens, được liên kết với child bằng `parent_id`, cung cấp đầy đủ bối cảnh cho LLM.
- **Indexing:** chỉ vectorize child chunk để giảm nhiễu; khi child được chọn, hệ thống nạp parent context và metadata liên quan.
- **Tái lập:** lưu tokenizer, kích thước chunk, overlap, phiên bản parser và thời gian ingestion.

### 2.2. Lưu trữ dữ liệu và cô lập vector (Dual-Storage Architecture)

Hệ thống AI Chatbot hỏi đáp tài liệu sử dụng **Chiến lược Lưu trữ Kép (Dual-Storage Strategy)** để tối ưu hóa hiệu năng truy hồi và bảo đảm tính toàn vẹn dữ liệu:

1. **Vector Search Engine (Qdrant)**: Chuyên trách lưu trữ Dense vectors (`multilingual-e5-large` / `bge-m3`), Sparse vectors (BM25 token weights) và phụ trách tìm kiếm lai (Hybrid Search) tích hợp RRF ở cấp độ engine.
2. **Relational / State Database (SQLite / PostgreSQL)**: Quản lý phiên hội thoại (`conversations`, `messages`), metadata cây phân cấp tài liệu (Parent-Child mapping), nhật ký truy vấn và điểm số đánh giá thực nghiệm RAG Triad.

#### Quyết định kiến trúc lựa chọn Vector Database (ADR - Architectural Decision Record)

Sau khi đánh giá đa chiều các giải pháp Vector Database phổ biến, hệ thống quyết định chọn **Qdrant** dựa trên các luận điểm kỹ thuật:
- **So với ChromaDB**: Qdrant hỗ trợ native Hybrid Search (Dense + Sparse) và Reciprocal Rank Fusion trực tiếp trong core Rust; cơ chế pre-filtering payload xử lý nhanh và an toàn hơn hẳn kiến trúc file-based SQLite của ChromaDB khi có nhiều request đồng thời. Ngoài ra, Qdrant cung cấp sẵn Web Dashboard phục vụ trực quan hóa dữ liệu cho luận văn.
- **So với Milvus**: Milvus yêu cầu cụm hạ tầng phức tạp (`etcd`, `MinIO`, `Pulsar`), tiêu tốn 4GB - 8GB RAM, không phù hợp cho môi trường máy cá nhân và máy demo bảo vệ. Qdrant chỉ ngốn 100 - 300MB RAM, khởi động trong vài giây.
- **So với Pinecone**: Pinecone là SaaS Cloud đóng, tiềm ẩn rủi ro mất mạng hoặc trễ mạng khi bảo vệ đồ án trước hội đồng; vi phạm nguyên tắc bảo mật và tự chủ dữ liệu On-premise (NFR-03, NFR-05). Qdrant hoàn toàn open-source và tự lưu trữ (self-hosted).
- **So với pgvector**: pgvector cồng kềnh khi thiết lập hybrid fusion với full-text search, tốc độ index HNSW và throughput kém hơn Rust engine chuyên biệt của Qdrant.

#### Cấu hình phân lập miền (Vector Isolation) trong Qdrant

Qdrant sử dụng collection riêng biệt cho từng miền tri thức để ngăn chặn hoàn toàn rò rỉ ngữ cảnh chéo (Cross-domain context contamination):

| Domain    | Qdrant collection | Mục đích                                 |
| --------- | ----------------- | ---------------------------------------- |
| Pháp luật | `kb_phap_luat`    | Child vectors và payload nguồn pháp luật |
| Giáo dục  | `kb_giao_duc`     | Child vectors và payload nguồn giáo dục  |

Chỉ mục BM25 dùng text đã tách từ tiếng Việt bằng `underthesea` hoặc `pyvi`. Sparse index phải lưu cùng `chunk_id`, `document_id` và `domain` để kết quả sparse có thể hợp nhất với dense result.

### 2.3. Tìm kiếm lai thích ứng (Adaptive Hybrid Search)

Với một query hợp lệ, hệ thống lấy điểm sparse và dense về cùng miền giá trị trước khi kết hợp:

$$S_{hybrid} = \alpha \times S_{sparse} + (1 - \alpha) \times S_{dense}$$

Trong đó:

- $S_{sparse}$ là điểm BM25 sau chuẩn hóa.
- $S_{dense}$ là độ tương đồng vector sau chuẩn hóa.
- $\alpha \in [0,1]$ là trọng số được Query Intent Router quyết định.

Query Intent Router tăng $\alpha$ khi câu hỏi chứa số hiệu văn bản, điều khoản, mã quy định hoặc cụm từ cần tra cứu chính xác. Router tăng $1-\alpha$ khi câu hỏi mang tính giải thích, so sánh hoặc suy luận ngữ nghĩa. Kết quả hai nhánh được hợp nhất theo `chunk_id`, loại trùng và giữ lại điểm thành phần để quan sát.

### 2.4. Tái xếp hạng và lọc nhiễu động (Re-ranking & Dynamic Thresholding)

Cross-Encoder `bge-reranker-large` nhận cặp `(query, candidate_chunk)` và tạo điểm liên quan. Chỉ các ứng viên đã qua lọc domain mới được đưa vào Re-ranker.

Cơ chế Dynamic Cut-off sử dụng điểm tuyệt đối và khoảng cách giữa các điểm liền kề:

- Loại ứng viên dưới ngưỡng an toàn tối thiểu.
- Dừng tại khoảng cách điểm lớn bất thường (score gap), tránh đưa các đoạn rác vào context.
- Giới hạn số chunk cuối cùng theo context window của LLM.
- Ghi lại `retrieval_top_k`, `rerank_top_k`, `threshold` và `score_gap` để tái lập.

### 2.5. Sinh ngôn ngữ và kháng ảo giác (Generation & Citation Engine)

Generation Engine dùng Prompt Grounding nghiêm ngặt theo hướng Extractive QA:

- Chỉ sử dụng các context đã được chọn và đánh dấu nguồn.
- Yêu cầu câu trả lời phân biệt nội dung trích xuất với phần diễn giải.
- Mỗi khẳng định quan trọng phải liên kết được với citation metadata.
- Với chế độ Tra cứu chính xác, ưu tiên nguyên văn và số điều/khoản; với Tóm tắt quy chế hoặc Hướng dẫn thủ tục, có thể diễn giải nhưng không được vượt quá bằng chứng.

Nếu không có chunk đạt ngưỡng an toàn, hệ thống fallback về câu trả lời từ chối có kiểm soát: **chưa tìm thấy thông tin đủ tin cậy trong kho tài liệu**. Không gọi LLM để suy đoán ngoài context.

Citation metadata tối thiểu gồm: `document_id`, tên file, phiên bản, miền, số trang, số chương/điều/khoản, `chunk_id`, `parent_id`, text span và tọa độ bounding box nếu PDF parser cung cấp.

## 3. Sơ đồ tuần tự luồng dữ liệu

### 3.1. Luồng ingestion và lập chỉ mục tài liệu

```mermaid
sequenceDiagram
    actor Admin
    participant API as FastAPI API
    participant Parser as Hierarchical Parser
    participant Chunker as Parent-Child Chunker
    participant Embed as BGE-M3 Embedding
    participant Index as BM25 Index
    participant Vector as Qdrant Vector DB
    participant SQL as SQLite/PostgreSQL

    Admin->>API: Upload file + domain + metadata
    API->>API: Validate auth, type, size, checksum
    API-->>Admin: Return document_id, status=queued
    API->>Parser: Parse pages and structural nodes
    Parser->>Chunker: Build parent-child chunks
    Chunker->>Embed: Vectorize child chunks
    Embed-->>Chunker: Dense vectors
    Chunker->>Index: Tokenize and index child text
    Chunker->>Vector: Upsert vectors + payload
    Chunker->>SQL: Save document, nodes, job status
    Vector-->>API: Index confirmation
    API-->>Admin: status=ready or failed + log
```

### 3.2. Luồng hỏi đáp thời gian thực

```mermaid
sequenceDiagram
    actor User
    participant API as FastAPI SSE API
    participant Router as Query Intent Router
    participant Search as Adaptive Hybrid Search
    participant Rerank as Cross-Encoder Re-ranker
    participant Guard as Prompt Guardrail
    participant LLM as LLM
    participant Cite as Citation Engine

    User->>API: POST /api/chat/stream
    API->>Router: Validate session, domain, mode, query
    Router->>Search: Query + selected collection + alpha
    Search->>Search: BM25 + Dense retrieval and fusion
    Search->>Rerank: Candidate chunks
    Rerank->>Rerank: Score gap and dynamic threshold
    Rerank-->>Guard: Safe parent contexts
    alt Context meets safety threshold
        Guard->>LLM: Grounded prompt + citations
        LLM-->>API: Token stream
        API-->>User: SSE token events
        Guard->>Cite: Build source references
        Cite-->>API: Page, clause, text span, coordinates
        API-->>User: SSE citation and done events
    else No safe context
        Guard-->>API: Refusal response
        API-->>User: SSE grounded refusal
    end
```

### 3.3. Luồng kiểm chứng nguồn trên PDF

```mermaid
sequenceDiagram
    actor User
    participant Viewer as PDF Viewer
    participant API as FastAPI API
    participant Cite as Citation Service
    participant Store as Document Storage

    User->>Viewer: Click citation
    Viewer->>API: GET /api/documents/{id}/source/{chunk_id}
    API->>Cite: Resolve page, clause and text span
    Cite->>Store: Get document and source metadata
    Store-->>Cite: PDF location + text coordinates
    Cite-->>API: Signed URL, page, span, bounding boxes
    API-->>Viewer: Source location payload
    Viewer->>Viewer: Open page and highlight text span
    Viewer-->>User: Display original evidence
```

## 4. Thiết kế cơ sở dữ liệu và Data Contracts

### 4.1. Vector DB payload schema

Mỗi Qdrant point lưu vector child chunk và payload có thể dùng cho filter, citation và traceability:

```json
{
  "id": "chunk-8f4a",
  "vector": "BGE-M3 embedding, 1024 dimensions",
  "payload": {
    "document_id": "doc-001",
    "domain": "phap_luat",
    "collection": "kb_phap_luat",
    "file_name": "luat_giao_thong.pdf",
    "version": "2026-01",
    "chunk_id": "child-008",
    "parent_id": "parent-003",
    "chunk_type": "child",
    "text": "...",
    "page_number": 12,
    "chapter": "Chương II",
    "article": "Điều 8",
    "clause": "Khoản 2",
    "char_start": 410,
    "char_end": 782,
    "bbox": [[72, 214, 510, 268]],
    "parser_version": "0.1.0",
    "ingestion_job_id": "job-20260916-001"
  }
}
```

### 4.2. Cơ sở dữ liệu quan hệ và ERD rút gọn

```mermaid
erDiagram
    DOCUMENTS ||--o{ DOCUMENT_NODES : contains
    DOCUMENTS ||--o{ SESSIONS : scopes
    SESSIONS ||--o{ MESSAGES : contains
    MESSAGES ||--o{ CITATIONS : references
    DOCUMENT_NODES ||--o{ CITATIONS : supports
    SESSIONS ||--o{ EVALUATION_LOGS : produces

    DOCUMENTS {
        string id PK
        string domain
        string file_name
        string checksum
        string status
        datetime created_at
    }
    DOCUMENT_NODES {
        string id PK
        string document_id FK
        string parent_id FK
        string node_type
        int page_number
        text content
    }
    SESSIONS {
        string id PK
        string domain
        string title
        datetime created_at
        datetime updated_at
    }
    MESSAGES {
        string id PK
        string session_id FK
        string role
        text content
        float confidence
        datetime created_at
    }
    CITATIONS {
        string id PK
        string message_id FK
        string node_id FK
        int page_number
        string article
        json text_span
    }
    EVALUATION_LOGS {
        string id PK
        string session_id FK
        string configuration
        json metrics
        datetime created_at
    }
```

### 4.3. API Data Contract: `/api/chat/stream`

**Request**

```json
{
  "session_id": "session-001",
  "domain": "phap_luat",
  "query": "Khoản 2 Điều 8 quy định nội dung gì?",
  "mode": "exact_lookup",
  "stream": true
}
```

**SSE response events**

```text
event: token
data: {"delta":"Khoản 2 Điều 8 quy định..."}

event: citation
data: {"document_id":"doc-001","file_name":"luat_giao_thong.pdf","page":12,"article":"Điều 8","chunk_id":"child-008"}

event: done
data: {"message_id":"msg-001","confidence":0.91,"latency_ms":1840}
```

**Error contract**

```json
{
  "error": {
    "code": "INSUFFICIENT_EVIDENCE",
    "message": "Chưa tìm thấy thông tin đủ tin cậy trong kho tài liệu.",
    "request_id": "req-001"
  }
}
```

### 4.4. API Data Contract: `/api/documents/upload`

**Request:** `multipart/form-data` gồm `file`, `domain`, `version` và `metadata`.

**Response**

```json
{
  "document_id": "doc-001",
  "file_name": "luat_giao_thong.pdf",
  "domain": "phap_luat",
  "status": "queued",
  "ingestion_job_id": "job-20260916-001"
}
```

## 5. Phân hệ đánh giá thực nghiệm

### 5.1. Cấu trúc module

```text
evaluation/
├── datasets/
│   ├── benchmark.jsonl
│   └── gold_contexts.jsonl
├── metrics/
│   ├── retrieval.py       # Hit Rate@K, MRR, NDCG@K
│   ├── generation.py      # ROUGE-L, BERTScore
│   └── ragas_metrics.py   # Faithfulness, relevance, precision, recall
├── runners/
│   ├── run_ablation.py
│   └── generate_report.py
├── reports/
│   └── export_tables.py
└── configs/
    └── experiment_matrix.yaml
```

### 5.2. Bộ chỉ số

| Tầng           | Chỉ số            | Mục tiêu                                       |
| -------------- | ----------------- | ---------------------------------------------- |
| Retrieval      | Hit Rate@K        | Đo tỷ lệ truy hồi đúng context trong top K     |
| Retrieval      | MRR               | Đo vị trí trung bình của kết quả đúng đầu tiên |
| Retrieval      | NDCG@K            | Đo chất lượng xếp hạng có xét mức độ liên quan |
| Generation     | ROUGE-L           | So sánh độ tương đồng chuỗi với đáp án chuẩn   |
| Generation     | BERTScore         | Đo tương đồng ngữ nghĩa                        |
| LLM-as-a-Judge | Faithfulness      | Đo mức bám bằng chứng, kháng ảo giác           |
| LLM-as-a-Judge | Answer Relevance  | Đo mức trả lời đúng trọng tâm                  |
| LLM-as-a-Judge | Context Precision | Đo tỷ lệ context được chọn có ích              |
| LLM-as-a-Judge | Context Recall    | Đo mức bao phủ context cần thiết               |

Ragas hoặc DeepEval được chạy với cùng benchmark, phiên bản dữ liệu và cấu hình model được ghi trong `evaluation_logs`.

### 5.3. Ma trận Ablation Study

| Cấu hình    | Chunking                  | Sparse | Dense | Re-ranking | Grounding   | Mục đích                   |
| ----------- | ------------------------- | ------ | ----- | ---------- | ----------- | -------------------------- |
| Naive RAG   | Recursive flat            | Không  | Có    | Không      | Cơ bản      | Baseline                   |
| Hybrid RAG  | Recursive flat            | BM25   | Có    | Không      | Cơ bản      | Đo tác động Hybrid Search  |
| RAG đề xuất | Hierarchical parent-child | BM25   | Có    | Có         | Nghiêm ngặt | Đánh giá kiến trúc đề xuất |

Mỗi cấu hình chạy trên cùng tập câu hỏi thuộc Pháp luật và Giáo dục. Báo cáo cần tách kết quả theo domain, loại intent và độ dài câu hỏi để tránh che khuất khác biệt giữa các nhóm dữ liệu.

## 6. Kiến trúc triển khai và cấu trúc mã nguồn

### 6.1. Container hóa

Môi trường phát triển và demo sử dụng `docker-compose.yml` với ba service chính:

```yaml
services:
  backend:
    build: ./backend
    ports: ["8000:8000"]
    depends_on: [vectordb]
  frontend:
    build: ./frontend
    ports: ["3000:3000"]
    depends_on: [backend]
  vectordb:
    image: qdrant/qdrant:latest
    ports: ["6333:6333"]
    volumes: ["qdrant_data:/qdrant/storage"]

volumes:
  qdrant_data:
```

SQLite phù hợp cho prototype một máy; PostgreSQL được dùng khi cần nhiều worker, truy cập đồng thời hoặc triển khai production. File PDF có thể nằm trong local volume ở giai đoạn nghiên cứu và chuyển sang object storage khi triển khai thực tế.

### 6.2. Cấu trúc cây mã nguồn chuẩn hóa

```text
AI-Document-Chatbot/
├── ARCHITECTURE.md
├── ROADMAP.md
├── docs/
│   ├── srs.md
│   ├── user_stories.md
│   └── report_outline.md
├── backend/
│   ├── app/
│   │   ├── main.py
│   │   ├── api/
│   │   │   ├── chat.py
│   │   │   ├── documents.py
│   │   │   └── sessions.py
│   │   ├── core/
│   │   │   ├── config.py
│   │   │   └── security.py
│   │   ├── ingestion/
│   │   │   ├── parser.py
│   │   │   ├── hierarchy.py
│   │   │   └── chunker.py
│   │   ├── retrieval/
│   │   │   ├── sparse.py
│   │   │   ├── dense.py
│   │   │   ├── hybrid.py
│   │   │   └── reranker.py
│   │   ├── generation/
│   │   │   ├── prompts.py
│   │   │   ├── guardrail.py
│   │   │   └── citations.py
│   │   ├── models/
│   │   ├── repositories/
│   │   └── schemas/
│   ├── tests/
│   └── requirements.txt
├── frontend/
│   ├── src/
│   │   ├── app/
│   │   ├── components/
│   │   │   ├── ChatPanel.tsx
│   │   │   ├── PdfViewer.tsx
│   │   │   └── CitationList.tsx
│   │   ├── lib/
│   │   └── types/
│   └── package.json
├── data/
│   ├── raw_documents/
│   └── evaluation_data/
├── evaluation/
└── docker-compose.yml
```

### 6.3. Quy ước vận hành và mở rộng

- Mọi endpoint phải có schema request/response và `request_id` để truy vết.
- Không công bố tài liệu vào truy hồi trước khi ingestion hoàn tất.
- Cấu hình domain, collection, alpha, top-k, threshold và model phải nằm ngoài mã nghiệp vụ.
- Log không được chứa secret; nội dung nhạy cảm phải được tối thiểu hóa.
- Khi thay đổi parser, chunker hoặc model embedding, phải tăng version và chạy lại benchmark để bảo đảm khả năng tái lập.

## 7. Trạng thái đồng bộ triển khai thực tế

Bảng dưới đây ghi nhận các thành phần đã triển khai thực tế để đảm bảo báo cáo luận văn khớp hoàn toàn với mã nguồn hiện hành:

| Thành phần | Thiết kế ban đầu | Triển khai thực tế hiện tại |
| --- | --- | --- |
| **Tên đề tài** | Tài liệu cũ có sử dụng tên viết tắt phụ | Thống nhất: **Xây dựng ứng dụng Chatbot hỏi đáp tài liệu sử dụng công nghệ RAG** |
| **Frontend** | Next.js / React | **React + Vite + TypeScript**, chia đôi màn hình Chat + PDF Highlight / PDF Viewer inline, có nút dừng trả lời (`AbortController`) |
| **Tổ chức Backend** | Tách nhiều file `api/chat.py`, `api/documents.py` | Gom gọn trong `backend/app/main.py` kèm `services/` (`rag_service.py`, `document_service.py`) và `core/auth.py` |
| **Hybrid Fusion** | Công thức trọng số $\alpha$ | **Reciprocal Rank Fusion (RRF, $k=60$)** + pre-filter `document_id` trực tiếp trên Qdrant & BM25 |
| **Re-ranking & Threshold** | `bge-reranker-large` + Dynamic Cut-off | `BAAI/bge-reranker-large` chạy CPU (`Top-12 → Top-3` ở runtime, `RERANK_REFUSAL_THRESHOLD=0.505`) |
| **LLM Generation** | Cloud LLM | Mặc định **Ollama nội bộ (`qwen2.5:7b-instruct`, lưu `D:\ollama\models`)**, Docker kết nối qua `http://host.docker.internal:11434`; hỗ trợ dự phòng Gemini |
| **Trích dẫn & PDF Highlight** | Jump trang + bounding box | Prompt **gom nhóm dẫn chứng theo Điều/Mục**, thẻ inline `[1]`, `[2]` bấm được + render PNG tô vàng đúng đoạn trích bằng **PyMuPDF** |
| **Phân quyền & Quản trị** | 2 vai trò (*End User*, *Admin*) | **4 vai trò** (`guest`, `member`, `staff`, `admin`) + **ABAC đa nhãn** (nhãn `All` tự bỏ chọn nhãn khác) + **Soft-Delete/Thùng rác** + **HttpOnly Cookie** + phân chủ sở hữu phiên chat (`owner_id`) + `activity_logs` |
| **Nginx & Upload** | Proxy API cơ bản | `client_max_body_size 55m;`, backend giới hạn 50 MB, khóa đồng bộ `threading.Lock` khi rebuild BM25 |
