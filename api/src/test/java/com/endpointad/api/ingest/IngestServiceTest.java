package com.endpointad.api.ingest;

import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.assertThatThrownBy;
import static org.mockito.ArgumentMatchers.any;
import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.when;

import com.endpointad.api.common.ApiException;
import com.endpointad.api.common.ErrorCode;
import com.endpointad.api.scoring.ActiveModelRepository;
import com.endpointad.api.scoring.EndpointEvent;
import com.endpointad.api.scoring.EventScoringPipeline;
import com.endpointad.api.scoring.EventStore;
import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;
import com.fasterxml.jackson.databind.node.ArrayNode;
import com.fasterxml.jackson.databind.node.ObjectNode;
import java.time.Clock;
import java.time.Instant;
import java.time.ZoneOffset;
import java.util.LinkedHashSet;
import java.util.List;
import java.util.Set;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;

class IngestServiceTest {

    private final ObjectMapper mapper = new ObjectMapper();
    private EventStore store;
    private ActiveModelRepository active;
    private IngestService service;

    @BeforeEach
    void setUp() {
        store = mock(EventStore.class);
        active = mock(ActiveModelRepository.class);
        when(active.hasModel("W")).thenReturn(true);
        when(store.insertNew(any())).thenAnswer(inv -> {
            List<EndpointEvent> events = inv.getArgument(0);
            Set<String> uids = new LinkedHashSet<>();
            events.forEach(e -> uids.add(e.eventUid()));
            return uids;
        });
        service = new IngestService(store, mock(EventScoringPipeline.class), active,
                Clock.fixed(Instant.parse("2026-11-29T00:00:00Z"), ZoneOffset.UTC));
    }

    private ObjectNode event(String ts) {
        ObjectNode e = mapper.createObjectNode();
        e.put("ts", ts);
        e.put("host_id", "h_1a2b3c4d");
        e.put("os_family", "windows");
        e.put("log_channel", "sysmon");
        e.put("event_code", "1");
        e.put("num_args", 3);
        return e;
    }

    private JsonNode body(String track, ObjectNode... events) {
        ObjectNode body = mapper.createObjectNode();
        body.put("track", track);
        ArrayNode array = body.putArray("events");
        for (ObjectNode e : events) {
            array.add(e);
        }
        return body;
    }

    @Test
    void acceptsValidRejectsInvalidPerIndex() {
        ObjectNode bad = event("2026-12-05T00:00:00Z");
        IngestService.IngestResponse response = service.ingest(body("W", event("2026-11-20T09:14:03.120Z"), bad));
        assertThat(response.accepted()).isEqualTo(1);
        assertThat(response.rejected()).singleElement().satisfies(r -> {
            assertThat(r.index()).isEqualTo(1);
            assertThat(r.reason()).contains("ts");
        });
        assertThat(response.eventUids()).singleElement().asString().hasSize(64);
    }

    @Test
    void duplicateEventsInBatchCollapseToOneUid() {
        IngestService.IngestResponse response = service.ingest(
                body("W", event("2026-11-20T09:14:03.120Z"), event("2026-11-20T09:14:03.120Z")));
        assertThat(response.eventUids()).hasSize(1);
    }

    @Test
    void sameEventTwiceGivesSameUid() {
        String first = service.ingest(body("W", event("2026-11-20T09:14:03.120Z"))).eventUids().get(0);
        String second = service.ingest(body("W", event("2026-11-20T09:14:03.120Z"))).eventUids().get(0);
        assertThat(first).isEqualTo(second);
    }

    @Test
    void batchLimitsAndTrack() {
        ObjectNode[] tooMany = new ObjectNode[501];
        for (int i = 0; i < tooMany.length; i++) {
            tooMany[i] = event("2026-11-20T09:14:03.120Z");
        }
        assertThatThrownBy(() -> service.ingest(body("W", tooMany)))
                .isInstanceOfSatisfying(ApiException.class, e -> assertThat(e.code().status().value()).isEqualTo(413));
        assertThatThrownBy(() -> service.ingest(body("W")))
                .isInstanceOfSatisfying(ApiException.class, e -> assertThat(e.code()).isEqualTo(ErrorCode.INPUT_INVALID));
        assertThatThrownBy(() -> service.ingest(body("X", event("2026-11-20T09:14:03.120Z"))))
                .isInstanceOfSatisfying(ApiException.class, e -> assertThat(e.code()).isEqualTo(ErrorCode.INPUT_INVALID));
        assertThatThrownBy(() -> service.ingest(body("L", event("2026-11-20T09:14:03.120Z"))))
                .isInstanceOfSatisfying(ApiException.class,
                        e -> assertThat(e.code()).isEqualTo(ErrorCode.MODEL_NOT_AVAILABLE));
    }
}
