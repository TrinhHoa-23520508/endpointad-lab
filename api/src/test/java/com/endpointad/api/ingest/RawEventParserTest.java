package com.endpointad.api.ingest;

import static org.assertj.core.api.Assertions.assertThat;

import com.endpointad.api.common.ApiException;
import com.endpointad.api.scoring.EndpointEvent;
import com.endpointad.api.scoring.EventUids;
import java.time.Instant;
import java.util.HashMap;
import java.util.Map;
import org.junit.jupiter.api.Test;

class RawEventParserTest {

    private static final Instant NOW = Instant.parse("2026-11-29T00:00:00Z");

    private static Map<String, String> valid() {
        Map<String, String> m = new HashMap<>();
        m.put("ts", "2026-11-20T09:14:03.120Z");
        m.put("host_id", "h_1a2b3c4d");
        m.put("os_family", "windows");
        m.put("log_channel", "sysmon");
        m.put("event_code", "1");
        m.put("process_name", "powershell.exe");
        m.put("num_args", "5");
        return m;
    }

    @Test
    void parsesValidEvent() {
        RawEventParser.Parsed parsed = RawEventParser.parse(valid(), "W", NOW);
        assertThat(parsed.valid()).isTrue();
        assertThat(parsed.event().numArgs()).isEqualTo(5);
        assertThat(parsed.event().ts()).isEqualTo(Instant.parse("2026-11-20T09:14:03.120Z"));
    }

    @Test
    void rejectsMissingRequiredAndFutureTs() {
        Map<String, String> m = valid();
        m.remove("host_id");
        m.put("ts", "2026-11-30T00:00:01Z");
        RawEventParser.Parsed parsed = RawEventParser.parse(m, "W", NOW);
        assertThat(parsed.errors()).extracting(ApiException.FieldError::field).containsExactlyInAnyOrder("ts", "host_id");
    }

    @Test
    void tsExactly24hInFutureIsAccepted() {
        Map<String, String> m = valid();
        m.put("ts", "2026-11-30T00:00:00Z");
        assertThat(RawEventParser.parse(m, "W", NOW).valid()).isTrue();
    }

    @Test
    void rejectsTrackMismatchAndBadUid() {
        Map<String, String> m = valid();
        m.put("event_uid", "XYZ");
        RawEventParser.Parsed parsed = RawEventParser.parse(m, "L", NOW);
        assertThat(parsed.errors()).extracting(ApiException.FieldError::field)
                .containsExactlyInAnyOrder("os_family", "event_uid");
    }

    @Test
    void liveUidFollowsContractRule() {
        EndpointEvent event = RawEventParser.parse(valid(), "W", NOW).event();
        String expected = EventUidsTestHelper.sha256(
                "live|h_1a2b3c4d|2026-11-20T09:14:03.120Z|1|powershell.exe|");
        assertThat(EventUids.live(event)).isEqualTo(expected).hasSize(64);
    }
}
