package com.endpointad.api.analytics;

import static org.assertj.core.api.Assertions.assertThat;

import com.fasterxml.jackson.databind.ObjectMapper;
import java.time.Duration;
import org.junit.jupiter.api.Test;

class AnalyticsRulesTest {

    @Test
    void autoBucketKeepsAtMost500Points() {
        assertThat(TimelineBucket.choose("auto", Duration.ofHours(2)).label()).isEqualTo("1m");
        assertThat(TimelineBucket.choose("auto", Duration.ofDays(1)).label()).isEqualTo("5m");
        assertThat(TimelineBucket.choose("auto", Duration.ofDays(10)).label()).isEqualTo("1h");
        assertThat(TimelineBucket.choose("1m", Duration.ofDays(10)).label()).isEqualTo("1h");
        assertThat(TimelineBucket.choose("1d", Duration.ofHours(1)).label()).isEqualTo("1d");
        assertThat(Duration.ofDays(3000).toSeconds() / TimelineBucket.choose("auto", Duration.ofDays(3000)).seconds())
                .isLessThan(TimelineBucket.MAX_POINTS);
    }

    @Test
    void confusionGridRatiosAreNullWhenUndefined() throws Exception {
        var mapper = new ObjectMapper();
        var row = ModelComparisonService.gridRow(mapper.readTree("{\"threshold\":0.5,\"tp\":8,\"fp\":2,\"tn\":85,\"fn\":5}"));
        assertThat(row.precision()).isEqualTo(0.8);
        assertThat(row.recall()).isCloseTo(8.0 / 13, org.assertj.core.data.Offset.offset(1e-9));
        assertThat(row.fpr()).isCloseTo(2.0 / 87, org.assertj.core.data.Offset.offset(1e-9));
        var empty = ModelComparisonService.gridRow(mapper.readTree("{\"threshold\":1.0,\"tp\":0,\"fp\":0,\"tn\":90,\"fn\":10}"));
        assertThat(empty.precision()).isNull();
        assertThat(empty.f1()).isNull();
        assertThat(empty.recall()).isEqualTo(0.0);
    }
}
