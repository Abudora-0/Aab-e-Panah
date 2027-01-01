const reportList = document.getElementById("report-list");
const confirmedList = document.getElementById("confirmed-list");
const reportMessage = document.getElementById("report-message");
const navReportCount = document.getElementById("nav-report-count");
const reportKinds = {
    AREA_FLOOD: {icon: "waves", text: "Area is flooding"},
    ROAD_BLOCKED: {icon: "ban", text: "Road is blocked"},
    NEED_HELP: {icon: "life-buoy", text: "People need help"},
};
const reportRefreshTime = 30000;
let shownReports = "";


function reportTrust(score) {
    if (score >= 60) {
        return {className: "trust-high", text: "Well supported"};
    }
    if (score >= 35) {
        return {className: "trust-medium", text: "Check first"};
    }
    return {className: "trust-low", text: "Little evidence"};
}


function addReportText(container, tagName, className, text) {
    const element = document.createElement(tagName);
    element.className = className;
    element.textContent = text;
    container.appendChild(element);
    return element;
}


function addReportButton(container, report, action, text, className) {
    const button = document.createElement("button");
    button.type = "button";
    button.className = className;
    button.dataset.reportAction = action;
    button.dataset.reportId = report.report_id;
    button.textContent = text;
    container.appendChild(button);
}


function reportHeading(report) {
    const kind = reportKinds[report.kind];
    const heading = document.createElement("div");
    heading.className = "report-heading";
    heading.appendChild(makeIcon(kind.icon));
    addReportText(heading, "strong", "", kind.text);
    addSeverityMeter(heading, report.severity);
    return heading;
}


function createReportCard(report, position) {
    const card = document.createElement("li");
    const trust = reportTrust(report.score);
    card.className = "report-card severity-edge-" + report.severity;
    if (position === 0) {
        addReportText(card, "span", "report-next", "Check this first");
    }
    card.appendChild(reportHeading(report));
    addReportText(card, "h3", "", report.road || report.place);
    addReportText(card, "p", "report-details", report.details);

    const facts = document.createElement("p");
    facts.className = "report-facts";
    addReportText(facts, "span", "", "Sent " + report.created_at);
    if (report.people) {
        addReportText(facts, "span", "", report.people + " people");
    }
    if (report.phone) {
        const phone = addReportText(facts, "a", "", "Call " + report.phone);
        phone.href = "tel:" + report.phone.replace(/[^+0-9]/g, "");
    }
    card.appendChild(facts);

    const trustRow = document.createElement("div");
    const bar = document.createElement("span");
    const fill = document.createElement("span");
    trustRow.className = "report-trust " + trust.className;
    bar.className = "trust-bar";
    bar.setAttribute("aria-hidden", "true");
    fill.style.width = report.score + "%";
    bar.appendChild(fill);
    addReportText(trustRow, "strong", "", trust.text);
    trustRow.appendChild(bar);
    addReportText(trustRow, "span", "", report.score + " of 100");
    card.appendChild(trustRow);

    const reasons = document.createElement("ul");
    reasons.className = "report-reasons";
    for (const reason of report.reasons) {
        const item = document.createElement("li");
        item.className = reason.good ? "reason-good" : "reason-bad";
        item.appendChild(makeIcon(reason.good ? "check" : "triangle-alert"));
        addReportText(item, "span", "", reason.text);
        reasons.appendChild(item);
    }
    if (report.reasons.length === 0) {
        addReportText(reasons, "li", "", "Nothing supports or contradicts it yet");
    }
    card.appendChild(reasons);

    const actions = document.createElement("div");
    actions.className = "report-actions";
    addReportButton(actions, report, "approve", "Confirm", "secondary-action");
    addReportButton(actions, report, "reject", "Reject as false", "quiet-action");
    card.appendChild(actions);
    return card;
}


function createConfirmedCard(report) {
    const card = document.createElement("article");
    card.className = "confirmed-card";
    card.appendChild(reportHeading(report));
    addReportText(card, "p", "", report.road || report.place);
    const closeTexts = {
        AREA_FLOOD: "Water is gone",
        ROAD_BLOCKED: "Road is open again",
        NEED_HELP: "Close",
    };
    const closeText = closeTexts[report.kind];
    addReportButton(card, report, "resolve", closeText, "quiet-action");
    return card;
}


function addEmptyReports(container, title, text) {
    const empty = document.createElement(
        container === reportList ? "li" : "div"
    );
    empty.className = "empty-state";
    addReportText(empty, "h4", "", title);
    addReportText(empty, "p", "", text);
    container.appendChild(empty);
}


function showReports(reports) {
    const waiting = reports.pending.length;
    document.getElementById("report-count").textContent = waiting + " waiting";
    navReportCount.textContent = waiting;
    navReportCount.hidden = waiting === 0;
    const helpCalls = reports.pending.filter(
        (report) => report.kind === "NEED_HELP"
    ).length;
    document.getElementById("help-waiting").textContent = helpCalls
        ? "Help reports waiting for your check: " + helpCalls
        : "No help reports are waiting for a check";

    reportList.textContent = "";
    for (let index = 0; index < waiting; index += 1) {
        reportList.appendChild(createReportCard(reports.pending[index], index));
    }
    if (waiting === 0) {
        addEmptyReports(
            reportList,
            "Every report is checked",
            "New reports from the public page appear here."
        );
    }
    confirmedList.textContent = "";
    for (const report of reports.confirmed) {
        confirmedList.appendChild(createConfirmedCard(report));
    }
    if (reports.confirmed.length === 0) {
        addEmptyReports(
            confirmedList,
            "Nothing is live",
            "Reports you confirm stay here until you close them."
        );
    }
}


async function loadReports() {
    try {
        const response = await fetch("/api/reports");
        const reports = await response.json();
        if (!response.ok) {
            throw new Error(reports.error);
        }
        // Drawing again without a change would move the buttons under a click.
        const latest = JSON.stringify(reports);
        if (latest !== shownReports) {
            shownReports = latest;
            showReports(reports);
        }
    } catch (error) {
        showMessage(
            reportMessage,
            error.message || "Could not load reports",
            true
        );
    }
}


async function handleReport(reportId, action) {
    try {
        const response = await fetch(
            "/api/reports/" + reportId + "/" + action,
            {method: "POST"}
        );
        const data = await response.json();
        showMessage(
            reportMessage,
            response.ok ? data.message : data.error,
            !response.ok
        );
        await loadReports();
        if (response.ok) {
            await Promise.all([
                refreshAreaData(),
                refreshRoadData(),
                loadRequests(),
                loadUndoHistory(),
                loadAuditEntries(),
            ]);
            refreshOverview();
        }
    } catch (error) {
        showMessage(reportMessage, "Could not update the report", true);
    }
}


document.getElementById("reports").addEventListener("click", function (event) {
    const button = event.target.closest("[data-report-action]");
    if (button) {
        handleReport(button.dataset.reportId, button.dataset.reportAction);
    }
});


window.setInterval(function () {
    if (!document.hidden) {
        loadReports();
    }
}, reportRefreshTime);
loadReports();
