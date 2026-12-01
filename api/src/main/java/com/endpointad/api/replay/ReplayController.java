package com.endpointad.api.replay;

import com.endpointad.api.config.Roles;
import com.endpointad.api.system.CurrentActor;
import java.util.List;
import java.util.UUID;
import org.springframework.http.HttpStatus;
import org.springframework.security.access.prepost.PreAuthorize;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RequestParam;
import org.springframework.web.bind.annotation.ResponseStatus;
import org.springframework.web.bind.annotation.RestController;

/** REST phát lại (API_CONTRACT §7), ANALYST+. */
@RestController
@RequestMapping("/api/v1/replay")
@PreAuthorize(Roles.ANALYST_PLUS)
public class ReplayController {

    public record SeekRequest(Double seekPercent) {}

    public record SpeedRequest(Integer speed) {}

    public record InjectRequest(String attackScenarioId, String targetHostId) {}

    private final ReplayService replay;

    public ReplayController(ReplayService replay) {
        this.replay = replay;
    }

    @PostMapping("/sessions")
    @ResponseStatus(HttpStatus.CREATED)
    public ReplaySession.View create(@RequestBody ReplayService.CreateRequest request) {
        return replay.create(request, actor()).view();
    }

    @GetMapping("/sessions")
    public List<ReplaySession.View> list() {
        return replay.list(actor()).stream().map(ReplaySession::view).toList();
    }

    @GetMapping("/sessions/{id}")
    public ReplaySession.View get(@PathVariable UUID id) {
        return replay.get(id, actor()).view();
    }

    @PostMapping("/sessions/{id}/play")
    public ReplaySession.View play(@PathVariable UUID id) {
        return replay.play(id, actor()).view();
    }

    @PostMapping("/sessions/{id}/pause")
    public ReplaySession.View pause(@PathVariable UUID id) {
        return replay.pause(id, actor()).view();
    }

    @PostMapping("/sessions/{id}/stop")
    public ReplaySession.View stop(@PathVariable UUID id) {
        return replay.stop(id, actor()).view();
    }

    @PostMapping("/sessions/{id}/seek")
    public ReplaySession.View seek(@PathVariable UUID id, @RequestBody SeekRequest request) {
        return replay.seek(id, request.seekPercent(), actor()).view();
    }

    @PostMapping("/sessions/{id}/speed")
    public ReplaySession.View speed(@PathVariable UUID id, @RequestBody SpeedRequest request) {
        return replay.speed(id, request.speed(), actor()).view();
    }

    @PostMapping("/sessions/{id}/inject")
    public ReplaySession.View inject(@PathVariable UUID id, @RequestBody InjectRequest request) {
        return replay.inject(id, request.attackScenarioId(), request.targetHostId(), actor()).view();
    }

    @GetMapping("/attack-library")
    public List<AttackLibrary.Entry> attackLibrary() {
        return replay.attackLibrary();
    }

    @GetMapping("/hosts")
    public List<String> hosts(@RequestParam(defaultValue = "T1") String scenario) {
        return replay.hosts(scenario);
    }

    private static CurrentActor actor() {
        return CurrentActor.current();
    }
}
