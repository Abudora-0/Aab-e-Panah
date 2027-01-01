// This file handles the account window: password and recovery code.

const accountDialog = document.getElementById("account-dialog");
const accountMessage = document.getElementById("account-message");
const accountCode = document.getElementById("account-code");


async function sendAccountChange(url, body) {
    accountCode.hidden = true;
    try {
        const response = await fetch(url, {
            method: "POST",
            headers: {"Content-Type": "application/json"},
            body: JSON.stringify(body),
        });
        const data = await response.json();
        if (!response.ok) {
            showMessage(accountMessage, data.error, true);
            return null;
        }
        return data;
    } catch (error) {
        showMessage(accountMessage, "Could not reach the server", true);
        return null;
    }
}


document.getElementById("open-account").addEventListener("click", function () {
    document.getElementById("password-form").reset();
    document.getElementById("recovery-form").reset();
    showMessage(accountMessage, "", false);
    accountCode.hidden = true;
    accountDialog.showModal();
});


document.getElementById("close-account").addEventListener("click", function () {
    accountDialog.close();
});


document.getElementById("password-form").addEventListener("submit", async function (event) {
    event.preventDefault();
    const data = await sendAccountChange("/api/account/password", {
        current: document.getElementById("current-password").value,
        password: document.getElementById("next-password").value,
    });
    if (data) {
        event.target.reset();
        showMessage(accountMessage, data.message, false);
    }
});


document.getElementById("recovery-form").addEventListener("submit", async function (event) {
    event.preventDefault();
    const data = await sendAccountChange("/api/account/recovery-code", {
        current: document.getElementById("recovery-password").value,
    });
    if (data) {
        event.target.reset();
        showMessage(accountMessage, "", false);
        accountCode.textContent = "Write this down, it is shown only once: "
            + data.recovery_code;
        accountCode.hidden = false;
    }
});
