package com.endpointad.api.scoring;

import static org.assertj.core.api.Assertions.assertThat;
import static org.mockito.ArgumentMatchers.any;
import static org.mockito.ArgumentMatchers.anyDouble;
import static org.mockito.ArgumentMatchers.eq;
import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.never;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.when;

import com.endpointad.api.scoring.ScoringService.ScoringMode;
import java.time.Instant;
import java.util.List;
import java.util.Map;
import java.util.OptionalDouble;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;

class ScoringServiceTest {

    private MlClient ml;
    private PrecomputedScoreRepository precomputed;
    private ActiveModelRepository active;
    private ScoringService service;

    static EndpointEvent event(String uid) {
        return new EndpointEvent(uid, Instant.parse("2026-11-20T09:00:00Z"), "h_1", "windows", "sysmon", "process",
                "1", null, "cmd.exe", null, null, null, null, 1, null, null, null, null, null, "LIVE", "W", null,
                null, null);
    }

    @BeforeEach
    void setUp() {
        ml = mock(MlClient.class);
        precomputed = mock(PrecomputedScoreRepository.class);
        active = mock(ActiveModelRepository.class);
        when(active.tauEns("W")).thenReturn(OptionalDouble.of(0.9));
        service = new ScoringService(ml, precomputed, active);
    }

    @Test
    void onlineScoresWhenMlAnswers() {
        when(ml.predict(any())).thenReturn(new MlDtos.PredictResponse("run", "W", 0.9, List.of(
                new MlDtos.Prediction("a", Map.of("xgb", 0.99, "iforest", 0.5), Map.of(), 0.97, true,
                        List.of("xgb"), List.of(), "OK", List.of(new MlDtos.Candidate("T1003.001", "LSASS Memory",
                        "Credential Access", "LOW", "rule"))))));

        ScoringService.ScoringOutcome outcome = service.score("W", List.of(event("a")), ScoringMode.ONLINE);

        ScoreResult r = outcome.results().get(0);
        assertThat(outcome.onlineFailed()).isFalse();
        assertThat(r.source()).isEqualTo(ScoreResult.ScoreSource.ONLINE);
        assertThat(r.anomalous()).isTrue();
        assertThat(r.topModel()).isEqualTo("xgb");
        assertThat(r.techniques().get(0).url()).isEqualTo("https://attack.mitre.org/techniques/T1003/001/");
        verify(precomputed, never()).lookup(any(), anyDouble());
    }

    @Test
    void mlFailureFallsBackToPrecomputedThenUnscored() {
        when(ml.predict(any())).thenThrow(MlServiceException.unavailable("timeout"));
        ScoreResult pre = new ScoreResult("a", ScoreResult.ScoreStatus.SCORED, ScoreResult.ScoreSource.PRECOMPUTED,
                0.95, true, 0.9, Map.of("ensemble", 0.95), Map.of(), List.of(), List.of());
        when(precomputed.lookup(eq(List.of("a", "b")), eq(0.9))).thenReturn(Map.of("a", pre));

        ScoringService.ScoringOutcome outcome = service.score("W", List.of(event("a"), event("b")), ScoringMode.ONLINE);

        assertThat(outcome.onlineFailed()).isTrue();
        assertThat(outcome.results().get(0).source()).isEqualTo(ScoreResult.ScoreSource.PRECOMPUTED);
        assertThat(outcome.results().get(1).status()).isEqualTo(ScoreResult.ScoreStatus.UNSCORED);
        assertThat(outcome.results().get(1).anomalous()).isFalse();
    }

    @Test
    void realtimeScoringChunksByHundredWithPerChunkFallback() {
        List<EndpointEvent> events = java.util.stream.IntStream.range(0, 250)
                .mapToObj(i -> event("e" + i)).toList();
        when(ml.predict(any())).thenAnswer(inv -> {
            MlDtos.PredictRequest request = inv.getArgument(0);
            if (request.events().get(0).eventUid().equals("e100")) {
                throw MlServiceException.unavailable("slow chunk");
            }
            return new MlDtos.PredictResponse("run", "W", 0.9, request.events().stream()
                    .map(e -> new MlDtos.Prediction(e.eventUid(), Map.of("xgb", 0.1), Map.of(), 0.1, false,
                            List.of("xgb"), List.of(), "OK", List.of()))
                    .toList());
        });
        when(precomputed.lookup(any(), anyDouble())).thenReturn(Map.of());

        ScoringService.ScoringOutcome outcome = service.score("W", events, ScoringMode.ONLINE);

        org.mockito.ArgumentCaptor<MlDtos.PredictRequest> requests =
                org.mockito.ArgumentCaptor.forClass(MlDtos.PredictRequest.class);
        verify(ml, org.mockito.Mockito.times(3)).predict(requests.capture());
        assertThat(requests.getAllValues()).extracting(r -> r.events().size()).containsExactly(100, 100, 50);
        assertThat(outcome.onlineFailed()).isTrue();
        assertThat(outcome.results().get(0).source()).isEqualTo(ScoreResult.ScoreSource.ONLINE);
        assertThat(outcome.results().get(150).status()).isEqualTo(ScoreResult.ScoreStatus.UNSCORED);
        assertThat(outcome.results().get(249).source()).isEqualTo(ScoreResult.ScoreSource.ONLINE);
    }

    @Test
    void uploadBatchModeUsesBatchClientWithChunksOfFiveHundred() {
        List<EndpointEvent> events = java.util.stream.IntStream.range(0, 250)
                .mapToObj(i -> event("e" + i)).toList();
        when(ml.predictBatch(any())).thenReturn(new MlDtos.PredictResponse("run", "W", 0.9, List.of()));
        when(precomputed.lookup(any(), anyDouble())).thenReturn(Map.of());

        service.score("W", events, ScoringMode.ONLINE_BATCH);

        verify(ml, org.mockito.Mockito.times(1)).predictBatch(any());
        verify(ml, never()).predict(any());
    }

    @Test
    void precomputedModeNeverCallsMl() {
        when(precomputed.lookup(any(), anyDouble())).thenReturn(Map.of());
        service.score("W", List.of(event("a")), ScoringMode.PRECOMPUTED);
        verify(ml, never()).predict(any());
    }

    @Test
    void modelNotAvailableFromMlIsAlsoAFallback() {
        when(ml.predict(any())).thenThrow(new MlServiceException("MODEL_NOT_AVAILABLE", 422, null, "no model"));
        when(precomputed.lookup(any(), anyDouble())).thenReturn(Map.of());
        ScoringService.ScoringOutcome outcome = service.score("W", List.of(event("a")), ScoringMode.ONLINE);
        assertThat(outcome.results().get(0).status()).isEqualTo(ScoreResult.ScoreStatus.UNSCORED);
    }
}
