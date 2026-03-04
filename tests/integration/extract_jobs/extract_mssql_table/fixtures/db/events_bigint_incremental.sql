CREATE TABLE {{ db }}.{{ schema }}.events_bigint_incremental  ( -- noqa: PRS
    event_uid        VARCHAR(36) NOT NULL,
    event_date       DATETIME NOT NULL,
    event_value      DECIMAL(4, 2) NOT NULL,
    UPDATED_ETL      BIGINT NOT NULL
);

INSERT INTO {{ db }}.{{ schema }}.events_bigint_incremental (
    event_uid,
    event_date,
    event_value,
    UPDATED_ETL
)
VALUES
('6bf5580d-5226-4783-91cb-92478ed0d50c', '2023-09-04 16:58:28', 16.94, 111111111115),
('a8f616e6-fcb1-4564-ae31-92e0f584b4da', '2023-09-04 16:57:28', 18.28, 111111111116),
('d9a1841e-f475-4ef0-8e0f-7a035148f853', '2023-09-04 16:56:28', 49.49, 111111111117),
('fb7f2f6a-35d8-4569-accd-bdd32215aa1d', '2023-09-04 16:55:28', 42.32, 111111111118),
('c5d96823-9ecf-40ec-a778-515e68399ad4', '2023-09-04 16:54:28', 52.91, 111111111119),
('bbf3bb46-c204-4fd0-930e-cd4ab319a6a4', '2023-09-04 16:53:28', 13.34, 1111111111120),
('c92530eb-095d-408a-bc29-675781dde56a', '2023-09-04 16:52:28', 71.63, 1111111111121),
('e94daab4-11d2-4ee2-a7fd-dcf198864e14', '2023-09-04 16:51:28', 9.72,  1111111111122),
('7e5a47d1-85b1-4d25-90b7-8de6c1f8292e', '2023-09-04 16:50:28', 57.12, 1111111111123),
('cdd989eb-637c-4173-bb9d-a42398cc94a8', '2023-09-04 16:49:28', 38.06, 111111111125),
('0d1f7b76-6a7e-4728-8be7-a73a859b451d', '2023-09-04 16:48:28', 57.17, 111111111136);
