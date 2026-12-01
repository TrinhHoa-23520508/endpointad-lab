package com.endpointad.api.artifact;

import java.io.IOException;
import java.io.Reader;
import java.io.UncheckedIOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.sql.Connection;
import java.sql.SQLException;
import javax.sql.DataSource;
import org.postgresql.PGConnection;
import org.springframework.jdbc.datasource.DataSourceUtils;
import org.springframework.stereotype.Component;

/** COPY CSV vào PostgreSQL trên kết nối của giao dịch hiện tại (nạp hàng trăm nghìn dòng trong vài giây). */
@Component
class PgCopy {

    private final DataSource dataSource;

    PgCopy(DataSource dataSource) {
        this.dataSource = dataSource;
    }

    long copy(String table, String columns, Path csv) {
        if (csv == null || !Files.isRegularFile(csv)) {
            return 0;
        }
        Connection connection = DataSourceUtils.getConnection(dataSource);
        try (Reader reader = Files.newBufferedReader(csv, StandardCharsets.UTF_8)) {
            return connection.unwrap(PGConnection.class).getCopyAPI()
                    .copyIn("COPY " + table + " (" + columns + ") FROM STDIN WITH (FORMAT csv)", reader);
        } catch (IOException e) {
            throw new UncheckedIOException(e);
        } catch (SQLException e) {
            throw new IllegalStateException("COPY " + table + " thất bại: " + e.getMessage(), e);
        } finally {
            DataSourceUtils.releaseConnection(connection, dataSource);
        }
    }
}
