-- M5-F additive: per-class tools allowed during exam mode (upload, web,
-- server_code, code, deep; a missing key means off). Apply after M5-E.
-- statement
ALTER TABLE classes ADD COLUMN IF NOT EXISTS exam_features JSON NOT NULL DEFAULT '{}';
