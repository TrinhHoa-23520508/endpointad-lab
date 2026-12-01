-- api-core: chỉ mục phục vụ nạp/gỡ artifact và truy vấn dashboard; bảng alert_event (liên kết cảnh báo phát lại ↔ sự kiện).
CREATE TABLE IF NOT EXISTS alert_event (
    alert_id  UUID        NOT NULL REFERENCES alert(id) ON DELETE CASCADE,
    event_uid VARCHAR(64) NOT NULL REFERENCES event(event_uid) ON DELETE CASCADE,
    PRIMARY KEY (alert_id, event_uid)
);
CREATE INDEX IF NOT EXISTS idx_alert_event_uid ON alert_event (event_uid);

CREATE INDEX IF NOT EXISTS idx_event_import ON event (import_id);
CREATE INDEX IF NOT EXISTS idx_event_scenario_anomaly ON event (scenario, is_anomaly);
CREATE INDEX IF NOT EXISTS idx_alert_import ON alert (import_id);
CREATE INDEX IF NOT EXISTS idx_alert_status_history_alert ON alert_status_history (alert_id, ts);
CREATE INDEX IF NOT EXISTS idx_candidate_event ON attack_candidate (event_uid);
CREATE INDEX IF NOT EXISTS idx_shap_event ON shap_value (event_uid);
