package com.endpointad.api.scoring;

import com.endpointad.api.alert.AlertSummary;
import java.sql.Array;
import java.sql.PreparedStatement;
import java.sql.SQLException;
import java.util.ArrayList;
import java.util.Collection;
import java.util.HashMap;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.jdbc.core.RowCallbackHandler;
import org.springframework.stereotype.Repository;

/** Điểm tính sẵn của artifact theo event_uid (bậc 2 của chuỗi dự phòng FR-ING-004). */
@Repository
public class PrecomputedScoreRepository {

    private final JdbcTemplate jdbc;

    public PrecomputedScoreRepository(JdbcTemplate jdbc) {
        this.jdbc = jdbc;
    }

    public Map<String, ScoreResult> lookup(Collection<String> eventUids, double tauEns) {
        if (eventUids.isEmpty()) {
            return Map.of();
        }
        Map<String, Map<String, Double>> norms = new LinkedHashMap<>();
        Map<String, Map<String, Double>> raws = new HashMap<>();
        Map<String, Boolean> anomalies = new HashMap<>();
        queryByUids("SELECT event_uid, model_id, score_raw, score_norm, is_anomaly FROM prediction "
                + "WHERE score_source = 'PRECOMPUTED' AND event_uid = ANY(?) ORDER BY id", eventUids, rs -> {
                    String uid = rs.getString(1);
                    String model = rs.getString(2);
                    norms.computeIfAbsent(uid, k -> new HashMap<>()).put(model, rs.getDouble(4));
                    double raw = rs.getDouble(3);
                    raws.computeIfAbsent(uid, k -> new HashMap<>()).put(model, rs.wasNull() ? null : raw);
                    if (ActiveModelRepository.ENSEMBLE.equals(model)) {
                        anomalies.put(uid, rs.getBoolean(5));
                    }
                });
        Map<String, List<AlertSummary.Technique>> techniques = techniques(eventUids);
        Map<String, List<MlDtos.ShapItem>> shap = shap(eventUids);
        Map<String, ScoreResult> results = new HashMap<>();
        norms.forEach((uid, scores) -> {
            Double ensemble = scores.get(ActiveModelRepository.ENSEMBLE);
            if (ensemble != null) {
                results.put(uid, new ScoreResult(uid, ScoreResult.ScoreStatus.SCORED,
                        ScoreResult.ScoreSource.PRECOMPUTED, ensemble, anomalies.getOrDefault(uid, ensemble >= tauEns),
                        tauEns, scores, raws.getOrDefault(uid, Map.of()), shap.getOrDefault(uid, List.of()),
                        techniques.getOrDefault(uid, List.of())));
            }
        });
        return results;
    }

    public Map<String, List<AlertSummary.Technique>> techniques(Collection<String> eventUids) {
        Map<String, List<AlertSummary.Technique>> result = new HashMap<>();
        queryByUids("SELECT c.event_uid, c.technique_id, t.name, t.tactic, c.confidence, c.source, t.url "
                + "FROM attack_candidate c LEFT JOIN attack_technique t ON t.technique_id = c.technique_id "
                + "WHERE c.event_uid = ANY(?) ORDER BY c.event_uid, c.rank", eventUids, rs ->
                result.computeIfAbsent(rs.getString(1), k -> new ArrayList<>()).add(Techniques.of(rs.getString(2),
                        rs.getString(3), rs.getString(4), rs.getString(5), rs.getString(6), rs.getString(7))));
        return result;
    }

    /** Technique theo catalog (tên/tactic/url); không có trong catalog → dùng mã làm tên. */
    public AlertSummary.Technique catalogTechnique(String techniqueId, String fallbackTactic, String confidence,
                                                   String source) {
        List<AlertSummary.Technique> rows = jdbc.query(
                "SELECT name, tactic, url FROM attack_technique WHERE technique_id = ?",
                (rs, i) -> Techniques.of(techniqueId, rs.getString(1), rs.getString(2), confidence, source,
                        rs.getString(3)), techniqueId);
        return rows.isEmpty()
                ? Techniques.of(techniqueId, techniqueId, fallbackTactic, confidence, source, null)
                : rows.get(0);
    }

    private Map<String, List<MlDtos.ShapItem>> shap(Collection<String> eventUids) {
        Map<String, List<MlDtos.ShapItem>> result = new HashMap<>();
        queryByUids("SELECT event_uid, feature, label_vi, value, contribution FROM shap_value "
                + "WHERE event_uid = ANY(?) ORDER BY event_uid, rank", eventUids, rs -> {
                    double value = rs.getDouble(4);
                    Double boxed = rs.wasNull() ? null : value;
                    result.computeIfAbsent(rs.getString(1), k -> new ArrayList<>()).add(
                            new MlDtos.ShapItem(rs.getString(2), rs.getString(3), boxed, rs.getDouble(5)));
                });
        return result;
    }

    private void queryByUids(String sql, Collection<String> uids, RowCallbackHandler handler) {
        jdbc.query(sql, (PreparedStatement ps) -> ps.setArray(1, toArray(ps, uids)), handler);
    }

    static Array toArray(PreparedStatement ps, Collection<String> values) throws SQLException {
        return ps.getConnection().createArrayOf("varchar", values.toArray());
    }
}
