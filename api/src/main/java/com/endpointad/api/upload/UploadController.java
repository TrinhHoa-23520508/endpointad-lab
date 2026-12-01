package com.endpointad.api.upload;

import com.endpointad.api.config.Roles;
import com.endpointad.api.system.CurrentActor;
import java.io.IOException;
import java.util.List;
import java.util.UUID;
import org.springframework.http.HttpStatus;
import org.springframework.http.MediaType;
import org.springframework.security.access.prepost.PreAuthorize;
import org.springframework.web.bind.annotation.DeleteMapping;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RequestParam;
import org.springframework.web.bind.annotation.RequestPart;
import org.springframework.web.bind.annotation.ResponseStatus;
import org.springframework.web.bind.annotation.RestController;
import org.springframework.web.multipart.MultipartFile;

/** REST upload (API_CONTRACT §8), ANALYST+; job của mình, ADMIN mọi job. */
@RestController
@RequestMapping("/api/v1/uploads")
@PreAuthorize(Roles.ANALYST_PLUS)
public class UploadController {

    private final UploadService uploads;

    public UploadController(UploadService uploads) {
        this.uploads = uploads;
    }

    @PostMapping(consumes = MediaType.MULTIPART_FORM_DATA_VALUE)
    @ResponseStatus(HttpStatus.CREATED)
    public UploadJob.View create(@RequestPart("file") MultipartFile file,
                                 @RequestParam(value = "track", required = false) String track) throws IOException {
        return uploads.create(file, track, CurrentActor.current()).view();
    }

    @GetMapping
    public List<UploadJob.View> list() {
        return uploads.list(CurrentActor.current()).stream().map(UploadJob::view).toList();
    }

    @GetMapping("/{id}")
    public UploadJob.View get(@PathVariable UUID id) {
        return uploads.get(id, CurrentActor.current()).view();
    }

    @DeleteMapping("/{id}")
    @ResponseStatus(HttpStatus.NO_CONTENT)
    public void delete(@PathVariable UUID id) {
        uploads.delete(id, CurrentActor.current());
    }
}
