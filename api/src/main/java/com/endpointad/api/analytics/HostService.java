package com.endpointad.api.analytics;

import com.endpointad.api.alert.AlertRows;
import com.endpointad.api.alert.AlertSummary;
import com.endpointad.api.alertengine.SeverityBoundaries;
import com.endpointad.api.alertengine.SeverityClassifier;
import com.endpointad.api.artifact.ActiveArtifact;
import com.endpointad.api.common.ApiException;
import com.endpointad.api.common.PageRequestParams;
import com.endpointad.api.common.PageResponse;
import com.endpointad.api.common.SqlWhere;
import java.time.Instant;
import java.util.List;
import java.util.Map;
import java.util.OptionalDouble;
import com.endpointad.api.settings.SettingsService;
import org.springframework.jdbc.core.namedparam.NamedParameterJdbcTemplate;
import org.springframework.stereotype.Service;

/** GET /hosts (FR-HST-001) và /hosts/{id}/timeline (FR-HST-002). */
@Service
public class HostService {

    public static final int MAX_TIMELINE_POINTS = 5_000;
    public static final int MAX_HOST_ALERTS = 500;
    public static final Map<String, String> SORTS = Map.of("riskScore", "risk_score", "events", "events",
            "anomalies", "anomalies", "alerts", "alerts", "openAlerts", "open_alerts", "lastSeen", "last_seen",
            "hostId", "host_id", "maxSeverity", "max_sev");
    private static final String[] SEVERITY_BY_RANK = {null, "LOW", "MEDIUM", "HIGH", "CRITICAL"};
    private static final String SEVERITY_RANK = "CASE a.severity WHEN 'LOW' THEN 1 WHEN 'MEDIUM' THEN 2 "
            + "WHEN 'HIGH' THEN 3 WHEN 'CRITICAL' THEN 4 END";

    /** Một dòng bảng host. */
    public record HostRow(String hostId, String osFamily, long events, long anomalies, long alerts, long openAlerts,
                          String maxSeverity, Double riskScore, Instant lastSeen) {}

    /** Một điểm scatter. */
    public record TimelinePoint(Instant ts, String eventUid, Double ensemble, Boolean isAnomaly, String eventCode,
                                String processName, String severity) {}

    /** Body /hosts/{id}/timeline. */
    public record HostTimeline(String hostId, Double tau, List<TimelinePoint> points, List<AlertSummary> alerts) {}

    private final NamedParameterJdbcTemplate jdbc;
    private final AlertRows alertRows;
    private final ActiveArtifact artifact;
    private final SettingsService settings;

    public HostService(NamedParameterJdbcTemplate jdbc, AlertRows alertRows, ActiveArtifact artifact,
                       SettingsService settings) {
        this.jdbc = jdbc;
        this.alertRows = alertRows;
        this.artifact = artifact;
        this.settings = settings;
    }

    public PageResponse<HostRow> hosts(DashboardScope scope, PageRequestParams paging) {
        SqlWhere ev = scope.events();
        SqlWhere al = scope.alerts();
        String sql = "WITH ev AS (SELECT e.host_id, max(e.os_family) AS os_family, count(*) AS events, "
                + "count(*) FILTER (WHERE e.is_anomaly) AS anomalies, max(e.ensemble) AS risk_score, "
                + "max(e.ts) AS last_seen FROM event e" + ev.sql() + " GROUP BY e.host_id), "
                + "al AS (SELECT a.host_id, count(*) AS alerts, "
                + "count(*) FILTER (WHERE a.status IN ('NEW','ACKNOWLEDGED')) AS open_alerts, "
                + "max(" + SEVERITY_RANK + ") AS max_sev FROM alert a" + al.sql() + " GROUP BY a.host_id) "
                + "SELECT ev.*, coalesce(al.alerts, 0) AS alerts, coalesce(al.open_alerts, 0) AS open_alerts, "
                + "coalesce(al.max_sev, 0) AS max_sev FROM ev LEFT JOIN al ON al.host_id = ev.host_id";
        var params = ev.params().addValues(al.params().getValues());
        Long total = jdbc.queryForObject("SELECT count(*) FROM (" + sql + ") x", params, Long.class);
        params.addValue("limit", paging.size()).addValue("offset", paging.offset());
        List<HostRow> rows = jdbc.query("SELECT * FROM (" + sql + ") x ORDER BY " + paging.orderBy()
                        + ", host_id LIMIT :limit OFFSET :offset", params,
                (rs, i) -> new HostRow(rs.getString("host_id"), rs.getString("os_family"), rs.getLong("events"),
                        rs.getLong("anomalies"), rs.getLong("alerts"), rs.getLong("open_alerts"),
                        SEVERITY_BY_RANK[rs.getInt("max_sev")], (Double) rs.getObject("risk_score"),
                        rs.getTimestamp("last_seen").toInstant()));
        return PageResponse.of(rows, paging, total == null ? 0 : total);
    }

    public HostTimeline timeline(String hostId, DashboardScope scope) {
        Boolean exists = jdbc.queryForObject("SELECT EXISTS (SELECT 1 FROM event WHERE host_id = :host)",
                Map.of("host", hostId), Boolean.class);
        if (!Boolean.TRUE.equals(exists)) {
            throw ApiException.notFound("host");
        }
        String track = jdbc.queryForObject("SELECT max(track) FROM event WHERE host_id = :host", Map.of("host", hostId),
                String.class);
        OptionalDouble tau = track == null ? OptionalDouble.empty() : artifact.tauEns(track);
        Double tauValue = tau.isPresent() ? tau.getAsDouble() : null;
        return new HostTimeline(hostId, tauValue, points(hostId, scope, tauValue), alerts(hostId, scope));
    }

    private List<TimelinePoint> points(String hostId, DashboardScope scope, Double tau) {
        SeverityBoundaries boundaries = settings.current().boundaries();
        SqlWhere ev = scope.events().add("e.host_id = :host", "host", hostId);
        Long normals = jdbc.queryForObject("SELECT count(*) FROM event e" + ev.sql()
                + " AND NOT coalesce(e.is_anomaly, false)", ev.params(), Long.class);
        Long anomalies = jdbc.queryForObject("SELECT count(*) FROM event e" + ev.sql() + " AND e.is_anomaly",
                ev.params(), Long.class);
        long budget = Math.max(0, MAX_TIMELINE_POINTS - (anomalies == null ? 0 : anomalies));
        long n = normals == null ? 0 : normals;
        long step = budget == 0 ? Long.MAX_VALUE : Math.max(1, (n + budget - 1) / budget);
        ev.param("step", step);
        return jdbc.query("SELECT * FROM (SELECT e.ts, e.event_uid, e.ensemble, e.is_anomaly, e.event_code, "
                        + "e.process_name, row_number() OVER (PARTITION BY coalesce(e.is_anomaly, false) "
                        + "ORDER BY e.ts) AS rn FROM event e" + ev.sql() + ") x "
                        + "WHERE coalesce(x.is_anomaly, false) OR (x.rn - 1) % :step = 0 ORDER BY x.ts", ev.params(),
                (rs, i) -> {
                    Double ensemble = (Double) rs.getObject(3);
                    Boolean isAnomaly = (Boolean) rs.getObject(4);
                    String severity = Boolean.TRUE.equals(isAnomaly) && ensemble != null && tau != null
                            ? SeverityClassifier.classify(ensemble, tau, boundaries).name() : null;
                    return new TimelinePoint(rs.getTimestamp(1).toInstant(), rs.getString(2), ensemble, isAnomaly,
                            rs.getString(5), rs.getString(6), severity);
                });
    }

    private List<AlertSummary> alerts(String hostId, DashboardScope scope) {
        SqlWhere al = scope.alerts().add("a.host_id = :host", "host", hostId).param("limit", MAX_HOST_ALERTS);
        return jdbc.query("SELECT " + AlertRows.COLUMNS + " FROM alert a" + al.sql()
                + " ORDER BY a.last_ts DESC LIMIT :limit", al.params(), alertRows.mapper());
    }
}
