package com.endpointad.api.scoring;

import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.assertThatThrownBy;
import static org.mockito.ArgumentMatchers.any;
import static org.mockito.ArgumentMatchers.anyDouble;
import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.when;

import com.fasterxml.jackson.databind.ObjectMapper;
import com.fasterxml.jackson.datatype.jsr310.JavaTimeModule;
import com.sun.net.httpserver.HttpServer;
import java.net.InetSocketAddress;
import java.util.List;
import java.util.Map;
import java.util.OptionalDouble;
import java.util.concurrent.CancellationException;
import org.junit.jupiter.api.AfterEach;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;

/** FR-ING-004: ML chậm hơn timeout (JDK client ném CancellationException) phải thành ML_SERVICE_UNAVAILABLE. */
class MlClientTimeoutTest {

    private HttpServer server;

    @BeforeEach
    void startSlowServer() throws Exception {
        server = HttpServer.create(new InetSocketAddress("127.0.0.1", 0), 0);
        server.createContext("/predict", exchange -> {
            try {
                Thread.sleep(1_000);
                exchange.sendResponseHeaders(200, -1);
            } catch (InterruptedException | java.io.IOException ignored) {
                // client đã bỏ kết nối
            } finally {
                exchange.close();
            }
        });
        server.start();
    }

    @AfterEach
    void stop() {
        server.stop(0);
    }

    @Test
    void timeoutBecomesMlServiceUnavailable() {
        MlClient client = new MlClient("http://127.0.0.1:" + server.getAddress().getPort(), 100, 100, 1,
                new ObjectMapper().registerModule(new JavaTimeModule()));
        MlDtos.PredictRequest request = new MlDtos.PredictRequest("W",
                List.of(MlDtos.MlEvent.of(ScoringServiceTest.event("a"))));

        assertThatThrownBy(() -> client.predict(request))
                .isInstanceOfSatisfying(MlServiceException.class,
                        e -> assertThat(e.code()).isEqualTo(MlServiceException.UNAVAILABLE));
    }

    @Test
    void cancellationFromClientStillFallsBack() {
        MlClient ml = mock(MlClient.class);
        when(ml.predict(any())).thenThrow(new CancellationException());
        PrecomputedScoreRepository precomputed = mock(PrecomputedScoreRepository.class);
        when(precomputed.lookup(any(), anyDouble())).thenReturn(Map.of());
        ActiveModelRepository active = mock(ActiveModelRepository.class);
        when(active.tauEns("W")).thenReturn(OptionalDouble.of(0.9));

        ScoringService.ScoringOutcome outcome = new ScoringService(ml, precomputed, active)
                .score("W", List.of(ScoringServiceTest.event("a")), ScoringService.ScoringMode.ONLINE);

        assertThat(outcome.onlineFailed()).isTrue();
        assertThat(outcome.results().get(0).status()).isEqualTo(ScoreResult.ScoreStatus.UNSCORED);
    }
}
