DROP TABLE IF EXISTS flood_reports;
DROP TABLE IF EXISTS supply_batches;
DROP TABLE IF EXISTS aid_requests;
DROP TABLE IF EXISTS camps;
DROP TABLE IF EXISTS roads;
DROP TABLE IF EXISTS areas;

CREATE TABLE areas (
    area_id INT AUTO_INCREMENT PRIMARY KEY,
    name VARCHAR(100) NOT NULL,
    level VARCHAR(20) NOT NULL,
    parent_id INT NULL,
    pcode VARCHAR(30) NULL UNIQUE,
    lat DOUBLE NULL,
    lng DOUBLE NULL,
    exposed_people INT NULL,
    exposed_percent DOUBLE NULL,
    exposed_from DATE NULL,
    UNIQUE KEY unique_area_parent_name (parent_id, name),
    FOREIGN KEY (parent_id) REFERENCES areas(area_id)
);

CREATE TABLE camps (
    camp_id INT AUTO_INCREMENT PRIMARY KEY,
    name VARCHAR(100) NOT NULL,
    district VARCHAR(100) NOT NULL,
    capacity INT NOT NULL,
    current_occupancy INT NOT NULL DEFAULT 0,
    area_id INT NULL,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (area_id) REFERENCES areas(area_id) ON DELETE SET NULL
);

CREATE TABLE roads (
    road_id INT AUTO_INCREMENT PRIMARY KEY,
    area_a_id INT NOT NULL,
    area_b_id INT NOT NULL,
    distance_km INT NOT NULL,
    status VARCHAR(10) NOT NULL DEFAULT 'OPEN',
    path MEDIUMTEXT NULL,
    UNIQUE (area_a_id, area_b_id),
    FOREIGN KEY (area_a_id) REFERENCES areas(area_id) ON DELETE CASCADE,
    FOREIGN KEY (area_b_id) REFERENCES areas(area_id) ON DELETE CASCADE
);

CREATE TABLE aid_requests (
    request_id INT AUTO_INCREMENT PRIMARY KEY,
    area_name VARCHAR(100) NOT NULL,
    needs VARCHAR(255) NOT NULL,
    severity INT NOT NULL,
    status VARCHAR(20) NOT NULL DEFAULT 'WAITING',
    area_id INT NULL,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    served_at TIMESTAMP NULL,
    FOREIGN KEY (area_id) REFERENCES areas(area_id) ON DELETE SET NULL
);

CREATE TABLE supply_batches (
    batch_id INT AUTO_INCREMENT PRIMARY KEY,
    camp_id INT NOT NULL,
    item_name VARCHAR(100) NOT NULL,
    quantity INT NOT NULL,
    expiry_days INT NOT NULL,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (camp_id) REFERENCES camps(camp_id) ON DELETE CASCADE
);

CREATE TABLE flood_reports (
    report_id INT AUTO_INCREMENT PRIMARY KEY,
    tracking_code CHAR(8) NOT NULL UNIQUE,
    kind VARCHAR(20) NOT NULL,
    area_id INT NULL,
    road_id INT NULL,
    place_note VARCHAR(100) NOT NULL DEFAULT '',
    details VARCHAR(200) NOT NULL,
    severity INT NOT NULL,
    people INT NULL,
    phone VARCHAR(20) NULL,
    lat DOUBLE NULL,
    lng DOUBLE NULL,
    source_hash CHAR(64) NOT NULL,
    status VARCHAR(20) NOT NULL DEFAULT 'PENDING',
    request_id INT NULL,
    reviewed_by VARCHAR(50) NULL,
    reviewed_at TIMESTAMP NULL,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    KEY reports_by_status (status),
    FOREIGN KEY (area_id) REFERENCES areas(area_id) ON DELETE SET NULL,
    FOREIGN KEY (road_id) REFERENCES roads(road_id) ON DELETE SET NULL,
    FOREIGN KEY (request_id) REFERENCES aid_requests(request_id) ON DELETE SET NULL
);

-- Setup keeps the tables below, so a data reset does not remove the admins.
-- scripts/upgrade_db.py adds any that an older database is missing.
CREATE TABLE IF NOT EXISTS admins (
    admin_id INT AUTO_INCREMENT PRIMARY KEY,
    username VARCHAR(50) NOT NULL UNIQUE,
    password_hash VARCHAR(255) NOT NULL,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS rate_events (
    event_id BIGINT AUTO_INCREMENT PRIMARY KEY,
    kind VARCHAR(20) NOT NULL,
    source_hash CHAR(64) NOT NULL,
    event_time BIGINT NOT NULL,
    KEY events_by_source (kind, source_hash, event_time)
);

CREATE TABLE IF NOT EXISTS admin_recovery (
    username VARCHAR(50) PRIMARY KEY,
    code_hash VARCHAR(255) NOT NULL
);

CREATE TABLE IF NOT EXISTS supply_items (
    name VARCHAR(100) PRIMARY KEY,
    unit VARCHAR(20) NOT NULL,
    need VARCHAR(20) NOT NULL DEFAULT '',
    covers DOUBLE NOT NULL DEFAULT 0
);
