package com.endpointad.api.explanation;

import com.endpointad.api.common.ApiException;
import com.endpointad.api.common.ErrorCode;
import com.endpointad.api.scoring.MlClient;
import com.endpointad.api.scoring.MlDtos;
import com.endpointad.api.scoring.MlServiceException;
import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;
import com.fasterxml.jackson.databind.node.ObjectNode;
import java.io.IOException;
import java.time.Instant;
import java.util.ArrayList;
import java.util.HashSet;
import java.util.List;
import java.util.OptionalLong;
import java.util.Set;
import java.util.UUID;
import org.springframework.stereotype.Service;

/**
 * Diễn giải LLM theo yêu cầu (FR-XAI-003/004): cache → hạn mức 10/phút/người → ML /explain → lưu explanation.
 * Lỗi ML ánh xạ sang LLM_UNAVAILABLE / LLM_QUOTA_EXCEEDED / LLM_OUTPUT_INVALID; đầu ra sai không được lưu.
 */
@Service
public class ExplanationService {

    public static final double LOW_FAITHFULNESS = 0.6;

    public record LlmExplanation(String summary, List<String> reasons, List<String> suggestedActions,
                                 List<String> citedFeatures, Double faithfulness, boolean lowFaithfulness,
                                 String promptVersion, String llmModel, boolean cached, Instant createdAt) {}

    private final ExplanationRepository repository;
    private final MlClient mlClient;
    private final LlmRateLimiter rateLimiter;
    private final ObjectMapper mapper;

    public ExplanationService(ExplanationRepository repository, MlClient mlClient, LlmRateLimiter rateLimiter,
                              ObjectMapper mapper) {
        this.repository = repository;
        this.mlClient = mlClient;
        this.rateLimiter = rateLimiter;
        this.mapper = mapper;
    }

    public LlmExplanation explain(UUID alertId, boolean force, String username) {
        ExplanationRepository.AlertContext alert = repository.alert(alertId)
                .orElseThrow(() -> ApiException.notFound("cảnh báo"));
        if (!force) {
            var cached = repository.cached(alertId);
            if (cached.isPresent()) {
                return toView(cached.get(), true);
            }
        }
        OptionalLong retryAfter = rateLimiter.tryAcquire(username);
        if (retryAfter.isPresent()) {
            throw new ApiException(ErrorCode.LLM_QUOTA_EXCEEDED, ErrorCode.LLM_QUOTA_EXCEEDED.defaultMessage(),
                    List.of(), (int) retryAfter.getAsLong());
        }
        List<MlDtos.ShapItem> shap = repository.shap(alert.maxEventUid());
        MlDtos.ExplainResponse response = callMl(alert, shap);
        if (response.llmText() == null || response.llmText().summary() == null || response.promptVersion() == null
                || response.llmModel() == null) {
            throw new ApiException(ErrorCode.LLM_OUTPUT_INVALID);
        }
        double faithfulness = response.faithfulness() != null ? response.faithfulness()
                : faithfulness(response.llmText().citedFeatures(), shap);
        var stored = repository.insert(alertId, alert.maxEventUid(), toJson(response.llmText()), response,
                faithfulness, username);
        return toView(stored, false);
    }

    /** faithfulness = |cited ∩ top-5 SHAP| / |cited|; cited rỗng → 0 (FR-XAI-004). */
    static double faithfulness(List<String> cited, List<MlDtos.ShapItem> shap) {
        if (cited == null || cited.isEmpty()) {
            return 0.0;
        }
        Set<String> top = new HashSet<>();
        shap.forEach(s -> top.add(s.feature()));
        long hits = cited.stream().filter(top::contains).count();
        return (double) hits / cited.size();
    }

    private MlDtos.ExplainResponse callMl(ExplanationRepository.AlertContext alert, List<MlDtos.ShapItem> shap) {
        MlDtos.ExplainRequest request = new MlDtos.ExplainRequest(
                new MlDtos.ExplainAlert(alert.id().toString(), alert.scenario(), alert.hostId(), alert.severity(),
                        alert.maxScore(), alert.firstTs(), alert.lastTs(), alert.eventCount()),
                repository.events(alert.id()), shap, candidates(alert.techniquesJson()));
        try {
            return mlClient.explain(request);
        } catch (MlServiceException e) {
            throw mapMlError(e);
        }
    }

    static ApiException mapMlError(MlServiceException e) {
        if (ErrorCode.LLM_QUOTA_EXCEEDED.name().equals(e.code()) || e.httpStatus() == 429) {
            return new ApiException(ErrorCode.LLM_QUOTA_EXCEEDED, ErrorCode.LLM_QUOTA_EXCEEDED.defaultMessage(),
                    List.of(), e.retryAfterSeconds() != null ? e.retryAfterSeconds() : 60);
        }
        if (ErrorCode.LLM_OUTPUT_INVALID.name().equals(e.code()) || e.httpStatus() == 502) {
            return new ApiException(ErrorCode.LLM_OUTPUT_INVALID);
        }
        return new ApiException(ErrorCode.LLM_UNAVAILABLE);
    }

    private List<MlDtos.Candidate> candidates(String techniquesJson) {
        List<MlDtos.Candidate> result = new ArrayList<>();
        try {
            for (JsonNode t : mapper.readTree(techniquesJson == null ? "[]" : techniquesJson)) {
                result.add(new MlDtos.Candidate(t.path("techniqueId").asText(), t.path("name").asText(null),
                        t.path("tactic").asText(null), t.path("confidence").asText(null),
                        t.path("source").asText(null)));
            }
        } catch (IOException e) {
            return List.of();
        }
        return result;
    }

    private String toJson(MlDtos.LlmText text) {
        ObjectNode node = mapper.createObjectNode();
        node.put("summary", text.summary());
        node.set("reasons", mapper.valueToTree(orEmpty(text.reasons())));
        node.set("suggested_actions", mapper.valueToTree(orEmpty(text.suggestedActions())));
        node.set("cited_features", mapper.valueToTree(orEmpty(text.citedFeatures())));
        return node.toString();
    }

    private LlmExplanation toView(ExplanationRepository.Stored stored, boolean cached) {
        JsonNode text;
        try {
            text = mapper.readTree(stored.llmTextJson());
        } catch (IOException e) {
            throw new ApiException(ErrorCode.LLM_OUTPUT_INVALID);
        }
        Double faith = stored.faithfulness();
        return new LlmExplanation(text.path("summary").asText(null), strings(text, "reasons"),
                strings(text, "suggested_actions", "suggestedActions"), strings(text, "cited_features", "citedFeatures"),
                faith, faith == null || faith < LOW_FAITHFULNESS, stored.promptVersion(), stored.llmModel(), cached,
                stored.createdAt());
    }

    private static List<String> strings(JsonNode node, String... keys) {
        for (String key : keys) {
            JsonNode array = node.get(key);
            if (array != null && array.isArray()) {
                List<String> values = new ArrayList<>();
                array.forEach(v -> values.add(v.asText()));
                return values;
            }
        }
        return List.of();
    }

    private static List<String> orEmpty(List<String> values) {
        return values == null ? List.of() : values;
    }
}
