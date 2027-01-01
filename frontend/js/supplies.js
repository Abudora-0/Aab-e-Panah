const supplyCamp = document.getElementById("supply-camp");
const supplyList = document.getElementById("supply-list");
const supplyNodes = document.getElementById("supply-nodes");
const supplyMessage = document.getElementById("supply-message");
const addSupplyForm = document.getElementById("add-supply-form");
const issueSupplyForm = document.getElementById("issue-supply-form");
const supplyItem = document.getElementById("supply-item");
const issueItem = document.getElementById("issue-item");
const otherItem = "something-else";
const shortagesShown = 5;
let shortages = [];
let showsAllShortages = false;


function addSupplyCell(row, value) {
    const cell = document.createElement("td");
    cell.textContent = value;
    row.appendChild(cell);
}


function showSupplies(supplies) {
    supplyList.textContent = "";
    supplyNodes.textContent = "";
    if (supplies.length === 0) {
        const empty = document.createElement("div");
        const title = document.createElement("h4");
        const copy = document.createElement("p");
        empty.className = "empty-state";
        title.textContent = "No supply batches at this camp";
        copy.textContent = "Add a batch to build the camp's expiry chain.";
        empty.appendChild(makeIcon("package-open"));
        empty.appendChild(title);
        empty.appendChild(copy);
        supplyNodes.appendChild(empty);
        return;
    }

    const firstUsable = supplies.findIndex((batch) => batch.expiry_days >= 0);
    for (let index = 0; index < supplies.length; index += 1) {
        const batch = supplies[index];
        const row = document.createElement("tr");
        addSupplyCell(row, batch.batch_id);
        addSupplyCell(row, batch.item_name);
        addSupplyCell(row, batch.quantity);
        addSupplyCell(row, batch.expiry_days);
        supplyList.appendChild(row);

        const node = document.createElement("article");
        const item = document.createElement("h4");
        const quantity = document.createElement("p");
        const expiry = document.createElement("p");
        node.className = "supply-node";
        if (batch.expiry_days < 0) {
            node.classList.add("is-expired");
        }
        if (index === firstUsable) {
            node.classList.add("is-head");
            const head = document.createElement("span");
            head.className = "node-head-label";
            head.textContent = "Issues first";
            node.appendChild(head);
        }
        item.textContent = batch.item_name;
        quantity.textContent = "Quantity " + Number(batch.quantity).toLocaleString();
        expiry.textContent = batch.expiry_days < 0
            ? "Expired, do not use"
            : "Expires in " + batch.expiry_days + " days";
        node.appendChild(item);
        node.appendChild(quantity);
        node.appendChild(expiry);
        supplyNodes.appendChild(node);
    }
    const nullEnd = document.createElement("span");
    nullEnd.className = "supply-null";
    nullEnd.textContent = "NULL";
    supplyNodes.appendChild(nullEnd);
    animateEntrance(supplyNodes, ".supply-node");
}


function addOption(selectElement, value, text) {
    const option = document.createElement("option");
    option.value = value;
    option.textContent = text;
    selectElement.appendChild(option);
}


// The usual items come from the database, with room to type any other.
async function loadSupplyItems() {
    const response = await fetch("/api/supply-items");
    const items = await response.json();
    if (!response.ok) {
        return;
    }
    supplyItem.textContent = "";
    addOption(supplyItem, "", "Choose an item");
    for (const item of items) {
        addOption(supplyItem, item.name, item.name + " (" + item.unit + ")");
    }
    addOption(supplyItem, otherItem, "Something else");
    showOtherItem();
}


function showOtherItem() {
    const isOther = supplyItem.value === otherItem;
    document.getElementById("supply-other-field").hidden = !isOther;
    document.getElementById("supply-other").required = isOther;
}


// Only what this camp holds and can still use is offered for issue.
function fillIssueItems(supplies) {
    const totals = new Map();
    for (const batch of supplies) {
        if (batch.expiry_days >= 0) {
            const key = batch.item_name.toLowerCase();
            const found = totals.get(key) || {name: batch.item_name, quantity: 0};
            found.quantity += batch.quantity;
            totals.set(key, found);
        }
    }
    const previous = issueItem.value;
    issueItem.textContent = "";
    addOption(issueItem, "", totals.size ? "Choose an item" : "Nothing in stock");
    for (const item of totals.values()) {
        addOption(
            issueItem,
            item.name,
            item.name + " (" + item.quantity.toLocaleString() + " available)"
        );
    }
    issueItem.value = Array.from(totals.values()).some((item) => item.name === previous)
        ? previous
        : "";
    issueItem.dispatchEvent(new Event("change", {bubbles: true}));
}


function showShortages() {
    const list = document.getElementById("shortage-list");
    const more = document.getElementById("shortage-all");
    list.textContent = "";
    document.getElementById("shortage-count").textContent =
        shortages.length ? "(" + shortages.length + ")" : "";
    const shown = showsAllShortages
        ? shortages
        : shortages.slice(0, shortagesShown);
    for (const camp of shown) {
        const row = document.createElement("li");
        const button = document.createElement("button");
        const name = document.createElement("strong");
        const detail = document.createElement("span");
        button.type = "button";
        name.textContent = camp.name;
        detail.textContent = camp.short.join(", ") + " ("
            + camp.people.toLocaleString() + " people)";
        button.appendChild(name);
        button.appendChild(detail);
        button.addEventListener("click", function () {
            supplyCamp.value = String(camp.camp_id);
            supplyCamp.dispatchEvent(new Event("change", {bubbles: true}));
        });
        row.appendChild(button);
        list.appendChild(row);
    }
    if (shortages.length === 0) {
        const row = document.createElement("li");
        row.className = "situation-empty";
        row.textContent = "Every camp has enough water, food and medicine.";
        list.appendChild(row);
    }
    more.hidden = shortages.length <= shortagesShown;
    more.textContent = showsAllShortages
        ? "Show the most urgent only"
        : "Show all " + shortages.length;
}


async function loadShortages() {
    const response = await fetch("/api/supplies/shortages");
    if (response.ok) {
        shortages = await response.json();
        showShortages();
    }
}


function showDiscardButton(supplies) {
    document.getElementById("discard-expired").hidden =
        !supplies.some((batch) => batch.expiry_days < 0);
}


async function loadCampSupplies() {
    if (!supplyCamp.value) {
        fillIssueItems([]);
        showDiscardButton([]);
        showSupplies([]);
        if (supplyCamp.options.length === 0) {
            showMessage(supplyMessage, "No camps are available", true);
        } else {
            showMessage(supplyMessage, "", false);
        }
        return;
    }
    showTableSkeleton(supplyList, 3, 4);
    try {
        const response = await fetch(
            "/api/camps/" + supplyCamp.value + "/supplies"
        );
        const data = await response.json();
        if (!response.ok) {
            showSupplies([]);
            showMessage(supplyMessage, data.error, true);
            return;
        }
        showSupplies(data.supplies);
        fillIssueItems(data.supplies);
        showDiscardButton(data.supplies);
        showMessage(supplyMessage, "", false);
    } catch (error) {
        showMessage(supplyMessage, "Could not load supplies", true);
    }
}


async function refreshCampSelect() {
    try {
        await fillCampSelect(supplyCamp);
        if (supplyCamp.options.length === 0) {
            showMessage(supplyMessage, "No camps are available", true);
        } else {
            showMessage(supplyMessage, "", false);
        }
        await Promise.all([loadCampSupplies(), loadShortages()]);
    } catch (error) {
        showMessage(supplyMessage, "Could not load camps", true);
    }
}


addSupplyForm.addEventListener("submit", async function (event) {
    event.preventDefault();
    const name = supplyItem.value === otherItem
        ? document.getElementById("supply-other").value.trim()
        : supplyItem.value;
    if (!name) {
        showMessage(supplyMessage, "Choose an item first", true);
        return;
    }
    const data = {
        item_name: name,
        quantity: Number(document.getElementById("supply-quantity").value),
        expiry_days: Number(document.getElementById("supply-expiry").value),
    };
    try {
        const response = await fetch(
            "/api/camps/" + supplyCamp.value + "/supplies",
            {
                method: "POST",
                headers: {"Content-Type": "application/json"},
                body: JSON.stringify(data),
            }
        );
        const result = await response.json();
        showMessage(supplyMessage, response.ok
            ? "Supply batch added"
            : result.error, !response.ok);
        if (response.ok) {
            addSupplyForm.reset();
            supplyItem.dispatchEvent(new Event("change", {bubbles: true}));
            await Promise.all([loadCampSupplies(), loadShortages()]);
            if (typeof loadUndoHistory === "function") {
                await loadUndoHistory();
            }
            refreshOverview();
        }
    } catch (error) {
        showMessage(supplyMessage, "Could not add supply", true);
    }
});


issueSupplyForm.addEventListener("submit", async function (event) {
    event.preventDefault();
    if (!issueItem.value) {
        showMessage(supplyMessage, "Choose an item first", true);
        return;
    }
    const data = {
        item_name: issueItem.value,
        amount: Number(document.getElementById("issue-amount").value),
    };
    try {
        const response = await fetch(
            "/api/camps/" + supplyCamp.value + "/supplies/issue",
            {
                method: "POST",
                headers: {"Content-Type": "application/json"},
                body: JSON.stringify(data),
            }
        );
        const result = await response.json();
        showMessage(supplyMessage, response.ok
            ? result.message
            : result.error, !response.ok);
        if (response.ok) {
            issueSupplyForm.reset();
            await Promise.all([loadCampSupplies(), loadShortages()]);
            if (typeof loadUndoHistory === "function") {
                await loadUndoHistory();
            }
        }
    } catch (error) {
        showMessage(supplyMessage, "Could not issue supplies", true);
    }
});


document.getElementById("discard-expired").addEventListener("click", async function () {
    try {
        const response = await fetch(
            "/api/camps/" + supplyCamp.value + "/supplies/discard-expired",
            {method: "POST"}
        );
        const result = await response.json();
        showMessage(supplyMessage, response.ok
            ? "Removed " + result.removed + " expired batches"
            : result.error, !response.ok);
        if (response.ok) {
            await loadCampSupplies();
        }
    } catch (error) {
        showMessage(supplyMessage, "Could not remove expired stock", true);
    }
});


document.getElementById("shortage-all").addEventListener("click", function () {
    showsAllShortages = !showsAllShortages;
    showShortages();
});


supplyItem.addEventListener("change", showOtherItem);
supplyCamp.addEventListener("change", loadCampSupplies);
loadSupplyItems();
refreshCampSelect();
