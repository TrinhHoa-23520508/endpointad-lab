package com.endpointad.api.replay;

import com.endpointad.api.common.ApiException;
import com.endpointad.api.common.ErrorCode;
import java.util.EnumMap;
import java.util.Map;

/** Máy trạng thái ReplaySession (SRS §6.3); lệnh tới đúng trạng thái hiện tại là idempotent. */
public enum ReplayState {
    READY, PLAYING, PAUSED, STOPPED, FINISHED;

    public enum Command { PLAY, PAUSE, STOP, SEEK, SPEED, INJECT, FINISH }

    private static final Map<ReplayState, Map<Command, ReplayState>> TRANSITIONS = new EnumMap<>(ReplayState.class);

    static {
        TRANSITIONS.put(READY, Map.of(Command.PLAY, PLAYING, Command.STOP, STOPPED));
        TRANSITIONS.put(PLAYING, Map.of(Command.PLAY, PLAYING, Command.PAUSE, PAUSED, Command.STOP, STOPPED,
                Command.SEEK, PLAYING, Command.SPEED, PLAYING, Command.INJECT, PLAYING, Command.FINISH, FINISHED));
        TRANSITIONS.put(PAUSED, Map.of(Command.PLAY, PLAYING, Command.PAUSE, PAUSED, Command.STOP, STOPPED,
                Command.SEEK, PAUSED, Command.SPEED, PAUSED, Command.INJECT, PAUSED));
        TRANSITIONS.put(STOPPED, Map.of(Command.STOP, STOPPED));
        TRANSITIONS.put(FINISHED, Map.of());
    }

    public ReplayState apply(Command command) {
        ReplayState next = TRANSITIONS.get(this).get(command);
        if (next == null) {
            throw new ApiException(ErrorCode.REPLAY_INVALID_STATE,
                    "Lệnh " + command + " không hợp lệ ở trạng thái " + this);
        }
        return next;
    }

    public boolean isTerminal() {
        return this == STOPPED || this == FINISHED;
    }
}
