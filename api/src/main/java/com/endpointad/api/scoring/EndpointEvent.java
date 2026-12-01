package com.endpointad.api.scoring;

import java.time.Instant;
import java.util.UUID;

/** Một dòng bảng event (DR-01 + metadata) dùng cho ingest, phát lại và upload. */
public record EndpointEvent(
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
        Integer label,
        String labelSource,
        String attackTechnique,
        String attackTactic,
        String scenario,
        String track,
        Long importId,
        UUID replaySessionId,
        UUID uploadJobId) {

    public EndpointEvent withUid(String uid) {
        return new EndpointEvent(uid, ts, hostId, osFamily, logChannel, eventCategory, eventCode, user, processName,
                parentProcessName, commandLine, target, outcome, numArgs, rawMessage, label, labelSource,
                attackTechnique, attackTactic, scenario, track, importId, replaySessionId, uploadJobId);
    }

    public EndpointEvent withContext(String newScenario, String newTrack, Long newImportId,
                                     UUID newReplaySessionId, UUID newUploadJobId) {
        return new EndpointEvent(eventUid, ts, hostId, osFamily, logChannel, eventCategory, eventCode, user,
                processName, parentProcessName, commandLine, target, outcome, numArgs, rawMessage, label,
                labelSource, attackTechnique, attackTactic, newScenario, newTrack, newImportId, newReplaySessionId,
                newUploadJobId);
    }
}
