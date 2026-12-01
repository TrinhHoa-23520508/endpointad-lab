package com.endpointad.api.alert;

import com.endpointad.api.common.ApiException;
import com.endpointad.api.common.AuditService;
import com.endpointad.api.common.ErrorCode;
import com.endpointad.api.realtime.RealtimePublisher;
import java.sql.Timestamp;
import java.time.Clock;
import java.util.ArrayList;
import java.util.List;
import java.util.Map;
import java.util.UUID;
import org.springframework.jdbc.core.namedparam.NamedParameterJdbcTemplate;
import org.springframework.stereotype.Service;
import org.springframework.transaction.support.TransactionTemplate;

/** Phân loại cảnh báo theo máy trạng thái §6.1 (FR-ALT-003): lịch sử + audit + phát /topic/alerts. */
@Service
public class AlertStatusService {

    public static final int MAX_NOTE_LENGTH = 500;
    public static final int MAX_BATCH = 100;

    /** Body PATCH /alerts/{id}/status. */
    public record StatusChange(String status, String note) {

        AlertStatus validatedTarget() {
            AlertStatus target = parse(status);
            if (note != null && note.length() > MAX_NOTE_LENGTH) {
                throw ApiException.invalid("note", "<= 500 chars");
            }
            if (target.requiresNote() && (note == null || note.isBlank())) {
                throw ApiException.invalid("note", "required for FALSE_POSITIVE");
            }
            return target;
        }

        private static AlertStatus parse(String status) {
            try {
                return AlertStatus.valueOf(status == null ? "" : status);
            } catch (IllegalArgumentException e) {
                throw ApiException.invalid("status", "ACKNOWLEDGED|RESOLVED|FALSE_POSITIVE");
            }
        }
    }

    /** Body POST /alerts/status:batch. */
    public record BatchChange(List<UUID> ids, String status, String note) {}

    /** Kết quả batch. */
    public record BatchResult(List<UUID> updated, List<Failure> failed) {}

    /** Một cảnh báo không cập nhật được. */
    public record Failure(UUID id, String code) {}

    private final NamedParameterJdbcTemplate jdbc;
    private final TransactionTemplate tx;
    private final AlertQueryService queries;
    private final AuditService audit;
    private final RealtimePublisher publisher;
    private final Clock clock;

    public AlertStatusService(NamedParameterJdbcTemplate jdbc, TransactionTemplate tx, AlertQueryService queries,
                              AuditService audit, RealtimePublisher publisher, Clock clock) {
        this.jdbc = jdbc;
        this.tx = tx;
        this.queries = queries;
        this.audit = audit;
        this.publisher = publisher;
        this.clock = clock;
    }

    public AlertSummary change(UUID id, StatusChange change, String actor) {
        AlertStatus target = change.validatedTarget();
        ChangeOutcome outcome = tx.execute(status -> applyChange(id, target, change.note(), actor));
        if (outcome.changed()) {
            publisher.publishAlert(RealtimePublisher.AlertChange.UPDATED, outcome.alert());
        }
        return outcome.alert();
    }

    public BatchResult changeBatch(BatchChange batch, String actor) {
        if (batch.ids() == null || batch.ids().isEmpty() || batch.ids().size() > MAX_BATCH) {
            throw ApiException.invalid("ids", "1..100 ids");
        }
        StatusChange change = new StatusChange(batch.status(), batch.note());
        change.validatedTarget();
        List<UUID> updated = new ArrayList<>();
        List<Failure> failed = new ArrayList<>();
        for (UUID id : batch.ids()) {
            try {
                change(id, change, actor);
                updated.add(id);
            } catch (ApiException e) {
                failed.add(new Failure(id, e.code().name()));
            }
        }
        return new BatchResult(updated, failed);
    }

    private record ChangeOutcome(AlertSummary alert, boolean changed) {}

    private ChangeOutcome applyChange(UUID id, AlertStatus target, String note, String actor) {
        AlertStatus current = lockStatus(id);
        if (current == target) {
            return new ChangeOutcome(queries.summary(id), false);
        }
        if (!current.canTransitionTo(target)) {
            throw new ApiException(ErrorCode.ALERT_INVALID_STATE,
                    "Không thể chuyển cảnh báo từ " + current + " sang " + target);
        }
        AlertSummary before = queries.summary(id);
        Map<String, Object> params = new java.util.HashMap<>();
        params.put("id", id);
        params.put("status", target.name());
        params.put("note", note == null || note.isBlank() ? null : note);
        params.put("now", Timestamp.from(clock.instant()));
        params.put("actor", actor);
        params.put("from", current.name());
        jdbc.update("UPDATE alert SET status = :status, note = COALESCE(:note, note), version = version + 1, "
                + "updated_at = :now WHERE id = :id", params);
        jdbc.update("INSERT INTO alert_status_history (alert_id, ts, actor, from_status, to_status, note) "
                + "VALUES (:id, :now, :actor, :from, :status, :note)", params);
        AlertSummary after = queries.summary(id);
        audit.record(actor, "ALERT_STATUS_CHANGE", "alert:" + id,
                Map.of("status", before.status()), Map.of("status", after.status(), "note", String.valueOf(note)));
        return new ChangeOutcome(after, true);
    }

    private AlertStatus lockStatus(UUID id) {
        return jdbc.query("SELECT status FROM alert WHERE id = :id FOR UPDATE", Map.of("id", id),
                        (rs, i) -> AlertStatus.valueOf(rs.getString(1)))
                .stream().findFirst().orElseThrow(() -> ApiException.notFound("cảnh báo"));
    }
}
