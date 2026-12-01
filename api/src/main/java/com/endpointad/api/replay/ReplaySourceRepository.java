package com.endpointad.api.replay;

import com.endpointad.api.scoring.EndpointEvent;
import com.endpointad.api.scoring.EventStore;
import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;
import java.time.Instant;
import java.util.ArrayList;
import java.util.HashMap;
import java.util.List;
import java.util.Map;
import java.util.Optional;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.jdbc.core.RowCallbackHandler;
import org.springframework.stereotype.Repository;

/** Nguồn phát lại: chỉ sự kiện split=test của artifact hoạt động (FR-RPL-003, BR-07). */
@Repository
public class ReplaySourceRepository {

    public static final String TEST_SPLIT = "test";

    public record Timeline(List<String> eventUids, List<Instant> timestamps, String track) {

        public int size() {
            return eventUids.size();
        }
    }

    private final JdbcTemplate jdbc;
    private final ObjectMapper mapper;

    public ReplaySourceRepository(JdbcTemplate jdbc, ObjectMapper mapper) {
        this.jdbc = jdbc;
        this.mapper = mapper;
    }

    public int countTestEvents(long importId, String scenario) {
        Integer count = jdbc.queryForObject("SELECT count(*) FROM event WHERE import_id = ? AND scenario = ? "
                + "AND split = ?", Integer.class, importId, scenario, TEST_SPLIT);
        return count == null ? 0 : count;
    }

    public Optional<String> trackOf(long importId, String scenario) {
        return jdbc.query("SELECT track FROM event WHERE import_id = ? AND scenario = ? AND split = ? LIMIT 1",
                (rs, i) -> rs.getString(1), importId, scenario, TEST_SPLIT).stream().findFirst();
    }

    public Timeline timeline(long importId, String scenario) {
        List<String> uids = new ArrayList<>();
        List<Instant> timestamps = new ArrayList<>();
        String[] track = {null};
        jdbc.query("SELECT event_uid, ts, track FROM event WHERE import_id = ? AND scenario = ? AND split = ? "
                + "ORDER BY ts, event_uid", (RowCallbackHandler) rs -> {
                    uids.add(rs.getString(1));
                    timestamps.add(rs.getTimestamp(2).toInstant());
                    track[0] = rs.getString(3);
                }, importId, scenario, TEST_SPLIT);
        return new Timeline(uids, timestamps, track[0]);
    }

    /** Đọc sự kiện theo thứ tự cho trước; lọc lại split=test để không bao giờ phát dữ liệu khác test. */
    public List<EndpointEvent> fetch(List<String> eventUids) {
        if (eventUids.isEmpty()) {
            return List.of();
        }
        Map<String, EndpointEvent> byUid = new HashMap<>();
        jdbc.query("SELECT " + EventStore.EVENT_COLUMNS + " FROM event WHERE event_uid = ANY(?) AND split = ?", ps -> {
            ps.setArray(1, ps.getConnection().createArrayOf("varchar", eventUids.toArray()));
            ps.setString(2, TEST_SPLIT);
        }, (RowCallbackHandler) rs -> byUid.put(rs.getString(1), EventStore.mapRow(rs)));
        return eventUids.stream().map(byUid::get).filter(e -> e != null).toList();
    }

    public List<String> hosts(long importId, String scenario) {
        return jdbc.query("SELECT DISTINCT host_id FROM event WHERE import_id = ? AND scenario = ? AND split = ? "
                + "ORDER BY host_id", (rs, i) -> rs.getString(1), importId, scenario, TEST_SPLIT);
    }

    public boolean hostExists(long importId, String scenario, String hostId) {
        Integer count = jdbc.queryForObject("SELECT count(*) FROM (SELECT 1 FROM event WHERE import_id = ? "
                + "AND scenario = ? AND split = ? AND host_id = ? LIMIT 1) x", Integer.class, importId, scenario,
                TEST_SPLIT, hostId);
        return count != null && count > 0;
    }

    public Optional<JsonNode> attackLibrary(long importId) {
        return jdbc.query("SELECT content::text FROM artifact_document WHERE import_id = ? AND name = 'attack_library'",
                (rs, i) -> rs.getString(1), importId).stream().findFirst().map(this::readTree);
    }

    private JsonNode readTree(String json) {
        try {
            return mapper.readTree(json);
        } catch (java.io.IOException e) {
            throw new IllegalStateException("attack_library không hợp lệ", e);
        }
    }
}
