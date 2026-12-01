package com.endpointad.api.alert;

import com.endpointad.api.alertengine.Severity;
import com.endpointad.api.common.ApiException;
import com.endpointad.api.common.Scenario;
import com.endpointad.api.common.SqlWhere;
import com.endpointad.api.common.TimeRange;
import java.util.Arrays;
import java.util.List;
import java.util.Set;
import java.util.regex.Pattern;

/** Bộ lọc GET /alerts và /alerts/export.csv (FR-ALT-001). */
public record AlertFilter(Scenario scenario, TimeRange range, String host, List<String> severities,
                          List<String> statuses, String technique, String topModel, String scoreSource, String q) {

    public static final int MAX_QUERY_LENGTH = 200;
    private static final Pattern TECHNIQUE = Pattern.compile("^T\\d{4}(\\.\\d{3})?$");
    private static final Set<String> SCORE_SOURCES = Set.of("ONLINE", "PRECOMPUTED");

    /** Tham số thô từ query string. */
    public record Raw(String scenario, String from, String to, String host, String severity, String status,
                      String technique, String topModel, String scoreSource, String q) {}

    public static AlertFilter parse(Raw raw) {
        String q = blankToNull(raw.q());
        if (q != null && q.length() > MAX_QUERY_LENGTH) {
            throw ApiException.invalid("q", "<= 200 chars");
        }
        String technique = blankToNull(raw.technique());
        if (technique != null && !TECHNIQUE.matcher(technique).matches()) {
            throw ApiException.invalid("technique", "Txxxx or Txxxx.yyy");
        }
        String scoreSource = blankToNull(raw.scoreSource());
        if (scoreSource != null && !SCORE_SOURCES.contains(scoreSource)) {
            throw ApiException.invalid("scoreSource", "ONLINE|PRECOMPUTED");
        }
        return new AlertFilter(Scenario.parse(raw.scenario()), TimeRange.parse(raw.from(), raw.to()),
                blankToNull(raw.host()), csv("severity", raw.severity(), enumNames(Severity.values())),
                csv("status", raw.status(), enumNames(AlertStatus.values())), technique, blankToNull(raw.topModel()),
                scoreSource, q);
    }

    public SqlWhere toWhere() {
        SqlWhere where = new SqlWhere();
        if (!scenario.isAll()) {
            where.add("a.scenario = :scenario", "scenario", scenario.value());
        }
        where.add("a.last_ts >= :from", "from", range.from())
                .add("a.first_ts < :to", "to", range.to())
                .add("a.host_id = :host", "host", host)
                .add("a.top_model = :topModel", "topModel", topModel)
                .add("a.score_source = :scoreSource", "scoreSource", scoreSource)
                .add("a.techniques @> CAST(:techniqueJson AS jsonb)", "techniqueJson",
                        technique == null ? null : "[{\"techniqueId\":\"" + technique + "\"}]");
        if (!severities.isEmpty()) {
            where.add("a.severity IN (:severities)", "severities", severities);
        }
        if (!statuses.isEmpty()) {
            where.add("a.status IN (:statuses)", "statuses", statuses);
        }
        if (q != null) {
            where.add("EXISTS (SELECT 1 FROM event e WHERE " + AlertRows.EVENT_IN_ALERT
                    + " AND (e.process_name ILIKE :q OR e.command_line ILIKE :q))", "q", SqlWhere.likeContains(q));
        }
        return where;
    }

    private static List<String> csv(String field, String value, Set<String> allowed) {
        if (value == null || value.isBlank()) {
            return List.of();
        }
        List<String> items = Arrays.stream(value.split(",")).map(String::trim).filter(s -> !s.isEmpty()).toList();
        for (String item : items) {
            if (!allowed.contains(item)) {
                throw ApiException.invalid(field, "allowed: " + String.join(",", allowed));
            }
        }
        return items;
    }

    private static Set<String> enumNames(Enum<?>[] values) {
        return Arrays.stream(values).map(Enum::name).collect(java.util.stream.Collectors.toSet());
    }

    private static String blankToNull(String value) {
        return value == null || value.isBlank() ? null : value.trim();
    }
}
