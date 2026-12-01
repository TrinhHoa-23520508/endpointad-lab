-- api-realtime: chỉ mục cho cảnh báo/sự kiện phát lại và upload (bảng alert_event do V2 của api-core tạo).
CREATE INDEX IF NOT EXISTS idx_alert_replay ON alert (replay_session_id) WHERE replay_session_id IS NOT NULL;
CREATE INDEX IF NOT EXISTS idx_event_upload ON event (upload_job_id) WHERE upload_job_id IS NOT NULL;
