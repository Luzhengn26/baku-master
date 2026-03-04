CREATE TABLE {{ db }}.{{ schema }}.events_edge_case_datetime2  (  -- noqa: PRS
    event_uid        VARCHAR(36) NOT NULL,
    event_date       DATETIME NOT NULL,
    event_value      DECIMAL(4, 2) NOT NULL,
    UPDATED_ETL      DATETIME2 NOT NULL
);

INSERT INTO {{ db }}.{{ schema }}.events_edge_case_datetime2 (
    event_uid,
    event_date,
    event_value,
    UPDATED_ETL
)
VALUES
('412a603c-e455-4b23-ac46-4bd90a0dbeef', '2023-09-04 16:58:28', 1.81, '2023-11-08 10:01:31.7530001');
