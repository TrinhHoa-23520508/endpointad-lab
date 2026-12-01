package com.endpointad.api.user;

import com.endpointad.api.common.AuditService;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.boot.ApplicationArguments;
import org.springframework.boot.ApplicationRunner;
import org.springframework.security.crypto.password.PasswordEncoder;
import org.springframework.stereotype.Component;
import org.springframework.transaction.annotation.Transactional;

/** Tạo 3 tài khoản seed admin/analyst/viewer từ env khi DB chưa có user (FR-AUT-004). */
@Component
public class UserSeeder implements ApplicationRunner {

    private static final Logger log = LoggerFactory.getLogger(UserSeeder.class);

    private final UserRepository users;
    private final PasswordEncoder encoder;
    private final AuditService audit;
    private final String adminPassword;
    private final String analystPassword;
    private final String viewerPassword;

    public UserSeeder(UserRepository users, PasswordEncoder encoder, AuditService audit,
                      @Value("${endpointad.seed.admin-password}") String adminPassword,
                      @Value("${endpointad.seed.analyst-password}") String analystPassword,
                      @Value("${endpointad.seed.viewer-password}") String viewerPassword) {
        this.users = users;
        this.encoder = encoder;
        this.audit = audit;
        this.adminPassword = adminPassword;
        this.analystPassword = analystPassword;
        this.viewerPassword = viewerPassword;
    }

    @Override
    @Transactional
    public void run(ApplicationArguments args) {
        if (users.count() > 0) {
            return;
        }
        seed("admin", adminPassword, "ADMIN");
        seed("analyst", analystPassword, "ANALYST");
        seed("viewer", viewerPassword, "VIEWER");
        log.info("Seeded 3 default accounts (admin, analyst, viewer)");
    }

    private void seed(String username, String password, String role) {
        if (!CredentialRules.isValidPassword(password)) {
            log.warn("Seed password for {} violates policy (10-128, letters+digits); seeding anyway", username);
        }
        long id = users.insert(username, encoder.encode(password), role);
        audit.record("system", "USER_SEED", "user:" + id, null, java.util.Map.of("username", username, "role", role));
    }
}
