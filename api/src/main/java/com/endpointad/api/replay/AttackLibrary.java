package com.endpointad.api.replay;

import com.endpointad.api.scoring.EndpointEvent;
import com.endpointad.api.scoring.EventScoringPipeline;
import com.endpointad.api.scoring.EventUids;
import com.fasterxml.jackson.databind.JsonNode;
import java.time.Instant;
import java.util.ArrayList;
import java.util.List;
import java.util.Optional;
import java.util.UUID;

/** Thư viện tấn công attack_library.json (ARTIFACT_CONTRACT §14) và dựng sự kiện chèn (FR-RPL-002). Hàm thuần. */
public final class AttackLibrary {

    public static final String WINDOWS_TRACK = "W";

    public record Entry(String attackScenarioId, String techniqueId, String name, String tactic,
                        String descriptionVi, int eventCount) {}

    public record InjectionTarget(UUID sessionId, String scenario, long importId, String hostId, Instant simTime,
                                  int injectSeq) {}

    private final JsonNode root;

    public AttackLibrary(JsonNode root) {
        this.root = root;
    }

    public List<Entry> entries() {
        List<Entry> entries = new ArrayList<>();
        for (JsonNode node : root) {
            entries.add(new Entry(node.path("attack_scenario_id").asText(), node.path("technique_id").asText(),
                    node.path("name").asText(null), node.path("tactic").asText(null),
                    node.path("description_vi").asText(null), node.path("events").size()));
        }
        return entries;
    }

    public Optional<JsonNode> find(String attackScenarioId) {
        for (JsonNode node : root) {
            if (attackScenarioId.equals(node.path("attack_scenario_id").asText())) {
                return Optional.of(node);
            }
        }
        return Optional.empty();
    }

    /** Dời thời gian về simTime + offset_ms, thay host bằng host đích, label_source=injected_live. */
    public static List<EndpointEvent> buildEvents(JsonNode scenarioNode, InjectionTarget target) {
        String attackId = scenarioNode.path("attack_scenario_id").asText();
        String technique = scenarioNode.path("technique_id").asText(null);
        String tactic = scenarioNode.path("tactic").asText(null);
        List<EndpointEvent> events = new ArrayList<>();
        int index = 0;
        for (JsonNode e : scenarioNode.path("events")) {
            Instant ts = target.simTime().plusMillis(e.path("offset_ms").asLong(0));
            events.add(new EndpointEvent(EventUids.injected(target.sessionId(), attackId, target.injectSeq(), index),
                    ts, target.hostId(), text(e, "os_family", "windows"), text(e, "log_channel", "sysmon"),
                    text(e, "event_category", null), text(e, "event_code", "0"), text(e, "user", null),
                    text(e, "process_name", null), text(e, "parent_process_name", null),
                    text(e, "command_line", null), text(e, "target", null), text(e, "outcome", null),
                    e.hasNonNull("num_args") ? e.get("num_args").asInt() : null, text(e, "raw_message", null), 1,
                    EventScoringPipeline.INJECTED_LIVE, technique, tactic, target.scenario(), WINDOWS_TRACK,
                    target.importId(), target.sessionId(), null));
            index++;
        }
        return events;
    }

    private static String text(JsonNode node, String field, String fallback) {
        JsonNode value = node.get(field);
        return value == null || value.isNull() ? fallback : value.asText();
    }
}
