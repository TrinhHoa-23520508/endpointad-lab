package com.endpointad.api.artifact;

import com.endpointad.api.common.ApiException;
import com.endpointad.api.common.AuditService;
import com.endpointad.api.common.ErrorCode;
import com.fasterxml.jackson.databind.JsonNode;
import jakarta.annotation.PreDestroy;
import java.nio.file.Path;
import java.util.List;
import java.util.Map;
import java.util.Set;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.stereotype.Service;

/** Job nạp artifact (FR-ING-001): kiểm đồng bộ, nạp bất đồng bộ tuần tự (1 job/lần), idempotent theo SHA-256. */
@Service
public class ArtifactImportService {

    private static final Logger log = LoggerFactory.getLogger(ArtifactImportService.class);
    private static final int MAX_ERROR_LENGTH = 2_000;

    /** Artifact trên đĩa + đã nạp chưa. */
    public record AvailableView(String runId, String path, String contractVersion, boolean synthetic,
                                boolean alreadyImported) {}

    private final ArtifactDirectory directory;
    private final ArtifactImportRepository imports;
    private final ArtifactLoader loader;
    private final MlReloadClient ml;
    private final AuditService audit;
    private final ExecutorService worker = Executors.newSingleThreadExecutor(r -> {
        Thread t = new Thread(r, "artifact-import");
        t.setDaemon(true);
        return t;
    });

    public ArtifactImportService(ArtifactDirectory directory, ArtifactImportRepository imports, ArtifactLoader loader,
                                 MlReloadClient ml, AuditService audit) {
        this.directory = directory;
        this.imports = imports;
        this.loader = loader;
        this.ml = ml;
        this.audit = audit;
    }

    public List<AvailableView> available() {
        Set<String> imported = Set.copyOf(imports.importedRunIds());
        return directory.scan().stream().map(a -> new AvailableView(a.runId(), a.path(), a.contractVersion(),
                a.synthetic(), imported.contains(a.runId()))).toList();
    }

    public List<ArtifactImportRepository.ImportView> list() {
        return imports.findAll();
    }

    public ArtifactImportRepository.ImportView start(String runId, String actor) {
        Path dir = directory.resolve(runId);
        JsonNode manifest = directory.manifest(dir);
        directory.validate(dir, manifest);
        String sha256 = directory.sha256(dir);
        imports.findBySha(sha256).ifPresent(existing -> {
            if (!"FAILED".equals(existing.status())) {
                throw new ApiException(ErrorCode.IMPORT_DUPLICATE,
                        "Artifact đã được nạp (import " + existing.id() + ", " + existing.status() + ")");
            }
            imports.delete(existing.id());
        });
        long id = imports.insertPending(runId, sha256, manifest, actor);
        audit.record(actor, "ARTIFACT_IMPORT", "import:" + id, null, Map.of("runId", runId, "sha256", sha256));
        worker.submit(() -> run(id, runId, dir, actor));
        return imports.findById(id).orElseThrow();
    }

    public ArtifactImportRepository.ImportView activate(long id, String actor) {
        var target = imports.findById(id).orElseThrow(() -> ApiException.notFound("lần nạp artifact"));
        if (!"SUCCEEDED".equals(target.status())) {
            throw new ApiException(ErrorCode.INPUT_INVALID, "Chỉ kích hoạt được bản nạp SUCCEEDED");
        }
        if (!target.active()) {
            if (imports.hasEvents(id) || eventCount(target) == 0) {
                loader.activateExisting(id);
            } else {
                reloadFromDisk(target);
            }
            audit.record(actor, "ARTIFACT_ACTIVATE", "import:" + id, null, Map.of("runId", target.runId()));
            ml.reload(target.runId());
        }
        return imports.findById(id).orElseThrow();
    }

    @PreDestroy
    void shutdown() {
        worker.shutdownNow();
    }

    private void reloadFromDisk(ArtifactImportRepository.ImportView target) {
        Path dir = directory.resolve(target.runId());
        if (!directory.sha256(dir).equals(target.sha256())) {
            throw new ApiException(ErrorCode.ARTIFACT_INCOMPLETE, "Thư mục artifact đã thay đổi so với bản đã nạp");
        }
        loader.load(target.id(), dir);
    }

    private void run(long id, String runId, Path dir, String actor) {
        try {
            imports.markRunning(id);
            Map<String, Long> counts = loader.load(id, dir);
            audit.record(actor, "ARTIFACT_IMPORT_SUCCEEDED", "import:" + id, null, counts);
            ml.reload(runId);
        } catch (RuntimeException e) {
            log.error("Artifact import {} ({}) failed", id, runId, e);
            String message = e.getMessage() == null ? e.getClass().getSimpleName() : e.getMessage();
            imports.markFailed(id, message.length() > MAX_ERROR_LENGTH ? message.substring(0, MAX_ERROR_LENGTH) : message);
            audit.record(actor, "ARTIFACT_IMPORT_FAILED", "import:" + id, null, Map.of("error", "see import.error"));
        }
    }

    private static long eventCount(ArtifactImportRepository.ImportView view) {
        return view.counts() == null ? 0 : view.counts().path("events").asLong(0);
    }
}
