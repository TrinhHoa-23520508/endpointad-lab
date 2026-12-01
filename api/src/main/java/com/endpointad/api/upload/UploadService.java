package com.endpointad.api.upload;

import com.endpointad.api.common.ApiException;
import com.endpointad.api.common.AuditService;
import com.endpointad.api.common.ErrorCode;
import com.endpointad.api.scoring.ActiveModelRepository;
import com.endpointad.api.system.CurrentActor;
import java.io.BufferedReader;
import java.io.IOException;
import java.io.InputStream;
import java.io.InputStreamReader;
import java.io.Reader;
import java.nio.charset.CharacterCodingException;
import java.nio.charset.CodingErrorAction;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardCopyOption;
import java.time.Clock;
import java.time.Duration;
import java.time.Instant;
import java.util.List;
import java.util.UUID;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.scheduling.annotation.Scheduled;
import org.springframework.stereotype.Service;
import org.springframework.web.multipart.MultipartFile;

/** FR-UPL-001/003: nhận tệp, kiểm (VALIDATING → QUEUED/REJECTED), liệt kê, xóa, dọn sau 7 ngày. */
@Service
public class UploadService {

    public static final long MAX_FILE_BYTES = 50L * 1024 * 1024;
    public static final double MAX_INVALID_RATIO = 0.20;
    public static final Duration RETENTION = Duration.ofDays(7);
    private static final Logger log = LoggerFactory.getLogger(UploadService.class);

    private final UploadJobRepository jobs;
    private final ActiveModelRepository activeModels;
    private final AuditService audit;
    private final Clock clock;
    private final Path uploadDir;

    public UploadService(UploadJobRepository jobs, ActiveModelRepository activeModels, AuditService audit,
                         Clock clock, @Value("${endpointad.uploads.dir}") String uploadDir) {
        this.jobs = jobs;
        this.activeModels = activeModels;
        this.audit = audit;
        this.clock = clock;
        this.uploadDir = Path.of(uploadDir);
    }

    public UploadJob create(MultipartFile file, String requestedTrack, CurrentActor actor) throws IOException {
        if (file == null || file.isEmpty()) {
            throw ApiException.invalid("file", "required");
        }
        if (file.getSize() > MAX_FILE_BYTES) {
            throw new ApiException(ErrorCode.UPLOAD_TOO_LARGE);
        }
        String track = normalizeTrack(requestedTrack);
        UUID id = UUID.randomUUID();
        Path staged = stage(id, file);
        UploadCsvScanner.Report report = scan(staged, track);
        UploadJob job = toJob(id, file, actor, staged, report);
        jobs.insert(job);
        audit.record(actor.username(), "UPLOAD_CREATE", "upload_job:" + id, null, job.view());
        failIfRejectedHard(job, report);
        return job;
    }

    public List<UploadJob> list(CurrentActor actor) {
        return jobs.list(actor.admin() ? null : actor.username());
    }

    public UploadJob get(UUID id, CurrentActor actor) {
        UploadJob job = jobs.find(id).orElseThrow(() -> ApiException.notFound("job upload"));
        if (!actor.canAccess(job.owner())) {
            throw new ApiException(ErrorCode.ACCESS_DENIED);
        }
        return job;
    }

    public void delete(UUID id, CurrentActor actor) {
        UploadJob job = get(id, actor);
        if (!job.state().deletable()) {
            throw new ApiException(ErrorCode.JOB_INVALID_STATE);
        }
        deleteJob(job);
        audit.record(actor.username(), "UPLOAD_DELETE", "upload_job:" + id, job.view(), null);
    }

    @Scheduled(fixedDelay = 3_600_000, initialDelay = 120_000)
    public void deleteExpired() {
        for (UploadJob job : jobs.createdBefore(clock.instant().minus(RETENTION))) {
            deleteJob(job);
        }
    }

    private void deleteJob(UploadJob job) {
        jobs.deleteWithData(job.id());
        try {
            if (job.stagedPath() != null) {
                Files.deleteIfExists(Path.of(job.stagedPath()));
            }
        } catch (IOException e) {
            log.warn("Could not delete staged file of job {}", job.id());
        }
    }

    private UploadCsvScanner.Report scan(Path staged, String track) throws IOException {
        try (Reader reader = openStrictUtf8(staged)) {
            return UploadCsvScanner.scan(reader, track, clock.instant(), (row, event) -> { });
        } catch (CharacterCodingException e) {
            throw new ApiException(ErrorCode.UPLOAD_SCHEMA_INVALID, "Tệp không phải UTF-8 hợp lệ");
        }
    }

    private UploadJob toJob(UUID id, MultipartFile file, CurrentActor actor, Path staged,
                            UploadCsvScanner.Report report) {
        String reason = rejectionReason(report);
        UploadJobState state = UploadJobState.VALIDATING
                .transitionTo(reason == null ? UploadJobState.QUEUED : UploadJobState.REJECTED);
        Instant now = clock.instant();
        String track = report.track() != null ? report.track() : "W";
        return new UploadJob(id, actor.username(), fileName(file), track, state, report.totalRows(),
                report.validRows(), report.invalidRows(), 0, report.errors(), report.unknownColumns(), reason,
                staged.toString(), now, state == UploadJobState.REJECTED ? now : null);
    }

    private String rejectionReason(UploadCsvScanner.Report report) {
        if (!report.missingColumns().isEmpty()) {
            return "UPLOAD_SCHEMA_INVALID: thiếu cột " + String.join(", ", report.missingColumns());
        }
        if (report.tooManyRows()) {
            return "UPLOAD_TOO_LARGE: vượt 200.000 dòng";
        }
        if (report.rejectedByErrorRate(MAX_INVALID_RATIO)) {
            return "INVALID_ROWS: " + report.invalidRows() + "/" + report.totalRows() + " dòng lỗi (> 20%)";
        }
        if (!activeModels.hasModel(report.track())) {
            return "MODEL_NOT_AVAILABLE: track " + report.track();
        }
        return null;
    }

    private static void failIfRejectedHard(UploadJob job, UploadCsvScanner.Report report) {
        if (!report.missingColumns().isEmpty()) {
            throw new ApiException(ErrorCode.UPLOAD_SCHEMA_INVALID, job.reason(),
                    report.missingColumns().stream().map(c -> new ApiException.FieldError(c, "missing column"))
                            .toList());
        }
        if (report.tooManyRows()) {
            throw new ApiException(ErrorCode.UPLOAD_TOO_LARGE);
        }
    }

    static Reader openStrictUtf8(Path path) throws IOException {
        InputStream in = Files.newInputStream(path);
        return new BufferedReader(new InputStreamReader(in, StandardCharsets.UTF_8.newDecoder()
                .onMalformedInput(CodingErrorAction.REPORT)
                .onUnmappableCharacter(CodingErrorAction.REPORT)), 1 << 16);
    }

    private Path stage(UUID id, MultipartFile file) throws IOException {
        Files.createDirectories(uploadDir);
        Path target = uploadDir.resolve(id + ".csv");
        try (InputStream in = file.getInputStream()) {
            Files.copy(in, target, StandardCopyOption.REPLACE_EXISTING);
        }
        return target.toAbsolutePath();
    }

    private static String normalizeTrack(String track) {
        if (track == null || track.isBlank() || "AUTO".equalsIgnoreCase(track)) {
            return null;
        }
        if (!"W".equals(track) && !"L".equals(track)) {
            throw ApiException.invalid("track", "must be W|L");
        }
        return track;
    }

    private static String fileName(MultipartFile file) {
        String name = file.getOriginalFilename() == null ? "upload.csv" : file.getOriginalFilename();
        String normalized = name.replace('\\', '/');
        String base = normalized.substring(normalized.lastIndexOf('/') + 1);
        return base.length() > 256 ? base.substring(0, 256) : base;
    }
}
