package com.endpointad.api.analytics;

import com.endpointad.api.artifact.ActiveArtifact;
import com.endpointad.api.common.ApiException;
import com.endpointad.api.common.JsonColumns;
import com.endpointad.api.common.Scenario;
import com.fasterxml.jackson.annotation.JsonInclude;
import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.node.JsonNodeFactory;
import java.time.Instant;
import java.util.ArrayList;
import java.util.Arrays;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.Set;
import java.util.stream.StreamSupport;
import org.springframework.jdbc.core.namedparam.MapSqlParameterSource;
import org.springframework.jdbc.core.namedparam.NamedParameterJdbcTemplate;
import org.springframework.stereotype.Service;

/** So sánh mô hình từ artifact active (FR-CMP-001..003, BR-08: chỉ đọc, không tính lại metric). */
@Service
public class ModelComparisonService {

    private static final Set<String> VARIANTS = Set.of("full", "dedup");
    private static final Set<String> CURVE_TYPES = Set.of("roc", "pr");

    /** Một mô hình trong registry. */
    public record ModelEntry(String modelId, String track, String family, boolean supervised, Double tau,
                             String policy, String status, String reason, JsonNode weights) {}

    /** Body GET /models. */
    public record Models(String runId, String contractVersion, boolean synthetic, Instant importedAt,
                         List<ModelEntry> models) {}

    /** Giá trị metric mean ± std hoặc N/A kèm lý do (BR-14). */
    @JsonInclude(JsonInclude.Include.NON_NULL)
    public record MetricValue(Double mean, Double std, String status, String reason) {}

    /** Một dòng bảng metric. */
    public record MetricRow(String modelId, int nSeeds, String status, String reason, Map<String, MetricValue> metrics) {}

    /** Body GET /metrics. */
    public record Metrics(String scenario, String variant, String policy, List<String> metricNames,
                          List<MetricRow> rows, List<Map<String, Object>> perTechnique) {}

    /** Đường cong một mô hình. */
    public record CurveSeries(String modelId, String type, Double auc, JsonNode points) {}

    /** Body GET /curves. */
    public record Curves(List<CurveSeries> series) {}

    /** Một ngưỡng trong lưới nhầm lẫn; tỉ lệ null khi mẫu số 0 (BR-14). */
    public record GridRow(double threshold, long tp, long fp, long tn, long fn, Double precision, Double recall,
                          Double f1, Double fpr) {}

    /** Body GET /confusion-grid. */
    public record ConfusionGrid(String modelId, Double tau, List<GridRow> rows) {}

    private final NamedParameterJdbcTemplate jdbc;
    private final ActiveArtifact artifact;
    private final JsonColumns json;

    public ModelComparisonService(NamedParameterJdbcTemplate jdbc, ActiveArtifact artifact, JsonColumns json) {
        this.jdbc = jdbc;
        this.artifact = artifact;
        this.json = json;
    }

    public Models models() {
        var active = artifact.current();
        if (active.isEmpty()) {
            return new Models(null, null, false, null, List.of());
        }
        List<ModelEntry> models = jdbc.query("SELECT model_id, track, family, supervised, tau, threshold_policy, "
                        + "status, reason, weights::text FROM model_registry WHERE import_id = :id "
                        + "ORDER BY track, family, model_id", Map.of("id", active.get().id()),
                (rs, i) -> new ModelEntry(rs.getString(1), rs.getString(2), rs.getString(3), rs.getBoolean(4),
                        (Double) rs.getObject(5), rs.getString(6), rs.getString(7), rs.getString(8),
                        json.parse(rs.getString(9))));
        var a = active.get();
        return new Models(a.runId(), a.contractVersion(), a.synthetic(), a.importedAt(), models);
    }

    public Metrics metrics(String scenarioParam, String variantParam) {
        Scenario scenario = artifactScenario(scenarioParam);
        String variant = variantParam == null || variantParam.isBlank() ? "full" : variantParam;
        if (!VARIANTS.contains(variant)) {
            throw ApiException.invalid("variant", "full|dedup");
        }
        JsonNode doc = artifact.document("metrics").orElse(JsonNodeFactory.instance.objectNode());
        List<String> names = textList(doc.path("metric_names"));
        List<MetricRow> rows = new ArrayList<>();
        String policy = null;
        for (JsonNode agg : doc.path("aggregate")) {
            if (scenario.value().equals(agg.path("scenario").asText()) && variant.equals(agg.path("variant").asText())) {
                rows.add(metricRow(agg, names));
                policy = policy == null ? textOrNull(agg.path("policy")) : policy;
            }
        }
        return new Metrics(scenario.value(), variant, policy, names, rows, perTechnique(doc, scenario.value()));
    }

    public Curves curves(String scenarioParam, String modelsParam, String typeParam) {
        Scenario scenario = artifactScenario(scenarioParam);
        String type = typeParam == null || typeParam.isBlank() ? "roc" : typeParam.toLowerCase();
        if (!CURVE_TYPES.contains(type)) {
            throw ApiException.invalid("type", "roc|pr");
        }
        MapSqlParameterSource params = new MapSqlParameterSource("scenario", scenario.value())
                .addValue("type", type.toUpperCase());
        String modelFilter = "";
        if (modelsParam != null && !modelsParam.isBlank()) {
            params.addValue("models", Arrays.stream(modelsParam.split(",")).map(String::trim).toList());
            modelFilter = " AND c.model_id IN (:models)";
        }
        JsonNode metrics = artifact.document("metrics").orElse(JsonNodeFactory.instance.objectNode());
        String aucMetric = type.equals("roc") ? "auc_roc" : "auc_pr";
        List<CurveSeries> series = jdbc.query("SELECT c.model_id, c.points::text FROM curve c JOIN artifact_import i "
                        + "ON i.id = c.import_id WHERE i.active AND c.scenario = :scenario AND c.type = :type"
                        + modelFilter + " ORDER BY c.model_id", params,
                (rs, i) -> new CurveSeries(rs.getString(1), type,
                        aucOf(metrics, scenario.value(), rs.getString(1), aucMetric), json.parse(rs.getString(2))));
        return new Curves(series);
    }

    public ConfusionGrid confusionGrid(String scenarioParam, String modelParam) {
        Scenario scenario = artifactScenario(scenarioParam);
        String model = modelParam == null || modelParam.isBlank() ? "ensemble" : modelParam;
        JsonNode points = jdbc.query("SELECT c.points::text FROM curve c JOIN artifact_import i ON i.id = c.import_id "
                        + "WHERE i.active AND c.scenario = :scenario AND c.model_id = :model AND c.type = 'CONF_GRID'",
                Map.of("scenario", scenario.value(), "model", model), (rs, i) -> json.parse(rs.getString(1)))
                .stream().findFirst().orElseThrow(() -> ApiException.notFound("lưới nhầm lẫn"));
        List<GridRow> rows = StreamSupport.stream(points.spliterator(), false).map(ModelComparisonService::gridRow)
                .toList();
        var tau = artifact.tau(scenario.artifactTrack().orElseThrow(), model);
        return new ConfusionGrid(model, tau.isPresent() ? tau.getAsDouble() : null, rows);
    }

    public JsonNode document(String name) {
        return artifact.document(name).orElseThrow(() -> ApiException.notFound(name));
    }

    /** AUC từ metrics.json (aggregate, variant full, mean) – đúng giá trị bảng metric (FR-CMP-002). */
    private static Double aucOf(JsonNode metrics, String scenario, String modelId, String metric) {
        for (JsonNode agg : metrics.path("aggregate")) {
            if (scenario.equals(agg.path("scenario").asText()) && "full".equals(agg.path("variant").asText())
                    && modelId.equals(agg.path("model_id").asText())) {
                JsonNode mean = agg.path("metrics").path(metric).path("mean");
                return mean.isNumber() ? mean.asDouble() : null;
            }
        }
        return null;
    }

    static GridRow gridRow(JsonNode p) {
        long tp = p.path("tp").asLong();
        long fp = p.path("fp").asLong();
        long tn = p.path("tn").asLong();
        long fn = p.path("fn").asLong();
        Double precision = ratio(tp, tp + fp);
        Double recall = ratio(tp, tp + fn);
        Double f1 = precision == null || recall == null || precision + recall == 0 ? null
                : 2 * precision * recall / (precision + recall);
        return new GridRow(p.path("threshold").asDouble(), tp, fp, tn, fn, precision, recall, f1, ratio(fp, fp + tn));
    }

    private static Double ratio(long num, long den) {
        return den == 0 ? null : (double) num / den;
    }

    private static MetricRow metricRow(JsonNode agg, List<String> names) {
        Map<String, MetricValue> metrics = new LinkedHashMap<>();
        JsonNode m = agg.path("metrics");
        String rowReason = textOrNull(agg.path("reason"));
        for (String name : names) {
            JsonNode v = m.path(name);
            Double mean = v.path("mean").isNumber() ? v.path("mean").asDouble() : null;
            Double std = v.path("std").isNumber() ? v.path("std").asDouble() : null;
            String reason = textOrNull(v.path("reason"));
            metrics.put(name, mean == null ? new MetricValue(null, null, "N/A", reason == null ? rowReason : reason)
                    : new MetricValue(mean, std, "OK", null));
        }
        return new MetricRow(agg.path("model_id").asText(), agg.path("n_seeds").asInt(),
                agg.path("status").asText("OK"), rowReason, metrics);
    }

    private List<Map<String, Object>> perTechnique(JsonNode doc, String scenario) {
        List<Map<String, Object>> rows = new ArrayList<>();
        for (JsonNode p : doc.path("per_technique")) {
            if (!scenario.equals(p.path("scenario").asText())) {
                continue;
            }
            Map<String, Object> row = new LinkedHashMap<>();
            row.put("modelId", p.path("model_id").asText());
            row.put("techniqueId", p.path("technique_id").asText());
            row.put("tactic", textOrNull(p.path("tactic")));
            row.put("nEvents", p.path("n_events").asLong());
            row.put("nDetected", p.path("n_detected").asLong());
            row.put("recall", p.path("recall").isNumber() ? p.path("recall").asDouble() : null);
            row.put("leakageFlag", p.path("leakage_flag").asBoolean(false));
            rows.add(row);
        }
        return rows;
    }

    private static Scenario artifactScenario(String raw) {
        Scenario scenario = Scenario.parse(raw);
        if (!scenario.isArtifactScenario()) {
            throw ApiException.invalid("scenario", "T1|T2|T3");
        }
        return scenario;
    }

    private static List<String> textList(JsonNode array) {
        List<String> out = new ArrayList<>();
        array.forEach(n -> out.add(n.asText()));
        return out;
    }

    private static String textOrNull(JsonNode node) {
        return node == null || node.isMissingNode() || node.isNull() ? null : node.asText();
    }
}
