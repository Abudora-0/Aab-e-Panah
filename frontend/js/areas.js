const areaTreeElement = document.getElementById("area-tree");
const areaMessage = document.getElementById("area-message");
const areaForm = document.getElementById("area-form");
const areaParentSelect = document.getElementById("area-parent");
const areaLevelInput = document.getElementById("area-level");
const areaNameInput = document.getElementById("new-area-name");
const areaReportEmpty = document.getElementById("area-report-empty");
const areaReportContent = document.getElementById("area-report-content");
const areaBreadcrumbs = document.getElementById("area-breadcrumbs");
const areaReportTitle = document.getElementById("area-report-title");
const areaReportLevel = document.getElementById("area-report-level");
const areaReportPercent = document.getElementById("area-report-percent");
const areaOccupancyTank = document.getElementById("area-occupancy-tank");
const areaOccupancyFill = document.getElementById("area-occupancy-fill");
const areaOccupancyCopy = document.getElementById("area-occupancy-copy");
const areaReportChildren = document.getElementById("area-report-children");
const areaReportCampsList = document.getElementById("area-report-camps-list");
const areaCampSelect = document.getElementById("camp-area");
const requestAreaSelect = document.getElementById("request-area");

const areaLevels = [
    "COUNTRY",
    "PROVINCE",
    "DISTRICT",
    "TEHSIL",
    "UNION_COUNCIL",
];
const areaLevelIcons = {
    COUNTRY: "globe",
    PROVINCE: "map",
    DISTRICT: "map-pin",
    TEHSIL: "building-2",
    UNION_COUNCIL: "house",
};
const areaTreeItems = new Map();
const areaTreeNodes = new Map();
const areaReports = new Map();
const areaMap = new FloodMap(document.getElementById("area-map"), {
    legend: document.getElementById("area-map-legend"),
    onArea: async function (node) {
        await selectAreaNode(await expandAreaAncestors(node.area_id));
    },
});
const pickPointButton = document.getElementById("pick-area-point");
let newAreaPoint = null;
let selectedAreaId = null;
let areaTreeData = null;


function areaIdKey(areaId) {
    return String(areaId);
}


function areaChildLevel(parentLevel) {
    const parentIndex = areaLevels.indexOf(parentLevel);
    if (parentIndex < 0 || parentIndex >= areaLevels.length - 1) {
        return "";
    }
    return areaLevels[parentIndex + 1];
}


function areaStatusText(node) {
    if (node.status === "CLEAR") {
        return "Clear";
    }
    if (node.status === "WATCH") {
        return "Watch";
    }
    if (node.children.length > 0) {
        return node.flooded_count + " flooded";
    }
    return "Flooded";
}


function createAreaTreeItem(node, parentId, rootNode) {
    const item = document.createElement("div");
    const row = document.createElement("div");
    const toggle = document.createElement("button");
    const select = document.createElement("button");
    const icon = makeIcon(areaLevelIcons[node.level] || "map-pin");
    const name = document.createElement("span");
    const status = document.createElement("span");
    const hasChildren = node.children.length > 0;
    item.setAttribute("role", "treeitem");
    item.setAttribute("aria-selected", "false");
    item.tabIndex = rootNode ? 0 : -1;
    item.className = "area-tree-item status-" + node.status.toLowerCase();
    item.dataset.areaId = areaIdKey(node.area_id);
    item.dataset.level = node.level;
    row.className = "area-tree-row";
    toggle.type = "button";
    toggle.className = "area-tree-toggle";
    toggle.tabIndex = -1;
    toggle.disabled = !hasChildren;
    toggle.setAttribute(
        "aria-label",
        (hasChildren ? "Expand " : "No children for ") + node.name
    );
    toggle.appendChild(makeIcon(hasChildren ? "chevron-right" : "minus"));
    select.type = "button";
    select.className = "area-tree-select";
    select.tabIndex = -1;
    icon.classList.add("area-tree-level-icon");
    name.className = "area-tree-name";
    name.textContent = node.name;
    status.className = "area-tree-status";
    status.textContent = areaStatusText(node);
    select.appendChild(icon);
    select.appendChild(name);
    select.appendChild(status);
    row.appendChild(toggle);
    row.appendChild(select);
    item.appendChild(row);
    areaTreeItems.set(areaIdKey(node.area_id), item);
    areaTreeNodes.set(areaIdKey(node.area_id), {
        node: node,
        parentId: parentId,
    });
    if (hasChildren) {
        item.setAttribute("aria-expanded", "false");
        const group = document.createElement("div");
        group.className = "area-tree-group";
        group.setAttribute("role", "group");
        group.hidden = true;
        for (const child of node.children) {
            group.appendChild(
                createAreaTreeItem(child, node.area_id, false)
            );
        }
        item.appendChild(group);
    }
    return item;
}


function renderAreaTree(tree) {
    areaTreeData = tree;
    areaTreeItems.clear();
    areaTreeNodes.clear();
    areaTreeElement.textContent = "";
    areaTreeElement.tabIndex = -1;
    if (!tree) {
        const empty = document.createElement("p");
        empty.className = "area-tree-loading";
        empty.textContent = "No areas are available yet.";
        areaTreeElement.appendChild(empty);
        return;
    }
    areaTreeElement.appendChild(createAreaTreeItem(tree, null, true));
}


function getAreaGroup(item) {
    for (const child of item.children) {
        if (child.getAttribute("role") === "group") {
            return child;
        }
    }
    return null;
}


function isAreaExpanded(item) {
    return item.getAttribute("aria-expanded") === "true";
}


function animateAreaGroup(group, expand, animate) {
    const canAnimate = animate && window.gsap
        && !window.matchMedia("(prefers-reduced-motion: reduce)").matches;
    if (expand) {
        group.hidden = false;
        if (!canAnimate) {
            group.style.height = "";
            return;
        }
        group.style.height = "0px";
        window.gsap.to(group, {
            height: "auto",
            duration: 0.28,
            ease: "power2.out",
            onComplete: function () {
                group.style.height = "";
            },
        });
        return;
    }
    if (!canAnimate) {
        group.hidden = true;
        group.style.height = "";
        return;
    }
    group.style.height = group.scrollHeight + "px";
    window.gsap.to(group, {
        height: 0,
        duration: 0.22,
        ease: "power2.in",
        onComplete: function () {
            group.hidden = true;
            group.style.height = "";
        },
    });
}


function toggleAreaNode(item, expand, animate) {
    const group = getAreaGroup(item);
    if (!group || isAreaExpanded(item) === expand) {
        return false;
    }
    item.setAttribute("aria-expanded", String(expand));
    const toggle = item.querySelector(".area-tree-toggle");
    toggle.textContent = "";
    toggle.appendChild(makeIcon(expand ? "chevron-down" : "chevron-right"));
    toggle.setAttribute(
        "aria-label",
        (expand ? "Collapse " : "Expand ") + areaTreeNodes.get(
            item.dataset.areaId
        ).node.name
    );
    animateAreaGroup(group, expand, animate);
    return true;
}


async function loadAreaReport(areaId) {
    const key = areaIdKey(areaId);
    let report = areaReports.get(key);
    try {
        if (!report) {
            const response = await fetch("/api/areas/" + key + "/report");
            report = await response.json();
            if (!response.ok) {
                throw new Error(report.error || "Could not load area report");
            }
            areaReports.set(key, report);
        }
        if (areaIdKey(selectedAreaId) === key) {
            renderAreaReport(report);
        }
        return report;
    } catch (error) {
        showMessage(areaMessage, error.message || "Could not load area report", true);
        return null;
    }
}


function appendAreaMetric(elementId, value) {
    updateMetric(document.getElementById(elementId), Number(value));
}


function renderAreaReport(report) {
    areaReportEmpty.hidden = true;
    areaReportContent.hidden = false;
    areaBreadcrumbs.textContent = "";
    for (const part of report.path) {
        const chip = document.createElement("span");
        chip.className = "area-breadcrumb-chip";
        chip.textContent = part.name;
        areaBreadcrumbs.appendChild(chip);
    }
    areaReportLevel.textContent = report.level;
    areaReportTitle.textContent = report.name;
    const node = areaTreeNodes.get(areaIdKey(report.area_id)).node;
    const flood = document.getElementById("area-report-flood");
    flood.className = "area-report-flood status-" + node.status.toLowerCase();
    flood.textContent = floodStatusText[node.status] + ". "
        + historyText(node.exposed_people, node.exposed_percent) + ".";
    const totals = report.totals;
    areaReportPercent.textContent = totals.occupancy_percent + "%";
    appendAreaMetric("area-report-camps", totals.camp_count);
    appendAreaMetric("area-report-sheltered", totals.current_occupancy);
    appendAreaMetric("area-report-free", totals.free_space);
    appendAreaMetric("area-report-requests", totals.waiting_requests);
    areaOccupancyFill.style.setProperty(
        "--area-fill",
        Math.max(0, Math.min(100, totals.occupancy_percent)) + "%"
    );
    areaOccupancyTank.setAttribute(
        "aria-label",
        totals.occupancy_percent + " percent occupancy"
    );
    areaOccupancyCopy.textContent = totals.occupancy_percent + "%";

    areaReportChildren.textContent = "";
    if (report.children.length === 0) {
        appendAreaEmptyCopy(areaReportChildren, "No child areas are listed.");
    } else {
        for (const child of report.children) {
            const button = document.createElement("button");
            const copy = document.createElement("span");
            const name = document.createElement("strong");
            const detail = document.createElement("span");
            const meter = document.createElement("span");
            const fill = document.createElement("span");
            const occupancy = child.totals.occupancy_percent;
            button.type = "button";
            button.className = "area-child-report";
            copy.className = "area-child-copy";
            name.textContent = child.name;
            detail.textContent = child.level + " · " + occupancy + "% occupied";
            copy.appendChild(name);
            copy.appendChild(detail);
            meter.className = "area-child-meter";
            meter.setAttribute("aria-hidden", "true");
            fill.style.setProperty(
                "--area-fill",
                Math.max(0, Math.min(100, occupancy)) + "%"
            );
            meter.appendChild(fill);
            button.appendChild(copy);
            button.appendChild(meter);
            button.dataset.areaId = areaIdKey(child.area_id);
            areaReportChildren.appendChild(button);
        }
    }

    areaReportCampsList.textContent = "";
    if (report.camps.length === 0) {
        appendAreaEmptyCopy(
            areaReportCampsList,
            "No camps are assigned directly to this area."
        );
    } else {
        for (const camp of report.camps) {
            const card = document.createElement("article");
            const copy = document.createElement("span");
            const name = document.createElement("strong");
            const detail = document.createElement("span");
            card.className = "area-camp-report";
            copy.className = "area-camp-copy";
            name.textContent = camp.name;
            detail.textContent = camp.current_occupancy + " sheltered of "
                + camp.capacity + " places";
            copy.appendChild(name);
            copy.appendChild(detail);
            card.appendChild(copy);
            areaReportCampsList.appendChild(card);
        }
    }
}


function appendAreaEmptyCopy(container, text) {
    const empty = document.createElement("p");
    empty.className = "area-empty-copy";
    empty.textContent = text;
    container.appendChild(empty);
}


async function selectAreaNode(item, movesFocus = true) {
    if (!item) {
        return;
    }
    selectedAreaId = item.dataset.areaId;
    for (const treeItem of areaTreeItems.values()) {
        treeItem.setAttribute(
            "aria-selected",
            String(treeItem === item)
        );
        treeItem.tabIndex = treeItem === item ? 0 : -1;
    }
    if (movesFocus) {
        item.focus({preventScroll: true});
    }
    areaMap.focusArea(selectedAreaId);
    await loadAreaReport(selectedAreaId);
}


async function expandAreaAncestors(areaId) {
    const record = areaTreeNodes.get(areaIdKey(areaId));
    if (!record) {
        return null;
    }
    const parentIds = [];
    let parentId = record.parentId;
    while (parentId !== null) {
        parentIds.push(parentId);
        const parentRecord = areaTreeNodes.get(areaIdKey(parentId));
        if (!parentRecord) {
            break;
        }
        parentId = parentRecord.parentId;
    }
    let index = parentIds.length - 1;
    while (index >= 0) {
        const parentItem = areaTreeItems.get(areaIdKey(parentIds[index]));
        toggleAreaNode(parentItem, true, false);
        index -= 1;
    }
    return areaTreeItems.get(areaIdKey(areaId));
}


function visibleAreaItems() {
    const items = [];
    for (const item of areaTreeItems.values()) {
        if (!item.closest("[hidden]")) {
            items.push(item);
        }
    }
    return items;
}


function focusAreaItem(item) {
    if (!item) {
        return;
    }
    for (const treeItem of areaTreeItems.values()) {
        treeItem.tabIndex = treeItem === item ? 0 : -1;
    }
    item.focus();
}


areaTreeElement.addEventListener("click", function (event) {
    const item = event.target.closest('[role="treeitem"]');
    if (!item) {
        return;
    }
    const toggle = event.target.closest(".area-tree-toggle");
    if (toggle && !toggle.disabled) {
        toggleAreaNode(item, !isAreaExpanded(item), true);
        return;
    }
    selectAreaNode(item);
});


areaTreeElement.addEventListener("keydown", function (event) {
    const item = event.target.closest('[role="treeitem"]');
    if (!item) {
        return;
    }
    const items = visibleAreaItems();
    const currentIndex = items.indexOf(item);
    let target = null;
    if (event.key === "ArrowDown" || event.key === "ArrowUp") {
        event.preventDefault();
        const direction = event.key === "ArrowDown" ? 1 : -1;
        let nextIndex = currentIndex + direction;
        if (nextIndex < 0) {
            nextIndex = 0;
        }
        if (nextIndex >= items.length) {
            nextIndex = items.length - 1;
        }
        target = items[nextIndex];
    } else if (event.key === "Home" || event.key === "End") {
        event.preventDefault();
        target = items[event.key === "Home" ? 0 : items.length - 1];
    } else if (event.key === "ArrowRight") {
        event.preventDefault();
        const group = getAreaGroup(item);
        if (group && !isAreaExpanded(item)) {
            toggleAreaNode(item, true, true);
        } else if (group) {
            target = group.querySelector('[role="treeitem"]');
        }
    } else if (event.key === "ArrowLeft") {
        event.preventDefault();
        if (isAreaExpanded(item)) {
            toggleAreaNode(item, false, true);
        } else {
            const parentGroup = item.parentElement.closest('[role="group"]');
            if (parentGroup) {
                target = parentGroup.parentElement;
            }
        }
    } else if (event.key === "Enter" || event.key === " ") {
        event.preventDefault();
        selectAreaNode(item);
    }
    if (target) {
        focusAreaItem(target);
    }
});


areaTreeElement.addEventListener("focusin", function (event) {
    const item = event.target.closest('[role="treeitem"]');
    if (item) {
        for (const treeItem of areaTreeItems.values()) {
            treeItem.tabIndex = treeItem === item ? 0 : -1;
        }
    }
});


areaReportChildren.addEventListener("click", async function (event) {
    const button = event.target.closest("[data-area-id]");
    if (!button) {
        return;
    }
    const item = await expandAreaAncestors(button.dataset.areaId);
    if (item) {
        focusAreaItem(item);
        await selectAreaNode(item);
    }
});


function setSelectOptions(selectElement, areas, includeNone, emptyLabel) {
    const oldValue = selectElement.value;
    selectElement.textContent = "";
    if (includeNone) {
        const noArea = document.createElement("option");
        noArea.value = "";
        noArea.textContent = emptyLabel;
        selectElement.appendChild(noArea);
    }
    for (const area of areas) {
        const option = document.createElement("option");
        option.value = area.area_id;
        option.textContent = areaLabel(area);
        selectElement.appendChild(option);
    }
    selectElement.value = oldValue;
    if (selectElement.selectedIndex < 0 && selectElement.options.length > 0) {
        selectElement.selectedIndex = 0;
    }
}


// Each camp area option remembers its district, to fill the field beside it.
function markCampDistricts(selectElement, areas, allAreas) {
    const districts = allAreas.filter((area) => area.level === "DISTRICT");
    for (const option of selectElement.options) {
        const area = areas.find((item) => String(item.area_id) === option.value);
        const district = area && districts.find(
            (item) => area.path.startsWith(item.path + " / ")
        );
        option.dataset.district = district ? district.name : "";
    }
}


areaCampSelect.addEventListener("change", function () {
    const option = areaCampSelect.selectedOptions[0];
    if (option && option.dataset.district) {
        document.getElementById("district").value = option.dataset.district;
    }
});


async function refreshAreaSelects() {
    try {
        const tehsilResponse = await fetch("/api/areas?level=TEHSIL");
        const councilResponse = await fetch("/api/areas?level=UNION_COUNCIL");
        const parentResponse = await fetch("/api/areas");
        const tehsils = await tehsilResponse.json();
        const councils = await councilResponse.json();
        const allAreas = await parentResponse.json();
        if (!tehsilResponse.ok || !councilResponse.ok || !parentResponse.ok) {
            throw new Error("Could not load area choices");
        }
        const linkableAreas = tehsils.concat(councils);
        setSelectOptions(areaCampSelect, linkableAreas, true, "Choose an area");
        markCampDistricts(areaCampSelect, linkableAreas, allAreas);
        setSelectOptions(requestAreaSelect, linkableAreas, true, "No area");
        const parents = [];
        for (const area of allAreas) {
            if (area.level !== "UNION_COUNCIL") {
                parents.push(area);
            }
        }
        setSelectOptions(areaParentSelect, parents, false, "");
        updateAreaLevel();
    } catch (error) {
        showMessage(areaMessage, error.message || "Could not load area choices", true);
    }
}


function updateAreaLevel() {
    let level = "";
    for (const area of areaTreeNodes.values()) {
        if (areaIdKey(area.node.area_id) === areaParentSelect.value) {
            level = areaChildLevel(area.node.level);
            break;
        }
    }
    areaLevelInput.value = level;
}


areaParentSelect.addEventListener("change", updateAreaLevel);


areaForm.addEventListener("submit", async function (event) {
    event.preventDefault();
    const parentId = Number(areaParentSelect.value);
    const payload = {
        name: areaNameInput.value.trim(),
        level: areaLevelInput.value,
        parent_id: parentId,
        lat: newAreaPoint ? newAreaPoint.lat : null,
        lng: newAreaPoint ? newAreaPoint.lng : null,
    };
    try {
        const response = await fetch("/api/areas", {
            method: "POST",
            headers: {"Content-Type": "application/json"},
            body: JSON.stringify(payload),
        });
        const data = await response.json();
        if (!response.ok) {
            showMessage(areaMessage, data.error, true);
            return;
        }
        showMessage(areaMessage, "Area added successfully", false);
        areaNameInput.value = "";
        setNewAreaPoint(null);
        await refreshAreaData();
        if (typeof refreshRoadData === "function") {
            await refreshRoadData();
        }
        const item = await expandAreaAncestors(data.area_id);
        if (item) {
            await selectAreaNode(item);
        }
        if (typeof loadUndoHistory === "function") {
            await loadUndoHistory();
        }
        if (typeof loadAuditEntries === "function") {
            await loadAuditEntries();
        }
    } catch (error) {
        showMessage(areaMessage, "Could not add area", true);
    }
});


// The tree opens along every branch that leads to a flooded area.
function affectedAreaIds(tree) {
    const ids = [tree.area_id];
    const waiting = [...tree.children];
    while (waiting.length > 0) {
        const node = waiting.pop();
        if (node.status !== "CLEAR") {
            ids.push(node.area_id);
            waiting.push(...node.children);
        }
    }
    return ids;
}


function setNewAreaPoint(point) {
    newAreaPoint = point;
    pickPointButton.setAttribute("aria-pressed", "false");
    pickPointButton.querySelector("span").textContent = point
        ? "Point: " + point.lat.toFixed(3) + ", " + point.lng.toFixed(3)
        : "Pick its point on the map";
}


pickPointButton.addEventListener("click", function () {
    if (pickPointButton.getAttribute("aria-pressed") === "true") {
        areaMap.cancelPick();
        setNewAreaPoint(null);
        return;
    }
    pickPointButton.setAttribute("aria-pressed", "true");
    pickPointButton.querySelector("span").textContent = "Click the area map";
    areaMap.focusArea(areaParentSelect.value);
    document.getElementById("area-map").scrollIntoView({block: "center"});
    areaMap.pickPoint(setNewAreaPoint);
});


async function refreshAreaData() {
    const expandedIds = [];
    for (const item of areaTreeItems.values()) {
        if (isAreaExpanded(item) && !item.closest("[hidden]")) {
            expandedIds.push(item.dataset.areaId);
        }
    }
    const selectedId = selectedAreaId;
    areaReports.clear();
    try {
        const response = await fetch("/api/areas/tree");
        const tree = await response.json();
        if (!response.ok) {
            throw new Error(tree.error || "Could not load area tree");
        }
        renderAreaTree(tree);
        await areaMap.setTree(tree);
        const campResponse = await fetch("/api/camps");
        if (campResponse.ok) {
            areaMap.setCamps(await campResponse.json());
        }
        if (tree) {
            if (expandedIds.length === 0) {
                expandedIds.push(...affectedAreaIds(tree));
            }
            for (const areaId of expandedIds) {
                const item = areaTreeItems.get(areaIdKey(areaId));
                if (item) {
                    toggleAreaNode(item, true, false);
                }
            }
            if (selectedId !== null && areaTreeItems.has(areaIdKey(selectedId))) {
                const selected = await expandAreaAncestors(selectedId);
                await selectAreaNode(selected, false);
            } else {
                const rootItem = areaTreeItems.get(areaIdKey(tree.area_id));
                await selectAreaNode(rootItem, false);
            }
        } else {
            selectedAreaId = null;
            areaReportContent.hidden = true;
            areaReportEmpty.hidden = false;
        }
        await refreshAreaSelects();
        showMessage(areaMessage, "", false);
    } catch (error) {
        showMessage(areaMessage, error.message || "Could not load area tree", true);
    }
}


connectMapSwitch(
    areaMap,
    document.getElementById("area-map-now"),
    document.getElementById("area-map-history")
);
refreshAreaData();
