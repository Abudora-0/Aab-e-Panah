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
