package com.endpointad.api.artifact;

import com.endpointad.api.common.JsonColumns;
import com.fasterxml.jackson.databind.JsonNode;
import java.io.IOException;
import java.io.UncheckedIOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.ArrayList;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.regex.Matcher;
import java.util.regex.Pattern;
import java.util.stream.Stream;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Component;

/** Nạp phần nhỏ của artifact: model_registry, tài liệu JSON, danh mục ATT&CK, đường cong (FR-ING-001). */
@Component
class ArtifactDocumentLoader {

    static final List<String> JSON_DOCUMENTS = List.of("manifest", "model_registry", "metrics", "ablation",
            "bench_stats", "leakage_report", "split_report", "attack_library", "attack_catalog");
    private static final Pattern CURVE_FILE = Pattern.compile("^(T[123])_(.+)_(roc|pr)\\.csv$");
    private static final String MITRE_URL = "https://attack.mitre.org/techniques/";

    private final JdbcTemplate jdbc;
    private final JsonColumns json;
    private final ArtifactDirectory directory;

    ArtifactDocumentLoader(JdbcTemplate jdbc, JsonColumns json, ArtifactDirectory directory) {
        this.jdbc = jdbc;
        this.json = json;
        this.directory = directory;
    }

    int loadDocuments(long importId, Path dir) {
        int n = 0;
        for (String name : JSON_DOCUMENTS) {
            Path file = dir.resolve(name + ".json");
            if (Files.isRegularFile(file)) {
                insertDocument(importId, name, json.write(directory.readJson(file)));
                n++;
            }
        }
        Path datasheet = dir.resolve("datasheet.md");
        if (Files.isRegularFile(datasheet)) {
            insertDocument(importId, "datasheet", json.write(Map.of("markdown", read(datasheet))));
            n++;
        }
        return n;
    }

    int loadRegistry(long importId, Path dir) {
        int n = 0;
        for (JsonNode m : directory.readJson(dir.resolve("model_registry.json"))) {
            JsonNode weights = m.path("weights");
            jdbc.update("INSERT INTO model_registry (import_id, model_id, track, family, supervised, tau, "
                            + "threshold_policy, status, reason, weights) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?::jsonb)",
                    importId, m.path("model_id").asText(), m.path("track").asText(), m.path("family").asText(),
                    m.path("supervised").asBoolean(false), m.path("tau").isNumber() ? m.path("tau").asDouble() : null,
                    text(m.path("policy")), m.path("status").asText("OK"), text(m.path("reason")),
                    weights.isObject() ? json.write(weights) : null);
            n++;
        }
        return n;
    }

    void loadCatalog(Path dir, List<ParquetStager.CandidateTechnique> fromCandidates) {
        Path catalog = dir.resolve("attack_catalog.json");
        if (Files.isRegularFile(catalog)) {
            for (JsonNode t : directory.readJson(catalog)) {
                String id = t.path("technique_id").asText();
                jdbc.update("INSERT INTO attack_technique (technique_id, name, tactic, url) VALUES (?, ?, ?, ?) "
                                + "ON CONFLICT (technique_id) DO UPDATE SET name = EXCLUDED.name, "
                                + "tactic = EXCLUDED.tactic, url = EXCLUDED.url",
                        id, t.path("name").asText(id), t.path("tactic").asText("Unknown"),
                        t.path("url").asText(mitreUrl(id)));
            }
        }
        for (ParquetStager.CandidateTechnique t : fromCandidates) {
            jdbc.update("INSERT INTO attack_technique (technique_id, name, tactic, url) VALUES (?, ?, ?, ?) "
                            + "ON CONFLICT (technique_id) DO NOTHING", t.techniqueId(),
                    t.name() == null ? t.techniqueId() : t.name(), t.tactic() == null ? "Unknown" : t.tactic(),
                    mitreUrl(t.techniqueId()));
        }
    }

    int loadCurves(long importId, Path dir) {
        int n = 0;
        Path curves = dir.resolve("curves");
        if (Files.isDirectory(curves)) {
            try (Stream<Path> files = Files.list(curves)) {
                for (Path file : files.sorted().toList()) {
                    n += loadCurve(importId, file);
                }
            } catch (IOException e) {
                throw new UncheckedIOException(e);
            }
        }
        return n + loadConfusionGrid(importId, dir.resolve("confusion_grid.csv"));
    }

    static String mitreUrl(String techniqueId) {
        return MITRE_URL + techniqueId.replace('.', '/') + "/";
    }

    private int loadCurve(long importId, Path file) {
        Matcher m = CURVE_FILE.matcher(file.getFileName().toString());
        if (!m.matches()) {
            return 0;
        }
        boolean roc = m.group(3).equals("roc");
        List<Map<String, String>> rows = csv(file);
        List<double[]> points = new ArrayList<>();
        for (Map<String, String> row : rows) {
            double[] point = roc ? new double[] {num(row.get("fpr")), num(row.get("tpr"))}
                    : new double[] {num(row.get("recall")), num(row.get("precision"))};
            if (!Double.isNaN(point[0]) && !Double.isNaN(point[1])) {
                points.add(point);
            }
        }
        insertCurve(importId, m.group(1), m.group(2), roc ? "ROC" : "PR", json.write(points));
        return 1;
    }

    private int loadConfusionGrid(long importId, Path file) {
        if (!Files.isRegularFile(file)) {
            return 0;
        }
        Map<String, List<Map<String, Object>>> grids = new LinkedHashMap<>();
        for (Map<String, String> row : csv(file)) {
            Map<String, Object> point = new LinkedHashMap<>();
            point.put("threshold", num(row.get("threshold")));
            for (String k : List.of("tp", "fp", "tn", "fn")) {
                point.put(k, (long) num(row.get(k)));
            }
            grids.computeIfAbsent(row.get("scenario") + "\u0000" + row.get("model_id"), k -> new ArrayList<>())
                    .add(point);
        }
        grids.forEach((key, points) -> {
            String[] parts = key.split("\u0000");
            insertCurve(importId, parts[0], parts[1], "CONF_GRID", json.write(points));
        });
        return grids.size();
    }

    private void insertCurve(long importId, String scenario, String modelId, String type, String points) {
        jdbc.update("INSERT INTO curve (import_id, scenario, model_id, type, points) VALUES (?, ?, ?, ?, ?::jsonb) "
                + "ON CONFLICT (import_id, scenario, model_id, type) DO UPDATE SET points = EXCLUDED.points",
                importId, scenario, modelId, type, points);
    }

    private void insertDocument(long importId, String name, String content) {
        jdbc.update("INSERT INTO artifact_document (import_id, name, content) VALUES (?, ?, ?::jsonb)",
                importId, name, content);
    }

    private static List<Map<String, String>> csv(Path file) {
        List<String> lines = readLines(file);
        if (lines.isEmpty()) {
            return List.of();
        }
        String[] header = lines.get(0).replace("﻿", "").split(",");
        List<Map<String, String>> rows = new ArrayList<>();
        for (String line : lines.subList(1, lines.size())) {
            if (line.isBlank()) {
                continue;
            }
            String[] cells = line.split(",", -1);
            Map<String, String> row = new LinkedHashMap<>();
            for (int i = 0; i < header.length && i < cells.length; i++) {
                row.put(header[i].trim(), cells[i].trim());
            }
            rows.add(row);
        }
        return rows;
    }

    private static double num(String value) {
        if (value == null || value.isEmpty()) {
            return Double.NaN;
        }
        return switch (value.toLowerCase()) {
            case "inf", "+inf", "infinity" -> Double.MAX_VALUE;
            case "-inf", "-infinity" -> -Double.MAX_VALUE;
            default -> Double.parseDouble(value);
        };
    }

    private static List<String> readLines(Path file) {
        try {
            return Files.readAllLines(file, StandardCharsets.UTF_8);
        } catch (IOException e) {
            throw new UncheckedIOException(e);
        }
    }

    private static String read(Path file) {
        try {
            return Files.readString(file, StandardCharsets.UTF_8);
        } catch (IOException e) {
            throw new UncheckedIOException(e);
        }
    }

    private static String text(JsonNode node) {
        return node == null || node.isMissingNode() || node.isNull() ? null : node.asText();
    }
}
