package com.endpointad.api.analytics;

import com.endpointad.api.artifact.ActiveArtifact;
import com.endpointad.api.common.ApiException;
import com.endpointad.api.common.SqlWhere;
import com.fasterxml.jackson.annotation.JsonInclude;
import com.fasterxml.jackson.databind.JsonNode;
import java.util.ArrayList;
import java.util.List;
import java.util.Map;
import org.springframework.jdbc.core.namedparam.NamedParameterJdbcTemplate;
import org.springframework.stereotype.Service;

/** Heatmap ATT&CK: đếm cảnh báo (FR-ATK-001) hoặc Phát hiện/Bỏ sót T3 (FR-ATK-002). */
@Service
public class AttackHeatmapService {

    public static final List<String> ENTERPRISE_TACTICS = List.of("Initial Access", "Execution", "Persistence",
            "Privilege Escalation", "Defense Evasion", "Credential Access", "Discovery", "Lateral Movement",
            "Collection", "Command and Control", "Exfiltration", "Impact");
    private static final String COVERAGE_SCENARIO = "T3";
    private static final String COVERAGE_MODEL = "ensemble";

    /** Một ô technique. */
    public record Cell(String tactic, String techniqueId, String name, long count, Long detected, Long missed,
                       Double recall, boolean leakageFlag, String url) {}

    /** Body GET /attack/heatmap. */
    @JsonInclude(JsonInclude.Include.NON_NULL)
    public record Heatmap(String mode, List<String> tactics, List<Cell> cells, String note) {}

    private record TechniqueInfo(String name, String tactic, String url) {}

    private final NamedParameterJdbcTemplate jdbc;
    private final ActiveArtifact artifact;

    public AttackHeatmapService(NamedParameterJdbcTemplate jdbc, ActiveArtifact artifact) {
        this.jdbc = jdbc;
        this.artifact = artifact;
    }

    public Heatmap heatmap(String mode, DashboardScope scope) {
        String m = mode == null || mode.isBlank() ? "count" : mode;
        return switch (m) {
            case "count" -> new Heatmap(m, ENTERPRISE_TACTICS, countCells(scope), null);
            case "coverage" -> coverage(scope);
            default -> throw ApiException.invalid("mode", "count|coverage");
        };
    }

    private List<Cell> countCells(DashboardScope scope) {
        SqlWhere al = scope.alerts();
        String confidence = "t->>'confidence' IN ('HIGH','MEDIUM')";
        String where = al.sql().isEmpty() ? " WHERE " + confidence : al.sql() + " AND " + confidence;
        return jdbc.query("SELECT t->>'techniqueId' AS tid, coalesce(at.tactic, max(t->>'tactic')) AS tactic, "
                        + "coalesce(at.name, max(t->>'name')) AS name, count(DISTINCT a.id) AS n, at.url "
                        + "FROM alert a CROSS JOIN LATERAL jsonb_array_elements(a.techniques) t "
                        + "LEFT JOIN attack_technique at ON at.technique_id = t->>'techniqueId'" + where
                        + " GROUP BY tid, at.tactic, at.name, at.url ORDER BY n DESC, tid", al.params(),
                (rs, i) -> new Cell(rs.getString("tactic"), rs.getString("tid"), rs.getString("name"),
                        rs.getLong("n"), null, null, null, false, rs.getString("url")));
    }

    private Heatmap coverage(DashboardScope scope) {
        if (!COVERAGE_SCENARIO.equals(scope.scenario().value())) {
            return new Heatmap("coverage", ENTERPRISE_TACTICS, List.of(), "Chỉ T3");
        }
        List<Cell> cells = new ArrayList<>();
        Map<String, TechniqueInfo> catalog = catalog();
        JsonNode perTechnique = artifact.document("metrics").map(d -> d.path("per_technique")).orElse(null);
        if (perTechnique != null) {
            for (JsonNode p : perTechnique) {
                if (COVERAGE_SCENARIO.equals(p.path("scenario").asText())
                        && COVERAGE_MODEL.equals(p.path("model_id").asText())) {
                    cells.add(coverageCell(p, catalog.get(p.path("technique_id").asText())));
                }
            }
        }
        return new Heatmap("coverage", ENTERPRISE_TACTICS, cells, null);
    }

    private static Cell coverageCell(JsonNode p, TechniqueInfo info) {
        long total = p.path("n_events").asLong();
        long detected = p.path("n_detected").asLong();
        Double recall = p.path("recall").isNumber() ? p.path("recall").asDouble() : null;
        String tactic = info != null ? info.tactic() : p.path("tactic").asText(null);
        return new Cell(tactic, p.path("technique_id").asText(), info == null ? null : info.name(), total, detected,
                total - detected, recall, p.path("leakage_flag").asBoolean(false), info == null ? null : info.url());
    }

    private Map<String, TechniqueInfo> catalog() {
        Map<String, TechniqueInfo> map = new java.util.HashMap<>();
        jdbc.query("SELECT technique_id, name, tactic, url FROM attack_technique", Map.of(),
                (org.springframework.jdbc.core.RowCallbackHandler) rs -> map.put(rs.getString(1),
                        new TechniqueInfo(rs.getString(2), rs.getString(3), rs.getString(4))));
        return map;
    }
}
