package com.endpointad.api.artifact;

import com.endpointad.api.common.JsonColumns;
import com.fasterxml.jackson.databind.JsonNode;
import java.time.Instant;
import java.util.Map;
import java.util.Optional;
import java.util.OptionalDouble;
import org.springframework.jdbc.core.namedparam.NamedParameterJdbcTemplate;
import org.springframework.stereotype.Service;

/** Truy cập artifact đang active: thông tin import, tài liệu JSON, τens theo track. Dùng chung api-realtime. */
@Service
public class ActiveArtifact {

    /** Bản import đang active. */
    public record ActiveImport(long id, String runId, String contractVersion, boolean synthetic, Instant importedAt) {}

    private final NamedParameterJdbcTemplate jdbc;
    private final JsonColumns json;

    public ActiveArtifact(NamedParameterJdbcTemplate jdbc, JsonColumns json) {
        this.jdbc = jdbc;
        this.json = json;
    }

    public Optional<ActiveImport> current() {
        return jdbc.query("SELECT id, run_id, contract_version, synthetic, finished_at FROM artifact_import "
                        + "WHERE active", Map.of(),
                (rs, i) -> new ActiveImport(rs.getLong(1), rs.getString(2), rs.getString(3), rs.getBoolean(4),
                        rs.getTimestamp(5) == null ? null : rs.getTimestamp(5).toInstant()))
                .stream().findFirst();
    }

    public Optional<JsonNode> document(String name) {
        return jdbc.query("SELECT d.content::text FROM artifact_document d JOIN artifact_import i "
                        + "ON i.id = d.import_id WHERE i.active AND d.name = :name", Map.of("name", name),
                (rs, i) -> json.parse(rs.getString(1))).stream().findFirst();
    }

    public OptionalDouble tauEns(String track) {
        return tau(track, "ensemble");
    }

    public OptionalDouble tau(String track, String modelId) {
        return jdbc.query("SELECT m.tau FROM model_registry m JOIN artifact_import i ON i.id = m.import_id "
                                + "WHERE i.active AND m.track = :track AND m.model_id = :model AND m.tau IS NOT NULL",
                        Map.of("track", track, "model", modelId), (rs, i) -> rs.getDouble(1))
                .stream().mapToDouble(Double::doubleValue).findFirst();
    }
}
