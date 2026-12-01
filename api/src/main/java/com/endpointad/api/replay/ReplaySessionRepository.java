package com.endpointad.api.replay;

import com.endpointad.api.scoring.ScoringService.ScoringMode;
import com.fasterxml.jackson.core.JsonProcessingException;
import com.fasterxml.jackson.core.type.TypeReference;
import com.fasterxml.jackson.databind.ObjectMapper;
import java.sql.ResultSet;
import java.sql.SQLException;
import java.sql.Timestamp;
import java.time.Instant;
import java.util.List;
import java.util.Optional;
import java.util.UUID;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Repository;
import org.springframework.transaction.annotation.Transactional;

/** Lưu ReplaySession (bảng replay_session) để phiên sống sót qua khởi động lại. */
@Repository
public class ReplaySessionRepository {

    private static final String COLUMNS = "id, owner, scenario, track, speed, scoring_mode, state, cursor, total, "
            + "sim_time, import_id, injections, created_at, stopped_at";
    private static final TypeReference<List<ReplaySession.Injection>> INJECTIONS = new TypeReference<>() {};

    private final JdbcTemplate jdbc;
    private final ObjectMapper mapper;

    public ReplaySessionRepository(JdbcTemplate jdbc, ObjectMapper mapper) {
        this.jdbc = jdbc;
        this.mapper = mapper;
    }

    public void insert(ReplaySession s) {
        jdbc.update("INSERT INTO replay_session (" + COLUMNS + ") VALUES (?,?,?,?,?,?,?,?,?,?,?,?::jsonb,?,?)",
                s.id(), s.owner(), s.scenario(), s.track(), s.speed(), s.scoringMode().name(), s.state().name(),
                s.cursor(), s.total(), ts(s.simTime()), s.importId(), json(s.injections()), ts(s.createdAt()),
                ts(s.stoppedAt()));
    }

    public void update(ReplaySession s) {
        jdbc.update("UPDATE replay_session SET speed = ?, state = ?, cursor = ?, total = ?, sim_time = ?, "
                        + "injections = ?::jsonb, stopped_at = ? WHERE id = ?",
                s.speed(), s.state().name(), s.cursor(), s.total(), ts(s.simTime()), json(s.injections()),
                ts(s.stoppedAt()), s.id());
    }

    public Optional<ReplaySession> find(UUID id) {
        return jdbc.query("SELECT " + COLUMNS + " FROM replay_session WHERE id = ?", this::map, id)
                .stream().findFirst();
    }

    public List<ReplaySession> list(String ownerOrNull) {
        if (ownerOrNull == null) {
            return jdbc.query("SELECT " + COLUMNS + " FROM replay_session ORDER BY created_at DESC", this::map);
        }
        return jdbc.query("SELECT " + COLUMNS + " FROM replay_session WHERE owner = ? ORDER BY created_at DESC",
                this::map, ownerOrNull);
    }

    public int pauseAllPlaying() {
        return jdbc.update("UPDATE replay_session SET state = 'PAUSED' WHERE state = 'PLAYING'");
    }

    public List<UUID> findExpired(Instant stoppedBefore) {
        return jdbc.query("SELECT id FROM replay_session WHERE state IN ('STOPPED','FINISHED') AND stopped_at < ?",
                (rs, i) -> rs.getObject(1, UUID.class), Timestamp.from(stoppedBefore));
    }

    /** Hủy phiên cùng cảnh báo và sự kiện chèn của nó (phiên tự hủy 2 giờ sau khi dừng, SRS §6.3). */
    @Transactional
    public void deleteWithData(UUID id) {
        jdbc.update("DELETE FROM alert WHERE replay_session_id = ?", id);
        jdbc.update("DELETE FROM event WHERE replay_session_id = ?", id);
        jdbc.update("DELETE FROM replay_session WHERE id = ?", id);
    }

    private ReplaySession map(ResultSet rs, int rowNum) throws SQLException {
        return new ReplaySession(rs.getObject("id", UUID.class), rs.getString("owner"), rs.getString("scenario"),
                rs.getString("track"), rs.getInt("speed"), ScoringMode.valueOf(rs.getString("scoring_mode")),
                ReplayState.valueOf(rs.getString("state")), rs.getInt("cursor"), rs.getInt("total"),
                instant(rs.getTimestamp("sim_time")), rs.getLong("import_id"), parse(rs.getString("injections")),
                instant(rs.getTimestamp("created_at")), instant(rs.getTimestamp("stopped_at")));
    }

    private static Timestamp ts(Instant instant) {
        return instant == null ? null : Timestamp.from(instant);
    }

    private static Instant instant(Timestamp ts) {
        return ts == null ? null : ts.toInstant();
    }

    private String json(List<ReplaySession.Injection> injections) {
        try {
            return mapper.writeValueAsString(injections);
        } catch (JsonProcessingException e) {
            throw new IllegalStateException(e);
        }
    }

    private List<ReplaySession.Injection> parse(String json) {
        try {
            return json == null ? List.of() : mapper.readValue(json, INJECTIONS);
        } catch (JsonProcessingException e) {
            return List.of();
        }
    }
}
