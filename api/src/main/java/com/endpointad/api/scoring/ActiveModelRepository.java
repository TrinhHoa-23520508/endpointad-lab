package com.endpointad.api.scoring;

import java.util.HashMap;
import java.util.List;
import java.util.Map;
import java.util.Optional;
import java.util.OptionalDouble;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.jdbc.core.RowCallbackHandler;
import org.springframework.stereotype.Repository;

/** Đọc artifact đang hoạt động và τens theo track từ model_registry (FR-ING-003). */
@Repository
public class ActiveModelRepository {

    public static final String ENSEMBLE = "ensemble";

    public record ActiveImport(long id, String runId, boolean synthetic) {}

    private final JdbcTemplate jdbc;

    public ActiveModelRepository(JdbcTemplate jdbc) {
        this.jdbc = jdbc;
    }

    public Optional<ActiveImport> activeImport() {
        List<ActiveImport> rows = jdbc.query(
                "SELECT id, run_id, synthetic FROM artifact_import WHERE active AND status = 'SUCCEEDED' LIMIT 1",
                (rs, i) -> new ActiveImport(rs.getLong(1), rs.getString(2), rs.getBoolean(3)));
        return rows.stream().findFirst();
    }

    public OptionalDouble tauEns(String track) {
        List<Double> rows = jdbc.query(
                "SELECT m.tau FROM model_registry m JOIN artifact_import a ON a.id = m.import_id "
                        + "WHERE a.active AND m.track = ? AND m.model_id = ? AND m.status = 'OK' AND m.tau IS NOT NULL",
                (rs, i) -> rs.getDouble(1), track, ENSEMBLE);
        return rows.isEmpty() ? OptionalDouble.empty() : OptionalDouble.of(rows.get(0));
    }

    public Map<String, Double> modelTaus(String track) {
        Map<String, Double> taus = new HashMap<>();
        jdbc.query("SELECT m.model_id, m.tau FROM model_registry m JOIN artifact_import a ON a.id = m.import_id "
                        + "WHERE a.active AND m.track = ? AND m.tau IS NOT NULL",
                (RowCallbackHandler) rs -> taus.put(rs.getString(1), rs.getDouble(2)), track);
        return taus;
    }

    public boolean hasModel(String track) {
        return tauEns(track).isPresent();
    }
}
