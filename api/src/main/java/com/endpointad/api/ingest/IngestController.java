package com.endpointad.api.ingest;

import com.endpointad.api.common.ApiException;
import com.endpointad.api.common.ErrorCode;
import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;
import jakarta.servlet.http.HttpServletRequest;
import java.io.IOException;
import java.io.InputStream;
import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;
import java.util.List;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.http.HttpStatus;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestHeader;
import org.springframework.web.bind.annotation.ResponseStatus;
import org.springframework.web.bind.annotation.RestController;

/** POST /api/v1/ingest (FR-ING-002): xác thực X-Ingest-Token, giới hạn 2 MiB. */
@RestController
public class IngestController {

    public static final int MAX_BODY_BYTES = 2 * 1024 * 1024;

    private final IngestService ingestService;
    private final ObjectMapper mapper;
    private final byte[] expectedToken;

    public IngestController(IngestService ingestService, ObjectMapper mapper,
                            @Value("${endpointad.ingest.token}") String token) {
        this.ingestService = ingestService;
        this.mapper = mapper;
        this.expectedToken = token.getBytes(StandardCharsets.UTF_8);
    }

    @PostMapping("/api/v1/ingest")
    @ResponseStatus(HttpStatus.ACCEPTED)
    public IngestService.IngestResponse ingest(
            @RequestHeader(value = "X-Ingest-Token", required = false) String token,
            HttpServletRequest request) throws IOException {
        requireToken(token);
        return ingestService.ingest(readBody(request));
    }

    private void requireToken(String token) {
        byte[] given = token == null ? new byte[0] : token.getBytes(StandardCharsets.UTF_8);
        if (!MessageDigest.isEqual(expectedToken, given)) {
            throw new ApiException(ErrorCode.AUTH_INVALID_CREDENTIALS, "X-Ingest-Token không hợp lệ");
        }
    }

    private JsonNode readBody(HttpServletRequest request) throws IOException {
        if (request.getContentLengthLong() > MAX_BODY_BYTES) {
            throw tooLarge();
        }
        byte[] bytes;
        try (InputStream in = request.getInputStream()) {
            bytes = in.readNBytes(MAX_BODY_BYTES + 1);
        }
        if (bytes.length > MAX_BODY_BYTES) {
            throw tooLarge();
        }
        try {
            JsonNode node = mapper.readTree(bytes);
            if (node == null || !node.isObject()) {
                throw ApiException.invalid("body", "must be a JSON object");
            }
            return node;
        } catch (com.fasterxml.jackson.core.JsonProcessingException e) {
            throw ApiException.invalid("body", "malformed JSON");
        }
    }

    private static ApiException tooLarge() {
        return new ApiException(ErrorCode.PAYLOAD_TOO_LARGE, "Lô vượt 2 MiB",
                List.of(new ApiException.FieldError("body", "larger than 2 MiB")));
    }
}
