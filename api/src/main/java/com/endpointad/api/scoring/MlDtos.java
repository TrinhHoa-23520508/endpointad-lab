package com.endpointad.api.scoring;

import java.util.List;
import java.util.Map;

/** DTO hợp đồng ML Service (docs/contracts/ML_SERVICE_CONTRACT.md); JSON snake_case do MlClient cấu hình. */
public final class MlDtos {

    private MlDtos() {
    }

    public record MlEvent(String eventUid, String ts, String hostId, String osFamily, String logChannel,
                          String eventCode, String eventCategory, String user, String processName,
                          String parentProcessName, String commandLine, String target, String outcome,
                          Integer numArgs) {

        public static MlEvent of(EndpointEvent e) {
            return new MlEvent(e.eventUid(), e.ts().toString(), e.hostId(), e.osFamily(), e.logChannel(),
                    e.eventCode(), e.eventCategory(), e.user(), e.processName(), e.parentProcessName(),
                    e.commandLine(), e.target(), e.outcome(), e.numArgs());
        }
    }

    public record PredictRequest(String track, List<MlEvent> events) {}

    public record ShapItem(String feature, String labelVi, Double value, double contribution) {}

    public record Candidate(String techniqueId, String name, String tactic, String confidence, String source) {}

    public record Prediction(String eventUid, Map<String, Double> scores, Map<String, Double> rawScores,
                             double ensemble, boolean isAnomaly, List<String> modelsUsed, List<ShapItem> shapTop5,
                             String explanationStatus, List<Candidate> attackCandidates) {}

    public record PredictResponse(String runId, String track, double tauEns, List<Prediction> predictions) {}

    public record Health(String status, String runId, List<String> tracks, Llm llm) {}

    public record Llm(String provider, boolean configured) {}

    public record ExplainAlert(String id, String scenario, String hostId, String severity, double maxScore,
                               String firstTs, String lastTs, int eventCount) {}

    public record ExplainRequest(ExplainAlert alert, List<MlEvent> events, List<ShapItem> shap,
                                 List<Candidate> candidates) {}

    public record LlmText(String summary, List<String> reasons, List<String> suggestedActions,
                          List<String> citedFeatures) {}

    public record ExplainResponse(LlmText llmText, Double faithfulness, String promptVersion, String llmModel,
                                  Integer tokens, Integer latencyMs) {}

    public record ErrorBody(String code, Integer status, String message) {}
}
