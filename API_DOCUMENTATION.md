# Radiology CBIR API Documentation

## Overview
This API provides content-based image retrieval for radiology images using MedSigLIP embeddings and PostgreSQL with pgvector extension.

## Base URL
```
http://localhost:8000
```

## Endpoints

### 1. Health Check
**GET /health**

Checks if the service is running properly.

**Response:**
```json
{
  "status": "ok"
}
```

**Example:**
```bash
curl -X GET http://localhost:8000/health
```

---

### 2. Search Similar Images
**POST /search**

Finds similar radiology images based on a query image using vector similarity search.

**Request:**
- Method: POST
- Content-Type: multipart/form-data
- Query Parameters:
  - `k` (optional): Number of results to return (default: 10)
  - `modality` (optional): Image modality filter (default: "XR")
  - `body_part` (optional): Body part filter (default: "CHEST")
- Form Data:
  - `file`: PNG/JPEG image file (X-ray query)

**Response:**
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
    {
      "id": 2,
      "file_name": "NIH-SERIES-00000002_001.png",
      "diagnosis": "Normal",
      "modality": "XR",
      "body_part": "CHEST",
      "distance": 0.1234
    }
  ]
}
```

**Logic:**
1. Read uploaded file using PIL.Image
2. Encode image using MedSigLIP to get query vector (q_vec)
3. Convert q_vec to PostgreSQL vector format
4. Execute SQL query with vector similarity search:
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
5. For each result, get the actual file name from series.description
6. Map results to SearchResponseItem format

**Example:**
```bash
curl -X POST \
  http://localhost:8000/search \
  -F "file=@query_image.png" \
  -F "k=5" \
  -F "modality=XR" \
  -F "body_part=CHEST"
```

---

### 3. Get Series Image
**GET /series-image/{series_uid}**

Retrieves the actual image file for a given series UID.

**Request:**
- Method: GET
- Path Parameters:
  - `series_uid`: The unique identifier for the series

**Response:**
- Content-Type: image/png
- Body: Binary image data
- Headers:
  - Content-Disposition: attachment; filename="{file_name}"

**Logic:**
1. Query series.description from database using series_uid
2. Construct file path using DATA_DIR + description
3. Return FileResponse with the image file

**Example:**
```bash
curl -X GET http://localhost:8000/series-image/1.2.840.113619.2.55.3.604688237.761.1243134237.589
```

**Error Responses:**
- 404: Series not found or image file not found

---

## Data Models

### SearchResponseItem
```python
class SearchResponseItem(BaseModel):
    id: int                    # Embedding ID
    file_name: str            # Actual PNG file name
    diagnosis: Optional[str]  # Primary diagnosis
    modality: Optional[str]   # Image modality
    body_part: Optional[str]  # Body part examined
    distance: float           # Vector similarity distance
```

### SearchResponse
```python
class SearchResponse(BaseModel):
    results: List[SearchResponseItem]
```

---

## Technical Details

### Vector Similarity
- Uses PostgreSQL pgvector extension
- Distance calculation: `e.vec <-> $1::vector` (Euclidean distance)
- Lower distance = higher similarity

### Image Processing
- Supported formats: PNG, JPEG
- Images converted to RGB before encoding
- MedSigLIP encoder generates 512-dimensional embeddings

### Database Schema
- **embeddings**: Stores image embeddings with metadata
- **studies**: Patient study information
- **series**: Image series with file descriptions
- **study_labels**: Diagnosis labels with primary flag

### Error Handling
- 404 errors for missing series or image files
- 422 errors for invalid request parameters
- 500 errors for server-side issues

---

## Usage Workflow

1. **Health Check**: Verify service is running
2. **Search**: Upload query image to find similar cases
3. **Retrieve Images**: Use series_uid from search results to get actual images
4. **Display**: Show results in UI with thumbnails and metadata

---

## Configuration

### Environment Variables
- `DATABASE_URL`: PostgreSQL connection string
- `DATA_DIR`: Path to image files directory

### Dependencies
- FastAPI
- asyncpg (PostgreSQL driver)
- pgvector (PostgreSQL extension)
- Pillow (PIL)
- MedSigLIP encoder
- Pydantic
