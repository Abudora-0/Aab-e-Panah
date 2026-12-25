// These helpers work with areas and routes on the public and admin pages.


function areaTreeById(node, result, parent) {
    node.parent = parent || null;
    result.set(String(node.area_id), node);
    for (const child of node.children) {
        areaTreeById(child, result, node);
    }
}


// The nearest name comes first, because that is what people look for.
function areaLabel(area) {
    return area.path.split(" / ").reverse().join(", ");
}


function appendSelectChoices(selectElement, areas, defaultIndex = 0) {
    const oldValue = selectElement.value;
    selectElement.textContent = "";
    for (const area of areas) {
        const option = document.createElement("option");
        option.value = area.area_id;
        option.textContent = areaLabel(area);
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


function campPercent(camp) {
    if (camp.capacity === 0) {
        return 100;
    }
    return Math.round(camp.current_occupancy / camp.capacity * 100);
}


function campLevel(camp) {
    const percent = campPercent(camp);
    if (percent > 90) {
        return "full";
    }
    return percent >= 70 ? "filling" : "room";
}
