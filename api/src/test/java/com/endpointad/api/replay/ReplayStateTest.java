package com.endpointad.api.replay;

import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.assertThatThrownBy;

import com.endpointad.api.common.ApiException;
import com.endpointad.api.common.ErrorCode;
import com.endpointad.api.replay.ReplayState.Command;
import org.junit.jupiter.params.ParameterizedTest;
import org.junit.jupiter.params.provider.CsvSource;

class ReplayStateTest {

    @ParameterizedTest
    @CsvSource({
            "READY, PLAY, PLAYING", "READY, STOP, STOPPED",
            "PLAYING, PAUSE, PAUSED", "PLAYING, STOP, STOPPED", "PLAYING, SEEK, PLAYING", "PLAYING, SPEED, PLAYING",
            "PLAYING, INJECT, PLAYING", "PLAYING, FINISH, FINISHED", "PLAYING, PLAY, PLAYING",
            "PAUSED, PLAY, PLAYING", "PAUSED, STOP, STOPPED", "PAUSED, SEEK, PAUSED", "PAUSED, SPEED, PAUSED",
            "PAUSED, INJECT, PAUSED", "PAUSED, PAUSE, PAUSED", "STOPPED, STOP, STOPPED"})
    void allowedTransitions(ReplayState from, Command command, ReplayState to) {
        assertThat(from.apply(command)).isEqualTo(to);
    }

    @ParameterizedTest
    @CsvSource({"READY, PAUSE", "READY, SEEK", "READY, INJECT", "PAUSED, FINISH", "STOPPED, PLAY", "STOPPED, SEEK",
            "FINISHED, PLAY", "FINISHED, STOP", "FINISHED, INJECT"})
    void rejectedTransitions(ReplayState from, Command command) {
        assertThatThrownBy(() -> from.apply(command))
                .isInstanceOfSatisfying(ApiException.class,
                        e -> assertThat(e.code()).isEqualTo(ErrorCode.REPLAY_INVALID_STATE));
    }
}
