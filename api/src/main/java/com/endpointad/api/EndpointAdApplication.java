package com.endpointad.api;

import java.util.TimeZone;
import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;
import org.springframework.boot.context.properties.ConfigurationPropertiesScan;
import org.springframework.scheduling.annotation.EnableAsync;
import org.springframework.scheduling.annotation.EnableScheduling;

@SpringBootApplication
@ConfigurationPropertiesScan
@EnableScheduling
@EnableAsync
public class EndpointAdApplication {

    public static void main(String[] args) {
        // Mọi thời gian xử lý ở UTC; tránh tên múi giờ JVM (ví dụ Asia/Saigon) mà PostgreSQL 16 không nhận.
        TimeZone.setDefault(TimeZone.getTimeZone("UTC"));
        SpringApplication.run(EndpointAdApplication.class, args);
    }
}
