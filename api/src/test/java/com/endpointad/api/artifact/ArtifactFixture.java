package com.endpointad.api.artifact;

import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.sql.Connection;
import java.sql.DriverManager;
import java.sql.SQLException;
import java.sql.Statement;
import java.util.ArrayList;
import java.util.List;

/**
 * Artifact tổng hợp tí hon theo ARTIFACT_CONTRACT 1.0, Parquet ghi bằng DuckDB.
 * T1: 6 sự kiện (h_a: bất thường +10s, +30s, +200s; h_b: bất thường +60s) → 3 cảnh báo.
 * T3: lại 6 sự kiện T1 (event_uid trùng) + 1 sự kiện cấy → 4 cảnh báo. τens(W) = 0.95.
 */
public final class ArtifactFixture {

    public static final String RUN_ID = "20261130-0800-test000";
    public static final String HOST_A = "h_aaaaaaaa";
    public static final String HOST_B = "h_bbbbbbbb";
    public static final String T0 = "2026-11-20 09:00:00+00";

    /** uid, host, offsetSeconds, ensemble, process, technique (nullable). */
    record Ev(String uid, String host, int offset, double ensemble, String process) {}

    static final List<Ev> T1_EVENTS = List.of(
            new Ev(uid(1), HOST_A, 0, 0.10, "explorer.exe"),
            new Ev(uid(2), HOST_A, 10, 0.97, "powershell.exe"),
            new Ev(uid(3), HOST_A, 30, 0.99, "rundll32.exe"),
            new Ev(uid(4), HOST_A, 200, 0.96, "procdump.exe"),
            new Ev(uid(5), HOST_B, 50, 0.20, "svchost.exe"),
            new Ev(uid(6), HOST_B, 60, 0.98, "cmd.exe"));
    static final Ev INJECTED = new Ev(uid(7), HOST_A, 500, 0.985, "mimikatz.exe");

    private ArtifactFixture() {
    }

    public static String uid(int n) {
        return String.format("%064x", n);
    }

    public static Path create(Path root) throws IOException, SQLException {
        Path dir = root.resolve(RUN_ID);
        Files.createDirectories(dir.resolve("events"));
        Files.createDirectories(dir.resolve("predictions"));
        Files.createDirectories(dir.resolve("curves"));
        writeJson(dir);
        try (Connection duck = DriverManager.getConnection("jdbc:duckdb:"); Statement st = duck.createStatement()) {
            writeScenario(st, dir, "T1", T1_EVENTS);
            List<Ev> t3 = new ArrayList<>(T1_EVENTS);
            t3.add(INJECTED);
            writeScenario(st, dir, "T3", t3);
            st.execute("COPY (SELECT * FROM (VALUES ('" + uid(3) + "', 'T1', 'xgb', 1, 'cmd_len', 'Độ dài lệnh', 120.0, 0.31),"
                    + "('" + uid(3) + "', 'T1', 'xgb', 2, 'rare_parent', 'Cặp cha hiếm', 1.0, 0.12),"
                    + "('" + uid(3) + "', 'T3', 'xgb', 1, 'cmd_len', 'Độ dài lệnh', 120.0, 0.30)) "
                    + "t(event_uid, scenario, model_id, rank, feature, label_vi, value, contribution)) TO "
                    + lit(dir.resolve("shap_topk.parquet")) + " (FORMAT parquet)");
            st.execute("COPY (SELECT * FROM (VALUES ('" + uid(4) + "', 'T1', 1, 'T1003.001', 'LSASS Memory', "
                    + "'Credential Access', 'HIGH', 'rule'), ('" + uid(7) + "', 'T3', 1, 'T1003.001', 'LSASS Memory', "
                    + "'Credential Access', 'HIGH', 'injected'), ('" + uid(2) + "', 'T1', 1, 'T1059.001', 'PowerShell', "
                    + "'Execution', 'MEDIUM', 'rule')) t(event_uid, scenario, rank, technique_id, name, tactic, confidence, "
                    + "source)) TO " + lit(dir.resolve("attack_candidates.parquet")) + " (FORMAT parquet)");
        }
        return dir;
    }

    private static void writeScenario(Statement st, Path dir, String scenario, List<Ev> events) throws SQLException {
        List<String> eventRows = new ArrayList<>();
        List<String> predictionRows = new ArrayList<>();
        for (Ev e : events) {
            boolean injected = e == INJECTED;
            eventRows.add("('" + e.uid() + "', TIMESTAMPTZ '" + T0 + "' + INTERVAL " + e.offset() + " SECOND, '"
                    + e.host() + "', 'windows', 'sysmon', 'process', '1', 'u_11111111', '" + e.process() + "', "
                    + "'cmd.exe', '" + e.process() + " -arg', 2, 'raw " + e.uid().substring(60) + "', "
                    + (injected ? 1 : 0) + ", '" + (injected ? "injected" : "original") + "', "
                    + (injected ? "'T1003.001'" : "NULL") + ", 'synthetic', 'test', '" + scenario + "', 'W')");
            boolean anomaly = e.ensemble() >= 0.95;
            predictionRows.add(pred(e.uid(), "ensemble", 42, e.ensemble(), anomaly));
            predictionRows.add(pred(e.uid(), "xgb", 42, Math.min(1.0, e.ensemble() + 0.01), anomaly));
            predictionRows.add(pred(e.uid(), "iforest", 42, e.ensemble() / 2, false));
            predictionRows.add(pred(e.uid(), "xgb", 13, 0.0, false));
        }
        st.execute("COPY (SELECT event_uid, ts, host_id, os_family, log_channel, event_category, event_code, \"user\", "
                + "process_name, parent_process_name, command_line, CAST(num_args AS INTEGER) AS num_args, raw_message, "
                + "CAST(label AS TINYINT) AS label, label_source, attack_technique, source_dataset, split, scenario, track "
                + "FROM (VALUES " + String.join(",", eventRows) + ") t(event_uid, ts, host_id, os_family, log_channel, "
                + "event_category, event_code, \"user\", process_name, parent_process_name, command_line, num_args, "
                + "raw_message, label, label_source, attack_technique, source_dataset, split, scenario, track)) TO "
                + lit(dir.resolve("events/" + scenario + ".parquet")) + " (FORMAT parquet, COMPRESSION zstd)");
        st.execute("COPY (SELECT event_uid, model_id, CAST(seed AS INTEGER) AS seed, score_raw, score_norm, is_anomaly "
                + "FROM (VALUES " + String.join(",", predictionRows) + ") t(event_uid, model_id, seed, score_raw, "
                + "score_norm, is_anomaly)) TO " + lit(dir.resolve("predictions/" + scenario + ".parquet"))
                + " (FORMAT parquet)");
    }

    private static String pred(String uid, String model, int seed, double score, boolean anomaly) {
        return "('" + uid + "', '" + model + "', " + seed + ", " + score + ", " + score + ", " + anomaly + ")";
    }

    private static void writeJson(Path dir) throws IOException {
        write(dir.resolve("manifest.json"), """
                {"run_id": "%s", "contract_version": "1.0", "created_at": "2026-11-30T08:00:00Z",
                 "git_commit": "test000", "synthetic": true, "seeds": [13, 42, 2026], "online_seed": 42,
                 "policies": {"T1": "P1", "T2": "P2", "T3": "P1"}, "deviations": []}
                """.formatted(RUN_ID));
        write(dir.resolve("model_registry.json"), """
                [{"model_id": "xgb", "track": "W", "family": "classic", "supervised": true, "tau": 0.97,
                  "policy": "P1", "status": "OK", "reason": null, "files": [], "explainer": true},
                 {"model_id": "iforest", "track": "W", "family": "classic", "supervised": false, "tau": 0.9,
                  "policy": "P1", "status": "OK", "reason": null, "files": []},
                 {"model_id": "deeplog", "track": "W", "family": "sequence", "supervised": false, "tau": null,
                  "policy": "P1", "status": "N/A", "reason": "TORCH_UNAVAILABLE", "files": []},
                 {"model_id": "ensemble", "track": "W", "family": "ensemble", "supervised": false, "tau": 0.95,
                  "policy": "P1", "status": "OK", "reason": null, "weights": {"xgb": 0.7, "iforest": 0.3}, "files": []}]
                """);
        write(dir.resolve("metrics.json"), """
                {"run_id": "%s", "metric_names": ["precision", "recall", "f1"],
                 "results": [],
                 "aggregate": [
                   {"scenario": "T1", "variant": "full", "model_id": "xgb", "n_seeds": 3, "policy": "P1",
                    "status": "OK", "reason": null,
                    "metrics": {"precision": {"mean": 0.8, "std": 0.01}, "recall": {"mean": 0.7, "std": 0.02},
                                "f1": {"mean": null, "std": null, "reason": "ZERO_DENOMINATOR"}}},
                   {"scenario": "T1", "variant": "full", "model_id": "deeplog", "n_seeds": 0, "policy": "P1",
                    "status": "N/A", "reason": "TORCH_UNAVAILABLE", "metrics": {}}],
                 "per_technique": [{"scenario": "T3", "model_id": "ensemble", "technique_id": "T1003.001",
                    "tactic": "Credential Access", "n_events": 4, "n_detected": 3, "recall": 0.75}]}
                """.formatted(RUN_ID));
        write(dir.resolve("attack_catalog.json"), """
                [{"technique_id": "T1003.001", "name": "LSASS Memory", "tactic": "Credential Access",
                  "url": "https://attack.mitre.org/techniques/T1003/001/"},
                 {"technique_id": "T1059.001", "name": "PowerShell", "tactic": "Execution",
                  "url": "https://attack.mitre.org/techniques/T1059/001/"}]
                """);
        write(dir.resolve("ablation.json"), "{\"rows\": [{\"scenario\": \"T1\", \"config\": \"single:xgb\", \"auc_pr\": 0.8}]}");
        write(dir.resolve("bench_stats.json"), "{\"sources\": [], \"injected\": {\"n_events\": 1, \"techniques\": [\"T1003.001\"]}}");
        write(dir.resolve("leakage_report.json"), "{\"checks\": [], \"verdict\": \"PASS\", \"reviewed_by\": null}");
        write(dir.resolve("datasheet.md"), "# Datasheet\n\nDữ liệu tổng hợp.");
        write(dir.resolve("curves/T1_xgb_roc.csv"), "fpr,tpr,threshold\n0,0,inf\n0.1,0.8,0.9\n1,1,0\n");
        write(dir.resolve("curves/T1_xgb_pr.csv"), "recall,precision,threshold\n0,1,1\n1,0.5,0\n");
        StringBuilder grid = new StringBuilder("scenario,model_id,threshold,tp,fp,tn,fn\n");
        for (int i = 0; i <= 100; i++) {
            grid.append("T1,ensemble,").append(String.format("%.2f", i / 100.0)).append(',')
                    .append(100 - i).append(',').append(50 - i / 2).append(',').append(i).append(',').append(i / 3)
                    .append('\n');
        }
        write(dir.resolve("confusion_grid.csv"), grid.toString());
        write(dir.resolve("llm_explanations.jsonl"), """
                {"scenario": "T1", "event_uid": "%s", "host_id": "%s", "first_ts": "2026-11-20T09:00:10Z", "rank": 1, "llm_text": {"summary": "Tóm tắt", "reasons": ["r1"], "suggested_actions": ["a1"], "cited_features": ["cmd_len"]}, "faithfulness": 0.5, "prompt_version": "v1", "llm_model": "template", "tokens": 0, "latency_ms": 0}
                """.formatted(uid(3), HOST_A));
    }

    private static void write(Path file, String content) throws IOException {
        Files.writeString(file, content, StandardCharsets.UTF_8);
    }

    private static String lit(Path path) {
        return "'" + path.toAbsolutePath().toString().replace('\\', '/') + "'";
    }
}
