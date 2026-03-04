CREATE TABLE {{ db }}.{{ schema }}.events_integer_incremental  (  -- noqa: PRS
    event_uid        VARCHAR(36) NOT NULL,
    event_date       DATETIME NOT NULL,
    event_value      DECIMAL(4, 2) NOT NULL,
    UPDATED_ETL      INTEGER NOT NULL
);

INSERT INTO {{ db }}.{{ schema }}.events_integer_incremental (
    event_uid,
    event_date,
    event_value,
    UPDATED_ETL
)
VALUES
('9e7df5e8-3978-4d28-8ecd-18f5b2232cba', '2023-09-04 16:58:28', 12.42, 1),
('685ec138-45f8-4a12-b7e6-ef6538613871', '2023-09-04 16:57:28', 48.32, 2),
('d88f8e0b-1fb8-4e64-9ae5-87c0e1b4ce03', '2023-09-04 16:56:28', 32.19, 3),
('df4c5e50-d374-4e49-8815-ed1c41db297d', '2023-09-04 16:55:28', 12.44, 4),
('48439ae2-4bb0-47d5-938a-37c09ed7ad92', '2023-09-04 16:54:28', 47.56, 5),
('de05510e-12bd-44f4-a801-a8453ff553cc', '2023-09-04 16:53:28', 19.54, 6),
('14817c1e-3681-4dfc-9953-80a936ec91e5', '2023-09-04 16:52:28', 38.38, 12),
('c55d1c68-5c55-4468-9c40-5057d9f888cb', '2023-09-04 16:51:28', 15.49, 13),
('06849542-6f61-4e7c-a962-fb2b88322b12', '2023-09-04 16:50:28', 77.03, 14),
('6699f46d-4a7d-457c-ad9f-c701298ecdb2', '2023-09-04 16:49:28', 71.25, 16),
('242596a6-3148-4d01-9892-39aa74710825', '2023-09-04 16:48:28', 29.84, 18);
