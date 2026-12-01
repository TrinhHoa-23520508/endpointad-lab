package com.endpointad.api.scoring;

import static org.assertj.core.api.Assertions.assertThat;
import static org.mockito.ArgumentMatchers.any;
import static org.mockito.ArgumentMatchers.anyLong;
import static org.mockito.ArgumentMatchers.eq;
import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.never;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.when;

import com.endpointad.api.alertengine.AlertWriter;
import com.endpointad.api.alertengine.LiveAnomaly;
import com.endpointad.api.realtime.RealtimePublisher;
import com.endpointad.api.scoring.ScoringService.ScoringMode;
import java.util.List;
import java.util.Map;
import java.util.concurrent.ScheduledExecutorService;
import java.util.concurrent.TimeUnit;
import org.junit.jupiter.api.Test;
import org.mockito.ArgumentCaptor;

class EventScoringPipelineTest {

    private final ScoringService scoring = mock(ScoringService.class);
    private final EventStore store = mock(EventStore.class);
    private final AlertWriter alertWriter = mock(AlertWriter.class);
    private final RealtimePublisher publisher = mock(RealtimePublisher.class);
    private final ScheduledExecutorService scheduler = mock(ScheduledExecutorService.class);
    private final EventScoringPipeline pipeline = new EventScoringPipeline(scoring, store, alertWriter, publisher,
            mock(PrecomputedScoreRepository.class), scheduler);

    @Test
    void unscoredCreatesNoAlertAndIsRetriedExactlyOnceAfterFiveSeconds() {
        List<EndpointEvent> events = List.of(ScoringServiceTest.event("a"));
        when(scoring.score(any(), any(), any())).thenReturn(
                new ScoringService.ScoringOutcome(List.of(ScoreResult.unscored("a")), true));

        pipeline.process(new EventScoringPipeline.Request("W", events, ScoringMode.ONLINE, true, true));

        @SuppressWarnings("unchecked")
        ArgumentCaptor<List<LiveAnomaly>> anomalies = ArgumentCaptor.forClass(List.class);
        verify(alertWriter).write(anomalies.capture());
        assertThat(anomalies.getValue()).isEmpty();
        ArgumentCaptor<Runnable> retry = ArgumentCaptor.forClass(Runnable.class);
        verify(scheduler).schedule(retry.capture(), eq(5L), eq(TimeUnit.SECONDS));

        retry.getValue().run();
        verify(scheduler, org.mockito.Mockito.times(1)).schedule(any(Runnable.class), anyLong(), any());
    }

    @Test
    void unexpectedScoringErrorMarksUnscoredAndSchedulesRetry() {
        List<EndpointEvent> events = List.of(ScoringServiceTest.event("a"));
        when(scoring.score(any(), any(), any())).thenThrow(new java.util.concurrent.CancellationException());

        EventScoringPipeline.Result result = pipeline.process(
                new EventScoringPipeline.Request("W", events, ScoringMode.ONLINE, true, true));

        assertThat(result.results()).singleElement()
                .satisfies(r -> assertThat(r.status()).isEqualTo(ScoreResult.ScoreStatus.UNSCORED));
        verify(store).saveScores("W", result.results());
        verify(scheduler).schedule(any(Runnable.class), eq(5L), eq(TimeUnit.SECONDS));
    }

    @Test
    void anomalyGoesToAlertWriterAndEventsArePublished() {
        List<EndpointEvent> events = List.of(ScoringServiceTest.event("a"));
        ScoreResult scored = new ScoreResult("a", ScoreResult.ScoreStatus.SCORED, ScoreResult.ScoreSource.ONLINE,
                0.97, true, 0.9, Map.of("xgb", 0.99, "ensemble", 0.97), Map.of(), List.of(), List.of());
        when(scoring.score(any(), any(), any())).thenReturn(new ScoringService.ScoringOutcome(List.of(scored), false));

        pipeline.process(new EventScoringPipeline.Request("W", events, ScoringMode.ONLINE, true, true));

        @SuppressWarnings("unchecked")
        ArgumentCaptor<List<LiveAnomaly>> anomalies = ArgumentCaptor.forClass(List.class);
        verify(alertWriter).write(anomalies.capture());
        assertThat(anomalies.getValue()).singleElement().satisfies(a -> {
            assertThat(a.scenario()).isEqualTo("LIVE");
            assertThat(a.anomaly().topModel()).isEqualTo("xgb");
        });
        verify(store).saveScores("W", List.of(scored));
        verify(publisher).publishEvents(any());
        verify(scheduler, never()).schedule(any(Runnable.class), anyLong(), any());
    }
}
