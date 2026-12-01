package com.endpointad.api.alert;

import com.endpointad.api.common.PageRequestParams;
import com.endpointad.api.common.PageResponse;
import com.endpointad.api.config.Roles;
import java.security.Principal;
import java.util.UUID;
import org.springframework.http.ContentDisposition;
import org.springframework.http.HttpHeaders;
import org.springframework.http.MediaType;
import org.springframework.http.ResponseEntity;
import org.springframework.security.access.prepost.PreAuthorize;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PatchMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RequestParam;
import org.springframework.web.bind.annotation.RestController;
import org.springframework.web.servlet.mvc.method.annotation.StreamingResponseBody;

/** /api/v1/alerts (FR-ALT-001..004). POST /alerts/{id}/explanations/llm thuộc api-realtime. */
@RestController
@RequestMapping("/api/v1/alerts")
public class AlertController {

    private static final MediaType TEXT_CSV = new MediaType("text", "csv", java.nio.charset.StandardCharsets.UTF_8);

    private final AlertQueryService queries;
    private final AlertStatusService statuses;
    private final AlertCsvExporter exporter;

    public AlertController(AlertQueryService queries, AlertStatusService statuses, AlertCsvExporter exporter) {
        this.queries = queries;
        this.statuses = statuses;
        this.exporter = exporter;
    }

    @GetMapping
    @PreAuthorize(Roles.VIEWER_PLUS)
    public PageResponse<AlertSummary> list(AlertFilter.Raw raw,
                                           @RequestParam(required = false) Integer page,
                                           @RequestParam(required = false) Integer size,
                                           @RequestParam(required = false) String sort) {
        PageRequestParams paging = PageRequestParams.parse(page, size, sort, AlertQueryService.SORTS, "lastTs,desc");
        return queries.list(AlertFilter.parse(raw), paging);
    }

    @GetMapping("/export.csv")
    @PreAuthorize(Roles.ANALYST_PLUS)
    public ResponseEntity<StreamingResponseBody> export(AlertFilter.Raw raw) {
        AlertFilter filter = AlertFilter.parse(raw);
        exporter.ensureExportable(filter);
        StreamingResponseBody body = out -> exporter.write(filter, out);
        return ResponseEntity.ok()
                .contentType(TEXT_CSV)
                .header(HttpHeaders.CONTENT_DISPOSITION,
                        ContentDisposition.attachment().filename(exporter.fileName(filter)).build().toString())
                .body(body);
    }

    @GetMapping("/{id}")
    @PreAuthorize(Roles.VIEWER_PLUS)
    public AlertQueryService.AlertDetail detail(@PathVariable UUID id) {
        return queries.detail(id);
    }

    @PatchMapping("/{id}/status")
    @PreAuthorize(Roles.ANALYST_PLUS)
    public AlertSummary changeStatus(@PathVariable UUID id, @RequestBody AlertStatusService.StatusChange change,
                                     Principal principal) {
        return statuses.change(id, change, principal.getName());
    }

    @PostMapping("/status:batch")
    @PreAuthorize(Roles.ANALYST_PLUS)
    public AlertStatusService.BatchResult changeBatch(@RequestBody AlertStatusService.BatchChange batch,
                                                      Principal principal) {
        return statuses.changeBatch(batch, principal.getName());
    }
}
