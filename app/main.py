# app/main.py
from fastapi import FastAPI, UploadFile, File, Depends, HTTPException
from fastapi.responses import FileResponse, JSONResponse
from typing import List
from io import BytesIO
from pathlib import Path
from PIL import Image
import random
import numpy as np
from datetime import datetime, timedelta

from .db import get_db
from .encoder_medsiglip import encoder
from .schemas import SearchResponse, SearchResponseItem

DATA_DIR = Path(r"D:\AI\ChestXray-NIHCC\data\images")

from fastapi.middleware.cors import CORSMiddleware

app = FastAPI(title="Radiology CBIR PoC - MedSigLIP + Full Schema")

# Add CORS middleware
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:4200"],  # Allow your Angular app's origin
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

def to_pgvector(v):
    return "[" + ",".join(str(float(x)) for x in v) + "]"

@app.get("/health")
async def health_check():
    return {"status": "ok"}

@app.post("/search", response_model=SearchResponse)
async def search_similar(
    file: UploadFile = File(...),
    k: int = 10,
    modality: str = "XR",
    body_part: str = "CHEST",
    conn=Depends(get_db),
):
    content = await file.read()
    img = Image.open(BytesIO(content)).convert("RGB")
    q_vec = encoder.encode_image(img).tolist()
    q_vec_str = to_pgvector(q_vec)

    rows = await conn.fetch(
        """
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
        LIMIT $4
        """,
        q_vec_str, modality, body_part, k,
    )

    results: List[SearchResponseItem] = []
    for r in rows:
        # Get series description for actual file name
        series_info = await conn.fetchrow(
            "SELECT description FROM series WHERE series_uid = $1", r["series_uid"]
        )
        file_name = series_info["description"] if series_info else f"{r['series_uid']}.png"
        
        results.append(SearchResponseItem(
            id=r["embedding_id"],
            series_uid=r["series_uid"],
            file_name=file_name,
            diagnosis=r["primary_dx"],
            modality=r["modality"],
            body_part=r["body_part"],
            distance=float(r["distance"]),
        ))
    return SearchResponse(results=results)

@app.get("/series-image/{series_uid}")
async def get_series_image(series_uid: str, conn=Depends(get_db)):
    # Get series description from database
    series_info = await conn.fetchrow(
        "SELECT description FROM series WHERE series_uid = $1", series_uid
    )
    
    if not series_info:
        raise HTTPException(status_code=404, detail="Series not found")
    
    file_name = series_info["description"]
    image_path = DATA_DIR / file_name
    
    if not image_path.exists():
        raise HTTPException(status_code=404, detail="Image file not found")
    
    return FileResponse(
        path=image_path,
        media_type="image/png",
        filename=file_name
    )
