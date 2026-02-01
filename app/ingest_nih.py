import asyncio
import asyncpg
import uuid
from pathlib import Path
from datetime import date
import csv
import json

from PIL import Image

from encoder_medsiglip import encoder
from db import DB_DSN

DATA_DIR = Path(r"D:\AI\ChestXray-NIHCC\data\images")
CSV_PATH = Path(r"D:\AI\ChestXray-NIHCC\miccai2023_nih-cxr-lt_labels_train.csv")

LABEL_COLUMNS = [
    "Atelectasis","Cardiomegaly","Consolidation","Edema","Effusion",
    "Emphysema","Fibrosis","Hernia","Infiltration","Mass","Nodule",
    "Pleural Thickening","Pneumonia","Pneumothorax","Pneumoperitoneum",
    "Pneumomediastinum","Subcutaneous Emphysema","Tortuous Aorta",
    "Calcification of the Aorta","No Finding"
]

async def ensure_patient(conn, subj_id: str) -> str:
    row = await conn.fetchrow(
        "SELECT anon_patient_id FROM patients WHERE source_patient_id=$1",
        subj_id,
    )
    if row:
        return row["anon_patient_id"]

    anon_id = uuid.uuid4()
    await conn.execute(
        """
        INSERT INTO patients (anon_patient_id, source_patient_id, source_system)
        VALUES ($1, $2, $3)
        """,
        anon_id, subj_id, "NIH-CXR",
    )
    return anon_id

def to_pgvector(v):
    # v: list[float] -> "[0.1,0.2,...]"
    return "[" + ",".join(str(float(x)) for x in v) + "]"

def get_primary_label(row: dict) -> str:
    # nếu No Finding = 1
    if row.get("No Finding", "0") == "1":
        return "No Finding"
    for col in LABEL_COLUMNS:
        if col != "No Finding" and row.get(col, "0") == "1":
            return col
    return "Unknown"

async def ingest_row(conn, row: dict):
    file_name = row["id"]
    subj_id = row["subj_id"]
    img_path = DATA_DIR / file_name
    if not img_path.exists():
        print("Missing file:", img_path)
        return

    anon_patient_id = await ensure_patient(conn, subj_id)

    study_uid = f"NIH-STUDY-{subj_id}"
    series_uid = f"NIH-SERIES-{file_name}"

    # upsert study
    await conn.execute(
        """
        INSERT INTO studies (study_uid, anon_patient_id, modality, body_part,
                             study_date, institution_name)
        VALUES ($1, $2, $3, $4, $5, $6)
        ON CONFLICT (study_uid) DO NOTHING
        """,
        study_uid,
        anon_patient_id,
        "XR",
        "CHEST",
        date.today(),
        "NIH-CXR",
    )

    # upsert series
    await conn.execute(
        """
        INSERT INTO series (series_uid, study_uid, series_number,
                            modality, body_part, description, num_images)
        VALUES ($1, $2, $3, $4, $5, $6, 1)
        ON CONFLICT (series_uid) DO NOTHING
        """,
        series_uid,
        study_uid,
        1,
        "XR",
        "CHEST",
        file_name,
    )

    # primary label
    primary_label = get_primary_label(row)

    # insert study_labels (simple: xóa cũ -> chèn mới)
    await conn.execute("DELETE FROM study_labels WHERE study_uid=$1", study_uid)
    await conn.execute(
        """
        INSERT INTO study_labels (study_uid, label_source, code_system,
                                  code, display, is_primary)
        VALUES ($1, $2, $3, $4, $5, true)
        """,
        study_uid,
        "NIH-CXR",
        "NIH-CXR",
        primary_label,
        primary_label,
    )

    # encode image bằng MedSigLIP
    img = Image.open(img_path).convert("RGB")
    vec = encoder.encode_image(img).tolist()
    
    # Convert vector list to PostgreSQL vector format string
    vec_str = to_pgvector(vec)

    await conn.execute(
        """
        INSERT INTO embeddings (study_uid, series_uid, roi_id, level,
                                modality, body_part, embedding_version,
                                model_name, preprocess_config, vec)
        VALUES ($1, $2, NULL, 'series',
                $3, $4, $5,
                $6, $7, $8::vector)
        """,
        study_uid,
        series_uid,
        "XR",
        "CHEST",
        1,
        encoder.model_name,
        '{"source":"nih_cxr_png"}',
        vec_str,
    )

async def ingest_csv():
    conn = await asyncpg.connect(DB_DSN)
    try:
        with CSV_PATH.open() as f:
            reader = csv.DictReader(f)
            for row in reader:
                await ingest_row(conn, row)
                print("Ingested", row["id"])
    finally:
        await conn.close()

if __name__ == "__main__":
    asyncio.run(ingest_csv())
