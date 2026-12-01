package com.endpointad.api.artifact;

import com.endpointad.api.common.ApiException;
import com.endpointad.api.common.ErrorCode;
import java.nio.file.Files;
import java.nio.file.Path;
import java.sql.Connection;
import java.sql.DriverManager;
import java.sql.ResultSet;
import java.sql.SQLException;
import java.sql.Statement;
import java.util.ArrayList;
import java.util.Collection;
import java.util.HashMap;
import java.util.HashSet;
import java.util.List;
import java.util.Map;
import java.util.Set;
import java.util.stream.Collectors;

/**
 * Đọc Parquet của artifact bằng DuckDB (in-memory) và ghi CSV khớp cột bảng PostgreSQL để COPY.
 * event_uid trùng với kịch bản nạp trước (T3 chứa lại sự kiện test T1) được đổi thành sha256(scenario|uid)
 * để giữ khóa chính event; mọi bảng con (predictions, shap, candidates, llm) dùng cùng ánh xạ.
 */
final class ParquetStager implements AutoCloseable {

    static final String EVENT_COLUMNS = "event_uid, import_id, ts, host_id, os_family, log_channel, event_category, "
            + "event_code, \"user\", process_name, parent_process_name, command_line, target, outcome, num_args, "
            + "raw_message, label, label_class, label_source, attack_technique, attack_tactic, source_dataset, split, "
            + "scenario, track, score_status, ensemble, is_anomaly, score_source";
    static final String PREDICTION_COLUMNS = "event_uid, model_id, seed, score_raw, score_norm, is_anomaly, score_source";
    static final String SHAP_COLUMNS = "event_uid, model_id, rank, feature, label_vi, value, contribution";
    static final String CANDIDATE_COLUMNS = "event_uid, rank, technique_id, confidence, source";
    static final int ONLINE_SEED = 42;
    private static final List<String> REQUIRED_EVENT_COLUMNS =
            List.of("event_uid", "ts", "host_id", "os_family", "log_channel", "event_code");

    /** Technique xuất hiện trong attack_candidates.parquet. */
    record CandidateTechnique(String techniqueId, String name, String tactic) {}

    private final Connection duck;
    private final Path artifactDir;
    private final Path workDir;
    private final long importId;

    ParquetStager(Path artifactDir, Path workDir, long importId) throws SQLException {
        this.duck = DriverManager.getConnection("jdbc:duckdb:");
        this.artifactDir = artifactDir;
        this.workDir = workDir;
        this.importId = importId;
        exec("SET TimeZone = 'UTC'");
        exec("CREATE TABLE uidmap (scenario VARCHAR, src_uid VARCHAR, db_uid VARCHAR)");
    }

    /** Ghi events_&lt;S&gt;.csv và predictions_&lt;S&gt;.csv cho kịch bản; trả đường dẫn [events, predictions]. */
    List<Path> stageScenario(String scenario, String track) throws SQLException {
        String events = parquet("events/" + scenario + ".parquet");
        String predictions = parquet("predictions/" + scenario + ".parquet");
        Set<String> cols = columns(events);
        List<String> missing = REQUIRED_EVENT_COLUMNS.stream().filter(c -> !cols.contains(c)).toList();
        if (!missing.isEmpty()) {
            throw new ApiException(ErrorCode.ARTIFACT_INCOMPLETE,
                    "events/" + scenario + ".parquet thiếu cột " + String.join(",", missing));
        }
        String ev = "ev_" + scenario;
        exec("CREATE TABLE " + ev + " AS SELECT * FROM read_parquet(" + events + ") "
                + "QUALIFY row_number() OVER (PARTITION BY event_uid ORDER BY ts) = 1");
        exec("INSERT INTO uidmap SELECT '" + scenario + "', event_uid, CASE WHEN event_uid IN "
                + "(SELECT db_uid FROM uidmap) THEN sha256('" + scenario + "|' || event_uid) ELSE event_uid END FROM " + ev);
        String seedFilter = columns(predictions).contains("seed") ? " WHERE p.seed = " + ONLINE_SEED : "";
        exec("CREATE TABLE pred_" + scenario + " AS SELECT p.* FROM read_parquet(" + predictions + ") p" + seedFilter);
        Path eventsCsv = workDir.resolve("events_" + scenario + ".csv");
        Path predictionsCsv = workDir.resolve("predictions_" + scenario + ".csv");
        exec("COPY (" + eventSelect(scenario, track, cols) + ") TO " + literal(eventsCsv) + " (HEADER false)");
        exec("COPY (SELECT m.db_uid, p.model_id, " + (seedFilter.isEmpty() ? ONLINE_SEED : "p.seed")
                + ", p.score_raw, p.score_norm, p.is_anomaly, 'PRECOMPUTED' FROM pred_" + scenario + " p "
                + "JOIN uidmap m ON m.scenario = '" + scenario + "' AND m.src_uid = p.event_uid) TO "
                + literal(predictionsCsv) + " (HEADER false)");
        return List.of(eventsCsv, predictionsCsv);
    }

    /** shap_topk.csv nếu artifact có shap_topk.parquet. */
    Path stageShap() throws SQLException {
        Path file = artifactDir.resolve("shap_topk.parquet");
        if (!Files.isRegularFile(file)) {
            return null;
        }
        Path csv = workDir.resolve("shap.csv");
        exec("COPY (SELECT m.db_uid, s.model_id, s.rank, left(s.feature, 128), left(s.label_vi, 256), s.value, "
                + "s.contribution FROM read_parquet(" + literal(file) + ") s JOIN uidmap m "
                + "ON m.scenario = s.scenario AND m.src_uid = s.event_uid "
                + "QUALIFY row_number() OVER (PARTITION BY m.db_uid, s.rank ORDER BY s.model_id) = 1) TO "
                + literal(csv) + " (HEADER false)");
        return csv;
    }

    /** attack_candidates.csv nếu có attack_candidates.parquet. */
    Path stageCandidates() throws SQLException {
        Path file = artifactDir.resolve("attack_candidates.parquet");
        if (!Files.isRegularFile(file)) {
            return null;
        }
        exec("CREATE TABLE cand AS SELECT * FROM read_parquet(" + literal(file) + ")");
        Path csv = workDir.resolve("candidates.csv");
        exec("COPY (SELECT m.db_uid, c.rank, left(c.technique_id, 16), upper(c.confidence), left(c.source, 16) "
                + "FROM cand c JOIN uidmap m ON m.scenario = c.scenario AND m.src_uid = c.event_uid "
                + "QUALIFY row_number() OVER (PARTITION BY m.db_uid, c.rank ORDER BY c.technique_id) = 1) TO "
                + literal(csv) + " (HEADER false)");
        return csv;
    }

    List<CandidateTechnique> candidateTechniques() throws SQLException {
        if (!Files.isRegularFile(artifactDir.resolve("attack_candidates.parquet"))) {
            return List.of();
        }
        Set<String> cols = columns(literal(artifactDir.resolve("attack_candidates.parquet")));
        String name = cols.contains("name") ? "max(name)" : "NULL";
        String tactic = cols.contains("tactic") ? "max(tactic)" : "NULL";
        List<CandidateTechnique> out = new ArrayList<>();
        try (Statement st = duck.createStatement();
             ResultSet rs = st.executeQuery("SELECT technique_id, " + name + ", " + tactic
                     + " FROM cand GROUP BY technique_id")) {
            while (rs.next()) {
                out.add(new CandidateTechnique(rs.getString(1), rs.getString(2), rs.getString(3)));
            }
        }
        return out;
    }

    /** event_uid trong DB cho các uid gốc của kịch bản. */
    Map<String, String> dbUids(String scenario, Collection<String> srcUids) throws SQLException {
        Map<String, String> out = new HashMap<>();
        if (srcUids.isEmpty()) {
            return out;
        }
        String in = srcUids.stream().map(u -> "'" + u.replace("'", "''") + "'").collect(Collectors.joining(","));
        try (Statement st = duck.createStatement();
             ResultSet rs = st.executeQuery("SELECT src_uid, db_uid FROM uidmap WHERE scenario = '"
                     + scenario.replace("'", "''") + "' AND src_uid IN (" + in + ")")) {
            while (rs.next()) {
                out.put(rs.getString(1), rs.getString(2));
            }
        }
        return out;
    }

    @Override
    public void close() throws SQLException {
        duck.close();
    }

    private String eventSelect(String scenario, String track, Set<String> cols) {
        String ev = "ev_" + scenario;
        return "SELECT m.db_uid, " + importId + ", strftime(make_timestamp(epoch_us(e.ts)), '%Y-%m-%d %H:%M:%S.%f') || '+00', "
                + str(cols, "host_id", 32) + ", " + str(cols, "os_family", 16) + ", " + str(cols, "log_channel", 16)
                + ", " + str(cols, "event_category", 16) + ", " + str(cols, "event_code", 32) + ", "
                + str(cols, "user", 64) + ", " + str(cols, "process_name", 256) + ", "
                + str(cols, "parent_process_name", 256) + ", " + str(cols, "command_line", 0) + ", "
                + str(cols, "target", 0) + ", " + str(cols, "outcome", 32) + ", " + cast(cols, "num_args", "INTEGER")
                + ", " + str(cols, "raw_message", 2000) + ", " + cast(cols, "label", "SMALLINT") + ", "
                + str(cols, "label_class", 64) + ", " + str(cols, "label_source", 16) + ", "
                + str(cols, "attack_technique", 16) + ", " + str(cols, "attack_tactic", 64) + ", "
                + str(cols, "source_dataset", 32) + ", coalesce(" + str(cols, "split", 8) + ", 'test'), '" + scenario
                + "', '" + track + "', CASE WHEN p.score_norm IS NULL THEN 'UNSCORED' ELSE 'SCORED' END, "
                + "p.score_norm, p.is_anomaly, CASE WHEN p.score_norm IS NULL THEN NULL ELSE 'PRECOMPUTED' END "
                + "FROM " + ev + " e JOIN uidmap m ON m.scenario = '" + scenario + "' AND m.src_uid = e.event_uid "
                + "LEFT JOIN (SELECT event_uid, any_value(score_norm) AS score_norm, any_value(is_anomaly) AS is_anomaly "
                + "FROM pred_" + scenario + " WHERE model_id = 'ensemble' GROUP BY event_uid) p ON p.event_uid = e.event_uid";
    }

    private static String str(Set<String> cols, String name, int maxLength) {
        if (!cols.contains(name)) {
            return "NULL";
        }
        String value = "CAST(e.\"" + name + "\" AS VARCHAR)";
        return maxLength > 0 ? "left(" + value + ", " + maxLength + ")" : value;
    }

    private static String cast(Set<String> cols, String name, String type) {
        return cols.contains(name) ? "CAST(e.\"" + name + "\" AS " + type + ")" : "NULL";
    }

    private Set<String> columns(String parquetLiteral) throws SQLException {
        Set<String> cols = new HashSet<>();
        try (Statement st = duck.createStatement();
             ResultSet rs = st.executeQuery("DESCRIBE SELECT * FROM read_parquet(" + parquetLiteral + ")")) {
            while (rs.next()) {
                cols.add(rs.getString(1));
            }
        }
        return cols;
    }

    private String parquet(String relative) {
        return literal(artifactDir.resolve(relative));
    }

    private static String literal(Path path) {
        return "'" + path.toAbsolutePath().toString().replace('\\', '/').replace("'", "''") + "'";
    }

    private void exec(String sql) throws SQLException {
        try (Statement st = duck.createStatement()) {
            st.execute(sql);
        }
    }
}
