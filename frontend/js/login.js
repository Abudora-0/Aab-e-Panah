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
