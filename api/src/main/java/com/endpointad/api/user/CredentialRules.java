package com.endpointad.api.user;

import java.util.Set;
import java.util.regex.Pattern;

/** Quy tắc AUT của Bảng 7: tên 3–32 [a-z0-9._-], mật khẩu 10–128 có chữ và số. */
public final class CredentialRules {

    public static final Set<String> ROLES = Set.of("ADMIN", "ANALYST", "VIEWER");
    private static final Pattern USERNAME = Pattern.compile("^[a-z0-9._-]{3,32}$");
    private static final int MIN_PASSWORD = 10;
    private static final int MAX_PASSWORD = 128;

    private CredentialRules() {
    }

    public static boolean isValidUsername(String username) {
        return username != null && USERNAME.matcher(username).matches();
    }

    public static boolean isValidPassword(String password) {
        return password != null && password.length() >= MIN_PASSWORD && password.length() <= MAX_PASSWORD
                && password.chars().anyMatch(Character::isLetter) && password.chars().anyMatch(Character::isDigit);
    }

    public static boolean isValidRole(String role) {
        return role != null && ROLES.contains(role);
    }
}
