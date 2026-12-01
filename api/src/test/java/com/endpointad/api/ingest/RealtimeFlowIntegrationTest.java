package com.endpointad.api.ingest;

import static org.assertj.core.api.Assertions.assertThat;
import static org.mockito.ArgumentMatchers.any;
import static org.mockito.Mockito.when;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.post;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.jsonPath;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

import com.endpointad.api.replay.ReplayService;
import com.endpointad.api.replay.ReplaySession;
import com.endpointad.api.replay.ReplayState;
import com.endpointad.api.scoring.MlClient;
import com.endpointad.api.scoring.MlDtos;
import com.endpointad.api.scoring.MlServiceException;
import com.endpointad.api.system.CurrentActor;
import com.endpointad.api.upload.UploadJob;
import com.endpointad.api.upload.UploadJobState;
import com.endpointad.api.upload.UploadService;
import java.nio.charset.StandardCharsets;
import java.sql.Timestamp;
import java.time.Instant;
import java.util.List;
import java.util.Map;
import java.util.UUID;
import java.util.function.BooleanSupplier;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.http.MediaType;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.mock.web.MockMultipartFile;
import org.springframework.test.context.DynamicPropertyRegistry;
import org.springframework.test.context.DynamicPropertySource;
import org.springframework.test.context.bean.override.mockito.MockitoBean;
import org.springframework.test.web.servlet.MockMvc;
import org.testcontainers.containers.PostgreSQLContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;

/** ingest → chấm điểm → cảnh báo; dự phòng UNSCORED; phát lại PRECOMPUTED; upload — trên PostgreSQL 16 thật. */
@SpringBootTest
@AutoConfigureMockMvc
@Testcontainers
class RealtimeFlowIntegrationTest {

    private static final String TOKEN = "integration-ingest-token-0123456789abcdef";

    @Container
    static final PostgreSQLContainer<?> POSTGRES = new PostgreSQLContainer<>("postgres:16-alpine");

    @DynamicPropertySource
    static void properties(DynamicPropertyRegistry registry) {
        registry.add("spring.datasource.url", POSTGRES::getJdbcUrl);
        registry.add("spring.datasource.username", POSTGRES::getUsername);
        registry.add("spring.datasource.password", POSTGRES::getPassword);
        registry.add("endpointad.ingest.token", () -> TOKEN);
        registry.add("endpointad.uploads.dir", () -> System.getProperty("java.io.tmpdir") + "/endpointad-it-uploads");
    }

    @Autowired
    private MockMvc mvc;
    @Autowired
    private JdbcTemplate jdbc;
    @Autowired
    private ReplayService replay;
    @Autowired
    private UploadService uploads;
    @MockitoBean
    private MlClient mlClient;

    private long importId;

    @BeforeEach
    void seedActiveArtifact() {
        jdbc.update("DELETE FROM alert");
        jdbc.update("DELETE FROM event");
        jdbc.update("DELETE FROM replay_session");
        jdbc.update("DELETE FROM upload_job");
        jdbc.update("DELETE FROM artifact_import");
        importId = jdbc.queryForObject("INSERT INTO artifact_import (run_id, sha256, contract_version, synthetic, "
                + "status, active) VALUES ('it-run', ?, '1.0', TRUE, 'SUCCEEDED', TRUE) RETURNING id", Long.class,
                UUID.randomUUID().toString().replace("-", ""));
        jdbc.update("INSERT INTO model_registry (import_id, model_id, track, family, tau, status) "
                + "VALUES (?, 'ensemble', 'W', 'ensemble', 0.9, 'OK')", importId);
        jdbc.update("INSERT INTO model_registry (import_id, model_id, track, family, tau, status) "
                + "VALUES (?, 'xgb', 'W', 'classic', 0.8, 'OK')", importId);
    }

    private void mlFlagsEverythingAnomalous() {
        when(mlClient.predict(any())).thenAnswer(inv -> anomalousResponse(inv.getArgument(0)));
        when(mlClient.predictBatch(any())).thenAnswer(inv -> anomalousResponse(inv.getArgument(0)));
    }

    private static MlDtos.PredictResponse anomalousResponse(MlDtos.PredictRequest request) {
        return new MlDtos.PredictResponse("it-run", "W", 0.9, request.events().stream()
                .map(e -> new MlDtos.Prediction(e.eventUid(), Map.of("xgb", 0.99), Map.of("xgb", 0.97), 0.97,
                        true, List.of("xgb"), List.of(new MlDtos.ShapItem("cmd_len", "Độ dài lệnh", 1.0, 0.3)),
                        "OK", List.of()))
                .toList());
    }

    private static String event(String ts, String code) {
        return "{\"ts\":\"" + ts + "\",\"host_id\":\"h_1a2b3c4d\",\"os_family\":\"windows\",\"log_channel\":\"sysmon\","
                + "\"event_code\":\"" + code + "\",\"process_name\":\"powershell.exe\",\"num_args\":2}";
    }

    @Test
    void ingestScoresAndGroupsAlerts() throws Exception {
        mlFlagsEverythingAnomalous();
        String body = "{\"track\":\"W\",\"events\":[" + event("2026-11-20T09:00:00Z", "1") + ","
                + event("2026-11-20T09:00:30Z", "1") + "," + event("2026-11-20T09:02:00Z", "1") + ","
                + "{\"ts\":\"bad\"}]}";

        mvc.perform(post("/api/v1/ingest").header("X-Ingest-Token", TOKEN)
                        .contentType(MediaType.APPLICATION_JSON).content(body))
                .andExpect(status().isAccepted())
                .andExpect(jsonPath("$.accepted").value(3))
                .andExpect(jsonPath("$.rejected[0].index").value(3))
                .andExpect(jsonPath("$.event_uids.length()").value(3));

        awaitTrue(() -> count("SELECT count(*) FROM alert WHERE scenario = 'LIVE'") == 2);
        awaitTrue(() -> count("SELECT count(*) FROM event WHERE scenario = 'LIVE' AND score_status = 'SCORED'") == 3);
        assertThat(jdbc.queryForList("SELECT event_count FROM alert WHERE scenario = 'LIVE' ORDER BY first_ts",
                Integer.class)).containsExactly(2, 1);
        assertThat(count("SELECT count(*) FROM alert_event")).isEqualTo(3);
        assertThat(count("SELECT count(*) FROM prediction WHERE score_source = 'ONLINE'")).isEqualTo(6);
        assertThat(count("SELECT count(*) FROM event WHERE alert_id IS NOT NULL")).isEqualTo(3);

        mvc.perform(post("/api/v1/ingest").header("X-Ingest-Token", TOKEN)
                        .contentType(MediaType.APPLICATION_JSON).content(body))
                .andExpect(status().isAccepted());
        Thread.sleep(500);
        assertThat(count("SELECT count(*) FROM event WHERE scenario = 'LIVE'")).isEqualTo(3);
        assertThat(count("SELECT count(*) FROM alert WHERE scenario = 'LIVE'")).isEqualTo(2);
    }

    @Test
    void ingestRejectsWrongToken() throws Exception {
        mvc.perform(post("/api/v1/ingest").header("X-Ingest-Token", "wrong")
                        .contentType(MediaType.APPLICATION_JSON).content("{}"))
                .andExpect(status().isUnauthorized());
    }

    @Test
    void mlDownWithoutPrecomputedLeavesEventsUnscoredAndNoAlert() throws Exception {
        when(mlClient.predict(any())).thenThrow(MlServiceException.unavailable("down"));
        mvc.perform(post("/api/v1/ingest").header("X-Ingest-Token", TOKEN).contentType(MediaType.APPLICATION_JSON)
                        .content("{\"track\":\"W\",\"events\":[" + event("2026-11-20T09:00:00Z", "3") + "]}"))
                .andExpect(status().isAccepted());
        awaitTrue(() -> count("SELECT count(*) FROM event WHERE score_status = 'UNSCORED'") == 1);
        assertThat(count("SELECT count(*) FROM alert")).isZero();
    }

    @Test
    void precomputedReplayCreatesSessionScopedAlertsAndFinishes() throws Exception {
        Instant t0 = Instant.parse("2026-11-20T09:00:00Z");
        for (int i = 0; i < 20; i++) {
            String uid = String.format("%064x", i + 1);
            jdbc.update("INSERT INTO event (event_uid, import_id, ts, host_id, os_family, log_channel, event_code, "
                    + "split, scenario, track, label, label_source) VALUES (?, ?, ?, 'h_00000001', 'windows', "
                    + "'sysmon', '1', 'test', 'T1', 'W', 0, 'original')", uid, importId, Timestamp.from(t0.plusSeconds(i)));
            double score = i < 3 ? 0.97 : 0.1;
            jdbc.update("INSERT INTO prediction (event_uid, model_id, seed, score_norm, is_anomaly, score_source) "
                    + "VALUES (?, 'ensemble', 42, ?, ?, 'PRECOMPUTED')", uid, score, score >= 0.9);
        }
        CurrentActor actor = new CurrentActor("analyst", false);
        ReplaySession session = replay.create(new ReplayService.CreateRequest("T1", 100, "PRECOMPUTED", null), actor);
        assertThat(session.total()).isEqualTo(20);

        replay.play(session.id(), actor);
        awaitTrue(() -> replay.get(session.id(), actor).state() == ReplayState.FINISHED);

        assertThat(count("SELECT count(*) FROM alert WHERE replay_session_id IS NOT NULL AND scenario = 'T1'"))
                .isEqualTo(1);
        assertThat(jdbc.queryForObject("SELECT event_count FROM alert WHERE replay_session_id IS NOT NULL",
                Integer.class)).isEqualTo(3);
        assertThat(jdbc.queryForObject("SELECT score_source FROM alert WHERE replay_session_id IS NOT NULL",
                String.class)).isEqualTo("PRECOMPUTED");
    }

    @Test
    void uploadCsvIsQueuedProcessedAndDeletable() throws Exception {
        mlFlagsEverythingAnomalous();
        String csv = "﻿ts,host_id,os_family,log_channel,event_code,command_line\n"
                + "2026-11-20T09:00:00Z,h_1,windows,sysmon,1,\"a,b\"\n"
                + "2026-11-20T09:00:10Z,h_1,windows,sysmon,1,x\n";
        CurrentActor actor = new CurrentActor("analyst", false);
        UploadJob job = uploads.create(new MockMultipartFile("file", "x.csv", "text/csv",
                csv.getBytes(StandardCharsets.UTF_8)), null, actor);
        assertThat(job.state()).isEqualTo(UploadJobState.QUEUED);

        awaitTrue(() -> uploads.get(job.id(), actor).state() == UploadJobState.COMPLETED);
        String scenario = job.scenario();
        assertThat(count("SELECT count(*) FROM event WHERE scenario = '" + scenario + "'")).isEqualTo(2);
        assertThat(count("SELECT count(*) FROM alert WHERE scenario = '" + scenario + "'")).isEqualTo(1);

        uploads.delete(job.id(), actor);
        assertThat(count("SELECT count(*) FROM event WHERE scenario = '" + scenario + "'")).isZero();
        assertThat(count("SELECT count(*) FROM alert WHERE scenario = '" + scenario + "'")).isZero();
    }

    private int count(String sql) {
        Integer value = jdbc.queryForObject(sql, Integer.class);
        return value == null ? 0 : value;
    }

    private static void awaitTrue(BooleanSupplier condition) throws InterruptedException {
        long deadline = System.currentTimeMillis() + 15_000;
        while (System.currentTimeMillis() < deadline) {
            if (condition.getAsBoolean()) {
                return;
            }
            Thread.sleep(100);
        }
        assertThat(condition.getAsBoolean()).as("condition within 15 s").isTrue();
    }
}
