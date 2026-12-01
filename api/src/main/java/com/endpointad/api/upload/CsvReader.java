package com.endpointad.api.upload;

import java.io.IOException;
import java.io.Reader;
import java.util.ArrayList;
import java.util.List;

/** Đọc CSV RFC 4180 (dấu phẩy, ngoặc kép, xuống dòng trong ô); bỏ BOM UTF-8 đầu tệp (DR-02). */
public class CsvReader {

    private static final int BOM = '﻿';

    private final Reader reader;
    private int peeked = -2;
    private boolean first = true;

    public CsvReader(Reader reader) {
        this.reader = reader;
    }

    /** Trả dòng kế tiếp hoặc null khi hết tệp. Dòng trống bị bỏ qua. */
    public List<String> next() throws IOException {
        while (true) {
            List<String> row = readRow();
            if (row == null) {
                return null;
            }
            if (!(row.size() == 1 && row.get(0).isEmpty())) {
                return row;
            }
        }
    }

    private List<String> readRow() throws IOException {
        int c = read();
        if (c == -1) {
            return null;
        }
        List<String> fields = new ArrayList<>();
        StringBuilder field = new StringBuilder();
        boolean quoted = false;
        while (true) {
            if (quoted) {
                if (c == -1) {
                    fields.add(field.toString());
                    return fields;
                }
                if (c == '"') {
                    int n = read();
                    if (n == '"') {
                        field.append('"');
                    } else {
                        quoted = false;
                        c = n;
                        continue;
                    }
                } else {
                    field.append((char) c);
                }
            } else if (c == '"' && field.isEmpty()) {
                quoted = true;
            } else if (c == ',') {
                fields.add(field.toString());
                field.setLength(0);
            } else if (c == '\n' || c == -1) {
                fields.add(field.toString());
                return fields;
            } else if (c == '\r') {
                int n = read();
                if (n != '\n') {
                    unread(n);
                }
                fields.add(field.toString());
                return fields;
            } else {
                field.append((char) c);
            }
            c = read();
        }
    }

    private int read() throws IOException {
        int c;
        if (peeked != -2) {
            c = peeked;
            peeked = -2;
        } else {
            c = reader.read();
        }
        if (first) {
            first = false;
            if (c == BOM) {
                return read();
            }
        }
        return c;
    }

    private void unread(int c) {
        peeked = c;
    }
}
