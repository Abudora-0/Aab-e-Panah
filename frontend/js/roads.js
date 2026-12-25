const roadList = document.getElementById("road-list");
const roadDetail = document.getElementById("road-detail");
const routeForm = document.getElementById("route-form");
const routeFromSelect = document.getElementById("route-from");
const routeToSelect = document.getElementById("route-to");
const roadMessage = document.getElementById("road-message");
const routeMessage = document.getElementById("route-result-message");
const routeResults = document.getElementById("route-results");
const cutoffAreas = document.getElementById("cutoff-areas");
const roadFilter = document.getElementById("road-filter");
const roadMap = new FloodMap(document.getElementById("road-map"), {
    legend: document.getElementById("road-map-legend"),
    showsRoads: true,
    onArea: function (node) {
        if (node.level === "DISTRICT") {
            roadMap.focusArea(node.area_id);
        } else {
            selectNode(node);
        }
    },
    onRoad: function (road) {
        selectRoad(road.road_id, false);
    },
});
let roadRows = [];
let tehsilAreas = [];
let routeAreas = [];
let selectedRoadId = null;
let routeMode = "place";
let nextNodeSelection = "from";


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


function findRoad(roadId) {
    for (const road of roadRows) {
        if (String(road.road_id) === String(roadId)) {
            return road;
        }
    }
    return null;
}


function selectRoad(roadId, moveMap) {
    selectedRoadId = String(roadId);
    renderRoadDetail(findRoad(roadId));
    roadMap.selectRoad(roadId, moveMap);
}


function renderRoadDetail(road) {
    roadDetail.textContent = "";
    if (!road) {
        const empty = document.createElement("div");
        const title = document.createElement("h3");
        const copy = document.createElement("p");
        empty.className = "empty-state";
        title.textContent = "Select a road";
        copy.textContent = "Choose a road on the map or in the list below.";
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
    status.textContent = road.status === "OPEN" ? "OPEN" : "BLOCKED";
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
    const routes = [];
    if (sameRoute && fewest) {
        routes.push({path: fewest.path, kind: "same"});
    } else {
        if (shortest) {
            routes.push({path: shortest.path, kind: "shortest"});
        }
        if (fewest) {
            routes.push({path: fewest.path, kind: "fewest"});
        }
    }
    roadMap.setRoutes(routes);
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
    const searchText = roadFilter.value.trim().toLowerCase();
    const shownRoads = roadRows.filter(function (road) {
        return (road.area_a_name + " " + road.area_b_name).toLowerCase()
            .includes(searchText);
    });
    // Blocked roads come first, because they need attention.
    shownRoads.sort(function (first, second) {
        return (second.status === "FLOODED") - (first.status === "FLOODED");
    });
    for (const road of shownRoads) {
        const row = document.createElement("article");
        const place = document.createElement("button");
        const title = document.createElement("strong");
        const distance = document.createElement("span");
        const status = document.createElement("span");
        const button = document.createElement("button");
        row.className = "road-list-row";
        place.type = "button";
        place.className = "road-list-place";
        place.title = "Show on the map";
        place.addEventListener("click", function () {
            selectRoad(road.road_id, true);
        });
        title.textContent = road.area_a_name + " to " + road.area_b_name;
        distance.textContent = road.distance_km + " km";
        status.className = "road-status " + (
            road.status === "OPEN" ? "status-open" : "status-flooded"
        );
        status.textContent = road.status === "OPEN" ? "OPEN" : "BLOCKED";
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
        await roadMap.setTree(data[4]);
        roadMap.setRoads(roadRows);
        roadMap.setCamps(data[5]);
        roadMap.setRoutes([]);
        document.getElementById("road-map-count").textContent =
            tehsilAreas.length + " tehsils, " + roadRows.length + " roads";
        const selectedRoad = findRoad(selectedRoadId);
        if (selectedRoad) {
            selectRoad(selectedRoadId, false);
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


roadFilter.addEventListener("input", renderRoadRows);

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
