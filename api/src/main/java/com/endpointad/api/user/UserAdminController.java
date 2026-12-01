package com.endpointad.api.user;

import com.endpointad.api.config.Roles;
import java.security.Principal;
import java.util.List;
import org.springframework.http.HttpStatus;
import org.springframework.security.access.prepost.PreAuthorize;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PatchMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.ResponseStatus;
import org.springframework.web.bind.annotation.RestController;

/** /api/v1/admin/users (FR-AUT-004, ADMIN). */
@RestController
@RequestMapping("/api/v1/admin/users")
@PreAuthorize(Roles.ADMIN)
public class UserAdminController {

    private final UserAdminService service;

    public UserAdminController(UserAdminService service) {
        this.service = service;
    }

    @GetMapping
    public List<UserAccount.UserView> list() {
        return service.list();
    }

    @PostMapping
    @ResponseStatus(HttpStatus.CREATED)
    public UserAccount.UserView create(@RequestBody UserAdminService.CreateUser request, Principal principal) {
        return service.create(request, principal.getName());
    }

    @PatchMapping("/{id}")
    public UserAccount.UserView patch(@PathVariable long id, @RequestBody UserAdminService.PatchUser request,
                                      Principal principal) {
        return service.patch(id, request, principal.getName());
    }
}
