function updateOccupancyGauge(gauge, occupancy) {
    const currentValue = Number(gauge.dataset.fill) || 0;
    const fillValue = {value: currentValue};
    function renderFill() {
        gauge.style.setProperty("--occupancy-fill", fillValue.value + "%");
    }
    if (window.gsap && !window.matchMedia("(prefers-reduced-motion: reduce)").matches) {
        gsap.to(fillValue, {
            value: occupancy,
            duration: 0.8,
            ease: "power2.out",
            onUpdate: renderFill,
        });
    } else {
        fillValue.value = occupancy;
        renderFill();
    }
    gauge.dataset.fill = String(occupancy);
}


function refreshOverview() {
    Promise.all([
        fetch("/api/camps"),
        fetch("/api/requests"),
    ]).then(function (responses) {
        return Promise.all([
            responses[0].json(),
            responses[1].json(),
        ]).then(function (data) {
            if (!responses[0].ok || !responses[1].ok) {
                throw new Error("Overview data request failed");
            }
            return data;
        });
    }).then(function (data) {
        const camps = data[0];
        const requests = data[1];
        let people = 0;
        let freePlaces = 0;
        let capacity = 0;
        for (const camp of camps) {
            people += Number(camp.current_occupancy);
            freePlaces += Number(camp.free_space);
            capacity += Number(camp.capacity);
        }
        const occupancy = capacity === 0 ? 0 : Math.round(people / capacity * 100);
        updateMetric(document.getElementById("overview-camps"), camps.length);
        updateMetric(document.getElementById("overview-people"), people);
        updateMetric(document.getElementById("overview-free"), freePlaces);
        updateMetric(
            document.getElementById("overview-waiting"),
            requests.waiting_count
        );
        document.getElementById("overview-occupancy").textContent = occupancy + "%";
        const gauge = document.getElementById("occupancy-gauge");
        updateOccupancyGauge(gauge, occupancy);
        gauge.setAttribute(
            "aria-label",
            occupancy + " percent occupancy"
        );
        let peopleLabel = " people";
        let campLabel = " active camps";
        if (people === 1) {
            peopleLabel = " person";
        }
        if (camps.length === 1) {
            campLabel = " active camp";
        }
        document.getElementById("occupancy-summary").textContent =
            people.toLocaleString() + peopleLabel + " across "
            + camps.length + campLabel;
        updateCampTank(camps, document.getElementById("evacuee-camp").value);
    }).catch(function () {
        showMessage(
            document.getElementById("camp-sort-message"),
            "Could not refresh the field picture",
            true
        );
    });
}


function updateCampTank(camps, campId) {
    if (!camps || !campId) {
        return;
    }
    let selectedCamp = null;
    for (const camp of camps) {
        if (String(camp.camp_id) === String(campId)) {
            selectedCamp = camp;
            break;
        }
    }
    if (!selectedCamp) {
        return;
    }
    let percent = 0;
    if (selectedCamp.capacity !== 0) {
        percent = Math.round(
            selectedCamp.current_occupancy / selectedCamp.capacity * 100
        );
    }
    const tank = document.getElementById("camp-tank");
    tank.style.setProperty("--tank-fill", percent + "%");
    tank.setAttribute(
        "aria-label",
        selectedCamp.name + ": " + percent + " percent occupied"
    );
    document.getElementById("camp-tank-percent").textContent = percent + "%";
    document.getElementById("camp-tank-name").textContent = selectedCamp.name;
    let freeSpaceLabel = " free places";
    if (selectedCamp.free_space === 1) {
        freeSpaceLabel = " free place";
    }
    document.getElementById("camp-tank-copy").textContent =
        selectedCamp.current_occupancy.toLocaleString() + " sheltered, "
        + selectedCamp.free_space.toLocaleString() + freeSpaceLabel;
}


function initializeCampDialog() {
    const dialog = document.getElementById("camp-dialog");
    document.querySelectorAll("[data-open-camp-form]").forEach(function (button) {
        button.addEventListener("click", function () {
            dialog.showModal();
        });
    });
    document.querySelectorAll("[data-close-camp-form]").forEach(function (button) {
        button.addEventListener("click", function () {
            dialog.close();
        });
    });
    dialog.addEventListener("click", function (event) {
        if (event.target === dialog) {
            dialog.close();
        }
    });
}


function setViewToggle(buttonIds, panelIds, selectedIndex) {
    for (let index = 0; index < buttonIds.length; index += 1) {
        const button = document.getElementById(buttonIds[index]);
        const panel = document.getElementById(panelIds[index]);
        const selected = index === selectedIndex;
        button.classList.toggle("is-selected", selected);
        button.setAttribute("aria-pressed", String(selected));
        panel.hidden = !selected;
    }
}


function initializeViewToggles() {
    document.getElementById("camp-view-cards").addEventListener("click", function () {
        setViewToggle(
            ["camp-view-cards", "camp-view-table"],
            ["camp-cards", "camp-table-panel"],
            0
        );
    });
    document.getElementById("camp-view-table").addEventListener("click", function () {
        setViewToggle(
            ["camp-view-cards", "camp-view-table"],
            ["camp-cards", "camp-table-panel"],
            1
        );
    });
    document.getElementById("supply-view-nodes").addEventListener("click", function () {
        setViewToggle(
            ["supply-view-nodes", "supply-view-table"],
            ["supply-nodes", "supply-table-panel"],
            0
        );
    });
    document.getElementById("supply-view-table").addEventListener("click", function () {
        setViewToggle(
            ["supply-view-nodes", "supply-view-table"],
            ["supply-nodes", "supply-table-panel"],
            1
        );
    });
}


async function showSignedInAdmin() {
    const response = await fetch("/api/session");
    const data = await response.json();
    document.getElementById("admin-name").textContent = data.username || "";
}


document.getElementById("sign-out").addEventListener("click", async function () {
    await fetch("/api/session", {method: "DELETE"});
    window.location.assign("/login");
});


initializeCampDialog();
initializeViewToggles();
refreshOverview();
showSignedInAdmin();
