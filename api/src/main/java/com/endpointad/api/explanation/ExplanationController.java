package com.endpointad.api.explanation;

import com.endpointad.api.config.Roles;
import com.endpointad.api.system.CurrentActor;
import java.util.UUID;
import org.springframework.security.access.prepost.PreAuthorize;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RestController;

/** POST /api/v1/alerts/{id}/explanations/llm (FR-XAI-003), ANALYST+. */
@RestController
public class ExplanationController {

    public record ExplainRequest(Boolean force) {}

    private final ExplanationService explanations;

    public ExplanationController(ExplanationService explanations) {
        this.explanations = explanations;
    }

    @PostMapping("/api/v1/alerts/{id}/explanations/llm")
    @PreAuthorize(Roles.ANALYST_PLUS)
    public ExplanationService.LlmExplanation explain(@PathVariable UUID id,
                                                     @RequestBody(required = false) ExplainRequest request) {
        boolean force = request != null && Boolean.TRUE.equals(request.force());
        return explanations.explain(id, force, CurrentActor.current().username());
    }
}
