package com.endpointad.api.event;

import com.fasterxml.jackson.annotation.JsonInclude;
import com.fasterxml.jackson.databind.PropertyNamingStrategies;
import com.fasterxml.jackson.databind.annotation.JsonNaming;
import java.time.Instant;

/**
 * Sự kiện DR-01 (snake_case theo API_CONTRACT §3) + điểm hiệu lực.
 * label/attack_technique chỉ có với T1–T3 (null → không xuất).
 */
@JsonNaming(PropertyNamingStrategies.SnakeCaseStrategy.class)
public record EventView(
        String eventUid,
        Instant ts,
        String hostId,
        String osFamily,
        String logChannel,
        String eventCategory,
        String eventCode,
        String user,
        String processName,
        String parentProcessName,
        String commandLine,
        String target,
        String outcome,
        Integer numArgs,
        String rawMessage,
        String scenario,
        String labelSource,
        String scoreStatus,
        Double ensemble,
        Boolean isAnomaly,
        String scoreSource,
        @JsonInclude(JsonInclude.Include.NON_NULL) Integer label,
        @JsonInclude(JsonInclude.Include.NON_NULL) String attackTechnique) {}
