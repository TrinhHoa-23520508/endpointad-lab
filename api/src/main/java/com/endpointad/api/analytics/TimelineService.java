package com.endpointad.api.analytics;

import com.endpointad.api.common.SqlWhere;
import java.sql.Timestamp;
import java.time.Duration;
import java.time.Instant;
import java.util.ArrayList;
import java.util.HashMap;
import java.util.List;
import java.util.Map;
import org.springframework.jdbc.core.RowCallbackHandler;
import org.springframework.jdbc.core.namedparam.NamedParameterJdbcTemplate;
import org.springframework.stereotype.Service;

/** GET /timeline: sự kiện, bất thường, cảnh báo theo bucket, điền 0 cho bucket trống (FR-OVR-002). */
@Service
public class TimelineService {

    /** Một bucket. */
    public record Point(Instant ts, long events, long anomalies, long alerts, long critical) {}

    /** Body GET /timeline. */
    public record Timeline(String bucket, List<Point> points) {}

    private record Counts(long events, long anomalies, long alerts) {}

    private final NamedParameterJdbcTemplate jdbc;

    public TimelineService(NamedParameterJdbcTemplate jdbc) {
        this.jdbc = jdbc;
    }

    public Timeline timeline(DashboardScope scope, String requestedBucket) {
        SqlWhere ev = scope.events();
        Map<String, Object> bounds = jdbc.queryForMap("SELECT min(e.ts) AS lo, max(e.ts) AS hi FROM event e" + ev.sql(),
                ev.params());
        Instant lo = scope.range().from() != null ? scope.range().from() : instant(bounds.get("lo"));
        Instant hi = scope.range().to() != null ? scope.range().to() : instant(bounds.get("hi"));
        if (lo == null || hi == null) {
            return new Timeline(TimelineBucket.choose(requestedBucket, Duration.ZERO).label(), List.of());
        }
        TimelineBucket bucket = TimelineBucket.choose(requestedBucket, Duration.between(lo, hi));
        Map<Long, long[]> counts = new HashMap<>();
        String bucketExpr = "floor(extract(epoch FROM %s) / :bucket)::bigint";
        ev.param("bucket", bucket.seconds());
        jdbc.query("SELECT " + bucketExpr.formatted("e.ts") + " AS b, count(*), count(*) FILTER (WHERE e.is_anomaly) "
                + "FROM event e" + ev.sql() + " GROUP BY b", ev.params(), (RowCallbackHandler) rs -> {
                    long[] c = counts.computeIfAbsent(rs.getLong(1), k -> new long[4]);
                    c[0] = rs.getLong(2);
                    c[1] = rs.getLong(3);
                });
        SqlWhere al = scope.alerts().param("bucket", bucket.seconds());
        jdbc.query("SELECT " + bucketExpr.formatted("a.first_ts") + " AS b, count(*), "
                + "count(*) FILTER (WHERE a.severity = 'CRITICAL') FROM alert a" + al.sql() + " GROUP BY b", al.params(),
                (RowCallbackHandler) rs -> {
                    long[] c = counts.computeIfAbsent(rs.getLong(1), k -> new long[4]);
                    c[2] = rs.getLong(2);
                    c[3] = rs.getLong(3);
                });
        return new Timeline(bucket.label(), fill(lo, hi, bucket.seconds(), counts));
    }

    private static List<Point> fill(Instant lo, Instant hi, long bucketSeconds, Map<Long, long[]> counts) {
        long first = Math.floorDiv(lo.getEpochSecond(), bucketSeconds);
        long last = Math.floorDiv(hi.getEpochSecond(), bucketSeconds);
        List<Point> points = new ArrayList<>();
        for (long b = first; b <= last && points.size() < TimelineBucket.MAX_POINTS; b++) {
            long[] c = counts.getOrDefault(b, new long[4]);
            points.add(new Point(Instant.ofEpochSecond(b * bucketSeconds), c[0], c[1], c[2], c[3]));
        }
        return points;
    }

    private static Instant instant(Object value) {
        return value instanceof Timestamp t ? t.toInstant() : null;
    }
}
