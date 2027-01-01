// This file draws flood status, roads and camps on an OpenStreetMap map.

const floodStatusText = {
    CLEAR: "No flood reported",
    WATCH: "Watch, minor flooding",
    FLOODED: "Flooded",
};
const historySteps = [0.5, 2, 5, 10];
const pakistanBounds = [[23.6, 60.8], [37.1, 77.8]];
let districtShapes = null;


function loadDistrictShapes() {
    if (!districtShapes) {
        districtShapes = fetch("/static/data/pakistan_districts.json").then(
            function (response) {
                return response.json();
            }
        );
    }
    return districtShapes;
}


// Leaflet treats a string as HTML, so labels are always built as elements.
function mapLabel(title, lines) {
    const label = document.createElement("div");
    const heading = document.createElement("strong");
    heading.textContent = title;
    label.appendChild(heading);
    for (const line of lines) {
        const text = document.createElement("span");
        text.textContent = line;
        label.appendChild(text);
    }
    return label;
}


function historyText(people, percent) {
    if (people === null || people === undefined) {
        return "No past flood estimate";
    }
    return "Past floods: about " + Number(people).toLocaleString()
        + " people exposed (" + percent + "%)";
}


function historyStep(percent) {
    let step = 0;
    for (const limit of historySteps) {
        if (percent >= limit) {
            step += 1;
        }
    }
    return step;
}


function nodePoint(node) {
    let current = node;
    while (current && current.lat === null) {
        current = current.parent;
    }
    return current ? [current.lat, current.lng] : null;
}


class FloodMap {
    constructor(element, options) {
        this.options = options || {};
        this.areas = new Map();
        this.roads = [];
        this.shapeLayers = new Map();
        this.roadLayers = new Map();
        this.selectedAreaId = null;
        this.camps = [];
        this.destinationCampId = null;
        this.showsHistory = false;
        this.motion = !window.matchMedia(
            "(prefers-reduced-motion: reduce)"
        ).matches;
        this.map = L.map(element, {
            // One finger must keep scrolling the page, two fingers move the map.
            dragging: !L.Browser.mobile,
            scrollWheelZoom: false,
            wheelPxPerZoomLevel: 120,
            minZoom: 4,
            zoomSnap: 0.5,
            maxZoom: 16,
            zoomAnimation: this.motion,
            fadeAnimation: this.motion,
        });
        this.map.attributionControl.setPrefix(false);
        L.tileLayer("https://tile.openstreetmap.org/{z}/{x}/{y}.png", {
            maxZoom: 16,
            // Tiles around the screen stay loaded, so dragging shows no gaps.
            keepBuffer: 5,
            updateWhenIdle: false,
            attribution: '&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a> contributors',
        }).addTo(this.map);
        // The wheel scrolls the page until the map is pressed. Districts and
        // roads swallow Leaflet's click, so this listens to the element.
        element.addEventListener("pointerdown", () => {
            this.map.scrollWheelZoom.enable();
        }, true);
        element.addEventListener("mouseleave", () => {
            this.map.scrollWheelZoom.disable();
        });
        this.addViewButtons(element);

        let zIndex = 410;
        for (const name of ["districts", "roads", "routes", "places"]) {
            this.map.createPane(name).style.zIndex = zIndex;
            zIndex += 10;
        }
        this.roadGroup = L.layerGroup().addTo(this.map);
        this.routeGroup = L.layerGroup().addTo(this.map);
        this.placeGroup = L.layerGroup();
        this.campGroup = L.layerGroup().addTo(this.map);
        this.map.on("zoomend", () => this.showPlacesWhenClose());
        this.map.fitBounds(pakistanBounds);
        new ResizeObserver(() => this.map.invalidateSize()).observe(element);
        this.drawLegend();
    }

    addViewButtons(element) {
        const control = L.control({position: "topright"});
        control.onAdd = () => {
            const bar = L.DomUtil.create("div", "leaflet-bar map-buttons");
            const add = (icon, label, action) => {
                const button = document.createElement("button");
                button.type = "button";
                button.title = label;
                button.setAttribute("aria-label", label);
                button.appendChild(makeIcon(icon));
                button.addEventListener("click", action);
                bar.appendChild(button);
            };
            add("locate", "Show all of Pakistan", () => {
                this.map.fitBounds(pakistanBounds, {animate: this.motion});
            });
            if (element.requestFullscreen) {
                add("maximize", "Full screen map", () => {
                    if (document.fullscreenElement) {
                        document.exitFullscreen();
                    } else {
                        element.requestFullscreen();
                    }
                });
            }
            L.DomEvent.disableClickPropagation(bar);
            return bar;
        };
        control.addTo(this.map);
    }

    // Tehsil dots would cover the whole country when zoomed out.
    showPlacesWhenClose() {
        this.map.getContainer().classList.toggle(
            "is-far",
            this.map.getZoom() < 7
        );
        if (this.map.getZoom() >= 7) {
            this.placeGroup.addTo(this.map);
        } else {
            this.placeGroup.remove();
        }
    }

    async setTree(tree) {
        this.areas = new Map();
        if (tree) {
            areaTreeById(tree, this.areas, null);
        }
        this.drawPlaces();
        await this.drawDistricts();
    }

    async drawDistricts() {
        const shapes = await loadDistrictShapes();
        const byPcode = new Map();
        for (const node of this.areas.values()) {
            byPcode.set(node.pcode, node);
        }
        if (this.districtLayer) {
            this.districtLayer.remove();
        }
        this.shapeLayers.clear();
        this.districtLayer = L.geoJSON(shapes, {
            pane: "districts",
            style: (shape) => {
                const node = byPcode.get(shape.properties.pcode);
                const step = historyStep(shape.properties.percent || 0);
                return {
                    className: "map-district history-" + step + (
                        node ? " status-" + node.status.toLowerCase() : ""
                    ),
                };
            },
            onEachFeature: (shape, layer) => {
                const details = shape.properties;
                const node = byPcode.get(details.pcode);
                const lines = [details.province];
                if (node) {
                    lines.push(floodStatusText[node.status]);
                    this.shapeLayers.set(String(node.area_id), layer);
                    layer.on("click", (event) => this.pickArea(node, event));
                } else {
                    lines.push("Not watched in this app yet");
                }
                lines.push(historyText(details.people, details.percent));
                layer.bindTooltip(
                    mapLabel(details.name, lines),
                    {sticky: true, className: "map-tooltip"}
                );
            },
        }).addTo(this.map);
        this.markSelectedArea();
    }

    drawPlaces() {
        this.placeGroup.clearLayers();
        for (const node of this.areas.values()) {
            const isPlace = node.level === "TEHSIL"
                || node.level === "UNION_COUNCIL";
            if (!isPlace || node.lat === null) {
                continue;
            }
            const dot = L.circleMarker([node.lat, node.lng], {
                pane: "places",
                radius: node.status === "CLEAR" ? 5 : 9,
                className: "map-place status-" + node.status.toLowerCase(),
            });
            dot.bindTooltip(
                mapLabel(node.name, [floodStatusText[node.status]]),
                {className: "map-tooltip"}
            );
            dot.on("click", (event) => this.pickArea(node, event));
            dot.addTo(this.placeGroup);
        }
        this.showPlacesWhenClose();
    }

    // While a form waits for a point, a click on an area is only a point.
    pickArea(node, event) {
        if (this.options.onArea && !this.pickingPoint) {
            L.DomEvent.stopPropagation(event);
            this.options.onArea(node);
        }
    }

    pickPoint(callback) {
        this.cancelPick();
        this.pickingPoint = (event) => {
            this.cancelPick();
            callback(event.latlng);
        };
        this.map.getContainer().classList.add("is-picking");
        this.map.on("click", this.pickingPoint);
    }

    cancelPick() {
        if (this.pickingPoint) {
            this.map.off("click", this.pickingPoint);
        }
        this.pickingPoint = null;
        this.map.getContainer().classList.remove("is-picking");
    }

    setHistory(showsHistory) {
        this.showsHistory = showsHistory;
        this.map.getContainer().classList.toggle("shows-history", showsHistory);
        this.drawLegend();
    }

    focusArea(areaId, keepView) {
        this.selectedAreaId = String(areaId);
        this.markSelectedArea();
        // Somebody already looking closely should not be thrown elsewhere.
        if (keepView && this.map.getZoom() >= 8) {
            return;
        }
        const node = this.areas.get(this.selectedAreaId);
        if (!node) {
            return;
        }
        const options = {animate: this.motion, padding: [24, 24], maxZoom: 11};
        const shape = this.shapeLayers.get(this.selectedAreaId);
        if (node.level === "COUNTRY") {
            this.map.fitBounds(pakistanBounds, {animate: this.motion});
        } else if (shape) {
            this.map.fitBounds(shape.getBounds(), options);
        } else if (node.level === "PROVINCE") {
            const points = [];
            for (const child of node.children) {
                points.push([child.lat, child.lng]);
            }
            if (points.length > 0) {
                this.map.fitBounds(points, options);
            }
        } else if (nodePoint(node)) {
            this.map.setView(nodePoint(node), 10, options);
        }
    }

    markSelectedArea() {
        for (const [areaId, layer] of this.shapeLayers) {
            const isSelected = areaId === this.selectedAreaId;
            const element = layer.getElement();
            if (element) {
                element.classList.toggle("is-selected", isSelected);
            }
            if (isSelected) {
                layer.bringToFront();
            }
        }
    }

    roadPoints(road) {
        if (road.path) {
            return road.path;
        }
        const start = nodePoint(this.areas.get(String(road.area_a_id)));
        const end = nodePoint(this.areas.get(String(road.area_b_id)));
        return start && end ? [start, end] : null;
    }

    setRoads(roads) {
        this.roads = roads;
        this.roadGroup.clearLayers();
        this.roadLayers.clear();
        for (const road of roads) {
            const points = this.roadPoints(road);
            if (!points) {
                continue;
            }
            const isFlooded = road.status === "FLOODED";
            const line = L.polyline(points, {
                pane: "roads",
                className: "map-road " + (
                    isFlooded ? "is-flooded" : "is-open"
                ),
            });
            line.bindTooltip(
                mapLabel(road.area_a_name + " to " + road.area_b_name, [
                    road.distance_km + " km",
                    isFlooded ? "Blocked by water" : "Open",
                ]),
                {sticky: true, className: "map-tooltip"}
            );
            line.on("click", () => {
                if (this.options.onRoad) {
                    this.options.onRoad(road);
                }
            });
            line.addTo(this.roadGroup);
            this.roadLayers.set(String(road.road_id), line);
            if (isFlooded) {
                const icon = L.divIcon({
                    className: "map-block",
                    html: makeIcon("x"),
                    iconSize: [20, 20],
                });
                L.marker(points[Math.floor(points.length / 2)], {
                    icon: icon,
                    interactive: false,
                    keyboard: false,
                }).addTo(this.roadGroup);
            }
        }
    }

    selectRoad(roadId, moveMap) {
        for (const [key, line] of this.roadLayers) {
            const isSelected = key === String(roadId);
            const element = line.getElement();
            if (element) {
                element.classList.toggle("is-selected", isSelected);
            }
            if (isSelected) {
                line.bringToFront();
                if (moveMap) {
                    this.map.fitBounds(line.getBounds(), {
                        animate: this.motion,
                        padding: [40, 40],
                    });
                }
            }
        }
    }

    setCamps(camps) {
        this.camps = camps;
        this.drawCamps();
    }

    // While a safe route is shown, only its camp stays on the map.
    drawCamps() {
        this.campGroup.clearLayers();
        const shown = this.destinationCampId === null
            ? this.camps
            : this.camps.filter((camp) => camp.camp_id === this.destinationCampId);
        for (const camp of shown) {
            const node = this.areas.get(String(camp.area_id));
            const point = node ? nodePoint(node) : null;
            if (!point) {
                continue;
            }
            const icon = L.divIcon({
                className: "map-camp camp-" + campLevel(camp),
                html: makeIcon("house"),
                iconSize: [28, 28],
            });
            const marker = L.marker(point, {
                icon: icon,
                alt: camp.name,
                title: "",
                riseOnHover: true,
            });
            marker.bindTooltip(
                mapLabel(camp.name, [
                    camp.free_space > 0
                        ? camp.free_space.toLocaleString() + " free places"
                        : "Full",
                    campPercent(camp) + "% occupied",
                    ...(camp.flooded ? ["Under water, do not go"] : []),
                ]),
                {className: "map-tooltip"}
            );
            marker.addTo(this.campGroup);
            if (this.destinationCampId !== null) {
                marker.unbindTooltip();
                marker.bindTooltip(mapLabel(camp.name, ["Go here"]), {
                    className: "map-tooltip",
                    permanent: true,
                    direction: "right",
                    offset: [16, 0],
                }).openTooltip();
            }
        }
    }

    // One route from where the person is to one camp. "here" is the phone's
    // own point, when they shared it.
    showSafeRoute(path, campId, here) {
        this.destinationCampId = campId;
        this.drawCamps();
        this.routeGroup.clearLayers();
        const start = nodePoint(this.areas.get(String(path[0].area_id)));
        const end = nodePoint(
            this.areas.get(String(path[path.length - 1].area_id))
        );
        const you = here || start;
        if (!you || !end) {
            return;
        }
        const points = this.routePoints(path);
        this.drawRouteLine(points, "safe");
        if (here && start) {
            L.polyline([here, points[0] || start], {
                pane: "routes",
                interactive: false,
                className: "map-route route-walk",
            }).addTo(this.routeGroup);
        }
        L.marker(you, {
            icon: L.divIcon({
                className: "map-you",
                html: makeIcon("user"),
                iconSize: [30, 30],
                iconAnchor: [15, 38],
            }),
            interactive: false,
            keyboard: false,
            zIndexOffset: 600,
        }).bindTooltip(mapLabel("You are here", [path[0].name]), {
            className: "map-tooltip",
            permanent: true,
            direction: "left",
            offset: [-18, -24],
        }).addTo(this.routeGroup);
        this.map.fitBounds(L.latLngBounds([you, end, ...points]), {
            animate: this.motion,
            // Room for the two labels, so neither is cut off.
            paddingTopLeft: [180, 80],
            paddingBottomRight: [200, 50],
            maxZoom: 12,
        });
    }

    clearSafeRoute() {
        if (this.destinationCampId !== null) {
            this.destinationCampId = null;
            this.routeGroup.clearLayers();
            this.drawCamps();
        }
    }

    drawRouteLine(points, kind) {
        const classNames = ["route-" + kind];
        if (kind !== "fewest") {
            classNames.unshift("map-route-edge");
        }
        for (const className of classNames) {
            L.polyline(points, {
                pane: "routes",
                interactive: false,
                className: "map-route " + className,
            }).addTo(this.routeGroup);
        }
    }

    // A route lists places, so find the open road used between each pair.
    routePoints(path) {
        const points = [];
        for (let index = 1; index < path.length; index += 1) {
            const from = path[index - 1].area_id;
            const to = path[index].area_id;
            let best = null;
            for (const road of this.roads) {
                const joins = (road.area_a_id === from && road.area_b_id === to)
                    || (road.area_a_id === to && road.area_b_id === from);
                if (joins && road.status === "OPEN"
                    && (!best || road.distance_km < best.distance_km)) {
                    best = road;
                }
            }
            const roadPoints = best ? this.roadPoints(best) : null;
            if (!roadPoints) {
                continue;
            }
            points.push(
                ...(best.area_a_id === from
                    ? roadPoints
                    : roadPoints.slice().reverse())
            );
        }
        return points;
    }

    setRoutes(routes) {
        this.routeGroup.clearLayers();
        const bounds = L.latLngBounds([]);
        for (const route of routes) {
            const points = this.routePoints(route.path);
            this.drawRouteLine(points, route.kind);
            const ends = [route.path[0], route.path[route.path.length - 1]];
            for (let index = 0; index < ends.length; index += 1) {
                const point = nodePoint(
                    this.areas.get(String(ends[index].area_id))
                );
                if (!point) {
                    continue;
                }
                bounds.extend(point);
                const letter = document.createElement("b");
                letter.textContent = index === 0 ? "A" : "B";
                L.marker(point, {
                    icon: L.divIcon({
                        className: "map-stop",
                        html: letter,
                        iconSize: [26, 26],
                        iconAnchor: [13, 34],
                    }),
                    interactive: false,
                    keyboard: false,
                    zIndexOffset: 500,
                }).addTo(this.routeGroup);
            }
            for (const point of points) {
                bounds.extend(point);
            }
        }
        if (bounds.isValid()) {
            this.map.fitBounds(bounds, {
                animate: this.motion,
                padding: [46, 46],
                maxZoom: 11,
            });
        }
    }

    drawLegend() {
        const legend = this.options.legend;
        if (!legend) {
            return;
        }
        legend.textContent = "";
        const items = [];
        if (this.showsHistory) {
            items.push(
                ["history-0", "Under 0.5% of people exposed"],
                ["history-1", "0.5 to 2%"],
                ["history-2", "2 to 5%"],
                ["history-3", "5 to 10%"],
                ["history-4", "Over 10%"]
            );
        } else {
            items.push(
                ["status-flooded", "Flooded"],
                ["status-watch", "Watch"],
                ["status-clear", "No flood reported"]
            );
        }
        if (this.options.showsRoads) {
            items.push(
                ["line-open", "Road open"],
                ["line-flooded", "Road blocked"]
            );
        }
        items.push(
            ["camp-room", "Camp with room"],
            ["camp-filling", "Camp filling up"],
            ["camp-full", "Camp almost full"]
        );
        for (const [className, text] of items) {
            const item = document.createElement("span");
            const mark = document.createElement("i");
            mark.className = "legend-mark " + className;
            if (className.startsWith("camp-")) {
                mark.appendChild(makeIcon("house"));
            }
            item.appendChild(mark);
            item.appendChild(document.createTextNode(text));
            legend.appendChild(item);
        }
        if (this.showsHistory) {
            const source = document.createElement("small");
            source.textContent = "FAO satellite estimate, August 2025 to "
                + "December 2026, not checked on the ground.";
            legend.appendChild(source);
        }
        const hint = document.createElement("small");
        hint.textContent = L.Browser.mobile
            ? "Use two fingers to move the map."
            : "Drag to move. Click the map once, then scroll to zoom.";
        legend.appendChild(hint);
    }
}


function connectMapSwitch(floodMap, nowButton, historyButton) {
    function show(showsHistory) {
        floodMap.setHistory(showsHistory);
        nowButton.classList.toggle("is-selected", !showsHistory);
        historyButton.classList.toggle("is-selected", showsHistory);
        nowButton.setAttribute("aria-pressed", String(!showsHistory));
        historyButton.setAttribute("aria-pressed", String(showsHistory));
    }
    nowButton.addEventListener("click", () => show(false));
    historyButton.addEventListener("click", () => show(true));
}
