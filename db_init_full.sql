CREATE EXTENSION IF NOT EXISTS vector;

CREATE TABLE patients (
  anon_patient_id   UUID PRIMARY KEY,
  source_patient_id TEXT NOT NULL,
  source_system     TEXT NOT NULL,
  birth_date        DATE,
  sex               VARCHAR(10),
  created_at        TIMESTAMPTZ DEFAULT now()
);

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

CREATE TABLE embeddings (
  embedding_id      BIGSERIAL PRIMARY KEY,
  study_uid         TEXT REFERENCES studies(study_uid),
  series_uid        TEXT REFERENCES series(series_uid),
  roi_id            UUID REFERENCES rois(roi_id),
  level             TEXT NOT NULL,
  modality          TEXT NOT NULL,
  body_part         TEXT,
  embedding_version INTEGER NOT NULL,
  model_name        TEXT NOT NULL,
  preprocess_config TEXT,
  vec               VECTOR(1152) NOT NULL,
  created_at        TIMESTAMPTZ DEFAULT now()
);

CREATE INDEX ON embeddings
USING ivfflat (vec vector_l2_ops)
WITH (lists = 100);

CREATE INDEX ON embeddings (modality, body_part, embedding_version);
CREATE INDEX ON embeddings (study_uid);
CREATE INDEX ON embeddings (roi_id);
