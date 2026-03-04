CREATE TABLE {{ db }}.{{ schema }}.events_edge_case_datetime  (  -- noqa: PRS
    event_uid        VARCHAR(36) NOT NULL,
    event_date       DATETIME NOT NULL,
    event_value      DECIMAL(4, 2) NOT NULL,
    UPDATED_ETL      DATETIME NOT NULL
);

INSERT INTO {{ db }}.{{ schema }}.events_edge_case_datetime (
    event_uid,
    event_date,
    event_value,
    UPDATED_ETL
)
VALUES
('56ceb3cd-e8d9-4b4d-b121-f7eac21a444e', '2023-09-04 17:00:22', 2.22, '2024-04-16 08:45:43.342'),
('16ceb3cd-e8d9-4b4d-b121-f7eac21a444e', '2023-09-04 16:58:28', 5.53, '2023-09-04 16:58:28.000');
