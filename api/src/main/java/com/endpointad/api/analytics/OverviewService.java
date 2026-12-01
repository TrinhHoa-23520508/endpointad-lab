package com.endpointad.api.analytics;

import com.endpointad.api.alert.AlertRows;
import com.endpointad.api.alert.AlertSummary;
import com.endpointad.api.artifact.ActiveArtifact;
import com.endpointad.api.common.SqlWhere;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import org.springframework.jdbc.core.RowCallbackHandler;
import org.springframework.jdbc.core.namedparam.NamedParameterJdbcTemplate;
import org.springframework.stereotype.Service;

/** GET /overview (FR-OVR-001, FR-OVR-003). */
@Service
public class OverviewService {

    public static final int TOP_N = 5;
    public static final int LATEST_ALERTS = 10;

    /** KPI. */
    public record Kpi(long totalEvents, long anomalies, double anomalyRate, long openAlerts, long criticalAlerts,
                      long hosts, Map<String, Long> scoreSources, Double precision, Double recall) {}

    /** Host có rủi ro cao. */
    public record TopHost(String hostId, long alerts, double riskScore) {}

    /** Technique xuất hiện nhiều nhất trong cảnh báo. */
    public record TopTechnique(String techniqueId, String name, String tactic, long count) {}

    /** Body GET /overview. */
    public record Overview(String scenario, String runId, boolean synthetic, Kpi kpi,
                           Map<String, Long> severityCounts, List<TopHost> topHosts,
                           List<TopTechnique> topTechniques, List<AlertSummary> latestAlerts) {}

    private final NamedParameterJdbcTemplate jdbc;
    private final AlertRows alertRows;
    private final ActiveArtifact artifact;

    public OverviewService(NamedParameterJdbcTemplate jdbc, AlertRows alertRows, ActiveArtifact artifact) {
        this.jdbc = jdbc;
        this.alertRows = alertRows;
        this.artifact = artifact;
    }

    public Overview overview(DashboardScope scope) {
        var active = artifact.current();
        return new Overview(scope.scenario().value(), active.map(ActiveArtifact.ActiveImport::runId).orElse(null),
                active.map(ActiveArtifact.ActiveImport::synthetic).orElse(false), kpi(scope),
                severityCounts(scope), topHosts(scope), topTechniques(scope), latestAlerts(scope));
    }

    private Kpi kpi(DashboardScope scope) {
        SqlWhere ev = scope.events();
        Map<String, Object> e = jdbc.queryForMap("SELECT count(*) AS total, count(*) FILTER (WHERE e.is_anomaly) AS anom, "
                + "count(DISTINCT e.host_id) AS hosts, "
                + "count(*) FILTER (WHERE e.score_status = 'SCORED' AND e.score_source = 'ONLINE') AS online, "
                + "count(*) FILTER (WHERE e.score_status = 'SCORED' AND e.score_source = 'PRECOMPUTED') AS pre, "
                + "count(*) FILTER (WHERE e.score_status = 'UNSCORED') AS unscored, "
                + "count(*) FILTER (WHERE e.is_anomaly AND e.label = 1) AS tp, "
                + "count(*) FILTER (WHERE e.is_anomaly AND e.label = 0) AS fp, "
                + "count(*) FILTER (WHERE NOT e.is_anomaly AND e.label = 1) AS fn FROM event e" + ev.sql(), ev.params());
        SqlWhere al = scope.alerts();
        Map<String, Object> a = jdbc.queryForMap("SELECT count(*) FILTER (WHERE a.status IN ('NEW','ACKNOWLEDGED')) AS open, "
                + "count(*) FILTER (WHERE a.severity = 'CRITICAL') AS critical FROM alert a" + al.sql(), al.params());
        long total = num(e.get("total"));
        long anomalies = num(e.get("anom"));
        Map<String, Long> sources = new LinkedHashMap<>();
        sources.put("ONLINE", num(e.get("online")));
        sources.put("PRECOMPUTED", num(e.get("pre")));
        sources.put("UNSCORED", num(e.get("unscored")));
        boolean labelled = scope.scenario().isArtifactScenario();
        long tp = num(e.get("tp"));
        return new Kpi(total, anomalies, total == 0 ? 0.0 : (double) anomalies / total, num(a.get("open")),
                num(a.get("critical")), num(e.get("hosts")), sources,
                labelled ? ratio(tp, tp + num(e.get("fp"))) : null, labelled ? ratio(tp, tp + num(e.get("fn"))) : null);
    }

    private Map<String, Long> severityCounts(DashboardScope scope) {
        Map<String, Long> counts = new LinkedHashMap<>();
        for (String s : List.of("LOW", "MEDIUM", "HIGH", "CRITICAL")) {
            counts.put(s, 0L);
        }
        SqlWhere al = scope.alerts();
        jdbc.query("SELECT a.severity, count(*) FROM alert a" + al.sql() + " GROUP BY a.severity", al.params(),
                (RowCallbackHandler) rs -> counts.put(rs.getString(1), rs.getLong(2)));
        return counts;
    }

    private List<TopHost> topHosts(DashboardScope scope) {
        SqlWhere al = scope.alerts().param("limit", TOP_N);
        return jdbc.query("SELECT a.host_id, count(*) AS alerts, max(a.max_score) AS risk FROM alert a" + al.sql()
                        + " GROUP BY a.host_id ORDER BY risk DESC, alerts DESC, a.host_id LIMIT :limit", al.params(),
                (rs, i) -> new TopHost(rs.getString(1), rs.getLong(2), rs.getDouble(3)));
    }

    private List<TopTechnique> topTechniques(DashboardScope scope) {
        SqlWhere al = scope.alerts().param("limit", TOP_N);
        return jdbc.query("SELECT t->>'techniqueId' AS tid, max(t->>'name'), max(t->>'tactic'), count(*) AS n "
                        + "FROM alert a CROSS JOIN LATERAL jsonb_array_elements(a.techniques) t" + al.sql()
                        + " GROUP BY tid ORDER BY n DESC, tid LIMIT :limit", al.params(),
                (rs, i) -> new TopTechnique(rs.getString(1), rs.getString(2), rs.getString(3), rs.getLong(4)));
    }

    private List<AlertSummary> latestAlerts(DashboardScope scope) {
        SqlWhere al = scope.alerts().param("limit", LATEST_ALERTS);
        return jdbc.query("SELECT " + AlertRows.COLUMNS + " FROM alert a" + al.sql()
                + " ORDER BY a.last_ts DESC, a.id LIMIT :limit", al.params(), alertRows.mapper());
    }

    private static Double ratio(long num, long den) {
        return den == 0 ? null : (double) num / den;
    }

    private static long num(Object value) {
        return value instanceof Number n ? n.longValue() : 0L;
    }
}
