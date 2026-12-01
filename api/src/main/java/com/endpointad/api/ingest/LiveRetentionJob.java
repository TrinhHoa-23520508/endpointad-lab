package com.endpointad.api.ingest;

import java.sql.Timestamp;
import java.time.Clock;
import java.time.Duration;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.scheduling.annotation.Scheduled;
import org.springframework.stereotype.Component;

/** Sự kiện LIVE giữ 7 ngày (SRS 3.15); cảnh báo không xóa (lịch sử). */
@Component
public class LiveRetentionJob {

    public static final Duration RETENTION = Duration.ofDays(7);
    private static final Logger log = LoggerFactory.getLogger(LiveRetentionJob.class);

    private final JdbcTemplate jdbc;
    private final Clock clock;

    public LiveRetentionJob(JdbcTemplate jdbc, Clock clock) {
        this.jdbc = jdbc;
        this.clock = clock;
    }

    @Scheduled(fixedDelay = 3_600_000, initialDelay = 300_000)
    public void deleteExpiredLiveEvents() {
        int deleted = jdbc.update("DELETE FROM event WHERE scenario = ? AND created_at < ?", IngestService.LIVE,
                Timestamp.from(clock.instant().minus(RETENTION)));
        if (deleted > 0) {
            log.info("Deleted {} LIVE events older than 7 days", deleted);
        }
    }
}
