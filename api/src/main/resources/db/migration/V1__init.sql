-- EndpointAD Lab – lược đồ V1 (SRS 4.2, Hình 5). Hợp đồng chung giữa các package api.
-- Không sửa file này sau khi đã chạy; thay đổi -> V2__*.sql.

CREATE TABLE app_user (
    id              BIGSERIAL PRIMARY KEY,
    username        VARCHAR(32)  NOT NULL UNIQUE,
    password_hash   VARCHAR(100) NOT NULL,
    role            VARCHAR(16)  NOT NULL CHECK (role IN ('ADMIN','ANALYST','VIEWER')),
    enabled         BOOLEAN      NOT NULL DEFAULT TRUE,
    failed_attempts INT          NOT NULL DEFAULT 0,
    first_failed_at TIMESTAMPTZ,
    locked_until    TIMESTAMPTZ,
    created_at      TIMESTAMPTZ  NOT NULL DEFAULT now()
);

CREATE TABLE refresh_token (
    id          BIGSERIAL PRIMARY KEY,
    user_id     BIGINT      NOT NULL REFERENCES app_user(id),
    token_hash  VARCHAR(64) NOT NULL UNIQUE,
    expires_at  TIMESTAMPTZ NOT NULL,
    revoked_at  TIMESTAMPTZ,
    created_at  TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE audit_log (
    id        BIGSERIAL PRIMARY KEY,
    ts        TIMESTAMPTZ NOT NULL DEFAULT now(),
    actor     VARCHAR(64),
    action    VARCHAR(64) NOT NULL,
    target    VARCHAR(256),
    before    JSONB,
    after     JSONB,
    ip        VARCHAR(64),
    trace_id  VARCHAR(64)
);
CREATE INDEX idx_audit_ts ON audit_log (ts DESC);

CREATE TABLE app_setting (
    id                       SMALLINT PRIMARY KEY DEFAULT 1 CHECK (id = 1),
    b1                       DOUBLE PRECISION NOT NULL DEFAULT 0.25,
    b2                       DOUBLE PRECISION NOT NULL DEFAULT 0.5,
    b3                       DOUBLE PRECISION NOT NULL DEFAULT 0.75,
    grouping_window_seconds  INT NOT NULL DEFAULT 60,
    updated_at               TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_by               VARCHAR(64)
);
INSERT INTO app_setting (id) VALUES (1);

CREATE TABLE artifact_import (
    id                BIGSERIAL PRIMARY KEY,
    run_id            VARCHAR(64)  NOT NULL,
    sha256            VARCHAR(64)  NOT NULL UNIQUE,
    contract_version  VARCHAR(8)   NOT NULL,
    synthetic         BOOLEAN      NOT NULL DEFAULT FALSE,
    status            VARCHAR(16)  NOT NULL CHECK (status IN ('PENDING','RUNNING','SUCCEEDED','FAILED')),
    active            BOOLEAN      NOT NULL DEFAULT FALSE,
    counts            JSONB,
    error             TEXT,
    manifest          JSONB,
    created_by        VARCHAR(64),
    created_at        TIMESTAMPTZ  NOT NULL DEFAULT now(),
    finished_at       TIMESTAMPTZ
);
CREATE UNIQUE INDEX uq_artifact_active ON artifact_import (active) WHERE active;

CREATE TABLE model_registry (
    id              BIGSERIAL PRIMARY KEY,
    import_id       BIGINT      NOT NULL REFERENCES artifact_import(id) ON DELETE CASCADE,
    model_id        VARCHAR(32) NOT NULL,
    track           CHAR(1)     NOT NULL CHECK (track IN ('W','L')),
    family          VARCHAR(16) NOT NULL,
    supervised      BOOLEAN     NOT NULL DEFAULT FALSE,
    tau             DOUBLE PRECISION,
    threshold_policy VARCHAR(4),
    status          VARCHAR(8)  NOT NULL,
    reason          VARCHAR(64),
    weights         JSONB,
    UNIQUE (import_id, track, model_id)
);

-- Tài liệu JSON nhỏ của artifact: metrics, ablation, bench_stats, leakage_report, split_report, datasheet, attack_library, attack_catalog
CREATE TABLE artifact_document (
    import_id  BIGINT      NOT NULL REFERENCES artifact_import(id) ON DELETE CASCADE,
    name       VARCHAR(64) NOT NULL,
    content    JSONB       NOT NULL,
    PRIMARY KEY (import_id, name)
);

CREATE TABLE curve (
    id        BIGSERIAL PRIMARY KEY,
    import_id BIGINT      NOT NULL REFERENCES artifact_import(id) ON DELETE CASCADE,
    scenario  VARCHAR(16) NOT NULL,
    model_id  VARCHAR(32) NOT NULL,
    type      VARCHAR(16) NOT NULL CHECK (type IN ('ROC','PR','CONF_GRID')),
    points    JSONB       NOT NULL,
    UNIQUE (import_id, scenario, model_id, type)
);

CREATE TABLE attack_technique (
    technique_id VARCHAR(16) PRIMARY KEY,
    name         VARCHAR(128) NOT NULL,
    tactic       VARCHAR(64)  NOT NULL,
    url          VARCHAR(256)
);

-- Sự kiện: T1/T2/T3 (từ artifact, import_id NOT NULL), LIVE, UPLOAD-<jobId>, sự kiện chèn khi phát lại.
CREATE TABLE event (
    event_uid           VARCHAR(64) PRIMARY KEY,
    import_id           BIGINT REFERENCES artifact_import(id) ON DELETE CASCADE,
    ts                  TIMESTAMPTZ NOT NULL,
    host_id             VARCHAR(32) NOT NULL,
    os_family           VARCHAR(16) NOT NULL,
    log_channel         VARCHAR(16) NOT NULL,
    event_category      VARCHAR(16),
    event_code          VARCHAR(32) NOT NULL,
    "user"              VARCHAR(64),
    process_name        VARCHAR(256),
    parent_process_name VARCHAR(256),
    command_line        TEXT,
    target              TEXT,
    outcome             VARCHAR(32),
    num_args            INT,
    raw_message         TEXT,
    label               SMALLINT,
    label_class         VARCHAR(64),
    label_source        VARCHAR(16),
    attack_technique    VARCHAR(16),
    attack_tactic       VARCHAR(64),
    source_dataset      VARCHAR(32),
    split               VARCHAR(8),
    scenario            VARCHAR(48) NOT NULL,
    track               CHAR(1)     NOT NULL,
    score_status        VARCHAR(16) NOT NULL DEFAULT 'SCORED' CHECK (score_status IN ('SCORED','PENDING','UNSCORED')),
    -- tóm tắt điểm ensemble hiệu lực (để truy vấn nhanh dashboard)
    ensemble            DOUBLE PRECISION,
    is_anomaly          BOOLEAN,
    score_source        VARCHAR(16),
    alert_id            UUID,
    replay_session_id   UUID,
    upload_job_id       UUID,
    created_at          TIMESTAMPTZ NOT NULL DEFAULT now()
);
CREATE INDEX idx_event_scenario_ts ON event (scenario, ts);
CREATE INDEX idx_event_host_ts ON event (host_id, ts);
CREATE INDEX idx_event_alert ON event (alert_id);
CREATE INDEX idx_event_replay ON event (replay_session_id);

CREATE TABLE prediction (
    id           BIGSERIAL PRIMARY KEY,
    event_uid    VARCHAR(64) NOT NULL REFERENCES event(event_uid) ON DELETE CASCADE,
    model_id     VARCHAR(32) NOT NULL,
    seed         INT,
    score_raw    DOUBLE PRECISION,
    score_norm   DOUBLE PRECISION NOT NULL,
    is_anomaly   BOOLEAN NOT NULL,
    score_source VARCHAR(16) NOT NULL CHECK (score_source IN ('ONLINE','PRECOMPUTED')),
    created_at   TIMESTAMPTZ NOT NULL DEFAULT now()
);
CREATE INDEX idx_prediction_event ON prediction (event_uid);

CREATE TABLE attack_candidate (
    id           BIGSERIAL PRIMARY KEY,
    event_uid    VARCHAR(64) NOT NULL REFERENCES event(event_uid) ON DELETE CASCADE,
    rank         SMALLINT    NOT NULL,
    technique_id VARCHAR(16) NOT NULL,
    confidence   VARCHAR(8)  NOT NULL CHECK (confidence IN ('HIGH','MEDIUM','LOW')),
    source       VARCHAR(16) NOT NULL,
    UNIQUE (event_uid, rank)
);
CREATE INDEX idx_candidate_technique ON attack_candidate (technique_id);

CREATE TABLE shap_value (
    id           BIGSERIAL PRIMARY KEY,
    event_uid    VARCHAR(64) NOT NULL REFERENCES event(event_uid) ON DELETE CASCADE,
    model_id     VARCHAR(32) NOT NULL,
    rank         SMALLINT    NOT NULL,
    feature      VARCHAR(128) NOT NULL,
    label_vi     VARCHAR(256),
    value        DOUBLE PRECISION,
    contribution DOUBLE PRECISION NOT NULL,
    UNIQUE (event_uid, rank)
);

CREATE TABLE alert (
    id           UUID PRIMARY KEY,
    scenario     VARCHAR(48) NOT NULL,
    host_id      VARCHAR(32) NOT NULL,
    first_ts     TIMESTAMPTZ NOT NULL,
    last_ts      TIMESTAMPTZ NOT NULL,
    event_count  INT         NOT NULL,
    max_score    DOUBLE PRECISION NOT NULL,
    max_event_uid VARCHAR(64),
    severity     VARCHAR(16) NOT NULL CHECK (severity IN ('LOW','MEDIUM','HIGH','CRITICAL')),
    status       VARCHAR(16) NOT NULL CHECK (status IN ('NEW','ACKNOWLEDGED','RESOLVED','FALSE_POSITIVE')),
    score_source VARCHAR(16) NOT NULL,
    top_model    VARCHAR(32),
    injected     BOOLEAN     NOT NULL DEFAULT FALSE,
    techniques   JSONB       NOT NULL DEFAULT '[]'::jsonb,
    note         VARCHAR(500),
    import_id    BIGINT REFERENCES artifact_import(id) ON DELETE CASCADE,
    replay_session_id UUID,
    version      INT         NOT NULL DEFAULT 0,
    created_at   TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at   TIMESTAMPTZ NOT NULL DEFAULT now()
);
CREATE INDEX idx_alert_scenario_last ON alert (scenario, last_ts DESC);
CREATE INDEX idx_alert_host ON alert (host_id, last_ts DESC);

CREATE TABLE alert_status_history (
    id        BIGSERIAL PRIMARY KEY,
    alert_id  UUID NOT NULL REFERENCES alert(id) ON DELETE CASCADE,
    ts        TIMESTAMPTZ NOT NULL DEFAULT now(),
    actor     VARCHAR(64),
    from_status VARCHAR(16),
    to_status   VARCHAR(16) NOT NULL,
    note      VARCHAR(500)
);

CREATE TABLE explanation (
    id             BIGSERIAL PRIMARY KEY,
    alert_id       UUID REFERENCES alert(id) ON DELETE CASCADE,
    event_uid      VARCHAR(64),
    llm_text       JSONB NOT NULL,
    prompt_version VARCHAR(16) NOT NULL,
    llm_model      VARCHAR(128) NOT NULL,
    faithfulness   DOUBLE PRECISION,
    tokens         INT,
    latency_ms     INT,
    precomputed    BOOLEAN NOT NULL DEFAULT FALSE,
    import_id      BIGINT REFERENCES artifact_import(id) ON DELETE CASCADE,
    created_by     VARCHAR(64),
    created_at     TIMESTAMPTZ NOT NULL DEFAULT now()
);
CREATE INDEX idx_explanation_event ON explanation (event_uid);
CREATE INDEX idx_explanation_alert ON explanation (alert_id);

CREATE TABLE replay_session (
    id            UUID PRIMARY KEY,
    owner         VARCHAR(64) NOT NULL,
    scenario      VARCHAR(8)  NOT NULL,
    track         CHAR(1)     NOT NULL,
    speed         INT         NOT NULL,
    scoring_mode  VARCHAR(16) NOT NULL CHECK (scoring_mode IN ('ONLINE','PRECOMPUTED')),
    state         VARCHAR(16) NOT NULL CHECK (state IN ('READY','PLAYING','PAUSED','STOPPED','FINISHED')),
    cursor        INT         NOT NULL DEFAULT 0,
    total         INT         NOT NULL DEFAULT 0,
    sim_time      TIMESTAMPTZ,
    import_id     BIGINT REFERENCES artifact_import(id) ON DELETE CASCADE,
    injections    JSONB       NOT NULL DEFAULT '[]'::jsonb,
    created_at    TIMESTAMPTZ NOT NULL DEFAULT now(),
    stopped_at    TIMESTAMPTZ
);

CREATE TABLE upload_job (
    id              UUID PRIMARY KEY,
    owner           VARCHAR(64) NOT NULL,
    file_name       VARCHAR(256) NOT NULL,
    track           CHAR(1)     NOT NULL,
    state           VARCHAR(16) NOT NULL CHECK (state IN ('VALIDATING','QUEUED','RUNNING','COMPLETED','FAILED','REJECTED')),
    total_rows      INT NOT NULL DEFAULT 0,
    valid_rows      INT NOT NULL DEFAULT 0,
    invalid_rows    INT NOT NULL DEFAULT 0,
    processed_rows  INT NOT NULL DEFAULT 0,
    errors          JSONB NOT NULL DEFAULT '[]'::jsonb,
    unknown_columns JSONB NOT NULL DEFAULT '[]'::jsonb,
    reason          TEXT,
    staged_path     VARCHAR(512),
    created_at      TIMESTAMPTZ NOT NULL DEFAULT now(),
    finished_at     TIMESTAMPTZ
);
