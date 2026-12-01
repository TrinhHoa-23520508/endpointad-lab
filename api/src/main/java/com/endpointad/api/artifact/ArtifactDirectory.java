package com.endpointad.api.artifact;

import com.endpointad.api.common.ApiException;
import com.endpointad.api.common.ErrorCode;
import com.endpointad.api.common.Hashing;
import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;
import java.io.IOException;
import java.io.InputStream;
import java.io.UncheckedIOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.security.DigestInputStream;
import java.security.MessageDigest;
import java.util.ArrayList;
import java.util.HexFormat;
import java.util.List;
import java.util.regex.Pattern;
import java.util.stream.Stream;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.stereotype.Component;

/** Thư mục artifacts/&lt;run_id&gt;/ (DR-03): quét, đọc manifest, kiểm tệp bắt buộc, tính SHA-256. */
@Component
public class ArtifactDirectory {

    public static final String SUPPORTED_CONTRACT = "1.0";
    public static final List<String> SCENARIOS = List.of("T1", "T2", "T3");
    static final List<String> REQUIRED_FILES = List.of("manifest.json", "model_registry.json", "metrics.json");
    private static final Pattern RUN_ID = Pattern.compile("^[A-Za-z0-9._-]{1,64}$");

    /** Một artifact tìm thấy trên đĩa. */
    public record Available(String runId, String path, String contractVersion, boolean synthetic) {}

    private final Path root;
    private final ObjectMapper mapper;

    public ArtifactDirectory(@Value("${endpointad.artifacts.dir}") String root, ObjectMapper mapper) {
        this.root = Path.of(root).toAbsolutePath().normalize();
        this.mapper = mapper;
    }

    public List<Available> scan() {
        if (!Files.isDirectory(root)) {
            return List.of();
        }
        try (Stream<Path> dirs = Files.list(root)) {
            return dirs.filter(d -> Files.isRegularFile(d.resolve("manifest.json"))).sorted()
                    .map(this::describe).toList();
        } catch (IOException e) {
            throw new UncheckedIOException(e);
        }
    }

    public Path resolve(String runId) {
        if (runId == null || !RUN_ID.matcher(runId).matches()) {
            throw ApiException.invalid("runId", "[A-Za-z0-9._-]{1,64}");
        }
        Path dir = root.resolve(runId).normalize();
        if (!dir.startsWith(root) || !Files.isRegularFile(dir.resolve("manifest.json"))) {
            throw ApiException.notFound("artifact " + runId);
        }
        return dir;
    }

    public JsonNode manifest(Path dir) {
        return readJson(dir.resolve("manifest.json"));
    }

    /** Kiểm phiên bản hợp đồng (422 IMPORT_VERSION_MISMATCH) và tệp bắt buộc (422 ARTIFACT_INCOMPLETE). */
    public void validate(Path dir, JsonNode manifest) {
        String version = manifest.path("contract_version").asText("");
        if (!SUPPORTED_CONTRACT.equals(version)) {
            throw new ApiException(ErrorCode.IMPORT_VERSION_MISMATCH,
                    "contract_version=" + version + ", chỉ hỗ trợ " + SUPPORTED_CONTRACT);
        }
        List<String> missing = new ArrayList<>();
        REQUIRED_FILES.stream().filter(f -> !Files.isRegularFile(dir.resolve(f))).forEach(missing::add);
        List<String> scenarios = scenarios(dir);
        if (scenarios.isEmpty()) {
            missing.add("events/T1.parquet");
        }
        scenarios.stream().map(s -> "predictions/" + s + ".parquet")
                .filter(f -> !Files.isRegularFile(dir.resolve(f))).forEach(missing::add);
        if (!missing.isEmpty()) {
            throw new ApiException(ErrorCode.ARTIFACT_INCOMPLETE, "Thiếu tệp: " + String.join(", ", missing));
        }
    }

    public List<String> scenarios(Path dir) {
        return SCENARIOS.stream().filter(s -> Files.isRegularFile(dir.resolve("events/" + s + ".parquet"))).toList();
    }

    /**
     * SHA-256 định danh artifact: của &lt;run_id&gt;.tar.gz cạnh thư mục nếu có; nếu không, băm xác định trên mọi tệp
     * trong thư mục theo thứ tự đường dẫn tương đối: với mỗi tệp "path\0size\0" + nội dung.
     */
    public String sha256(Path dir) {
        Path tarball = dir.resolveSibling(dir.getFileName() + ".tar.gz");
        try {
            if (Files.isRegularFile(tarball)) {
                MessageDigest digest = Hashing.newSha256();
                updateDigest(digest, tarball);
                return HexFormat.of().formatHex(digest.digest());
            }
            MessageDigest digest = Hashing.newSha256();
            for (Path file : listFiles(dir)) {
                String rel = dir.relativize(file).toString().replace('\\', '/');
                digest.update((rel + "\0" + Files.size(file) + "\0").getBytes(StandardCharsets.UTF_8));
                updateDigest(digest, file);
            }
            return HexFormat.of().formatHex(digest.digest());
        } catch (IOException e) {
            throw new UncheckedIOException(e);
        }
    }

    public JsonNode readJson(Path file) {
        try {
            return mapper.readTree(file.toFile());
        } catch (IOException e) {
            throw new ApiException(ErrorCode.ARTIFACT_INCOMPLETE, "JSON không đọc được: " + file.getFileName());
        }
    }

    private Available describe(Path dir) {
        JsonNode manifest = readJson(dir.resolve("manifest.json"));
        return new Available(dir.getFileName().toString(), dir.toString(),
                manifest.path("contract_version").asText(null), manifest.path("synthetic").asBoolean(false));
    }

    private static List<Path> listFiles(Path dir) throws IOException {
        try (Stream<Path> files = Files.walk(dir)) {
            return files.filter(Files::isRegularFile)
                    .sorted((a, b) -> dir.relativize(a).toString().replace('\\', '/')
                            .compareTo(dir.relativize(b).toString().replace('\\', '/')))
                    .toList();
        }
    }

    private static void updateDigest(MessageDigest digest, Path file) throws IOException {
        try (InputStream in = new DigestInputStream(Files.newInputStream(file), digest)) {
            in.transferTo(java.io.OutputStream.nullOutputStream());
        }
    }
}
