package com.endpointad.api.settings;

import static org.assertj.core.api.Assertions.assertThatCode;
import static org.assertj.core.api.Assertions.assertThatThrownBy;

import com.endpointad.api.common.ApiException;
import org.junit.jupiter.params.ParameterizedTest;
import org.junit.jupiter.params.provider.CsvSource;

class SettingsUpdateTest {

    @ParameterizedTest
    @CsvSource({"0.25,0.5,0.75,60", "0.1,0.2,0.3,10", "0.25,0.5,0.6,600"})
    void acceptsValidSettings(double b1, double b2, double b3, int window) {
        assertThatCode(() -> new SettingsUpdate(b1, b2, b3, window).validate()).doesNotThrowAnyException();
    }

    @ParameterizedTest
    @CsvSource({"0,0.5,0.75,60", "0.5,0.5,0.75,60", "0.25,0.8,0.75,60", "0.25,0.5,1.0,60", "0.25,0.5,0.75,9",
        "0.25,0.5,0.75,601"})
    void rejectsInvalidSettings(double b1, double b2, double b3, int window) {
        assertThatThrownBy(() -> new SettingsUpdate(b1, b2, b3, window).validate()).isInstanceOf(ApiException.class);
    }
}
