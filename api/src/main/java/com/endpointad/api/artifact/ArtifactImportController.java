package com.endpointad.api.artifact;

import com.endpointad.api.config.Roles;
import java.security.Principal;
import java.util.List;
import org.springframework.http.HttpStatus;
import org.springframework.security.access.prepost.PreAuthorize;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.ResponseStatus;
import org.springframework.web.bind.annotation.RestController;

/** /api/v1/admin/imports (FR-ING-001, ADMIN). */
@RestController
@RequestMapping("/api/v1/admin/imports")
@PreAuthorize(Roles.ADMIN)
public class ArtifactImportController {

    /** Body POST /admin/imports. */
    public record StartImport(String runId) {}

    private final ArtifactImportService service;

    public ArtifactImportController(ArtifactImportService service) {
        this.service = service;
    }

    @GetMapping
    public List<ArtifactImportRepository.ImportView> list() {
        return service.list();
    }

    @GetMapping("/available")
    public List<ArtifactImportService.AvailableView> available() {
        return service.available();
    }

    @PostMapping
    @ResponseStatus(HttpStatus.ACCEPTED)
    public ArtifactImportRepository.ImportView start(@RequestBody StartImport request, Principal principal) {
        return service.start(request.runId(), principal.getName());
    }

    @PostMapping("/{id}/activate")
    public ArtifactImportRepository.ImportView activate(@PathVariable long id, Principal principal) {
        return service.activate(id, principal.getName());
    }
}
