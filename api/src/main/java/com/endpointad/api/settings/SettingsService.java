package com.endpointad.api.settings;

import com.endpointad.api.common.AuditService;
import java.time.Clock;
import java.sql.Timestamp;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

/** Đọc/ghi cài đặt mức độ (FR-SET-001). Dùng chung: api-realtime gọi current() khi tạo cảnh báo. */
@Service
public class SettingsService {

    private final JdbcTemplate jdbc;
    private final AuditService audit;
    private final Clock clock;

    public SettingsService(JdbcTemplate jdbc, AuditService audit, Clock clock) {
        this.jdbc = jdbc;
        this.audit = audit;
        this.clock = clock;
    }

    public AppSettings current() {
        return jdbc.queryForObject("SELECT b1, b2, b3, grouping_window_seconds, updated_at, updated_by "
                        + "FROM app_setting WHERE id = 1",
                (rs, i) -> new AppSettings(rs.getDouble(1), rs.getDouble(2), rs.getDouble(3), rs.getInt(4),
                        rs.getTimestamp(5).toInstant(), rs.getString(6)));
    }

    @Transactional
    public AppSettings update(SettingsUpdate update, String actor) {
        update.validate();
        AppSettings before = current();
        jdbc.update("UPDATE app_setting SET b1 = ?, b2 = ?, b3 = ?, grouping_window_seconds = ?, updated_at = ?, "
                        + "updated_by = ? WHERE id = 1",
                update.b1(), update.b2(), update.b3(), update.groupingWindowSeconds(),
                Timestamp.from(clock.instant()), actor);
        AppSettings after = current();
        audit.record(actor, "SETTINGS_UPDATE", "app_setting", before, after);
        return after;
    }
}
