# Radiology CBIR PoC – MedSigLIP + NIH Chest X‑ray

PoC hệ thống **Content‑Based Image Retrieval (CBIR)** cho X‑ray ngực, dùng **MedSigLIP** (vision encoder y khoa) + **PostgreSQL/pgvector**. Mục tiêu: demo workflow tìm **ca bệnh tương tự** từ một ảnh X‑ray query.

***

## 1. Kiến trúc tổng quan

### 1.1. Mục tiêu

- Input: một ảnh chest X‑ray (PNG/JPEG, convert từ NIH CXR).  
- Output: danh sách các study/series tương tự nhất, kèm chẩn đoán (label NIH) và khoảng cách embedding.  
- Hệ thống một container (FastAPI) + Postgres/pgvector, dễ chạy local cho demo.

### 1.2. Các thành phần

- **PostgreSQL + pgvector**  
  - Lưu metadata lâm sàng (patients/studies/series/labels).  
  - Lưu embedding MedSigLIP trong bảng `embeddings.vec VECTOR(1152)` và thực hiện similarity search với `<->`.

- **FastAPI service**  
  - `app/ingest_nih.py`: script ingest offline NIH CXR -> DB + embeddings.  
  - `app/encoder_medsiglip_hf.py`: load `google/medsiglip-448` từ HuggingFace, sinh embedding image.
  - `app/main.py`: API `/search` (image similarity), `/series-image/{series_uid}` (trả ảnh).  
  - `app/db.py`: kết nối asyncpg + connection pool.

- **Data**  
  - Ảnh NIH CXR đã convert sang PNG/JPEG.
  - File CSV label từ NIH (ví dụ `miccai2023_nih-cxr-lt_labels_train.csv`) với one‑hot theo bệnh.

Kiến trúc high‑level:

```mermaid
flowchart LR
    subgraph DataLayer["Data & Storage"]
        DICOM[NIH CXR PNG/JPEG\ndata/images]
        CSV[nih_labels.csv\none-hot labels]
        DB[(PostgreSQL + pgvector\npatients/studies/series/\nstudy_labels/embeddings)]
    end

    subgraph OfflineIngest["Offline Ingestion"]
        IN[ingest_nih.py]
        ENC[MedSigLIP encoder\nHuggingFace]
    end

    subgraph APILayer["Online API Service (FastAPI)"]
        API[main.py\n/health, /search,\n/series-image]
        ENC2[MedSigLIP encoder\nHuggingFace]
    end

    subgraph Client["Client / Demo UI"]
        UI[Web UI / Swagger\nupload query image\nview similar cases]
    end

    %% Ingestion flow
    DICOM --> IN
    CSV --> IN
    IN --> ENC
    ENC -->|embedding vec 1152| IN
    IN -->|INSERT patients/studies/\nseries/study_labels/embeddings| DB

    %% Online search flow
    UI -->|upload query image| API
    API --> ENC2
    ENC2 -->|query embedding| API
    API -->|SELECT top-K\nORDER BY vec <-> query| DB
    DB -->|similar cases + labels| API
    API -->|JSON results +\nseries-image link| UI

```

***

## 2. Cấu trúc project

```text
radiology-cbir-poc/
  docker-compose.yml              # (optional) nếu chạy bằng Docker
  Dockerfile.app                  # build image cho FastAPI
  requirements.txt
  db_init_full.sql                # schema Postgres + pgvector

  configs/
    encoder.yaml                  # cấu hình MedSigLIP HF

  data/
    images/                       # PNG/JPEG NIH CXR
    nih_labels.csv                # CSV labels NIH (id, Atelectasis, ..., No Finding, subj_id)

  app/
    __init__.py
    db.py                         # asyncpg pool + get_db()
    encoder_medsiglip_hf.py       # load MedSigLIP HF, encode_image()
    ingest_nih.py                 # ingest NIH CSV -> patients/studies/series/labels/embeddings
    schemas.py                    # Pydantic models cho API response
    main.py                       # FastAPI: /health, /search, /series-image/{series_uid}
```

***

## 3. Database & schema

### 3.1. Extension pgvector

```sql
CREATE EXTENSION IF NOT EXISTS vector;
```

### 3.2. Các bảng chính

#### `patients`: bệnh nhân (ẩn danh)

```sql
CREATE TABLE patients (
  anon_patient_id   UUID PRIMARY KEY,
  source_patient_id TEXT NOT NULL,
  source_system     TEXT NOT NULL,
  birth_date        DATE,
  sex               VARCHAR(10),
  created_at        TIMESTAMPTZ DEFAULT now()
);
```

- **Vai trò**  
  - Lưu thông tin bệnh nhân đã được **pseudonymize**. `anon_patient_id` là ID dùng nội bộ hệ CBIR, không leak ID thật ra ngoài.  
  - `source_patient_id` + `source_system` là cầu nối về RIS/HIS/PACS gốc (nằm trong mạng tin cậy), dùng nếu sau này cần truy xuất hồ sơ thật.
- **Ý nghĩa lâm sàng**  
  - Hỗ trợ phân tích theo bệnh nhân: nhiều study theo thời gian (follow‑up), tránh data leakage khi train (split theo bệnh nhân).  
  - Dễ áp dụng policy privacy (xóa/mask 1 bệnh nhân) mà không ảnh hưởng logic embedding.

#### `studies`: lần chụp (exam)

```sql
CREATE TABLE studies (
  study_uid         TEXT PRIMARY KEY,
  anon_patient_id   UUID REFERENCES patients(anon_patient_id),
  accession_number  TEXT,
  modality          TEXT,
  body_part         TEXT,
  study_date        DATE,
  institution_name  TEXT,
  age_at_study      INTEGER,
  created_at        TIMESTAMPTZ DEFAULT now()
);
```

- **Vai trò**  
  - Mỗi record ~ một **Imaging Study**: một lần bệnh nhân vào chụp (có thể gồm nhiều series: frontal/lateral, các phase CT...).  
  - Liên kết với `patients` qua `anon_patient_id`.  
- **Các field quan trọng**  
  - `modality` (`XR`, `CT`, `MR`…) và `body_part` (`CHEST`, `BRAIN`…) là filter chính khi search (chỉ tìm trong cùng modality/body part).  
  - `study_date`, `age_at_study`, `institution_name` giúp filter thêm (ví dụ chỉ lấy case gần đây, hoặc trong một cơ sở).
- **Trong API**  
  - Khi trả kết quả search, join sang `studies` để hiển thị thông tin context (ngày chụp, tuổi) nếu cần cho bác sĩ.


#### `series`: tập ảnh trong một study

```sql
CREATE TABLE series (
  series_uid        TEXT PRIMARY KEY,
  study_uid         TEXT REFERENCES studies(study_uid),
  series_number     INTEGER,
  modality          TEXT,
  body_part         TEXT,
  description       TEXT,
  num_images        INTEGER,
  created_at        TIMESTAMPTZ DEFAULT now()
);
```

- **Vai trò**  
  - Mỗi series là một **chuỗi ảnh**:  
    - Ví dụ: với CXR: 1 series = 1 view (PA, Lateral).  
    - Với CT/MRI: 1 series = 1 protocol (lung window, mediastinum, phase).  
  - CBIR PoC đang đặt **1 series <-> 1 file PNG** để đơn giản hoá.  
- **Field chính**  
  - `description`: dùng để map ngược sang file ảnh trên ổ (PoC: đặt bằng tên file PNG).  
  - `num_images`: sau này hữu ích nếu chuyển sang volume thực (bao nhiêu slice).  
- **Trong API**  
  - Response `file_name` đang map tạm `series_uid`; endpoint `/series-image/{series_uid}` lấy `description` để trả file PNG.

#### `study_labels`: nhãn chẩn đoán cho study

```sql
CREATE TABLE study_labels (
  id                BIGSERIAL PRIMARY KEY,
  study_uid         TEXT REFERENCES studies(study_uid),
  label_source      TEXT,
  code_system       TEXT,
  code              TEXT,
  display           TEXT,
  is_primary        BOOLEAN DEFAULT false,
  created_at        TIMESTAMPTZ DEFAULT now()
);
```

- **Vai trò**  
  - Lưu các **label lâm sàng** gắn với 1 study: chẩn đoán trên báo cáo, kết quả pathology, registry…
  - Cho phép nhiều label trên một study (đa bệnh lý), nhưng đánh dấu 1 `is_primary=true` để dùng cho training / hiển thị đơn giản.  
- **Trong ingest NIH CXR**  
  - Dòng `get_primary_label()` đọc one‑hot (`Cardiomegaly`, `No Finding`, v.v.) rồi chọn 1 label chính, insert vào đây với `label_source='NIH-CXR'`, `code_system='NIH-CXR'`.  
- **Trong API**  
  - Query search `LEFT JOIN LATERAL` lấy `display` của `is_primary=true` -> field `diagnosis` trong JSON response.


#### `rois`: vùng tổn thương/ROI

```sql
CREATE TABLE rois (
  roi_id            UUID PRIMARY KEY,
  series_uid        TEXT REFERENCES series(series_uid),
  sop_uid           TEXT,
  roi_type          TEXT,
  mask_ref          TEXT,
  bbox              float8[],
  created_by        TEXT,
  created_at        TIMESTAMPTZ DEFAULT now()
);
```

- **Vai trò**  
  - Lưu **Region of Interest**:  
    - Lesion, organ, hay segment được bác sĩ vẽ hoặc do model segmentation tạo.  
  - `roi_id` dùng để gắn embedding **lesion‑level** (thay vì cả series).  
- **Field**  
  - `mask_ref`: đường dẫn tới DICOM SEG hoặc NIfTI, để render overlay hoặc tính toán volume.  
  - `bbox`: bounding box chuẩn hoá `[x_min, y_min, x_max, y_max]` trên ảnh 2D để crop ROI khi encode.  
- **Trong PoC hiện tại**  
  - Chưa dùng (luôn `NULL` ở bảng `embeddings`), nhưng sẵn sàng để nâng cấp similarity search ở mức "tổn thương giống nhau" thay vì "series giống nhau".

#### `embeddings`: vector cho CBIR

```sql
CREATE TABLE embeddings (
  embedding_id      BIGSERIAL PRIMARY KEY,
  study_uid         TEXT REFERENCES studies(study_uid),
  series_uid        TEXT REFERENCES series(series_uid),
  roi_id            UUID REFERENCES rois(roi_id),
  level             TEXT NOT NULL,      -- study / series / roi
  modality          TEXT NOT NULL,
  body_part         TEXT,
  embedding_version INTEGER NOT NULL,
  model_name        TEXT NOT NULL,
  preprocess_config TEXT,
  vec               VECTOR(1152) NOT NULL,
  created_at        TIMESTAMPTZ DEFAULT now()
);
```

- **Vai trò**  
  - Đây là **trái tim CBIR**: mỗi hàng là một embedding (vector) cho 1 đơn vị hình ảnh (study / series / ROI).  
- **Liên kết**  
  - `study_uid`, `series_uid`, `roi_id` cho phép map từ vector -> dữ liệu lâm sàng cụ thể.  
  - `level` cho biết granularity:  
    - PoC hiện tại dùng `"series"`.  
    - Sau này có thể thêm `"study"` (gộp nhiều series) hoặc `"roi"` cho lesion.  
- **Thông tin model**  
  - `embedding_version`: version logic embedding (khi anh đổi model/preprocessing sẽ tăng số này, cho phép co‑exist nhiều index).  
  - `model_name`: tên model (ví dụ `"google/medsiglip-448"` hoặc `"medsiglip-448-ft-nih-v1"`).  
  - `preprocess_config`: JSON string, ghi lại windowing, resize, crop, v.v. để audit/reproduce.  
- **Vector & index**  
  - `vec VECTOR(1152)`: embedding từ MedSigLIP HF.
  - Index `ivfflat` trên `vec vector_l2_ops` + các index metadata (`modality`, `body_part`, `embedding_version`) giúp query top‑K nhanh trong Postgres.

Indexes:

```sql
CREATE INDEX ON embeddings
USING ivfflat (vec vector_l2_ops)
WITH (lists = 100);

CREATE INDEX ON embeddings (modality, body_part, embedding_version);
CREATE INDEX ON embeddings (study_uid);
CREATE INDEX ON embeddings (roi_id);
```

***

## 4. Pipeline ingest NIH CXR

### 4.1. Input dữ liệu

- Thư mục ảnh: `data/images/` chứa các file từ NIH CXR (`00000001_000.png`, …).  
- CSV label: `data/nih_labels.csv` (ví dụ `miccai2023_nih-cxr-lt_labels_train.csv`) gồm cột:

```text
id,Atelectasis,Cardiomegaly,...,No Finding,subj_id
00000001_000.png,0,1,...,0,00000001
...
```

### 4.2. Mappings vào schema

Trong `app/ingest_nih.py`:

- `file_name = row["id"]` -> `img_path = data/images/file_name`.  
- `subj_id = row["subj_id"]` -> bệnh nhân:  
  - Nếu chưa tồn tại `patients.source_patient_id = subj_id` -> tạo `anon_patient_id` mới.  
- `study_uid = "NIH-STUDY-{subj_id}"` (1 study/patient).  
- `series_uid = "NIH-SERIES-{file_name}"` (1 series/file).  
- `primary_label` =  
  - `"No Finding"` nếu cột `No Finding = 1`.  
  - Ngược lại: tên bệnh đầu tiên trong danh sách one‑hot có giá trị 1.

### 4.3. Encode và insert embedding

- Mở ảnh PNG bằng PIL -> `encoder.encode_image(img)` (MedSigLIP HF):  
  - Dùng `AutoImageProcessor` + `AutoModel` từ `google/medsiglip-448`.  
  - Lấy `model.get_image_features(...)` -> `[1,1152]`, chuẩn hoá L2 -> `np.ndarray(1152,)`.
- Chuyển list float thành chuỗi vector pgvector: `"[v1,v2,...,v1152]"`.  
- Insert record vào `embeddings` với:

```sql
INSERT INTO embeddings (
  study_uid, series_uid, roi_id, level,
  modality, body_part, embedding_version,
  model_name, preprocess_config, vec
)
VALUES (..., $8::vector);
```

Khi ingest xong: `embeddings` chứa N vector, mỗi vector gắn với cả thông tin patient/study/series/label.

---

## 5. API thiết kế

### 5.1. `/health` – kiểm tra dịch vụ

- **Method**: `GET /health`  
- **Response**:

```json
{"status": "ok"}
```

### 5.2. `/search` – tìm ca tương tự

- **Method**: `POST /search`  
- **Body**: multipart form

  - `file`: ảnh PNG/JPEG (X‑ray query).  
  - Query params:  
    - `k`: số kết quả (mặc định 10).  
    - `modality`: mặc định `"XR"`.  
    - `body_part`: mặc định `"CHEST"`.

- **Logic**:

  1. Đọc file -> `PIL.Image`.  
  2. Encode bằng MedSigLIP -> `q_vec`.  
  3. Convert `q_vec` thành chuỗi vector, truyền vào SQL:

```sql
SELECT e.embedding_id,
       e.study_uid,
       e.series_uid,
       e.modality,
       e.body_part,
       s.study_date,
       s.age_at_study,
       l.display AS primary_dx,
       (e.vec <-> $1::vector) AS distance
FROM embeddings e
JOIN studies s ON e.study_uid = s.study_uid
LEFT JOIN LATERAL (
  SELECT display
  FROM study_labels
  WHERE study_uid = e.study_uid AND is_primary = true
  LIMIT 1
) l ON true
WHERE e.modality = $2
  AND e.body_part = $3
  AND e.embedding_version = 1
ORDER BY e.vec <-> $1::vector
LIMIT $4;
```

- `e.vec <-> $1::vector` = khoảng cách giữa embedding query và từng embedding trong bảng.  
- Filter `modality/body_part/embedding_version` đảm bảo so sánh "cùng không gian".

  4. Map mỗi row thành `SearchResponseItem`.

- **Response** (`SearchResponse`):

```json
{
  "results": [
    {
      "id": 1,
      "file_name": "NIH-SERIES-00000001_000.png",
      "diagnosis": "Cardiomegaly",
      "modality": "XR",
      "body_part": "CHEST",
      "distance": 0.0
    },
    ...
  ]
}
```

- `id` dùng nếu muốn gọi thêm API chi tiết (`/cases/{study_uid}`, `/series-image/{series_uid}`).  
- `file_name` ở PoC là `NIH-SERIES-0000...`, còn ảnh thật lấy qua `series.description` -> tên file PNG.  
- `diagnosis` là thông tin lâm sàng chính để bác sĩ hiểu "case retrieved này là bệnh gì".  
- `distance` cho phép bác sĩ đánh giá độ gần/gần tương đối giữa các ca.

### 5.3. `/series-image/{series_uid}` – trả ảnh

- **Method**: `GET /series-image/{series_uid}`  
- **Logic**:
  - Truy vấn `series.description` từ `series` theo `series_uid`.  
  - `description` là tên file PNG; server trả `FileResponse(data/images/{description})`.  
- **Dùng để**:
  - Hiển thị ảnh kết quả trong UI (grid các thumbnail/detail view).

***

## 6. Cách chạy PoC

### 6.1. Chuẩn bị

1. Cài Python 3.11, tạo venv, cài `requirements.txt`.  
2. Chạy Postgres, tạo DB, bật pgvector, chạy `db_init_full.sql`.
3. Tải NIH CXR PNG + CSV labels vào `data/images` và `data/nih_labels.csv`.

### 6.2. Ingest dữ liệu

```bash
python -m app.ingest_nih
```

Kiểm tra:

```sql
SELECT COUNT(*) FROM embeddings;  -- >0
```

### 6.3. Chạy API

```bash
uvicorn app.main:app --host 0.0.0.0 --port 8000 --reload
```

- Kiểm tra health: `GET http://localhost:8000/health`.  
- Swagger UI: `http://localhost:8000/docs`.

### 6.4. Test search

```bash
curl -X POST "http://localhost:8000/search?k=10&modality=XR&body_part=CHEST" ^
  -H "accept: application/json" ^
  -H "Content-Type: multipart/form-data" ^
  -F "file=@data/images/00000001_000.png"
```
```json
{
  "results": [
    {
      "id": 9,
      "file_name": "NIH-SERIES-00000005_003.png",
      "diagnosis": "Effusion",
      "modality": "XR",
      "body_part": "CHEST",
      "distance": 0.6953919397471768
    },
    {
      "id": 10,
      "file_name": "NIH-SERIES-00000005_004.png",
      "diagnosis": "Effusion",
      "modality": "XR",
      "body_part": "CHEST",
      "distance": 0.7115383752914027
    }
  ]
}
```
## 7. Evaluation (Recall@K)  
Đánh giá chất lượng truy hồi bằng Recall@K trên bộ nhãn NIH CXR:

- Với mỗi embedding trong bảng **embeddings**, coi đó là một truy vấn (query).  
- Lấy ra top‑K hàng xóm gần nhất (loại bỏ chính nó) bằng phép đo khoảng cách `vec <-> query_vec`.  
- Một query được tính là **hit** nếu trong top‑K có ít nhất một hàng xóm có **primary label** (trong bảng `study_labels`) trùng với label của query.  
- Recall@K được tính bằng công thức:  
  **Recall@K = (số query có ít nhất một hàng xóm đúng trong top‑K) / (tổng số query)**.  
- File `evaluate_recall.py` hiện thực chi tiết quá trình tính toán này, dựa theo các chuẩn đánh giá CBIR trong y văn.

