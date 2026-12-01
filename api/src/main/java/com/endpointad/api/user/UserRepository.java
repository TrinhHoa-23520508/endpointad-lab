package com.endpointad.api.user;

import com.endpointad.api.auth.LoginAttemptPolicy.AttemptState;
import java.sql.ResultSet;
import java.sql.SQLException;
import java.sql.Timestamp;
import java.time.Instant;
import java.util.List;
import java.util.Optional;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Repository;

/** Truy cập app_user bằng JDBC. */
@Repository
public class UserRepository {

    private static final String COLUMNS =
            "id, username, password_hash, role, enabled, failed_attempts, first_failed_at, locked_until, created_at";

    private final JdbcTemplate jdbc;

    public UserRepository(JdbcTemplate jdbc) {
        this.jdbc = jdbc;
    }

    public long count() {
        Long n = jdbc.queryForObject("SELECT count(*) FROM app_user", Long.class);
        return n == null ? 0 : n;
    }

    public Optional<UserAccount> findByUsername(String username) {
        return jdbc.query("SELECT " + COLUMNS + " FROM app_user WHERE username = ?", UserRepository::map, username)
                .stream().findFirst();
    }

    public Optional<UserAccount> findById(long id) {
        return jdbc.query("SELECT " + COLUMNS + " FROM app_user WHERE id = ?", UserRepository::map, id)
                .stream().findFirst();
    }

    public List<UserAccount> findAll() {
        return jdbc.query("SELECT " + COLUMNS + " FROM app_user ORDER BY id", UserRepository::map);
    }

    public long countEnabledAdmins() {
        Long n = jdbc.queryForObject("SELECT count(*) FROM app_user WHERE role = 'ADMIN' AND enabled", Long.class);
        return n == null ? 0 : n;
    }

    public long insert(String username, String passwordHash, String role) {
        Long id = jdbc.queryForObject("INSERT INTO app_user (username, password_hash, role) VALUES (?, ?, ?) "
                + "RETURNING id", Long.class, username, passwordHash, role);
        return id == null ? 0 : id;
    }

    public void saveAttempts(long id, AttemptState state) {
        jdbc.update("UPDATE app_user SET failed_attempts = ?, first_failed_at = ?, locked_until = ? WHERE id = ?",
                state.failedAttempts(), ts(state.firstFailedAt()), ts(state.lockedUntil()), id);
    }

    public void updateRole(long id, String role) {
        jdbc.update("UPDATE app_user SET role = ? WHERE id = ?", role, id);
    }

    public void updateEnabled(long id, boolean enabled) {
        jdbc.update("UPDATE app_user SET enabled = ? WHERE id = ?", enabled, id);
    }

    public void updatePassword(long id, String passwordHash) {
        jdbc.update("UPDATE app_user SET password_hash = ? WHERE id = ?", passwordHash, id);
    }

    private static Timestamp ts(Instant instant) {
        return instant == null ? null : Timestamp.from(instant);
    }

    private static Instant instant(ResultSet rs, String column) throws SQLException {
        Timestamp t = rs.getTimestamp(column);
        return t == null ? null : t.toInstant();
    }

    private static UserAccount map(ResultSet rs, int row) throws SQLException {
        AttemptState attempts = new AttemptState(rs.getInt("failed_attempts"), instant(rs, "first_failed_at"),
                instant(rs, "locked_until"));
        return new UserAccount(rs.getLong("id"), rs.getString("username"), rs.getString("password_hash"),
                rs.getString("role"), rs.getBoolean("enabled"), attempts, instant(rs, "created_at"));
    }
}
