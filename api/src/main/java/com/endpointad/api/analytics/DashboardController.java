package com.endpointad.api.analytics;

import com.endpointad.api.common.PageRequestParams;
import com.endpointad.api.common.PageResponse;
import com.endpointad.api.config.Roles;
import com.fasterxml.jackson.databind.JsonNode;
import java.util.Map;
import org.springframework.security.access.prepost.PreAuthorize;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RequestParam;
import org.springframework.web.bind.annotation.RestController;

/** Endpoint đọc dashboard VIEWER+: OVR, HST, CMP, ATK, BEN. */
@RestController
@RequestMapping("/api/v1")
@PreAuthorize(Roles.VIEWER_PLUS)
public class DashboardController {

    private final OverviewService overview;
    private final TimelineService timeline;
    private final HostService hosts;
    private final ModelComparisonService models;
    private final AttackHeatmapService attack;

    public DashboardController(OverviewService overview, TimelineService timeline, HostService hosts,
                               ModelComparisonService models, AttackHeatmapService attack) {
        this.overview = overview;
        this.timeline = timeline;
        this.hosts = hosts;
        this.models = models;
        this.attack = attack;
    }

    @GetMapping("/overview")
    public OverviewService.Overview overview(@RequestParam(required = false) String scenario,
                                             @RequestParam(required = false) String from,
                                             @RequestParam(required = false) String to) {
        return overview.overview(DashboardScope.parse(scenario, from, to));
    }

    @GetMapping("/timeline")
    public TimelineService.Timeline timeline(@RequestParam(required = false) String scenario,
                                             @RequestParam(required = false) String from,
                                             @RequestParam(required = false) String to,
                                             @RequestParam(required = false) String bucket) {
        return timeline.timeline(DashboardScope.parse(scenario, from, to), bucket);
    }

    @GetMapping("/hosts")
    public PageResponse<HostService.HostRow> hosts(@RequestParam(required = false) String scenario,
                                                   @RequestParam(required = false) String from,
                                                   @RequestParam(required = false) String to,
                                                   @RequestParam(required = false) Integer page,
                                                   @RequestParam(required = false) Integer size,
                                                   @RequestParam(required = false) String sort) {
        PageRequestParams paging = PageRequestParams.parse(page, size, sort, HostService.SORTS, "riskScore,desc");
        return hosts.hosts(DashboardScope.parse(scenario, from, to), paging);
    }

    @GetMapping("/hosts/{id}/timeline")
    public HostService.HostTimeline hostTimeline(@PathVariable String id,
                                                 @RequestParam(required = false) String scenario,
                                                 @RequestParam(required = false) String from,
                                                 @RequestParam(required = false) String to) {
        return hosts.timeline(id, DashboardScope.parse(scenario, from, to));
    }

    @GetMapping("/models")
    public ModelComparisonService.Models models() {
        return models.models();
    }

    @GetMapping("/metrics")
    public ModelComparisonService.Metrics metrics(@RequestParam(required = false) String scenario,
                                                  @RequestParam(required = false) String variant) {
        return models.metrics(scenario, variant);
    }

    @GetMapping("/curves")
    public ModelComparisonService.Curves curves(@RequestParam(required = false) String scenario,
                                                @RequestParam(required = false) String models,
                                                @RequestParam(required = false) String type) {
        return this.models.curves(scenario, models, type);
    }

    @GetMapping("/confusion-grid")
    public ModelComparisonService.ConfusionGrid confusionGrid(@RequestParam(required = false) String scenario,
                                                              @RequestParam(required = false) String model) {
        return models.confusionGrid(scenario, model);
    }

    @GetMapping("/ablation")
    public JsonNode ablation() {
        return models.document("ablation");
    }

    @GetMapping("/attack/heatmap")
    public AttackHeatmapService.Heatmap heatmap(@RequestParam(required = false) String mode,
                                                @RequestParam(required = false) String scenario,
                                                @RequestParam(required = false) String from,
                                                @RequestParam(required = false) String to) {
        return attack.heatmap(mode, DashboardScope.parse(scenario, from, to));
    }

    @GetMapping("/benchmark/{name}")
    public JsonNode benchmark(@PathVariable String name) {
        String document = Map.of("stats", "bench_stats", "datasheet", "datasheet", "leakage", "leakage_report",
                "split", "split_report").get(name);
        if (document == null) {
            throw com.endpointad.api.common.ApiException.notFound("tài liệu benchmark");
        }
        return models.document(document);
    }
}
