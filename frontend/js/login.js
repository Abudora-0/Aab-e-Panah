const loginForm = document.getElementById("login-form");
const loginMessage = document.getElementById("login-message");


loginForm.addEventListener("submit", async function (event) {
    event.preventDefault();
    const password = document.getElementById("password");
    try {
        const response = await fetch("/api/session", {
            method: "POST",
            headers: {"Content-Type": "application/json"},
            body: JSON.stringify({
                username: document.getElementById("username").value,
                password: password.value,
                remember: document.getElementById("remember").checked,
            }),
        });
        const data = await response.json();
        if (response.ok) {
            window.location.assign("/admin");
            return;
        }
        showMessage(loginMessage, data.error, true);
        password.value = "";
        password.focus();
    } catch (error) {
        showMessage(loginMessage, "Could not reach the server", true);
    }
});


const resetForm = document.getElementById("reset-form");
const newCode = document.getElementById("new-code");


function showReset(shown) {
    resetForm.hidden = !shown;
    loginForm.hidden = shown;
    newCode.hidden = true;
    showMessage(loginMessage, "", false);
    document.getElementById(shown ? "reset-username" : "username").focus();
}


document.getElementById("show-reset").addEventListener("click", function () {
    showReset(true);
});
document.getElementById("hide-reset").addEventListener("click", function () {
    showReset(false);
});


resetForm.addEventListener("submit", async function (event) {
    event.preventDefault();
    const password = document.getElementById("reset-password").value;
    if (password !== document.getElementById("reset-repeat").value) {
        showMessage(loginMessage, "The two passwords do not match", true);
        return;
    }
    const username = document.getElementById("reset-username").value;
    try {
        const response = await fetch("/api/password/reset", {
            method: "POST",
            headers: {"Content-Type": "application/json"},
            body: JSON.stringify({
                username: username,
                code: document.getElementById("reset-code").value,
                password: password,
            }),
        });
        const data = await response.json();
        if (!response.ok) {
            showMessage(loginMessage, data.error, true);
            return;
        }
        resetForm.reset();
        showReset(false);
        document.getElementById("username").value = username;
        showMessage(loginMessage, "Password changed. Sign in with it now.", false);
        newCode.textContent = "Your new recovery code, shown only once: "
            + data.recovery_code;
        newCode.hidden = false;
    } catch (error) {
        showMessage(loginMessage, "Could not reach the server", true);
    }
});
