DELETE FROM supply_batches;
DELETE FROM aid_requests;
DELETE FROM camps;
DELETE FROM roads;
DELETE FROM areas WHERE level = 'UNION_COUNCIL';
DELETE FROM areas WHERE level = 'TEHSIL';
DELETE FROM areas WHERE level = 'DISTRICT';
DELETE FROM areas WHERE level = 'PROVINCE';
DELETE FROM areas WHERE level = 'COUNTRY';

-- This area tree is sample data.
INSERT INTO areas (name, level, parent_id) VALUES
('Pakistan', 'COUNTRY', NULL);

INSERT INTO areas (name, level, parent_id)
SELECT 'Khyber Pakhtunkhwa', 'PROVINCE', area_id
FROM areas WHERE name = 'Pakistan' AND level = 'COUNTRY';
INSERT INTO areas (name, level, parent_id)
SELECT 'Punjab', 'PROVINCE', area_id
FROM areas WHERE name = 'Pakistan' AND level = 'COUNTRY';
INSERT INTO areas (name, level, parent_id)
SELECT 'Sindh', 'PROVINCE', area_id
FROM areas WHERE name = 'Pakistan' AND level = 'COUNTRY';

INSERT INTO areas (name, level, parent_id)
SELECT 'Charsadda', 'DISTRICT', area_id
FROM areas WHERE name = 'Khyber Pakhtunkhwa' AND level = 'PROVINCE';
INSERT INTO areas (name, level, parent_id)
SELECT 'Nowshera', 'DISTRICT', area_id
FROM areas WHERE name = 'Khyber Pakhtunkhwa' AND level = 'PROVINCE';
INSERT INTO areas (name, level, parent_id)
SELECT 'Rajanpur', 'DISTRICT', area_id
FROM areas WHERE name = 'Punjab' AND level = 'PROVINCE';
INSERT INTO areas (name, level, parent_id)
SELECT 'Jacobabad', 'DISTRICT', area_id
FROM areas WHERE name = 'Sindh' AND level = 'PROVINCE';
INSERT INTO areas (name, level, parent_id)
SELECT 'Dadu', 'DISTRICT', area_id
FROM areas WHERE name = 'Sindh' AND level = 'PROVINCE';

INSERT INTO areas (name, level, parent_id)
SELECT 'Charsadda', 'TEHSIL', area_id
FROM areas WHERE name = 'Charsadda' AND level = 'DISTRICT';
INSERT INTO areas (name, level, parent_id)
SELECT 'Tangi', 'TEHSIL', area_id
FROM areas WHERE name = 'Charsadda' AND level = 'DISTRICT';
INSERT INTO areas (name, level, parent_id)
SELECT 'Shabqadar', 'TEHSIL', area_id
FROM areas WHERE name = 'Charsadda' AND level = 'DISTRICT';
INSERT INTO areas (name, level, parent_id)
SELECT 'Nowshera', 'TEHSIL', area_id
FROM areas WHERE name = 'Nowshera' AND level = 'DISTRICT';
INSERT INTO areas (name, level, parent_id)
SELECT 'Pabbi', 'TEHSIL', area_id
FROM areas WHERE name = 'Nowshera' AND level = 'DISTRICT';
INSERT INTO areas (name, level, parent_id)
SELECT 'Jehangira', 'TEHSIL', area_id
FROM areas WHERE name = 'Nowshera' AND level = 'DISTRICT';
INSERT INTO areas (name, level, parent_id)
SELECT 'Rajanpur', 'TEHSIL', area_id
FROM areas WHERE name = 'Rajanpur' AND level = 'DISTRICT';
INSERT INTO areas (name, level, parent_id)
SELECT 'Jampur', 'TEHSIL', area_id
FROM areas WHERE name = 'Rajanpur' AND level = 'DISTRICT';
INSERT INTO areas (name, level, parent_id)
SELECT 'Rojhan', 'TEHSIL', area_id
FROM areas WHERE name = 'Rajanpur' AND level = 'DISTRICT';
INSERT INTO areas (name, level, parent_id)
SELECT 'Jacobabad', 'TEHSIL', area_id
FROM areas WHERE name = 'Jacobabad' AND level = 'DISTRICT';
INSERT INTO areas (name, level, parent_id)
SELECT 'Thul', 'TEHSIL', area_id
FROM areas WHERE name = 'Jacobabad' AND level = 'DISTRICT';
INSERT INTO areas (name, level, parent_id)
SELECT 'Garhi Khairo', 'TEHSIL', area_id
FROM areas WHERE name = 'Jacobabad' AND level = 'DISTRICT';
INSERT INTO areas (name, level, parent_id)
SELECT 'Dadu', 'TEHSIL', area_id
FROM areas WHERE name = 'Dadu' AND level = 'DISTRICT';
INSERT INTO areas (name, level, parent_id)
SELECT 'Mehar', 'TEHSIL', area_id
FROM areas WHERE name = 'Dadu' AND level = 'DISTRICT';
INSERT INTO areas (name, level, parent_id)
SELECT 'Johi', 'TEHSIL', area_id
FROM areas WHERE name = 'Dadu' AND level = 'DISTRICT';

INSERT INTO areas (name, level, parent_id)
SELECT 'Charsadda UC-1', 'UNION_COUNCIL', area_id
FROM areas WHERE name = 'Charsadda' AND level = 'TEHSIL';
INSERT INTO areas (name, level, parent_id)
SELECT 'Charsadda UC-2', 'UNION_COUNCIL', area_id
FROM areas WHERE name = 'Charsadda' AND level = 'TEHSIL';
INSERT INTO areas (name, level, parent_id)
SELECT 'Tangi UC-1', 'UNION_COUNCIL', area_id
FROM areas WHERE name = 'Tangi' AND level = 'TEHSIL';
INSERT INTO areas (name, level, parent_id)
SELECT 'Tangi UC-2', 'UNION_COUNCIL', area_id
FROM areas WHERE name = 'Tangi' AND level = 'TEHSIL';
INSERT INTO areas (name, level, parent_id)
SELECT 'Shabqadar UC-1', 'UNION_COUNCIL', area_id
FROM areas WHERE name = 'Shabqadar' AND level = 'TEHSIL';
INSERT INTO areas (name, level, parent_id)
SELECT 'Shabqadar UC-2', 'UNION_COUNCIL', area_id
FROM areas WHERE name = 'Shabqadar' AND level = 'TEHSIL';
INSERT INTO areas (name, level, parent_id)
SELECT 'Nowshera UC-1', 'UNION_COUNCIL', area_id
FROM areas WHERE name = 'Nowshera' AND level = 'TEHSIL';
INSERT INTO areas (name, level, parent_id)
SELECT 'Nowshera UC-2', 'UNION_COUNCIL', area_id
FROM areas WHERE name = 'Nowshera' AND level = 'TEHSIL';
INSERT INTO areas (name, level, parent_id)
SELECT 'Pabbi UC-1', 'UNION_COUNCIL', area_id
FROM areas WHERE name = 'Pabbi' AND level = 'TEHSIL';
INSERT INTO areas (name, level, parent_id)
SELECT 'Pabbi UC-2', 'UNION_COUNCIL', area_id
FROM areas WHERE name = 'Pabbi' AND level = 'TEHSIL';
INSERT INTO areas (name, level, parent_id)
SELECT 'Jehangira UC-1', 'UNION_COUNCIL', area_id
FROM areas WHERE name = 'Jehangira' AND level = 'TEHSIL';
INSERT INTO areas (name, level, parent_id)
SELECT 'Jehangira UC-2', 'UNION_COUNCIL', area_id
FROM areas WHERE name = 'Jehangira' AND level = 'TEHSIL';
INSERT INTO areas (name, level, parent_id)
SELECT 'Rajanpur UC-1', 'UNION_COUNCIL', area_id
FROM areas WHERE name = 'Rajanpur' AND level = 'TEHSIL';
INSERT INTO areas (name, level, parent_id)
SELECT 'Rajanpur UC-2', 'UNION_COUNCIL', area_id
FROM areas WHERE name = 'Rajanpur' AND level = 'TEHSIL';
INSERT INTO areas (name, level, parent_id)
SELECT 'Jampur UC-1', 'UNION_COUNCIL', area_id
FROM areas WHERE name = 'Jampur' AND level = 'TEHSIL';
INSERT INTO areas (name, level, parent_id)
SELECT 'Jampur UC-2', 'UNION_COUNCIL', area_id
FROM areas WHERE name = 'Jampur' AND level = 'TEHSIL';
INSERT INTO areas (name, level, parent_id)
SELECT 'Rojhan UC-1', 'UNION_COUNCIL', area_id
FROM areas WHERE name = 'Rojhan' AND level = 'TEHSIL';
INSERT INTO areas (name, level, parent_id)
SELECT 'Rojhan UC-2', 'UNION_COUNCIL', area_id
FROM areas WHERE name = 'Rojhan' AND level = 'TEHSIL';
INSERT INTO areas (name, level, parent_id)
SELECT 'Jacobabad UC-1', 'UNION_COUNCIL', area_id
FROM areas WHERE name = 'Jacobabad' AND level = 'TEHSIL';
INSERT INTO areas (name, level, parent_id)
SELECT 'Jacobabad UC-2', 'UNION_COUNCIL', area_id
FROM areas WHERE name = 'Jacobabad' AND level = 'TEHSIL';
INSERT INTO areas (name, level, parent_id)
SELECT 'Thul UC-1', 'UNION_COUNCIL', area_id
FROM areas WHERE name = 'Thul' AND level = 'TEHSIL';
INSERT INTO areas (name, level, parent_id)
SELECT 'Thul UC-2', 'UNION_COUNCIL', area_id
FROM areas WHERE name = 'Thul' AND level = 'TEHSIL';
INSERT INTO areas (name, level, parent_id)
SELECT 'Garhi Khairo UC-1', 'UNION_COUNCIL', area_id
FROM areas WHERE name = 'Garhi Khairo' AND level = 'TEHSIL';
INSERT INTO areas (name, level, parent_id)
SELECT 'Garhi Khairo UC-2', 'UNION_COUNCIL', area_id
FROM areas WHERE name = 'Garhi Khairo' AND level = 'TEHSIL';
INSERT INTO areas (name, level, parent_id)
SELECT 'Dadu UC-1', 'UNION_COUNCIL', area_id
FROM areas WHERE name = 'Dadu' AND level = 'TEHSIL';
INSERT INTO areas (name, level, parent_id)
SELECT 'Dadu UC-2', 'UNION_COUNCIL', area_id
FROM areas WHERE name = 'Dadu' AND level = 'TEHSIL';
INSERT INTO areas (name, level, parent_id)
SELECT 'Mehar UC-1', 'UNION_COUNCIL', area_id
FROM areas WHERE name = 'Mehar' AND level = 'TEHSIL';
INSERT INTO areas (name, level, parent_id)
SELECT 'Mehar UC-2', 'UNION_COUNCIL', area_id
FROM areas WHERE name = 'Mehar' AND level = 'TEHSIL';
INSERT INTO areas (name, level, parent_id)
SELECT 'Johi UC-1', 'UNION_COUNCIL', area_id
FROM areas WHERE name = 'Johi' AND level = 'TEHSIL';
INSERT INTO areas (name, level, parent_id)
SELECT 'Johi UC-2', 'UNION_COUNCIL', area_id
FROM areas WHERE name = 'Johi' AND level = 'TEHSIL';

-- sample road network, distances are approximate and for demonstration only
INSERT INTO roads (area_a_id, area_b_id, distance_km, status)
SELECT LEAST(a.area_id, b.area_id), GREATEST(a.area_id, b.area_id), 18, 'OPEN'
FROM areas a JOIN areas b
WHERE a.name = 'Charsadda' AND a.level = 'TEHSIL'
AND b.name = 'Tangi' AND b.level = 'TEHSIL';
INSERT INTO roads (area_a_id, area_b_id, distance_km, status)
SELECT LEAST(a.area_id, b.area_id), GREATEST(a.area_id, b.area_id), 22, 'OPEN'
FROM areas a JOIN areas b
WHERE a.name = 'Charsadda' AND a.level = 'TEHSIL'
AND b.name = 'Shabqadar' AND b.level = 'TEHSIL';
INSERT INTO roads (area_a_id, area_b_id, distance_km, status)
SELECT LEAST(a.area_id, b.area_id), GREATEST(a.area_id, b.area_id), 25, 'OPEN'
FROM areas a JOIN areas b
WHERE a.name = 'Tangi' AND a.level = 'TEHSIL'
AND b.name = 'Shabqadar' AND b.level = 'TEHSIL';
INSERT INTO roads (area_a_id, area_b_id, distance_km, status)
SELECT LEAST(a.area_id, b.area_id), GREATEST(a.area_id, b.area_id), 30, 'OPEN'
FROM areas a JOIN areas b
WHERE a.name = 'Charsadda' AND a.level = 'TEHSIL'
AND b.name = 'Nowshera' AND b.level = 'TEHSIL';
INSERT INTO roads (area_a_id, area_b_id, distance_km, status)
SELECT LEAST(a.area_id, b.area_id), GREATEST(a.area_id, b.area_id), 14, 'OPEN'
FROM areas a JOIN areas b
WHERE a.name = 'Nowshera' AND a.level = 'TEHSIL'
AND b.name = 'Pabbi' AND b.level = 'TEHSIL';
INSERT INTO roads (area_a_id, area_b_id, distance_km, status)
SELECT LEAST(a.area_id, b.area_id), GREATEST(a.area_id, b.area_id), 28, 'OPEN'
FROM areas a JOIN areas b
WHERE a.name = 'Nowshera' AND a.level = 'TEHSIL'
AND b.name = 'Jehangira' AND b.level = 'TEHSIL';
INSERT INTO roads (area_a_id, area_b_id, distance_km, status)
SELECT LEAST(a.area_id, b.area_id), GREATEST(a.area_id, b.area_id), 35, 'OPEN'
FROM areas a JOIN areas b
WHERE a.name = 'Pabbi' AND a.level = 'TEHSIL'
AND b.name = 'Jehangira' AND b.level = 'TEHSIL';
INSERT INTO roads (area_a_id, area_b_id, distance_km, status)
SELECT LEAST(a.area_id, b.area_id), GREATEST(a.area_id, b.area_id), 90, 'OPEN'
FROM areas a JOIN areas b
WHERE a.name = 'Charsadda' AND a.level = 'TEHSIL'
AND b.name = 'Pabbi' AND b.level = 'TEHSIL';
INSERT INTO roads (area_a_id, area_b_id, distance_km, status)
SELECT LEAST(a.area_id, b.area_id), GREATEST(a.area_id, b.area_id), 45, 'OPEN'
FROM areas a JOIN areas b
WHERE a.name = 'Rajanpur' AND a.level = 'TEHSIL'
AND b.name = 'Jampur' AND b.level = 'TEHSIL';
INSERT INTO roads (area_a_id, area_b_id, distance_km, status)
SELECT LEAST(a.area_id, b.area_id), GREATEST(a.area_id, b.area_id), 60, 'OPEN'
FROM areas a JOIN areas b
WHERE a.name = 'Rajanpur' AND a.level = 'TEHSIL'
AND b.name = 'Rojhan' AND b.level = 'TEHSIL';
INSERT INTO roads (area_a_id, area_b_id, distance_km, status)
SELECT LEAST(a.area_id, b.area_id), GREATEST(a.area_id, b.area_id), 95, 'OPEN'
FROM areas a JOIN areas b
WHERE a.name = 'Jampur' AND a.level = 'TEHSIL'
AND b.name = 'Rojhan' AND b.level = 'TEHSIL';
INSERT INTO roads (area_a_id, area_b_id, distance_km, status)
SELECT LEAST(a.area_id, b.area_id), GREATEST(a.area_id, b.area_id), 38, 'OPEN'
FROM areas a JOIN areas b
WHERE a.name = 'Jacobabad' AND a.level = 'TEHSIL'
AND b.name = 'Thul' AND b.level = 'TEHSIL';
INSERT INTO roads (area_a_id, area_b_id, distance_km, status)
SELECT LEAST(a.area_id, b.area_id), GREATEST(a.area_id, b.area_id), 42, 'OPEN'
FROM areas a JOIN areas b
WHERE a.name = 'Jacobabad' AND a.level = 'TEHSIL'
AND b.name = 'Garhi Khairo' AND b.level = 'TEHSIL';
INSERT INTO roads (area_a_id, area_b_id, distance_km, status)
SELECT LEAST(a.area_id, b.area_id), GREATEST(a.area_id, b.area_id), 55, 'OPEN'
FROM areas a JOIN areas b
WHERE a.name = 'Thul' AND a.level = 'TEHSIL'
AND b.name = 'Garhi Khairo' AND b.level = 'TEHSIL';
INSERT INTO roads (area_a_id, area_b_id, distance_km, status)
SELECT LEAST(a.area_id, b.area_id), GREATEST(a.area_id, b.area_id), 52, 'OPEN'
FROM areas a JOIN areas b
WHERE a.name = 'Dadu' AND a.level = 'TEHSIL'
AND b.name = 'Mehar' AND b.level = 'TEHSIL';
INSERT INTO roads (area_a_id, area_b_id, distance_km, status)
SELECT LEAST(a.area_id, b.area_id), GREATEST(a.area_id, b.area_id), 48, 'OPEN'
FROM areas a JOIN areas b
WHERE a.name = 'Dadu' AND a.level = 'TEHSIL'
AND b.name = 'Johi' AND b.level = 'TEHSIL';
INSERT INTO roads (area_a_id, area_b_id, distance_km, status)
SELECT LEAST(a.area_id, b.area_id), GREATEST(a.area_id, b.area_id), 70, 'OPEN'
FROM areas a JOIN areas b
WHERE a.name = 'Mehar' AND a.level = 'TEHSIL'
AND b.name = 'Johi' AND b.level = 'TEHSIL';
INSERT INTO roads (area_a_id, area_b_id, distance_km, status)
SELECT LEAST(a.area_id, b.area_id), GREATEST(a.area_id, b.area_id), 120, 'OPEN'
FROM areas a JOIN areas b
WHERE a.name = 'Rojhan' AND a.level = 'TEHSIL'
AND b.name = 'Jacobabad' AND b.level = 'TEHSIL';
INSERT INTO roads (area_a_id, area_b_id, distance_km, status)
SELECT LEAST(a.area_id, b.area_id), GREATEST(a.area_id, b.area_id), 140, 'OPEN'
FROM areas a JOIN areas b
WHERE a.name = 'Rajanpur' AND a.level = 'TEHSIL'
AND b.name = 'Thul' AND b.level = 'TEHSIL';
INSERT INTO roads (area_a_id, area_b_id, distance_km, status)
SELECT LEAST(a.area_id, b.area_id), GREATEST(a.area_id, b.area_id), 160, 'OPEN'
FROM areas a JOIN areas b
WHERE a.name = 'Garhi Khairo' AND a.level = 'TEHSIL'
AND b.name = 'Mehar' AND b.level = 'TEHSIL';
INSERT INTO roads (area_a_id, area_b_id, distance_km, status)
SELECT LEAST(a.area_id, b.area_id), GREATEST(a.area_id, b.area_id), 520, 'OPEN'
FROM areas a JOIN areas b
WHERE a.name = 'Nowshera' AND a.level = 'TEHSIL'
AND b.name = 'Jampur' AND b.level = 'TEHSIL';
INSERT INTO roads (area_a_id, area_b_id, distance_km, status)
SELECT LEAST(a.area_id, b.area_id), GREATEST(a.area_id, b.area_id), 560, 'OPEN'
FROM areas a JOIN areas b
WHERE a.name = 'Pabbi' AND a.level = 'TEHSIL'
AND b.name = 'Rajanpur' AND b.level = 'TEHSIL';

INSERT INTO camps (name, district, capacity, area_id)
SELECT 'Dadu Relief Camp', 'Dadu', 500, area_id FROM areas
WHERE name = 'Dadu' AND level = 'TEHSIL';
INSERT INTO camps (name, district, capacity, area_id)
SELECT 'Jacobabad Safe Shelter', 'Jacobabad', 350, area_id FROM areas
WHERE name = 'Jacobabad' AND level = 'TEHSIL';
INSERT INTO camps (name, district, capacity, area_id)
SELECT 'Nowshera Community Camp', 'Nowshera', 700, area_id FROM areas
WHERE name = 'Nowshera' AND level = 'TEHSIL';
INSERT INTO camps (name, district, capacity, area_id)
SELECT 'Rajanpur Flood Relief Camp', 'Rajanpur', 250, area_id FROM areas
WHERE name = 'Rajanpur' AND level = 'TEHSIL';
INSERT INTO camps (name, district, capacity, area_id)
SELECT 'Charsadda Relief Centre', 'Charsadda', 600, area_id FROM areas
WHERE name = 'Charsadda' AND level = 'TEHSIL';

INSERT INTO supply_batches (camp_id, item_name, quantity, expiry_days)
SELECT camp_id, 'Water bottles', 1000, 30 FROM camps
WHERE name = 'Dadu Relief Camp';
INSERT INTO supply_batches (camp_id, item_name, quantity, expiry_days)
SELECT camp_id, 'Rice bags', 300, 180 FROM camps
WHERE name = 'Dadu Relief Camp';
INSERT INTO supply_batches (camp_id, item_name, quantity, expiry_days)
SELECT camp_id, 'Medicine kits', 80, 14 FROM camps
WHERE name = 'Dadu Relief Camp';
INSERT INTO supply_batches (camp_id, item_name, quantity, expiry_days)
SELECT camp_id, 'Tents', 120, 90 FROM camps
WHERE name = 'Jacobabad Safe Shelter';
INSERT INTO supply_batches (camp_id, item_name, quantity, expiry_days)
SELECT camp_id, 'Blankets', 250, 365 FROM camps
WHERE name = 'Jacobabad Safe Shelter';
INSERT INTO supply_batches (camp_id, item_name, quantity, expiry_days)
SELECT camp_id, 'Water bottles', 700, 45 FROM camps
WHERE name = 'Jacobabad Safe Shelter';
INSERT INTO supply_batches (camp_id, item_name, quantity, expiry_days)
SELECT camp_id, 'Rice bags', 500, 150 FROM camps
WHERE name = 'Nowshera Community Camp';
INSERT INTO supply_batches (camp_id, item_name, quantity, expiry_days)
SELECT camp_id, 'Tents', 160, 60 FROM camps
WHERE name = 'Nowshera Community Camp';
INSERT INTO supply_batches (camp_id, item_name, quantity, expiry_days)
SELECT camp_id, 'Medicine kits', 100, 10 FROM camps
WHERE name = 'Nowshera Community Camp';
INSERT INTO supply_batches (camp_id, item_name, quantity, expiry_days)
SELECT camp_id, 'Blankets', 180, 240 FROM camps
WHERE name = 'Rajanpur Flood Relief Camp';
INSERT INTO supply_batches (camp_id, item_name, quantity, expiry_days)
SELECT camp_id, 'Water bottles', 400, 20 FROM camps
WHERE name = 'Rajanpur Flood Relief Camp';
INSERT INTO supply_batches (camp_id, item_name, quantity, expiry_days)
SELECT camp_id, 'Tents', 70, 75 FROM camps
WHERE name = 'Rajanpur Flood Relief Camp';
INSERT INTO supply_batches (camp_id, item_name, quantity, expiry_days)
SELECT camp_id, 'Rice bags', 450, 120 FROM camps
WHERE name = 'Charsadda Relief Centre';
INSERT INTO supply_batches (camp_id, item_name, quantity, expiry_days)
SELECT camp_id, 'Medicine kits', 90, 12 FROM camps
WHERE name = 'Charsadda Relief Centre';
INSERT INTO supply_batches (camp_id, item_name, quantity, expiry_days)
SELECT camp_id, 'Blankets', 220, 300 FROM camps
WHERE name = 'Charsadda Relief Centre';

INSERT INTO aid_requests (area_name, needs, severity, area_id)
SELECT 'Mehar', 'water', 5, area_id FROM areas
WHERE name = 'Mehar' AND level = 'TEHSIL';

INSERT INTO aid_requests (area_name, needs, severity, area_id)
SELECT 'Thul', 'food', 4, area_id FROM areas
WHERE name = 'Thul' AND level = 'TEHSIL';

INSERT INTO aid_requests (area_name, needs, severity, area_id)
SELECT 'Nowshera Village', 'tents', 3, area_id FROM areas
WHERE name = 'Nowshera UC-1' AND level = 'UNION_COUNCIL';

INSERT INTO aid_requests (area_name, needs, severity, area_id)
SELECT 'Rajanpur East', 'medicine', 5, area_id FROM areas
WHERE name = 'Rajanpur UC-1' AND level = 'UNION_COUNCIL';

INSERT INTO aid_requests (area_name, needs, severity, area_id)
SELECT 'Charsadda Lowland', 'boats', 4, area_id FROM areas
WHERE name = 'Charsadda UC-2' AND level = 'UNION_COUNCIL';
