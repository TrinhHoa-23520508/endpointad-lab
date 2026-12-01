package com.endpointad.api.ingest;

import com.endpointad.api.common.ApiException;
import com.endpointad.api.common.ErrorCode;
import com.endpointad.api.scoring.ActiveModelRepository;
import com.endpointad.api.scoring.EndpointEvent;
import com.endpointad.api.scoring.EventScoringPipeline;
import com.endpointad.api.scoring.EventStore;
import com.endpointad.api.scoring.EventUids;
import com.endpointad.api.scoring.ScoringService.ScoringMode;
import com.fasterxml.jackson.annotation.JsonProperty;
import com.fasterxml.jackson.databind.JsonNode;
import jakarta.annotation.PreDestroy;
import java.time.Clock;
import java.time.Instant;
import java.util.ArrayList;
import java.util.HashMap;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.Set;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.stream.Collectors;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.stereotype.Service;

/** FR-ING-002: kiểm lô, lưu sự kiện LIVE idempotent, chấm điểm + cảnh báo bất đồng bộ để giữ 202 nhanh. */
@Service
public class IngestService {

    public static final int MAX_EVENTS = 500;
    public static final String LIVE = "LIVE";
    private static final Logger log = LoggerFactory.getLogger(IngestService.class);

    public record Rejected(int index, String reason) {}

    public record IngestResponse(int accepted, List<Rejected> rejected,
                                 @JsonProperty("event_uids") List<String> eventUids) {}

    private final EventStore store;
    private final EventScoringPipeline pipeline;
    private final ActiveModelRepository activeModels;
    private final Clock clock;
    private final ExecutorService scoringExecutor = Executors.newSingleThreadExecutor(r -> {
        Thread t = new Thread(r, "ingest-scoring");
        t.setDaemon(true);
        return t;
    });

    public IngestService(EventStore store, EventScoringPipeline pipeline, ActiveModelRepository activeModels,
                         Clock clock) {
        this.store = store;
        this.pipeline = pipeline;
        this.activeModels = activeModels;
        this.clock = clock;
    }

    public IngestResponse ingest(JsonNode body) {
        String track = requireTrack(body);
        JsonNode events = requireEvents(body);
        if (!activeModels.hasModel(track)) {
            throw new ApiException(ErrorCode.MODEL_NOT_AVAILABLE);
        }
        Instant now = clock.instant();
        Map<String, EndpointEvent> valid = new LinkedHashMap<>();
        List<Rejected> rejected = new ArrayList<>();
        for (int i = 0; i < events.size(); i++) {
            RawEventParser.Parsed parsed = parse(events.get(i), track, now);
            if (!parsed.valid()) {
                rejected.add(new Rejected(i, describe(parsed.errors())));
                continue;
            }
            EndpointEvent event = parsed.event().withContext(LIVE, track, null, null, null);
            EndpointEvent withUid = event.withUid(event.eventUid() != null ? event.eventUid() : EventUids.live(event));
            valid.putIfAbsent(withUid.eventUid(), withUid);
        }
        List<EndpointEvent> toStore = List.copyOf(valid.values());
        Set<String> inserted = toStore.isEmpty() ? Set.of() : store.insertNew(toStore);
        List<EndpointEvent> fresh = toStore.stream().filter(e -> inserted.contains(e.eventUid())).toList();
        scoreAsync(track, fresh);
        List<String> uids = new ArrayList<>(valid.keySet());
        return new IngestResponse(uids.size(), rejected, uids);
    }

    private void scoreAsync(String track, List<EndpointEvent> events) {
        if (events.isEmpty()) {
            return;
        }
        scoringExecutor.submit(() -> {
            try {
                pipeline.process(new EventScoringPipeline.Request(track, events, ScoringMode.ONLINE, true, true));
            } catch (RuntimeException e) {
                log.error("Scoring of {} LIVE events failed", events.size(), e);
            }
        });
    }

    private static String requireTrack(JsonNode body) {
        String track = body.path("track").asText("");
        if (!"W".equals(track) && !"L".equals(track)) {
            throw ApiException.invalid("track", "must be W|L");
        }
        return track;
    }

    private static JsonNode requireEvents(JsonNode body) {
        JsonNode events = body.path("events");
        if (!events.isArray() || events.isEmpty()) {
            throw ApiException.invalid("events", "must contain 1..500 events");
        }
        if (events.size() > MAX_EVENTS) {
            throw new ApiException(ErrorCode.PAYLOAD_TOO_LARGE, "Lô vượt 500 sự kiện",
                    List.of(new ApiException.FieldError("events", "more than 500 events")));
        }
        return events;
    }

    private static RawEventParser.Parsed parse(JsonNode node, String track, Instant now) {
        if (!node.isObject()) {
            return new RawEventParser.Parsed(null, List.of(new ApiException.FieldError("event", "must be object")));
        }
        Map<String, String> fields = new HashMap<>();
        node.fields().forEachRemaining(f -> {
            JsonNode v = f.getValue();
            if (!v.isNull()) {
                fields.put(f.getKey(), v.isValueNode() ? v.asText() : v.toString());
            }
        });
        fields.remove("label");
        return RawEventParser.parse(fields, track, now);
    }

    private static String describe(List<ApiException.FieldError> errors) {
        return errors.stream().map(e -> e.field() + ": " + e.reason()).collect(Collectors.joining("; "));
    }

    @PreDestroy
    void shutdown() {
        scoringExecutor.shutdown();
    }
}
