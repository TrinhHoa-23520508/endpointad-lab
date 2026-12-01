package com.endpointad.api.scoring;

import com.endpointad.api.common.TraceIdFilter;
import com.fasterxml.jackson.databind.DeserializationFeature;
import com.fasterxml.jackson.databind.ObjectMapper;
import com.fasterxml.jackson.databind.PropertyNamingStrategies;
import java.io.IOException;
import java.net.http.HttpClient;
import java.time.Duration;
import java.util.UUID;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.http.HttpHeaders;
import org.springframework.http.HttpStatusCode;
import org.springframework.http.MediaType;
import org.springframework.http.client.ClientHttpResponse;
import org.springframework.http.client.JdkClientHttpRequestFactory;
import org.springframework.http.converter.json.MappingJackson2HttpMessageConverter;
import org.springframework.stereotype.Component;
import org.springframework.web.client.RestClient;

/** Client HTTP tới ML Service: /predict 200 ms (FR-ING-004), lô upload 10 s, /explain 25 s (SRS 5), /health. */
@Component
public class MlClient {

    private static final Duration HEALTH_TIMEOUT = Duration.ofSeconds(1);

    private final RestClient predictClient;
    private final RestClient batchPredictClient;
    private final RestClient explainClient;
    private final RestClient healthClient;
    private final ObjectMapper snakeMapper;

    public MlClient(@Value("${endpointad.ml.url}") String baseUrl,
                    @Value("${endpointad.ml.timeout-ms:200}") long timeoutMs,
                    @Value("${endpointad.ml.batch-timeout-ms:10000}") long batchTimeoutMs,
                    @Value("${endpointad.ml.explain-timeout-seconds:25}") long explainTimeoutSeconds,
                    ObjectMapper objectMapper) {
        this.snakeMapper = objectMapper.copy()
                .setPropertyNamingStrategy(PropertyNamingStrategies.SNAKE_CASE)
                .configure(DeserializationFeature.FAIL_ON_UNKNOWN_PROPERTIES, false);
        this.predictClient = build(baseUrl, Duration.ofMillis(timeoutMs));
        this.batchPredictClient = build(baseUrl, Duration.ofMillis(batchTimeoutMs));
        this.explainClient = build(baseUrl, Duration.ofSeconds(explainTimeoutSeconds));
        this.healthClient = build(baseUrl, HEALTH_TIMEOUT);
    }

    public MlDtos.PredictResponse predict(MlDtos.PredictRequest request) {
        return post(predictClient, "/predict", request, MlDtos.PredictResponse.class);
    }

    /** Job upload (FR-UPL-002) không bị ràng buộc 200 ms của luồng thời gian thực. */
    public MlDtos.PredictResponse predictBatch(MlDtos.PredictRequest request) {
        return post(batchPredictClient, "/predict", request, MlDtos.PredictResponse.class);
    }

    public MlDtos.ExplainResponse explain(MlDtos.ExplainRequest request) {
        return post(explainClient, "/explain", request, MlDtos.ExplainResponse.class);
    }

    public MlDtos.Health health() {
        try {
            return healthClient.get().uri("/health")
                    .header(TraceIdFilter.HEADER, traceId())
                    .exchange((req, res) -> readOrThrow(res, MlDtos.Health.class));
        } catch (MlServiceException e) {
            throw e;
        } catch (RuntimeException e) {
            throw unavailable(e);
        }
    }

    private <T> T post(RestClient client, String path, Object body, Class<T> type) {
        try {
            return client.post().uri(path)
                    .contentType(MediaType.APPLICATION_JSON)
                    .header(TraceIdFilter.HEADER, traceId())
                    .body(body)
                    .exchange((req, res) -> readOrThrow(res, type));
        } catch (MlServiceException e) {
            throw e;
        } catch (RuntimeException e) {
            throw unavailable(e);
        }
    }

    private <T> T readOrThrow(ClientHttpResponse response, Class<T> type) throws IOException {
        HttpStatusCode status = response.getStatusCode();
        byte[] bytes = response.getBody().readAllBytes();
        if (status.is2xxSuccessful()) {
            return snakeMapper.readValue(bytes, type);
        }
        throw toException(status.value(), bytes, response.getHeaders());
    }

    private MlServiceException toException(int status, byte[] bytes, HttpHeaders headers) {
        String code = MlServiceException.UNAVAILABLE;
        try {
            MlDtos.ErrorBody error = snakeMapper.readValue(bytes, MlDtos.ErrorBody.class);
            if (error.code() != null) {
                code = error.code();
            }
        } catch (IOException ignored) {
            // thân lỗi không phải JSON: giữ mã ML_SERVICE_UNAVAILABLE
        }
        return new MlServiceException(code, status, parseRetryAfter(headers.getFirst(HttpHeaders.RETRY_AFTER)),
                "ML " + status + " " + code);
    }

    private static Integer parseRetryAfter(String value) {
        if (value == null) {
            return null;
        }
        try {
            return Integer.parseInt(value.trim());
        } catch (NumberFormatException e) {
            return null;
        }
    }

    private RestClient build(String baseUrl, Duration timeout) {
        HttpClient httpClient = HttpClient.newBuilder()
                .connectTimeout(timeout)
                .version(HttpClient.Version.HTTP_1_1)
                .build();
        JdkClientHttpRequestFactory factory = new JdkClientHttpRequestFactory(httpClient);
        factory.setReadTimeout(timeout);
        return RestClient.builder()
                .baseUrl(baseUrl)
                .requestFactory(factory)
                .messageConverters(converters -> {
                    converters.removeIf(c -> c instanceof MappingJackson2HttpMessageConverter);
                    converters.add(0, new MappingJackson2HttpMessageConverter(snakeMapper));
                })
                .build();
    }

    /** Mọi lỗi vận chuyển (timeout → CancellationException, I/O, RestClientException...) = ML không khả dụng. */
    private static MlServiceException unavailable(RuntimeException e) {
        return MlServiceException.unavailable(e.getClass().getSimpleName() + ": " + e.getMessage());
    }

    private static String traceId() {
        String current = TraceIdFilter.current();
        return current != null ? current : UUID.randomUUID().toString().replace("-", "").substring(0, 16);
    }
}
