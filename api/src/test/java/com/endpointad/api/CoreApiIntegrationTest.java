package com.endpointad.api;

import static org.assertj.core.api.Assertions.assertThat;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.asyncDispatch;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.patch;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.post;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.put;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.content;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.cookie;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.header;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.jsonPath;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.request;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

import com.endpointad.api.artifact.ArtifactFixture;
import com.jayway.jsonpath.JsonPath;
import jakarta.servlet.http.Cookie;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.List;
import java.util.Map;
import org.hamcrest.Matchers;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.http.HttpHeaders;
import org.springframework.http.MediaType;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.test.context.DynamicPropertyRegistry;
import org.springframework.test.context.DynamicPropertySource;
import org.springframework.test.web.servlet.MockMvc;
import org.springframework.test.web.servlet.MvcResult;
import org.testcontainers.containers.PostgreSQLContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;

/** Auth/phân quyền, nạp artifact tí hon, truy vấn dashboard và phân loại cảnh báo trên PostgreSQL 16 thật. */
@SpringBootTest
@AutoConfigureMockMvc
@Testcontainers
class CoreApiIntegrationTest {

    @Container
    static final PostgreSQLContainer<?> POSTGRES = new PostgreSQLContainer<>("postgres:16-alpine");

    private static final Path ARTIFACTS = createArtifacts();

    @DynamicPropertySource
    static void properties(DynamicPropertyRegistry registry) {
        registry.add("spring.datasource.url", POSTGRES::getJdbcUrl);
        registry.add("spring.datasource.username", POSTGRES::getUsername);
        registry.add("spring.datasource.password", POSTGRES::getPassword);
        registry.add("endpointad.artifacts.dir", ARTIFACTS::toString);
        registry.add("endpointad.ml.url", () -> "http://127.0.0.1:9");
    }

    @Autowired
    private MockMvc mvc;
    @Autowired
    private JdbcTemplate jdbc;

    private static boolean imported;

    @BeforeEach
    void importOnce() throws Exception {
        if (imported) {
            return;
        }
        String admin = login("admin", "Admin12345");
        mvc.perform(get("/api/v1/admin/imports/available").header(HttpHeaders.AUTHORIZATION, admin))
                .andExpect(status().isOk())
                .andExpect(jsonPath("$[0].runId").value(ArtifactFixture.RUN_ID))
                .andExpect(jsonPath("$[0].alreadyImported").value(false));
        mvc.perform(post("/api/v1/admin/imports").header(HttpHeaders.AUTHORIZATION, admin)
                        .contentType(MediaType.APPLICATION_JSON).content("{\"runId\":\"" + ArtifactFixture.RUN_ID + "\"}"))
                .andExpect(status().isAccepted())
                .andExpect(jsonPath("$.status").value("PENDING"));
        awaitImport();
        imported = true;
    }

    @Test
    void importLoadsEventsPredictionsAndBuildsAlerts() throws Exception {
        String admin = login("admin", "Admin12345");
        mvc.perform(get("/api/v1/admin/imports").header(HttpHeaders.AUTHORIZATION, admin))
                .andExpect(jsonPath("$[0].status").value("SUCCEEDED"))
                .andExpect(jsonPath("$[0].active").value(true))
                .andExpect(jsonPath("$[0].counts.events").value(13))
                .andExpect(jsonPath("$[0].counts.predictions").value(39))
                .andExpect(jsonPath("$[0].counts.alerts").value(7))
                .andExpect(jsonPath("$[0].counts.explanations").value(1));
        mvc.perform(post("/api/v1/admin/imports").header(HttpHeaders.AUTHORIZATION, admin)
                        .contentType(MediaType.APPLICATION_JSON).content("{\"runId\":\"" + ArtifactFixture.RUN_ID + "\"}"))
                .andExpect(status().isConflict())
                .andExpect(jsonPath("$.code").value("IMPORT_DUPLICATE"));
        assertThat(jdbc.queryForObject("SELECT count(*) FROM event WHERE scenario = 'T3' AND event_uid = ?",
                Long.class, ArtifactFixture.uid(3))).isZero();
        assertThat(jdbc.queryForObject("SELECT count(*) FROM event WHERE score_source = 'PRECOMPUTED'", Long.class))
                .isEqualTo(13);
    }

    @Test
    void alertsListFiltersAndDetail() throws Exception {
        String viewer = login("viewer", "Viewer12345");
        mvc.perform(get("/api/v1/alerts?scenario=T1").header(HttpHeaders.AUTHORIZATION, viewer))
                .andExpect(status().isOk())
                .andExpect(jsonPath("$.totalElements").value(3))
                .andExpect(jsonPath("$.content[0].scoreSource").value("PRECOMPUTED"));
        mvc.perform(get("/api/v1/alerts?scenario=T1&severity=CRITICAL").header(HttpHeaders.AUTHORIZATION, viewer))
                .andExpect(jsonPath("$.totalElements").value(1))
                .andExpect(jsonPath("$.content[0].eventCount").value(2))
                .andExpect(jsonPath("$.content[0].topModel").value("xgb"));
        mvc.perform(get("/api/v1/alerts?scenario=T1&technique=T1003.001").header(HttpHeaders.AUTHORIZATION, viewer))
                .andExpect(jsonPath("$.totalElements").value(1))
                .andExpect(jsonPath("$.content[0].severity").value("HIGH"))
                .andExpect(jsonPath("$.content[0].techniques[0].tactic").value("Credential Access"));
        mvc.perform(get("/api/v1/alerts?scenario=T1&q=rundll32").header(HttpHeaders.AUTHORIZATION, viewer))
                .andExpect(jsonPath("$.totalElements").value(1));
        mvc.perform(get("/api/v1/alerts?scenario=T3&sort=maxScore,desc").header(HttpHeaders.AUTHORIZATION, viewer))
                .andExpect(jsonPath("$.totalElements").value(4))
                .andExpect(jsonPath("$.content[1].injected").value(true));
        mvc.perform(get("/api/v1/alerts?size=7").header(HttpHeaders.AUTHORIZATION, viewer))
                .andExpect(status().isBadRequest())
                .andExpect(jsonPath("$.code").value("INPUT_INVALID"));

        String id = criticalAlertId();
        mvc.perform(get("/api/v1/alerts/" + id).header(HttpHeaders.AUTHORIZATION, viewer))
                .andExpect(status().isOk())
                .andExpect(jsonPath("$.hostId").value(ArtifactFixture.HOST_A))
                .andExpect(jsonPath("$.events.length()").value(2))
                .andExpect(jsonPath("$.events[0].label").value(0))
                .andExpect(jsonPath("$.events[0].is_anomaly").value(true))
                .andExpect(jsonPath("$.modelScores[1].scores.ensemble").value(0.99))
                .andExpect(jsonPath("$.shapTop5.length()").value(2))
                .andExpect(jsonPath("$.explanationStatus").value("OK"))
                .andExpect(jsonPath("$.llm.summary").value("Tóm tắt"))
                .andExpect(jsonPath("$.llm.lowFaithfulness").value(true))
                .andExpect(jsonPath("$.tauEns").value(0.95));
        mvc.perform(get("/api/v1/alerts/00000000-0000-0000-0000-000000000000").header(HttpHeaders.AUTHORIZATION, viewer))
                .andExpect(status().isNotFound());
    }

    @Test
    void alertTriageFollowsStateMachine() throws Exception {
        String analyst = login("analyst", "Analyst12345");
        String viewer = login("viewer", "Viewer12345");
        String id = jdbc.queryForObject("SELECT id::text FROM alert WHERE scenario = 'T1' AND host_id = ?",
                String.class, ArtifactFixture.HOST_B);
        String path = "/api/v1/alerts/" + id + "/status";
        mvc.perform(patch(path).header(HttpHeaders.AUTHORIZATION, viewer).contentType(MediaType.APPLICATION_JSON)
                .content("{\"status\":\"ACKNOWLEDGED\"}")).andExpect(status().isForbidden());
        mvc.perform(patch(path).header(HttpHeaders.AUTHORIZATION, analyst).contentType(MediaType.APPLICATION_JSON)
                .content("{\"status\":\"FALSE_POSITIVE\"}"))
                .andExpect(status().isBadRequest()).andExpect(jsonPath("$.code").value("INPUT_INVALID"));
        mvc.perform(patch(path).header(HttpHeaders.AUTHORIZATION, analyst).contentType(MediaType.APPLICATION_JSON)
                .content("{\"status\":\"ACKNOWLEDGED\"}"))
                .andExpect(status().isOk()).andExpect(jsonPath("$.status").value("ACKNOWLEDGED"));
        mvc.perform(patch(path).header(HttpHeaders.AUTHORIZATION, analyst).contentType(MediaType.APPLICATION_JSON)
                .content("{\"status\":\"RESOLVED\",\"note\":\"done\"}"))
                .andExpect(status().isOk()).andExpect(jsonPath("$.note").value("done"));
        mvc.perform(patch(path).header(HttpHeaders.AUTHORIZATION, analyst).contentType(MediaType.APPLICATION_JSON)
                .content("{\"status\":\"NEW\"}"))
                .andExpect(status().isConflict()).andExpect(jsonPath("$.code").value("ALERT_INVALID_STATE"));
        mvc.perform(get("/api/v1/alerts/" + id).header(HttpHeaders.AUTHORIZATION, viewer))
                .andExpect(jsonPath("$.history.length()").value(2))
                .andExpect(jsonPath("$.history[1].to").value("RESOLVED"));
        String other = criticalAlertId();
        mvc.perform(post("/api/v1/alerts/status:batch").header(HttpHeaders.AUTHORIZATION, analyst)
                        .contentType(MediaType.APPLICATION_JSON)
                        .content("{\"ids\":[\"" + id + "\",\"" + other + "\"],\"status\":\"ACKNOWLEDGED\"}"))
                .andExpect(status().isOk())
                .andExpect(jsonPath("$.updated[0]").value(other))
                .andExpect(jsonPath("$.failed[0].code").value("ALERT_INVALID_STATE"));
        assertThat(jdbc.queryForObject("SELECT count(*) FROM audit_log WHERE action = 'ALERT_STATUS_CHANGE'",
                Long.class)).isGreaterThanOrEqualTo(3);
    }

    @Test
    void csvExportHasBomHeaderAndEscapedRows() throws Exception {
        String analyst = login("analyst", "Analyst12345");
        MvcResult started = mvc.perform(get("/api/v1/alerts/export.csv?scenario=T1")
                        .header(HttpHeaders.AUTHORIZATION, analyst))
                .andExpect(request().asyncStarted()).andReturn();
        MvcResult result = mvc.perform(asyncDispatch(started))
                .andExpect(status().isOk())
                .andExpect(header().string(HttpHeaders.CONTENT_DISPOSITION, Matchers.containsString("alerts_T1_")))
                .andReturn();
        String body = result.getResponse().getContentAsString(StandardCharsets.UTF_8);
        assertThat(body).startsWith("﻿alert_id,scenario,host_id");
        assertThat(body.split("\r\n")).hasSize(4);
        mvc.perform(get("/api/v1/alerts/export.csv").header(HttpHeaders.AUTHORIZATION, login("viewer", "Viewer12345")))
                .andExpect(status().isForbidden());
    }

    @Test
    void dashboardEndpointsServeArtifactData() throws Exception {
        String viewer = login("viewer", "Viewer12345");
        mvc.perform(get("/api/v1/overview?scenario=T1").header(HttpHeaders.AUTHORIZATION, viewer))
                .andExpect(status().isOk())
                .andExpect(jsonPath("$.runId").value(ArtifactFixture.RUN_ID))
                .andExpect(jsonPath("$.synthetic").value(true))
                .andExpect(jsonPath("$.kpi.totalEvents").value(6))
                .andExpect(jsonPath("$.kpi.anomalies").value(4))
                .andExpect(jsonPath("$.kpi.hosts").value(2))
                .andExpect(jsonPath("$.kpi.scoreSources.PRECOMPUTED").value(6))
                .andExpect(jsonPath("$.kpi.precision").value(0.0))
                .andExpect(jsonPath("$.kpi.recall").value(Matchers.nullValue()))
                .andExpect(jsonPath("$.topTechniques[0].techniqueId").exists())
                .andExpect(jsonPath("$.latestAlerts.length()").value(3));
        mvc.perform(get("/api/v1/timeline?scenario=T1").header(HttpHeaders.AUTHORIZATION, viewer))
                .andExpect(jsonPath("$.bucket").value("1m"))
                .andExpect(jsonPath("$.points[0].events").value(4))
                .andExpect(jsonPath("$.points[0].critical").value(1));
        mvc.perform(get("/api/v1/hosts?scenario=T1").header(HttpHeaders.AUTHORIZATION, viewer))
                .andExpect(jsonPath("$.totalElements").value(2))
                .andExpect(jsonPath("$.content[0].hostId").value(ArtifactFixture.HOST_A))
                .andExpect(jsonPath("$.content[0].riskScore").value(0.99))
                .andExpect(jsonPath("$.content[0].maxSeverity").value("CRITICAL"));
        mvc.perform(get("/api/v1/hosts/" + ArtifactFixture.HOST_A + "/timeline?scenario=T1")
                        .header(HttpHeaders.AUTHORIZATION, viewer))
                .andExpect(jsonPath("$.points.length()").value(4))
                .andExpect(jsonPath("$.tau").value(0.95))
                .andExpect(jsonPath("$.points[1].severity").value("MEDIUM"))
                .andExpect(jsonPath("$.alerts.length()").value(2));
        mvc.perform(get("/api/v1/hosts/h_unknown/timeline").header(HttpHeaders.AUTHORIZATION, viewer))
                .andExpect(status().isNotFound());
        mvc.perform(get("/api/v1/models").header(HttpHeaders.AUTHORIZATION, viewer))
                .andExpect(jsonPath("$.models.length()").value(4))
                .andExpect(jsonPath("$.contractVersion").value("1.0"));
        mvc.perform(get("/api/v1/metrics?scenario=T1").header(HttpHeaders.AUTHORIZATION, viewer))
                .andExpect(jsonPath("$.policy").value("P1"))
                .andExpect(jsonPath("$.rows[0].metrics.precision.mean").value(0.8))
                .andExpect(jsonPath("$.rows[0].metrics.f1.status").value("N/A"))
                .andExpect(jsonPath("$.rows[1].status").value("N/A"));
        mvc.perform(get("/api/v1/curves?scenario=T1&models=xgb&type=roc").header(HttpHeaders.AUTHORIZATION, viewer))
                .andExpect(jsonPath("$.series[0].points.length()").value(3));
        mvc.perform(get("/api/v1/confusion-grid?scenario=T1&model=ensemble").header(HttpHeaders.AUTHORIZATION, viewer))
                .andExpect(jsonPath("$.rows.length()").value(101))
                .andExpect(jsonPath("$.tau").value(0.95));
        mvc.perform(get("/api/v1/attack/heatmap?mode=count&scenario=T1").header(HttpHeaders.AUTHORIZATION, viewer))
                .andExpect(jsonPath("$.cells.length()").value(2));
        mvc.perform(get("/api/v1/attack/heatmap?mode=coverage&scenario=T3").header(HttpHeaders.AUTHORIZATION, viewer))
                .andExpect(jsonPath("$.cells[0].missed").value(1))
                .andExpect(jsonPath("$.cells[0].name").value("LSASS Memory"));
        mvc.perform(get("/api/v1/attack/heatmap?mode=coverage&scenario=T1").header(HttpHeaders.AUTHORIZATION, viewer))
                .andExpect(jsonPath("$.note").value("Chỉ T3"));
        mvc.perform(get("/api/v1/benchmark/datasheet").header(HttpHeaders.AUTHORIZATION, viewer))
                .andExpect(jsonPath("$.markdown").value(Matchers.startsWith("# Datasheet")));
        mvc.perform(get("/api/v1/benchmark/leakage").header(HttpHeaders.AUTHORIZATION, viewer))
                .andExpect(jsonPath("$.verdict").value("PASS"));
        mvc.perform(get("/api/v1/ablation").header(HttpHeaders.AUTHORIZATION, viewer))
                .andExpect(jsonPath("$.rows[0].config").value("single:xgb"));
        mvc.perform(get("/api/v1/events/" + ArtifactFixture.uid(4)).header(HttpHeaders.AUTHORIZATION, viewer))
                .andExpect(jsonPath("$.event_uid").value(ArtifactFixture.uid(4)))
                .andExpect(jsonPath("$.predictions.length()").value(3))
                .andExpect(jsonPath("$.attackCandidates[0].confidence").value("HIGH"));
        mvc.perform(get("/api/v1/events/" + ArtifactFixture.uid(3) + "/context").header(HttpHeaders.AUTHORIZATION, viewer))
                .andExpect(jsonPath("$.before.length()").value(2))
                .andExpect(jsonPath("$.after.length()").value(1));
    }

    @Test
    void authenticationAndAuthorizationMatrix() throws Exception {
        mvc.perform(get("/api/v1/alerts"))
                .andExpect(status().isUnauthorized())
                .andExpect(jsonPath("$.code").value("AUTH_TOKEN_EXPIRED"));
        mvc.perform(get("/api/v1/alerts").header(HttpHeaders.AUTHORIZATION, "Bearer not-a-jwt"))
                .andExpect(status().isUnauthorized());
        String viewer = login("viewer", "Viewer12345");
        mvc.perform(get("/api/v1/auth/me").header(HttpHeaders.AUTHORIZATION, viewer))
                .andExpect(jsonPath("$.role").value("VIEWER"));
        for (String path : List.of("/api/v1/admin/users", "/api/v1/admin/imports", "/api/v1/admin/audit")) {
            mvc.perform(get(path).header(HttpHeaders.AUTHORIZATION, viewer))
                    .andExpect(status().isForbidden())
                    .andExpect(jsonPath("$.code").value("ACCESS_DENIED"));
        }
        mvc.perform(get("/api/v1/admin/users").header(HttpHeaders.AUTHORIZATION, login("analyst", "Analyst12345")))
                .andExpect(status().isForbidden());
        assertThat(jdbc.queryForObject("SELECT count(*) FROM audit_log WHERE action = 'ACCESS_DENIED'", Long.class))
                .isGreaterThanOrEqualTo(4);
        mvc.perform(get("/actuator/health")).andExpect(status().isOk());
        mvc.perform(post("/api/v1/auth/login").contentType(MediaType.APPLICATION_JSON)
                        .content("{\"username\":\"viewer\",\"password\":\"wrong-password1\"}"))
                .andExpect(status().isUnauthorized())
                .andExpect(jsonPath("$.code").value("AUTH_INVALID_CREDENTIALS"));
    }

    @Test
    void lockoutRefreshAndLogout() throws Exception {
        String admin = login("admin", "Admin12345");
        mvc.perform(post("/api/v1/admin/users").header(HttpHeaders.AUTHORIZATION, admin)
                        .contentType(MediaType.APPLICATION_JSON)
                        .content("{\"username\":\"lock.me\",\"password\":\"Password123\",\"role\":\"VIEWER\"}"))
                .andExpect(status().isCreated());
        for (int i = 0; i < 4; i++) {
            mvc.perform(post("/api/v1/auth/login").contentType(MediaType.APPLICATION_JSON)
                    .content("{\"username\":\"lock.me\",\"password\":\"bad\"}")).andExpect(status().isUnauthorized());
        }
        mvc.perform(post("/api/v1/auth/login").contentType(MediaType.APPLICATION_JSON)
                        .content("{\"username\":\"lock.me\",\"password\":\"bad\"}"))
                .andExpect(status().isLocked())
                .andExpect(jsonPath("$.code").value("AUTH_LOCKED"));
        mvc.perform(post("/api/v1/auth/login").contentType(MediaType.APPLICATION_JSON)
                        .content("{\"username\":\"lock.me\",\"password\":\"Password123\"}"))
                .andExpect(status().isLocked());

        MvcResult login = mvc.perform(post("/api/v1/auth/login").contentType(MediaType.APPLICATION_JSON)
                        .content("{\"username\":\"analyst\",\"password\":\"Analyst12345\"}"))
                .andExpect(cookie().httpOnly("refresh_token", true))
                .andExpect(jsonPath("$.expiresIn").value(3600))
                .andReturn();
        Cookie refresh = login.getResponse().getCookie("refresh_token");
        assertThat(jdbc.queryForObject("SELECT count(*) FROM refresh_token WHERE token_hash = ?", Long.class,
                refresh.getValue())).isZero();
        MvcResult refreshed = mvc.perform(post("/api/v1/auth/refresh").cookie(refresh))
                .andExpect(status().isOk()).andExpect(jsonPath("$.user.username").value("analyst")).andReturn();
        mvc.perform(post("/api/v1/auth/refresh").cookie(refresh))
                .andExpect(status().isUnauthorized()).andExpect(jsonPath("$.code").value("AUTH_TOKEN_EXPIRED"));
        Cookie rotated = refreshed.getResponse().getCookie("refresh_token");
        mvc.perform(post("/api/v1/auth/logout").cookie(rotated)).andExpect(status().isNoContent());
        mvc.perform(post("/api/v1/auth/logout").cookie(rotated)).andExpect(status().isNoContent());
        mvc.perform(post("/api/v1/auth/refresh").cookie(rotated)).andExpect(status().isUnauthorized());
    }

    @Test
    void userAdminAndSettingsRules() throws Exception {
        String admin = login("admin", "Admin12345");
        mvc.perform(post("/api/v1/admin/users").header(HttpHeaders.AUTHORIZATION, admin)
                        .contentType(MediaType.APPLICATION_JSON)
                        .content("{\"username\":\"viewer\",\"password\":\"Password123\",\"role\":\"VIEWER\"}"))
                .andExpect(status().isBadRequest());
        long adminId = jdbc.queryForObject("SELECT id FROM app_user WHERE username = 'admin'", Long.class);
        mvc.perform(patch("/api/v1/admin/users/" + adminId).header(HttpHeaders.AUTHORIZATION, admin)
                        .contentType(MediaType.APPLICATION_JSON).content("{\"enabled\":false}"))
                .andExpect(status().isForbidden());
        mvc.perform(patch("/api/v1/admin/users/" + adminId).header(HttpHeaders.AUTHORIZATION, admin)
                        .contentType(MediaType.APPLICATION_JSON).content("{\"role\":\"VIEWER\"}"))
                .andExpect(status().isForbidden());
        mvc.perform(get("/api/v1/admin/users").header(HttpHeaders.AUTHORIZATION, admin))
                .andExpect(jsonPath("$[0].passwordHash").doesNotExist());

        mvc.perform(put("/api/v1/settings").header(HttpHeaders.AUTHORIZATION, admin).contentType(MediaType.APPLICATION_JSON)
                        .content("{\"b1\":0.5,\"b2\":0.4,\"b3\":0.75,\"groupingWindowSeconds\":60}"))
                .andExpect(status().isBadRequest());
        mvc.perform(put("/api/v1/settings").header(HttpHeaders.AUTHORIZATION, login("viewer", "Viewer12345"))
                        .contentType(MediaType.APPLICATION_JSON)
                        .content("{\"b1\":0.25,\"b2\":0.5,\"b3\":0.75,\"groupingWindowSeconds\":60}"))
                .andExpect(status().isForbidden());
        mvc.perform(put("/api/v1/settings").header(HttpHeaders.AUTHORIZATION, admin).contentType(MediaType.APPLICATION_JSON)
                        .content("{\"b1\":0.25,\"b2\":0.5,\"b3\":0.75,\"groupingWindowSeconds\":90}"))
                .andExpect(status().isOk())
                .andExpect(jsonPath("$.groupingWindowSeconds").value(90))
                .andExpect(jsonPath("$.updatedBy").value("admin"));
        mvc.perform(get("/api/v1/admin/audit?action=SETTINGS_UPDATE").header(HttpHeaders.AUTHORIZATION, admin))
                .andExpect(jsonPath("$.totalElements").value(1))
                .andExpect(jsonPath("$.content[0].after.groupingWindowSeconds").value(90));
        mvc.perform(put("/api/v1/settings").header(HttpHeaders.AUTHORIZATION, admin).contentType(MediaType.APPLICATION_JSON)
                .content("{\"b1\":0.25,\"b2\":0.5,\"b3\":0.75,\"groupingWindowSeconds\":60}")).andExpect(status().isOk());
    }

    private String criticalAlertId() {
        return jdbc.queryForObject("SELECT id::text FROM alert WHERE scenario = 'T1' AND severity = 'CRITICAL'",
                String.class);
    }

    private void awaitImport() throws Exception {
        for (int i = 0; i < 300; i++) {
            Map<String, Object> row = jdbc.queryForMap("SELECT status, error FROM artifact_import ORDER BY id DESC LIMIT 1");
            if ("SUCCEEDED".equals(row.get("status"))) {
                return;
            }
            assertThat(row.get("status")).as("import error: %s", row.get("error")).isNotEqualTo("FAILED");
            Thread.sleep(100);
        }
        throw new AssertionError("import timeout");
    }

    private String login(String username, String password) throws Exception {
        MvcResult result = mvc.perform(post("/api/v1/auth/login").contentType(MediaType.APPLICATION_JSON)
                        .content("{\"username\":\"" + username + "\",\"password\":\"" + password + "\"}"))
                .andExpect(status().isOk())
                .andExpect(content().contentTypeCompatibleWith(MediaType.APPLICATION_JSON))
                .andReturn();
        return "Bearer " + JsonPath.read(result.getResponse().getContentAsString(), "$.accessToken");
    }

    private static Path createArtifacts() {
        try {
            Path root = Files.createTempDirectory("ead-artifacts-");
            ArtifactFixture.create(root);
            return root;
        } catch (Exception e) {
            throw new IllegalStateException(e);
        }
    }
}
