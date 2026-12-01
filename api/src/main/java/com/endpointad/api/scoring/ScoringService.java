package com.endpointad.api.scoring;

import java.util.ArrayList;
import java.util.HashMap;
import java.util.List;
import java.util.Map;
import java.util.OptionalDouble;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.stereotype.Service;

/**
 * Chuỗi dự phòng nguồn điểm (FR-ING-004): ML Service ONLINE → điểm tính sẵn PRECOMPUTED theo event_uid → UNSCORED.
 * Không ghi DB; EventScoringPipeline lo lưu, cảnh báo, phát và thử lại.
 */
@Service
public class ScoringService {

    public static final int MAX_ML_BATCH = 500;
    public static final int DEFAULT_REALTIME_CHUNK = 100;
    private static final Logger log = LoggerFactory.getLogger(ScoringService.class);

    /** ONLINE_BATCH: như ONLINE nhưng dùng timeout lô (upload), nguồn điểm vẫn là ONLINE. */
    public enum ScoringMode { ONLINE, PRECOMPUTED, ONLINE_BATCH }

    public record ScoringOutcome(List<ScoreResult> results, boolean onlineFailed) {}

    private final MlClient mlClient;
    private final PrecomputedScoreRepository precomputed;
    private final ActiveModelRepository activeModels;
    private final int realtimeChunkSize;

    @Autowired
    public ScoringService(MlClient mlClient, PrecomputedScoreRepository precomputed,
                          ActiveModelRepository activeModels,
                          @Value("${endpointad.ml.max-batch:" + DEFAULT_REALTIME_CHUNK + "}") int realtimeChunkSize) {
        this.mlClient = mlClient;
        this.precomputed = precomputed;
        this.activeModels = activeModels;
        this.realtimeChunkSize = Math.max(1, Math.min(realtimeChunkSize, MAX_ML_BATCH));
    }

    ScoringService(MlClient mlClient, PrecomputedScoreRepository precomputed, ActiveModelRepository activeModels) {
        this(mlClient, precomputed, activeModels, DEFAULT_REALTIME_CHUNK);
    }

    public ScoringOutcome score(String track, List<EndpointEvent> events, ScoringMode mode) {
        Map<String, ScoreResult> byUid = new HashMap<>();
        boolean onlineFailed = false;
        if (mode != ScoringMode.PRECOMPUTED) {
            onlineFailed = !scoreOnline(track, events, byUid, mode == ScoringMode.ONLINE_BATCH);
        }
        List<String> remaining = events.stream().map(EndpointEvent::eventUid).filter(u -> !byUid.containsKey(u)).toList();
        OptionalDouble tau = activeModels.tauEns(track);
        if (!remaining.isEmpty() && tau.isPresent()) {
            byUid.putAll(precomputed.lookup(remaining, tau.getAsDouble()));
        }
        List<ScoreResult> results = new ArrayList<>(events.size());
        for (EndpointEvent event : events) {
            results.add(byUid.getOrDefault(event.eventUid(), ScoreResult.unscored(event.eventUid())));
        }
        return new ScoringOutcome(results, onlineFailed);
    }

    /**
     * Đường thời gian thực chia lô ≤ endpointad.ml.max-batch sự kiện, mỗi lô có ngân sách 200 ms và dự phòng riêng
     * (một lô chậm không đẩy cả lô ingest 500 sang dự phòng). Upload dùng lô 500 với timeout lô.
     * @return false nếu có ít nhất một lô ML lỗi
     */
    private boolean scoreOnline(String track, List<EndpointEvent> events, Map<String, ScoreResult> sink,
                                boolean batchTimeout) {
        int chunkSize = batchTimeout ? MAX_ML_BATCH : realtimeChunkSize;
        boolean allOk = true;
        for (int from = 0; from < events.size(); from += chunkSize) {
            List<EndpointEvent> chunk = events.subList(from, Math.min(events.size(), from + chunkSize));
            allOk &= scoreChunk(track, chunk, sink, batchTimeout);
        }
        return allOk;
    }

    private boolean scoreChunk(String track, List<EndpointEvent> chunk, Map<String, ScoreResult> sink,
                               boolean batchTimeout) {
        MlDtos.PredictRequest request =
                new MlDtos.PredictRequest(track, chunk.stream().map(MlDtos.MlEvent::of).toList());
        try {
            MlDtos.PredictResponse response = batchTimeout
                    ? mlClient.predictBatch(request) : mlClient.predict(request);
            for (MlDtos.Prediction p : response.predictions()) {
                sink.put(p.eventUid(), toResult(p, response.tauEns()));
            }
            return true;
        } catch (MlServiceException e) {
            log.warn("ML predict failed ({}), chunk of {} falls back to PRECOMPUTED/UNSCORED", e.code(), chunk.size());
            return false;
        } catch (RuntimeException e) {
            log.warn("ML predict failed unexpectedly ({}), chunk of {} falls back", e.toString(), chunk.size());
            return false;
        }
    }

    private static ScoreResult toResult(MlDtos.Prediction p, double tauEns) {
        Map<String, Double> scores = new HashMap<>(p.scores() == null ? Map.of() : p.scores());
        scores.put(ActiveModelRepository.ENSEMBLE, p.ensemble());
        List<MlDtos.Candidate> candidates = p.attackCandidates() == null ? List.of() : p.attackCandidates();
        return new ScoreResult(p.eventUid(), ScoreResult.ScoreStatus.SCORED, ScoreResult.ScoreSource.ONLINE,
                p.ensemble(), p.isAnomaly(), tauEns, scores, p.rawScores() == null ? Map.of() : p.rawScores(),
                p.shapTop5() == null ? List.of() : p.shapTop5(),
                candidates.stream().map(Techniques::of).toList());
    }
}
