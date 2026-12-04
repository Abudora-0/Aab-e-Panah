const roadMap = document.getElementById("road-map");
const roadList = document.getElementById("road-list");
const roadDetail = document.getElementById("road-detail");
const routeForm = document.getElementById("route-form");
const routeFromSelect = document.getElementById("route-from");
const routeToSelect = document.getElementById("route-to");
const roadMessage = document.getElementById("road-message");
const routeMessage = document.getElementById("route-result-message");
const routeResults = document.getElementById("route-results");
const cutoffAreas = document.getElementById("cutoff-areas");
const roadSvgNamespace = "http://www.w3.org/2000/svg";
const fixedDistrictCenters = {
    Charsadda: {x: 210, y: 170},
    Nowshera: {x: 385, y: 205},
    Rajanpur: {x: 515, y: 390},
    Jacobabad: {x: 725, y: 500},
    Dadu: {x: 845, y: 605},
};
const provinceCenters = {
    "Khyber Pakhtunkhwa": {x: 300, y: 170},
    Punjab: {x: 535, y: 365},
    Sindh: {x: 790, y: 545},
};
let roadRows = [];
let tehsilAreas = [];
let routeAreas = [];
let areaTree = null;
let camps = [];
let selectedRoadId = null;
let routeMode = "place";
let nextNodeSelection = "from";
let nodePositions = new Map();
let roadElements = new Map();
let nameById = new Map();


function roadSvgElement(tagName, attributes) {
    const element = document.createElementNS(roadSvgNamespace, tagName);
    for (const name in attributes) {
        element.setAttribute(name, attributes[name]);
    }
    return element;
}


function areaTreeById(node, result, parent) {
    node.parent = parent || null;
    result.set(String(node.area_id), node);
    for (const child of node.children) {
        areaTreeById(child, result, node);
    }
}


function appendSelectChoices(selectElement, areas, defaultIndex = 0) {
    const oldValue = selectElement.value;
    selectElement.textContent = "";
    for (const area of areas) {
        const option = document.createElement("option");
        option.value = area.area_id;
        option.textContent = area.path;
        selectElement.appendChild(option);
    }
    if (oldValue) {
        selectElement.value = oldValue;
    }
    const needsDefault = !oldValue || selectElement.selectedIndex < 0;
    if (needsDefault && selectElement.options.length > 0) {
        selectElement.selectedIndex = Math.min(
            defaultIndex,
            selectElement.options.length - 1
        );
    }
    selectElement.dispatchEvent(new Event("change", {bubbles: true}));
}


function districtAndProvince(area) {
    const parts = area.path.split(" / ");
    return {
        province: parts.length > 0 ? parts[0] : "",
        district: parts.length > 1 ? parts[1] : "",
    };
}


function makeDistrictPositions() {
    const positions = new Map();
    const districts = new Map();
    for (const area of tehsilAreas) {
        const location = districtAndProvince(area);
        const districtKey = location.province + "|" + location.district;
        if (!districts.has(districtKey)) {
            districts.set(districtKey, {
                name: location.district,
                province: location.province,
                tehsils: [],
            });
        }
        districts.get(districtKey).tehsils.push(area);
    }
    let extraDistrictIndex = 0;
    for (const district of districts.values()) {
        const districtName = district.name;
        let center = fixedDistrictCenters[districtName];
        if (!center) {
            const provinceCenter = provinceCenters[district.province]
                || {x: 520, y: 340};
            const angle = extraDistrictIndex * 1.7;
            center = {
                x: provinceCenter.x + Math.cos(angle) * 112,
                y: provinceCenter.y + Math.sin(angle) * 86,
            };
            extraDistrictIndex += 1;
        }
        const count = district.tehsils.length;
        for (let index = 0; index < count; index += 1) {
            const angle = -Math.PI / 2 + index * Math.PI * 2 / count;
            const radius = count === 1 ? 0 : 53;
            positions.set(String(district.tehsils[index].area_id), {
                x: center.x + Math.cos(angle) * radius,
                y: center.y + Math.sin(angle) * radius,
                province: district.province,
            });
        }
    }
    return {positions: positions, districts: districts};
}


function provinceClass(province) {
    if (province === "Punjab") {
        return "province-punjab";
    }
    if (province === "Sindh") {
        return "province-sindh";
    }
    return "province-kp";
}


function tehsilForArea(areaId) {
    const area = areaTree && areaTree.get(String(areaId));
    if (!area) {
        return null;
    }
    if (area.level === "TEHSIL") {
        return area;
    }
    if (area.level === "UNION_COUNCIL") {
        return area.parent;
    }
    return null;
}


function campSummaryByTehsil() {
    const result = new Map();
    for (const camp of camps) {
        const tehsil = tehsilForArea(camp.area_id);
        if (!tehsil) {
            continue;
        }
        const key = String(tehsil.area_id);
        if (!result.has(key)) {
            result.set(key, {capacity: 0, occupancy: 0});
        }
        const summary = result.get(key);
        summary.capacity += Number(camp.capacity);
        summary.occupancy += Number(camp.current_occupancy);
    }
    return result;
}


function addDistrictLabels(svg, districts, positions) {
    for (const district of districts.values()) {
        const districtName = district.name;
        const firstArea = district.tehsils[0];
        const center = positions.get(String(firstArea.area_id));
        if (!center) {
            continue;
        }
        let xTotal = 0;
        let lowestY = center.y;
        for (const area of district.tehsils) {
            const position = positions.get(String(area.area_id));
            xTotal += position.x;
            lowestY = Math.max(lowestY, position.y);
        }
        const label = roadSvgElement("text", {
            x: xTotal / district.tehsils.length,
            y: lowestY + 50,
            class: "map-district-label",
            "text-anchor": "middle",
        });
        label.textContent = districtName;
        svg.appendChild(label);
    }
}


function makeMapBackground(svg) {
    const background = roadSvgElement("rect", {
        x: 0,
        y: 0,
        width: 1000,
        height: 700,
        rx: 30,
        class: "map-water",
    });
    svg.appendChild(background);
    for (let index = 0; index < 8; index += 1) {
        const wave = roadSvgElement("path", {
            d: "M " + (-40 + index * 6) + " " + (100 + index * 78)
                + " C 180 " + (40 + index * 78) + ", 350 "
                + (160 + index * 78) + ", 560 " + (100 + index * 78)
                + " S 850 " + (40 + index * 78) + ", 1040 "
                + (120 + index * 78),
            class: "map-wave",
        });
        svg.appendChild(wave);
    }
}


function renderRoadLinks(svg) {
    roadElements = new Map();
    for (const road of roadRows) {
        const from = nodePositions.get(String(road.area_a_id));
        const to = nodePositions.get(String(road.area_b_id));
        if (!from || !to) {
            continue;
        }
        const group = roadSvgElement("g", {
            class: "map-road " + (
                road.status === "FLOODED" ? "is-flooded" : "is-open"
            ),
            tabindex: 0,
            role: "button",
            "aria-label": road.area_a_name + " to " + road.area_b_name
                + ", " + road.distance_km + " km, " + road.status,
        });
        group.dataset.roadId = road.road_id;
        const line = roadSvgElement("path", {
            d: "M " + from.x + " " + from.y + " L " + to.x + " " + to.y,
            class: "map-road-line",
        });
        const label = roadSvgElement("text", {
            x: (from.x + to.x) / 2,
            y: (from.y + to.y) / 2 - 7,
            class: "map-road-km",
            "text-anchor": "middle",
        });
        label.textContent = road.distance_km + " km";
        group.appendChild(line);
        group.appendChild(label);
        if (road.status === "FLOODED") {
            const wave = roadSvgElement("text", {
                x: (from.x + to.x) / 2,
                y: (from.y + to.y) / 2 + 5,
                class: "map-flood-symbol",
                "text-anchor": "middle",
            });
            wave.textContent = "~";
            group.appendChild(wave);
        }
        const title = roadSvgElement("title", {});
        title.textContent = road.distance_km + " km";
        group.appendChild(title);
        group.addEventListener("click", function () {
            selectRoad(road.road_id);
        });
        group.addEventListener("keydown", function (event) {
            if (event.key === "Enter" || event.key === " ") {
                event.preventDefault();
                selectRoad(road.road_id);
            }
        });
        svg.appendChild(group);
        roadElements.set(String(road.road_id), group);
    }
}


function selectNode(area) {
    if (nextNodeSelection === "from") {
        routeFromSelect.value = String(area.area_id);
        routeFromSelect.dispatchEvent(new Event("change", {bubbles: true}));
        nextNodeSelection = "to";
    } else {
        routeToSelect.value = String(area.area_id);
        routeToSelect.dispatchEvent(new Event("change", {bubbles: true}));
        nextNodeSelection = "from";
    }
    showMessage(
        roadMessage,
        "Selected " + area.name + " as "
            + (nextNodeSelection === "to" ? "From" : "To"),
        false
    );
}


function renderRoadNodes(svg, positions) {
    const campSummary = campSummaryByTehsil();
    nameById = new Map();
    for (const area of tehsilAreas) {
        nameById.set(String(area.area_id), area.name);
        const position = positions.get(String(area.area_id));
        if (!position) {
            continue;
        }
        const group = roadSvgElement("g", {
            class: "map-node " + provinceClass(position.province),
            tabindex: 0,
            role: "button",
            "aria-label": area.name + ", tehsil",
        });
        group.dataset.areaId = area.area_id;
        const summary = campSummary.get(String(area.area_id));
        const circle = roadSvgElement("circle", {
            cx: position.x,
            cy: position.y,
            r: 12,
            class: "map-node-circle",
        });
        group.appendChild(circle);
        if (summary) {
            let percent = 0;
            if (summary.capacity > 0) {
                percent = summary.occupancy / summary.capacity * 100;
            }
            const ring = roadSvgElement("circle", {
                cx: position.x,
                cy: position.y,
                r: 16,
                class: "map-camp-ring",
                "stroke-dasharray": percent + " 100",
                transform: "rotate(-90 " + position.x + " " + position.y + ")",
            });
            group.appendChild(ring);
            const house = roadSvgElement("path", {
                d: "M " + (position.x - 4) + " " + (position.y + 1)
                    + " L " + position.x + " " + (position.y - 3)
                    + " L " + (position.x + 4) + " " + (position.y + 1)
                    + " V " + (position.y + 5) + " H "
                    + (position.x - 4) + " Z",
                class: "map-camp-house",
            });
            group.appendChild(house);
        }
        const label = roadSvgElement("text", {
            x: position.x,
            y: position.y + 30,
            class: "map-node-label",
            "text-anchor": "middle",
        });
        label.textContent = area.name;
        group.appendChild(label);
        group.addEventListener("click", function () {
            selectNode(area);
        });
        group.addEventListener("keydown", function (event) {
            if (event.key === "Enter" || event.key === " ") {
                event.preventDefault();
                selectNode(area);
            }
        });
        svg.appendChild(group);
    }
}


function renderMap() {
    roadMap.textContent = "";
    const layout = makeDistrictPositions();
    nodePositions = layout.positions;
    makeMapBackground(roadMap);
    addDistrictLabels(roadMap, layout.districts, nodePositions);
    renderRoadLinks(roadMap);
    renderRoadNodes(roadMap, nodePositions);
    const tehsilLabel = tehsilAreas.length === 1 ? " tehsil, " : " tehsils, ";
    const roadLabel = roadRows.length === 1 ? " road" : " roads";
    document.getElementById("road-map-count").textContent =
        tehsilAreas.length + tehsilLabel + roadRows.length + roadLabel;
}


function findRoad(roadId) {
    for (const road of roadRows) {
        if (String(road.road_id) === String(roadId)) {
            return road;
        }
    }
    return null;
}


function selectRoad(roadId) {
    selectedRoadId = String(roadId);
    renderRoadDetail(findRoad(roadId));
    for (const element of roadElements.values()) {
        element.classList.toggle(
            "is-selected",
            element.dataset.roadId === selectedRoadId
        );
    }
}


function renderRoadDetail(road) {
    roadDetail.textContent = "";
    if (!road) {
        const empty = document.createElement("div");
        const title = document.createElement("h3");
        const copy = document.createElement("p");
        empty.className = "empty-state";
        title.textContent = "Select a road";
        copy.textContent = "Choose a road line on the map to inspect its status.";
        empty.appendChild(title);
        empty.appendChild(copy);
        roadDetail.appendChild(empty);
        return;
    }
    const eyebrow = document.createElement("p");
    const title = document.createElement("h3");
    const distance = document.createElement("p");
    const status = document.createElement("span");
    const button = document.createElement("button");
    eyebrow.className = "eyebrow";
    eyebrow.textContent = "Selected road";
    title.textContent = road.area_a_name + " to " + road.area_b_name;
    distance.textContent = road.distance_km + " km";
    status.className = "road-status " + (
        road.status === "OPEN" ? "status-open" : "status-flooded"
    );
    status.textContent = road.status;
    button.type = "button";
    button.className = road.status === "OPEN"
        ? "secondary-action road-detail-action"
        : "primary-action road-detail-action";
    button.textContent = road.status === "OPEN" ? "Block road" : "Open road";
    button.addEventListener("click", function () {
        changeRoadStatus(road, button);
    });
    roadDetail.appendChild(eyebrow);
    roadDetail.appendChild(title);
    roadDetail.appendChild(distance);
    roadDetail.appendChild(status);
    roadDetail.appendChild(button);
}


function appendRoutePath(container, path) {
    const pathRow = document.createElement("div");
    pathRow.className = "route-path-chips";
    for (let index = 0; index < path.length; index += 1) {
        const chip = document.createElement("span");
        chip.className = "route-path-chip";
        chip.textContent = (index + 1) + " " + path[index].name;
        pathRow.appendChild(chip);
    }
    container.appendChild(pathRow);
}


function fillRouteCard(card, titleText, route, badgeText) {
    card.textContent = "";
    card.hidden = false;
    const heading = document.createElement("div");
    const title = document.createElement("h4");
    const summary = document.createElement("p");
    title.textContent = titleText;
    heading.className = "route-result-heading";
    heading.appendChild(title);
    if (badgeText) {
        const badge = document.createElement("span");
        badge.className = "same-route-badge";
        badge.textContent = badgeText;
        heading.appendChild(badge);
    }
    summary.className = "route-result-summary";
    const roadLabel = route.roads === 1 ? " road" : " roads";
    summary.textContent = route.km + " km, " + route.roads + roadLabel;
    card.appendChild(heading);
    card.appendChild(summary);
    appendRoutePath(card, route.path);
}


function drawRouteLines(fewest, shortest, sameRoute) {
    const existing = roadMap.querySelectorAll(".map-route-line");
    for (const line of existing) {
        line.remove();
    }
    const reducedMotion = window.matchMedia(
        "(prefers-reduced-motion: reduce)"
    ).matches;
    const pathSets = [];
    if (sameRoute && fewest) {
        pathSets.push({path: fewest.path, kind: "same"});
    } else {
        if (shortest) {
            pathSets.push({path: shortest.path, kind: "shortest"});
        }
        if (fewest) {
            pathSets.push({path: fewest.path, kind: "fewest"});
        }
    }
    for (const route of pathSets) {
        let index = 1;
        while (index < route.path.length) {
            const from = nodePositions.get(String(route.path[index - 1].area_id));
            const to = nodePositions.get(String(route.path[index].area_id));
            if (from && to) {
                const line = roadSvgElement("path", {
                    d: "M " + from.x + " " + from.y + " L " + to.x + " " + to.y,
                    class: "map-route-line route-" + route.kind,
                    "stroke-dasharray": "1",
                    "stroke-dashoffset": reducedMotion ? "0" : "1",
                });
                roadMap.appendChild(line);
                if (!reducedMotion && window.gsap) {
                    window.gsap.to(line, {
                        strokeDashoffset: 0,
                        duration: 0.7,
                        ease: "power1.out",
                    });
                }
            }
            index += 1;
        }
    }
}


async function findSafeRoute(fromId, toId) {
    const response = await fetch(
        "/api/routes/safe?from=" + encodeURIComponent(fromId)
        + "&to=" + encodeURIComponent(toId)
    );
    const data = await response.json();
    if (!response.ok) {
        throw new Error(data.error || "Could not find a safe route");
    }
    routeResults.hidden = false;
    if (!data.fewest_roads.found) {
        document.getElementById("fewest-route-card").hidden = true;
        document.getElementById("shortest-route-card").hidden = true;
        showMessage(routeMessage, data.fewest_roads.message, true);
        drawRouteLines(null, null, false);
        return;
    }
    showMessage(routeMessage, "", false);
    fillRouteCard(
        document.getElementById("fewest-route-card"),
        "Fewest roads",
        data.fewest_roads,
        data.same_route ? "Same route" : ""
    );
    fillRouteCard(
        document.getElementById("shortest-route-card"),
        "Shortest distance",
        data.shortest_distance,
        ""
    );
    drawRouteLines(
        data.fewest_roads,
        data.shortest_distance,
        data.same_route
    );
}


async function findNearestCamp(fromId, people) {
    const response = await fetch(
        "/api/routes/nearest-camp?from=" + encodeURIComponent(fromId)
        + "&people=" + encodeURIComponent(people)
    );
    const data = await response.json();
    if (!response.ok) {
        throw new Error(data.error || "Could not find a camp route");
    }
    routeResults.hidden = false;
    const shortestCard = document.getElementById("shortest-route-card");
    shortestCard.hidden = true;
    const card = document.getElementById("fewest-route-card");
    if (!data.found) {
        card.hidden = true;
        showMessage(routeMessage, data.message, true);
        drawRouteLines(null, null, false);
        return;
    }
    card.textContent = "";
    card.hidden = false;
    const title = document.createElement("h4");
    const summary = document.createElement("p");
    const camp = document.createElement("p");
    title.textContent = "Nearest camp with room";
    const roadLabel = data.roads === 1 ? " road" : " roads";
    summary.textContent = data.km + " km, " + data.roads + roadLabel;
    camp.textContent = data.camp.name + " has " + data.camp.free_space
        + " free places";
    card.appendChild(title);
    card.appendChild(camp);
    card.appendChild(summary);
    appendRoutePath(card, data.path);
    showMessage(routeMessage, data.message, false);
    drawRouteLines(data, data, true);
}


function setRouteMode(mode) {
    routeMode = mode;
    const placeMode = mode === "place";
    document.getElementById("route-mode-place").classList.toggle(
        "is-selected",
        placeMode
    );
    document.getElementById("route-mode-place").setAttribute(
        "aria-pressed",
        String(placeMode)
    );
    document.getElementById("route-mode-camp").classList.toggle(
        "is-selected",
        !placeMode
    );
    document.getElementById("route-mode-camp").setAttribute(
        "aria-pressed",
        String(!placeMode)
    );
    document.getElementById("route-to-field").hidden = !placeMode;
    document.getElementById("route-people-field").hidden = placeMode;
    routeToSelect.required = placeMode;
    document.getElementById("route-people").required = !placeMode;
}


function renderRoadRows() {
    roadList.textContent = "";
    document.getElementById("roads-count").textContent =
        roadRows.length + " roads";
    if (roadRows.length === 0) {
        const empty = document.createElement("p");
        empty.className = "empty-state";
        empty.textContent = "No roads have been added.";
        roadList.appendChild(empty);
        return;
    }
    for (const road of roadRows) {
        const row = document.createElement("article");
        const place = document.createElement("div");
        const title = document.createElement("strong");
        const distance = document.createElement("span");
        const status = document.createElement("span");
        const button = document.createElement("button");
        row.className = "road-list-row";
        place.className = "road-list-place";
        title.textContent = road.area_a_name + " to " + road.area_b_name;
        distance.textContent = road.distance_km + " km";
        status.className = "road-status " + (
            road.status === "OPEN" ? "status-open" : "status-flooded"
        );
        status.textContent = road.status;
        button.type = "button";
        button.className = "road-toggle-button";
        button.textContent = road.status === "OPEN" ? "Block" : "Open";
        button.dataset.status = road.status;
        button.setAttribute(
            "aria-pressed",
            String(road.status === "FLOODED")
        );
        button.setAttribute(
            "aria-label",
            (road.status === "OPEN" ? "Block " : "Open ")
                + road.area_a_name + " to " + road.area_b_name
        );
        button.addEventListener("click", function () {
            changeRoadStatus(road, button);
        });
        place.appendChild(title);
        place.appendChild(distance);
        row.appendChild(place);
        row.appendChild(status);
        row.appendChild(button);
        roadList.appendChild(row);
    }
}


function renderCutoffAreas(areas) {
    cutoffAreas.textContent = "";
    document.getElementById("cutoff-count").textContent =
        areas.length + (areas.length === 1 ? " area" : " areas");
    updateMetric(
        document.getElementById("overview-cutoff-areas"),
        areas.length
    );
    if (areas.length === 0) {
        const empty = document.createElement("p");
        empty.className = "cutoff-empty";
        empty.textContent = "Every area can still reach a camp with room";
        cutoffAreas.appendChild(empty);
        return;
    }
    for (const area of areas) {
        const chip = document.createElement("span");
        const icon = makeIcon("triangle-alert");
        const label = document.createElement("span");
        chip.className = "cutoff-chip";
        chip.title = area.path;
        label.textContent = area.name;
        chip.appendChild(icon);
        chip.appendChild(label);
        cutoffAreas.appendChild(chip);
    }
}


async function refreshRoadData() {
    try {
        const responses = await Promise.all([
            fetch("/api/roads"),
            fetch("/api/roads/cut-off"),
            fetch("/api/areas?level=TEHSIL"),
            fetch("/api/areas?level=UNION_COUNCIL"),
            fetch("/api/areas/tree"),
            fetch("/api/camps"),
        ]);
        const data = await Promise.all(responses.map(function (response) {
            return response.json();
        }));
        for (const response of responses) {
            if (!response.ok) {
                throw new Error("Could not load road network");
            }
        }
        roadRows = data[0];
        const cutoff = data[1];
        tehsilAreas = data[2];
        const councilAreas = data[3];
        routeAreas = tehsilAreas.concat(councilAreas);
        areaTree = new Map();
        if (data[4]) {
            areaTreeById(data[4], areaTree, null);
        }
        camps = data[5];
        appendSelectChoices(routeFromSelect, routeAreas);
        appendSelectChoices(routeToSelect, routeAreas, 1);
        appendSelectChoices(
            document.getElementById("new-road-from"),
            tehsilAreas
        );
        appendSelectChoices(
            document.getElementById("new-road-to"),
            tehsilAreas,
            1
        );
        renderRoadRows();
        renderCutoffAreas(cutoff.areas);
        let floodedCount = 0;
        for (const road of roadRows) {
            if (road.status === "FLOODED") {
                floodedCount += 1;
            }
        }
        updateMetric(
            document.getElementById("overview-flooded-roads"),
            floodedCount
        );
        renderMap();
        const selectedRoad = findRoad(selectedRoadId);
        if (selectedRoad) {
            renderRoadDetail(selectedRoad);
        } else {
            renderRoadDetail(null);
        }
        routeResults.hidden = true;
        showMessage(routeMessage, "", false);
        showMessage(roadMessage, "", false);
    } catch (error) {
        showMessage(roadMessage, error.message || "Could not load roads", true);
    }
}


async function refreshRoadOverview() {
    const response = await fetch("/api/roads");
    const roads = await response.json();
    if (!response.ok) {
        throw new Error(roads.error || "Could not refresh road counts");
    }
    let flooded = 0;
    for (const road of roads) {
        if (road.status === "FLOODED") {
            flooded += 1;
        }
    }
    updateMetric(document.getElementById("overview-flooded-roads"), flooded);
}


async function changeRoadStatus(road, button) {
    button.disabled = true;
    try {
        const path = road.status === "OPEN" ? "block" : "open";
        const response = await fetch(
            "/api/roads/" + road.road_id + "/" + path,
            {method: "POST"}
        );
        const data = await response.json();
        if (!response.ok) {
            showMessage(roadMessage, data.error, true);
            return;
        }
        showMessage(
            roadMessage,
            road.status === "OPEN" ? "Road blocked" : "Road opened",
            false
        );
        await refreshRoadData();
        await refreshRoadOverview();
        if (typeof loadUndoHistory === "function") {
            await loadUndoHistory();
        }
        if (typeof loadAuditEntries === "function") {
            await loadAuditEntries();
        }
        refreshOverview();
    } catch (error) {
        showMessage(roadMessage, "Could not change road status", true);
    } finally {
        button.disabled = false;
    }
}


document.getElementById("route-mode-place").addEventListener(
    "click",
    function () {
        setRouteMode("place");
    }
);
document.getElementById("route-mode-camp").addEventListener(
    "click",
    function () {
        setRouteMode("camp");
    }
);

routeForm.addEventListener("submit", async function (event) {
    event.preventDefault();
    const button = document.getElementById("find-route-button");
    button.disabled = true;
    button.setAttribute("aria-busy", "true");
    try {
        if (routeMode === "place") {
            await findSafeRoute(routeFromSelect.value, routeToSelect.value);
        } else {
            await findNearestCamp(
                routeFromSelect.value,
                document.getElementById("route-people").value
            );
        }
        if (typeof loadAuditEntries === "function") {
            await loadAuditEntries();
        }
    } catch (error) {
        showMessage(routeMessage, error.message || "Could not find route", true);
    } finally {
        button.disabled = false;
        button.removeAttribute("aria-busy");
    }
});


document.getElementById("add-road-form").addEventListener(
    "submit",
    async function (event) {
        event.preventDefault();
        const form = event.currentTarget;
        const payload = {
            from_area_id: Number(document.getElementById("new-road-from").value),
            to_area_id: Number(document.getElementById("new-road-to").value),
            distance_km: Number(
                document.getElementById("new-road-distance").value
            ),
        };
        try {
            const response = await fetch("/api/roads", {
                method: "POST",
                headers: {"Content-Type": "application/json"},
                body: JSON.stringify(payload),
            });
            const data = await response.json();
            if (!response.ok) {
                showMessage(roadMessage, data.error, true);
                return;
            }
            showMessage(roadMessage, "Road added", false);
            document.getElementById("new-road-distance").value = "1";
            await refreshRoadData();
            await refreshRoadOverview();
            if (typeof loadUndoHistory === "function") {
                await loadUndoHistory();
            }
            if (typeof loadAuditEntries === "function") {
                await loadAuditEntries();
            }
            refreshOverview();
        } catch (error) {
            showMessage(roadMessage, "Could not add road", true);
        }
    }
);


refreshRoadData();
