import asyncio
import asyncpg
from collections import defaultdict
from tqdm import tqdm

DB_DSN = "postgresql://postgres:1234@localhost:5432/postgres"

K_LIST = [1, 3, 5, 10]

async def fetch_embeddings(conn):
    rows = await conn.fetch(
        """
        SELECT e.embedding_id,
               e.study_uid,
               l.display AS primary_label
        FROM embeddings e
        JOIN study_labels l
          ON l.study_uid = e.study_uid AND l.is_primary = true
        WHERE e.modality = 'XR'
          AND e.body_part = 'CHEST'
          AND e.embedding_version = 1
        """
    )
    return [
        {
            "embedding_id": r["embedding_id"],
            "study_uid": r["study_uid"],
            "label": r["primary_label"],
        }
        for r in rows
    ]

def to_pgvector(v):
    return "[" + ",".join(str(float(x)) for x in v) + "]"

async def recall_eval():
    conn = await asyncpg.connect(DB_DSN)
    try:
        samples = await fetch_embeddings(conn)
        n = len(samples)
        print(f"Total samples: {n}")

        hits_at_k = {k: 0 for k in K_LIST}

        # duyệt từng embedding làm query
        for s in tqdm(samples):
            q_id = s["embedding_id"]
            q_label = s["label"]

            # lấy vector query từ DB
            row = await conn.fetchrow(
                "SELECT vec FROM embeddings WHERE embedding_id=$1",
                q_id,
            )
            vec = row["vec"]   # asyncpg trả dưới dạng list[float] / memoryview tùy adapter
            # nếu vec đã là list, convert format string:
            if isinstance(vec, list):
                q_vec_str = to_pgvector(vec)
            else:
                # nếu là pgvector type (ví dụ khi dùng adapter), convert sang string
                q_vec_str = "[" + ",".join(str(float(x)) for x in vec) + "]"

            rows = await conn.fetch(
                """
                SELECT e.embedding_id,
                       l.display AS primary_label,
                       (e.vec <-> $1::vector) AS distance
                FROM embeddings e
                JOIN study_labels l
                  ON l.study_uid = e.study_uid AND l.is_primary = true
                WHERE e.modality = 'XR'
                  AND e.body_part = 'CHEST'
                  AND e.embedding_version = 1
                  AND e.embedding_id <> $2
                ORDER BY e.vec <-> $1::vector
                LIMIT $3
                """,
                q_vec_str,
                q_id,
                max(K_LIST),
            )

            labels_rank = [r["primary_label"] for r in rows]

            for k in K_LIST:
                if q_label in labels_rank[:k]:
                    hits_at_k[k] += 1

        for k in K_LIST:
            recall_k = hits_at_k[k] / n
            print(f"Recall@{k}: {recall_k:.4f}")
    finally:
        await conn.close()

if __name__ == "__main__":
    asyncio.run(recall_eval())
