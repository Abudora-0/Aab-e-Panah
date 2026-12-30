const reportForm = document.getElementById("report-form");
const reportArea = document.getElementById("report-area");
const reportRoad = document.getElementById("report-road");
const reportMessage = document.getElementById("report-message");
const helpFrom = document.getElementById("help-from");
const helpMessage = document.getElementById("help-message");
const helpResult = document.getElementById("help-result");
const trackMessage = document.getElementById("track-message");
const locationButton = document.getElementById("share-location");
const publicMap = new FloodMap(document.getElementById("public-map"), {
    legend: document.getElementById("public-map-legend"),
    showsRoads: true,
    onArea: function (node) {
        publicMap.focusArea(node.area_id);
        if (node.level !== "DISTRICT") {
            helpFrom.value = String(node.area_id);
            helpFrom.dispatchEvent(new Event("change", {bubbles: true}));
        }
    },
});
const reportStatusText = {
    PENDING: "Received. An operator is going to check it.",
    VERIFIED: "Confirmed. It is now part of the live picture.",
    HELP_SENT: "Help has been sent.",
    REJECTED: "An operator could not confirm this report.",
    RESOLVED: "Closed. The situation is over.",
};
const notListedArea = "not-listed";
const savedCodesKey = "aab-report-codes";
const refreshTime = 60000;
let places = [];
let sharedLocation = null;


async function getJson(url, options) {
    const response = await fetch(url, options);
    const data = await response.json();
    if (!response.ok) {
        throw new Error(data.error || "Could not load the latest information");
    }
    return data;
}


function addText(container, tagName, text, className) {
    const element = document.createElement(tagName);
    element.textContent = text;
    if (className) {
        element.className = className;
    }
    container.appendChild(element);
    return element;
}


function fillList(listId, items, emptyText) {
    const list = document.getElementById(listId);
    list.textContent = "";
    if (items.length === 0) {
        addText(list, "li", emptyText, "situation-empty");
        return;
    }
    for (const item of items) {
        const row = document.createElement("li");
        row.className = item.className;
        row.appendChild(makeIcon(item.icon));
        const copy = document.createElement("span");
        addText(copy, "strong", item.title);
        addText(copy, "span", item.detail);
        row.appendChild(copy);
        list.appendChild(row);
    }
}


function floodedPlaces(tree) {
    const found = [];
    const waiting = tree ? [tree] : [];
    while (waiting.length > 0) {
        const node = waiting.pop();
        const isPlace = node.level === "TEHSIL"
            || node.level === "UNION_COUNCIL";
        if (isPlace && node.status !== "CLEAR") {
            found.push(node);
        }
        waiting.push(...node.children);
    }
    found.sort(function (first, second) {
        return first.status.localeCompare(second.status);
    });
    return found;
}


function showSituation(tree, roads, camps) {
    const flooded = floodedPlaces(tree);
    const blocked = roads.filter((road) => road.status === "FLOODED");
    const open = camps.filter((camp) => camp.free_space > 0 && !camp.flooded);
    open.sort((first, second) => second.free_space - first.free_space);
    let freePlaces = 0;
    for (const camp of open) {
        freePlaces += camp.free_space;
    }
    updateMetric(
        document.getElementById("count-flooded"),
        flooded.filter((node) => node.status === "FLOODED").length
    );
    updateMetric(document.getElementById("count-blocked"), blocked.length);
    updateMetric(document.getElementById("count-free"), freePlaces);

    fillList("flooded-list", flooded.map((node) => ({
        className: node.status === "FLOODED" ? "is-danger" : "is-warning",
        icon: "waves",
        title: node.name,
        detail: floodStatusText[node.status] + ", " + node.parent.name,
    })), "No area is reported as flooded right now.");
    fillList("blocked-list", blocked.map((road) => ({
        className: "is-danger",
        icon: "ban",
        title: road.area_a_name + " to " + road.area_b_name,
        detail: "Do not use this road",
    })), "Every road we watch is open.");
    fillList("camp-room-list", open.map((camp) => ({
        className: campLevel(camp) === "room" ? "is-safe" : "is-warning",
        icon: "house",
        title: camp.name,
        detail: camp.free_space.toLocaleString() + " free places, "
            + (camp.area_name || camp.district),
    })), "No camp has free places right now.");
}


async function refreshPublicPage() {
    const message = document.getElementById("situation-message");
    try {
        const [tree, roads, camps, tehsils, councils] = await Promise.all([
            getJson("/api/areas/tree"),
            getJson("/api/roads"),
            getJson("/api/camps"),
            getJson("/api/areas?level=TEHSIL"),
            getJson("/api/areas?level=UNION_COUNCIL"),
        ]);
        const hadPlaces = places.length > 0;
        places = tehsils.concat(councils);
        await publicMap.setTree(tree);
        publicMap.setRoads(roads);
        publicMap.setCamps(camps);
        showSituation(tree, roads, camps);
        if (!hadPlaces) {
            fillChoices(helpFrom, places, "Choose your area");
            fillChoices(reportArea, places, "Choose your area");
            const notListed = document.createElement("option");
            notListed.value = notListedArea;
            notListed.textContent = "My area is not in this list";
            reportArea.insertBefore(notListed, reportArea.options[1]);
            fillRoadChoices(roads);
        }
        showMessage(message, "", false);
        document.getElementById("situation-time").textContent = "Updated "
            + new Date().toLocaleTimeString([], {
                hour: "2-digit",
                minute: "2-digit",
            });
    } catch (error) {
        showMessage(message, "Could not get the latest information. Check your signal.", true);
    }
}


// Nothing is chosen at first, so nobody reports the wrong place by accident.
function fillChoices(selectElement, choices, emptyText) {
    appendSelectChoices(selectElement, choices);
    const empty = document.createElement("option");
    empty.value = "";
    empty.textContent = emptyText;
    selectElement.insertBefore(empty, selectElement.firstChild);
    selectElement.value = "";
}


function fillRoadChoices(roads) {
    const choices = roads.map(function (road) {
        return {
            area_id: road.road_id,
            path: road.area_a_name + " to " + road.area_b_name,
        };
    });
    choices.sort((first, second) => first.path.localeCompare(second.path));
    fillChoices(reportRoad, choices, "Choose the road");
}


function askLocation() {
    return new Promise(function (resolve, reject) {
        if (!navigator.geolocation) {
            reject(new Error("This phone cannot share its location."));
            return;
        }
        navigator.geolocation.getCurrentPosition(
            (position) => resolve(position.coords),
            () => reject(new Error("Location was not shared. Choose your area instead.")),
            {timeout: 12000, maximumAge: 60000}
        );
    });
}


function nearestPlace(coords) {
    const here = L.latLng(coords.latitude, coords.longitude);
    let nearest = null;
    for (const node of publicMap.areas.values()) {
        const isPlace = node.level === "TEHSIL"
            || node.level === "UNION_COUNCIL";
        if (!isPlace || node.lat === null) {
            continue;
        }
        const distance = here.distanceTo([node.lat, node.lng]) / 1000;
        if (!nearest || distance < nearest.distance) {
            nearest = {node: node, distance: distance};
        }
    }
    return nearest;
}


document.getElementById("use-location").addEventListener("click", async function () {
    try {
        const nearest = nearestPlace(await askLocation());
        if (!nearest || nearest.distance > 100) {
            throw new Error("You are far from every area we watch.");
        }
        helpFrom.value = String(nearest.node.area_id);
        helpFrom.dispatchEvent(new Event("change", {bubbles: true}));
        showMessage(helpMessage, "Nearest area: " + nearest.node.name, false);
    } catch (error) {
        showMessage(helpMessage, error.message, true);
    }
});


document.getElementById("help-form").addEventListener("submit", async function (event) {
    event.preventDefault();
    helpResult.hidden = true;
    if (!helpFrom.value) {
        showMessage(helpMessage, "Choose your area first.", true);
        return;
    }
    try {
        const route = await getJson(
            "/api/routes/nearest-camp?from=" + encodeURIComponent(helpFrom.value)
            + "&people=" + encodeURIComponent(
                document.getElementById("help-people").value
            )
        );
        if (!route.found) {
            publicMap.setRoutes([]);
            showMessage(
                helpMessage,
                "We found no open road to a camp with room. Move to high ground and call 1122.",
                true
            );
            return;
        }
        showMessage(helpMessage, "", false);
        helpResult.textContent = "";
        helpResult.hidden = false;
        addText(helpResult, "h3", route.camp.name);
        addText(
            helpResult,
            "p",
            (route.roads === 0
                ? "This camp is in your area."
                : route.km + " km by open roads.")
                + " " + route.camp.free_space.toLocaleString() + " free places.",
            "help-summary"
        );
        if (route.roads > 0) {
            appendRoutePath(helpResult, route.path);
        }
        publicMap.setRoutes([{path: route.path, kind: "safe"}]);
        if (window.innerWidth <= 850) {
            helpResult.scrollIntoView({block: "center"});
        }
    } catch (error) {
        showMessage(helpMessage, error.message, true);
    }
});


function updateReportFields() {
    const kind = reportForm.elements.kind.value;
    const isRoad = kind === "ROAD_BLOCKED";
    document.getElementById("report-road-field").hidden = !isRoad;
    document.getElementById("report-area-field").hidden = isRoad;
    document.getElementById("report-people-field").hidden = kind !== "NEED_HELP";
    const placeNote = document.getElementById("report-place");
    placeNote.required = !isRoad
        && reportArea.value === notListedArea;
    document.querySelector('label[for="report-place"]').textContent =
        placeNote.required
            ? "Name of the place"
            : "Street, village or landmark (optional)";
}


reportForm.addEventListener("change", updateReportFields);


locationButton.addEventListener("click", async function () {
    const label = locationButton.querySelector("span");
    if (sharedLocation) {
        sharedLocation = null;
        locationButton.setAttribute("aria-pressed", "false");
        label.textContent = "Add my location";
        return;
    }
    try {
        const coords = await askLocation();
        sharedLocation = {lat: coords.latitude, lng: coords.longitude};
        locationButton.setAttribute("aria-pressed", "true");
        label.textContent = "Location added";
    } catch (error) {
        showMessage(reportMessage, error.message, true);
    }
});


function savedCodes() {
    try {
        return JSON.parse(localStorage.getItem(savedCodesKey)) || [];
    } catch (error) {
        return [];
    }
}


function saveCode(code) {
    const codes = savedCodes().filter((saved) => saved !== code);
    codes.unshift(code);
    try {
        localStorage.setItem(savedCodesKey, JSON.stringify(codes.slice(0, 5)));
    } catch (error) {
        // The code is still on the screen, so the person can write it down.
    }
}


async function trackReport(code) {
    const result = document.getElementById("track-result");
    result.hidden = true;
    try {
        const report = await getJson(
            "/api/reports/track/" + encodeURIComponent(code)
        );
        showMessage(trackMessage, "", false);
        result.textContent = "";
        result.className = "track-result track-" + report.status.toLowerCase();
        addText(result, "strong", code.toUpperCase());
        addText(result, "span", reportStatusText[report.status]);
        result.hidden = false;
    } catch (error) {
        showMessage(trackMessage, error.message, true);
    }
}


function showSavedCodes() {
    const container = document.getElementById("saved-codes");
    container.textContent = "";
    for (const code of savedCodes()) {
        const button = addText(container, "button", code, "quiet-action");
        button.type = "button";
        button.addEventListener("click", () => trackReport(code));
    }
}


reportForm.addEventListener("submit", async function (event) {
    event.preventDefault();
    const fields = reportForm.elements;
    const kind = fields.kind.value;
    const isRoad = kind === "ROAD_BLOCKED";
    const people = Number(document.getElementById("report-people").value);
    if (isRoad ? !reportRoad.value : !reportArea.value) {
        showMessage(
            reportMessage,
            isRoad ? "Choose the blocked road." : "Choose your area.",
            true
        );
        return;
    }
    const report = {
        kind: kind,
        severity: Number(fields.severity.value),
        details: document.getElementById("report-details").value,
        place_note: document.getElementById("report-place").value,
        phone: document.getElementById("report-phone").value,
        area_id: isRoad || reportArea.value === notListedArea
            ? null
            : Number(reportArea.value),
        road_id: isRoad ? Number(reportRoad.value) : null,
        people: kind === "NEED_HELP" && people > 0 ? people : null,
    };
    if (sharedLocation) {
        report.lat = sharedLocation.lat;
        report.lng = sharedLocation.lng;
    }
    try {
        const data = await getJson("/api/reports", {
            method: "POST",
            headers: {"Content-Type": "application/json"},
            body: JSON.stringify(report),
        });
        saveCode(data.tracking_code);
        showSavedCodes();
        document.getElementById("report-code").textContent = data.tracking_code;
        document.getElementById("report-done").hidden = false;
        reportForm.hidden = true;
        document.getElementById("report-done").focus();
        showMessage(reportMessage, "", false);
    } catch (error) {
        // The form keeps its text, so nothing has to be typed again.
        const text = error instanceof TypeError
            ? "Not sent. Check your signal and press Send again."
            : error.message;
        showMessage(reportMessage, text, true);
    }
});


document.getElementById("report-again").addEventListener("click", function () {
    document.getElementById("report-done").hidden = true;
    document.getElementById("report-details").value = "";
    reportForm.hidden = false;
});


document.getElementById("track-form").addEventListener("submit", function (event) {
    event.preventDefault();
    trackReport(document.getElementById("track-code").value.trim());
});


connectMapSwitch(
    publicMap,
    document.getElementById("public-map-now"),
    document.getElementById("public-map-history")
);
updateReportFields();
showSavedCodes();
refreshPublicPage();
window.setInterval(function () {
    if (!document.hidden) {
        refreshPublicPage();
    }
}, refreshTime);
