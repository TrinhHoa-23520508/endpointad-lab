package com.endpointad.api.system;

import com.endpointad.api.config.Roles;
import com.endpointad.api.scoring.ActiveModelRepository;
import com.endpointad.api.scoring.MlClient;
import com.endpointad.api.scoring.MlDtos;
import com.endpointad.api.scoring.MlServiceException;
import java.time.Clock;
import java.time.Instant;
import org.springframework.security.access.prepost.PreAuthorize;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RestController;

/** GET /api/v1/system/status (API_CONTRACT §10): trạng thái ML/LLM cho biểu tượng trên thanh trên (NFR-REL-001). */
@RestController
public class SystemStatusController {

    public record Ml(String status, String runId, Long latencyMs) {}

    public record Llm(boolean configured, String provider) {}

    public record SystemStatus(Ml ml, Llm llm, String activeRunId, boolean synthetic, Instant serverTime) {}

    private final MlClient mlClient;
    private final ActiveModelRepository activeModels;
    private final Clock clock;

    public SystemStatusController(MlClient mlClient, ActiveModelRepository activeModels, Clock clock) {
        this.mlClient = mlClient;
        this.activeModels = activeModels;
        this.clock = clock;
    }

    @GetMapping("/api/v1/system/status")
    @PreAuthorize(Roles.VIEWER_PLUS)
    public SystemStatus status() {
        var active = activeModels.activeImport();
        long started = System.nanoTime();
        Ml ml;
        Llm llm;
        try {
            MlDtos.Health health = mlClient.health();
            long latency = (System.nanoTime() - started) / 1_000_000;
            ml = new Ml("UP".equals(health.status()) ? "UP" : "DOWN", health.runId(), latency);
            llm = health.llm() == null ? new Llm(false, null)
                    : new Llm(health.llm().configured(), health.llm().provider());
        } catch (MlServiceException e) {
            ml = new Ml("DOWN", null, null);
            llm = new Llm(false, null);
        }
        return new SystemStatus(ml, llm, active.map(ActiveModelRepository.ActiveImport::runId).orElse(null),
                active.map(ActiveModelRepository.ActiveImport::synthetic).orElse(false), clock.instant());
    }
}
