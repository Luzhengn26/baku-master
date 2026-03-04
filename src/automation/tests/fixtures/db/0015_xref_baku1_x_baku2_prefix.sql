CREATE SCHEMA IF NOT EXISTS admin;

CREATE TABLE admin.xref_baku1_x_baku2_prefix (
    baku1_prefix        VARCHAR(256),
    baku2_prefix        VARCHAR(256)
);

-- Static data
INSERT INTO admin.xref_baku1_x_baku2_prefix (
    baku1_prefix,
    baku2_prefix
)
VALUES  ('ad',	'adamantium'),
('ae',	'aether'),
('ag',	'argentum');
