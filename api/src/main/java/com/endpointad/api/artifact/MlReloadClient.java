package com.endpointad.api.artifact;

import java.util.Map;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.http.MediaType;
import org.springframework.http.client.SimpleClientHttpRequestFactory;
import org.springframework.stereotype.Component;
import org.springframework.web.client.RestClient;
import org.springframework.web.client.RestClientException;

/** Báo ML Service tải lại mô hình sau khi kích hoạt artifact (UC-05); best effort, lỗi chỉ ghi log. */
@Component
public class MlReloadClient {

    private static final Logger log = LoggerFactory.getLogger(MlReloadClient.class);
    private static final int CONNECT_TIMEOUT_MS = 2_000;
    private static final int READ_TIMEOUT_MS = 60_000;

    private final RestClient client;

    public MlReloadClient(@Value("${endpointad.ml.url}") String mlUrl) {
        SimpleClientHttpRequestFactory factory = new SimpleClientHttpRequestFactory();
        factory.setConnectTimeout(CONNECT_TIMEOUT_MS);
        factory.setReadTimeout(READ_TIMEOUT_MS);
        this.client = RestClient.builder().baseUrl(mlUrl).requestFactory(factory).build();
    }

    public void reload(String runId) {
        try {
            client.post().uri("/reload").contentType(MediaType.APPLICATION_JSON).body(Map.of("run_id", runId))
                    .retrieve().toBodilessEntity();
            log.info("ML service reloaded run {}", runId);
        } catch (RestClientException e) {
            log.warn("ML service reload for run {} failed: {}", runId, e.getMessage());
        }
    }
}
