package com.endpointad.api.artifact;

import com.endpointad.api.common.JsonColumns;
import com.endpointad.api.common.Scenario;
import com.endpointad.api.settings.SettingsService;
import com.fasterxml.jackson.databind.JsonNode;
import java.io.IOException;
import java.io.UncheckedIOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.sql.SQLException;
import java.sql.Timestamp;
import java.time.Clock;
import java.util.ArrayList;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.stream.Stream;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

/**
 * Nạp toàn bộ dữ liệu một artifact trong MỘT giao dịch (FR-ING-001): lỗi giữa chừng → rollback, artifact cũ giữ nguyên.
 * Dữ liệu T1–T3 của artifact khác bị gỡ trong cùng giao dịch (event_uid là khóa chính dùng chung); kích hoạt lại bản cũ
 * sẽ nạp lại từ đĩa.
 */
@Service
public class ArtifactLoader {

    private static final Logger log = LoggerFactory.getLogger(ArtifactLoader.class);

    private final JdbcTemplate jdbc;
    private final PgCopy copy;
    private final ArtifactDirectory directory;
    private final ArtifactDocumentLoader documents;
    private final PrecomputedAlertBuilder alerts;
    private final SettingsService settings;
    private final JsonColumns json;
    private final Clock clock;

    public ArtifactLoader(JdbcTemplate jdbc, PgCopy copy, ArtifactDirectory directory, ArtifactDocumentLoader documents,
                          PrecomputedAlertBuilder alerts, SettingsService settings, JsonColumns json, Clock clock) {
        this.jdbc = jdbc;
        this.copy = copy;
        this.directory = directory;
        this.documents = documents;
        this.alerts = alerts;
        this.settings = settings;
        this.json = json;
        this.clock = clock;
    }

    @Transactional
    public Map<String, Long> load(long importId, Path dir) {
        long started = System.nanoTime();
        purgeOtherArtifacts(importId);
        Map<String, Long> counts = new LinkedHashMap<>();
        counts.put("models", (long) documents.loadRegistry(importId, dir));
        counts.put("documents", (long) documents.loadDocuments(importId, dir));
        Path work = tempDir();
        try (ParquetStager stager = new ParquetStager(dir, work, importId)) {
            loadParquet(importId, dir, stager, counts);
            counts.put("curves", (long) documents.loadCurves(importId, dir));
            counts.put("alerts", buildAlerts(importId, dir));
            counts.put("explanations", (long) loadExplanations(importId, dir, stager));
        } catch (SQLException e) {
            throw new IllegalStateException("DuckDB: " + e.getMessage(), e);
        } finally {
            deleteQuietly(work);
        }
        activate(importId, counts);
        log.info("Artifact import {} loaded in {} ms: {}", importId, (System.nanoTime() - started) / 1_000_000, counts);
        return counts;
    }

    @Transactional
    public void activateExisting(long importId) {
        jdbc.update("UPDATE artifact_import SET active = FALSE WHERE active AND id <> ?", importId);
        jdbc.update("UPDATE artifact_import SET active = TRUE WHERE id = ?", importId);
    }

    private void loadParquet(long importId, Path dir, ParquetStager stager, Map<String, Long> counts)
            throws SQLException {
        long events = 0;
        long predictions = 0;
        for (String scenario : directory.scenarios(dir)) {
            List<Path> csv = stager.stageScenario(scenario, Scenario.ARTIFACT_TRACKS.get(scenario));
            events += copy.copy("event", ParquetStager.EVENT_COLUMNS, csv.get(0));
            predictions += copy.copy("prediction", ParquetStager.PREDICTION_COLUMNS, csv.get(1));
        }
        counts.put("events", events);
        counts.put("predictions", predictions);
        counts.put("shap", copy.copy("shap_value", ParquetStager.SHAP_COLUMNS, stager.stageShap()));
        Path candidates = stager.stageCandidates();
        documents.loadCatalog(dir, stager.candidateTechniques());
        counts.put("attackCandidates", copy.copy("attack_candidate", ParquetStager.CANDIDATE_COLUMNS, candidates));
        jdbc.execute("ANALYZE event");
        jdbc.execute("ANALYZE prediction");
    }

    private long buildAlerts(long importId, Path dir) {
        var current = settings.current();
        long n = 0;
        for (String scenario : directory.scenarios(dir)) {
            n += alerts.build(importId, scenario, Scenario.ARTIFACT_TRACKS.get(scenario), current);
        }
        return n;
    }

    private int loadExplanations(long importId, Path dir, ParquetStager stager) throws SQLException {
        Path file = dir.resolve("llm_explanations.jsonl");
        if (!Files.isRegularFile(file)) {
            return 0;
        }
        List<JsonNode> lines = readJsonLines(file);
        Map<String, List<String>> uidsByScenario = new LinkedHashMap<>();
        lines.forEach(l -> uidsByScenario.computeIfAbsent(l.path("scenario").asText(), k -> new ArrayList<>())
                .add(l.path("event_uid").asText()));
        Map<String, Map<String, String>> dbUids = new LinkedHashMap<>();
        for (var e : uidsByScenario.entrySet()) {
            dbUids.put(e.getKey(), stager.dbUids(e.getKey(), e.getValue()));
        }
        List<Object[]> rows = new ArrayList<>();
        for (JsonNode l : lines) {
            String uid = dbUids.getOrDefault(l.path("scenario").asText(), Map.of()).get(l.path("event_uid").asText());
            if (uid != null) {
                rows.add(explanationRow(importId, uid, l));
            }
        }
        jdbc.batchUpdate("INSERT INTO explanation (alert_id, event_uid, llm_text, prompt_version, llm_model, "
                + "faithfulness, tokens, latency_ms, precomputed, import_id, created_by) "
                + "SELECT (SELECT alert_id FROM event WHERE event_uid = ?), ?, ?::jsonb, ?, ?, ?, ?, ?, TRUE, ?, 'artifact'",
                rows);
        return rows.size();
    }

    private Object[] explanationRow(long importId, String uid, JsonNode l) {
        return new Object[] {uid, uid, json.write(l.path("llm_text")), truncate(l.path("prompt_version").asText("v1"), 16),
            truncate(l.path("llm_model").asText("template"), 128),
            l.path("faithfulness").isNumber() ? l.path("faithfulness").asDouble() : null,
            l.path("tokens").isNumber() ? l.path("tokens").asInt() : null,
            l.path("latency_ms").isNumber() ? l.path("latency_ms").asInt() : null, importId};
    }

    private void purgeOtherArtifacts(long importId) {
        jdbc.update("DELETE FROM alert WHERE import_id IS NOT NULL");
        jdbc.update("DELETE FROM explanation WHERE import_id = ?", importId);
        jdbc.update("DELETE FROM event WHERE import_id IS NOT NULL");
        jdbc.update("DELETE FROM curve WHERE import_id = ?", importId);
        jdbc.update("DELETE FROM artifact_document WHERE import_id = ?", importId);
        jdbc.update("DELETE FROM model_registry WHERE import_id = ?", importId);
    }

    private void activate(long importId, Map<String, Long> counts) {
        jdbc.update("UPDATE artifact_import SET active = FALSE WHERE active AND id <> ?", importId);
        jdbc.update("UPDATE artifact_import SET active = TRUE, status = 'SUCCEEDED', counts = ?::jsonb, error = NULL, "
                + "finished_at = ? WHERE id = ?", json.write(counts), Timestamp.from(clock.instant()), importId);
    }

    private List<JsonNode> readJsonLines(Path file) {
        try (Stream<String> lines = Files.lines(file, StandardCharsets.UTF_8)) {
            return lines.filter(s -> !s.isBlank()).map(json::parse).toList();
        } catch (IOException e) {
            throw new UncheckedIOException(e);
        }
    }

    private static Path tempDir() {
        try {
            return Files.createTempDirectory("ead-import-");
        } catch (IOException e) {
            throw new UncheckedIOException(e);
        }
    }

    private static void deleteQuietly(Path dir) {
        try (Stream<Path> files = Files.walk(dir)) {
            files.sorted(java.util.Comparator.reverseOrder()).forEach(p -> p.toFile().delete());
        } catch (IOException e) {
            log.warn("Cannot delete temp dir {}", dir);
        }
    }

    private static String truncate(String value, int max) {
        return value.length() > max ? value.substring(0, max) : value;
    }
}
