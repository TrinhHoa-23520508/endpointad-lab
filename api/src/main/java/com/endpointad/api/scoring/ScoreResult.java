package com.endpointad.api.scoring;

import com.endpointad.api.alert.AlertSummary;
import java.util.List;
import java.util.Map;

/** Kết quả chấm một sự kiện sau chuỗi dự phòng ONLINE → PRECOMPUTED → UNSCORED (FR-ING-004). */
public record ScoreResult(
        String eventUid,
        ScoreStatus status,
        ScoreSource source,
        Double ensemble,
        Boolean isAnomaly,
        Double tauEns,
        Map<String, Double> scores,
        Map<String, Double> rawScores,
        List<MlDtos.ShapItem> shapTop5,
        List<AlertSummary.Technique> techniques) {

    public enum ScoreStatus { SCORED, PENDING, UNSCORED }

    public enum ScoreSource { ONLINE, PRECOMPUTED }

    public static ScoreResult unscored(String eventUid) {
        return new ScoreResult(eventUid, ScoreStatus.UNSCORED, null, null, null, null, Map.of(), Map.of(),
                List.of(), List.of());
    }

    public boolean anomalous() {
        return status == ScoreStatus.SCORED && Boolean.TRUE.equals(isAnomaly);
    }

    /** Mô hình thành phần có điểm chuẩn hóa cao nhất (cột "mô hình đóng góp lớn nhất", FR-ALT-001). */
    public String topModel() {
        return scores.entrySet().stream()
                .filter(e -> !"ensemble".equals(e.getKey()) && e.getValue() != null)
                .max(Map.Entry.comparingByValue())
                .map(Map.Entry::getKey)
                .orElse("ensemble");
    }
}
