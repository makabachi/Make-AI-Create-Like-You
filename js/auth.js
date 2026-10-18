async function sendAuthRequest(endpoint, email, password) {
    const response = await fetch(endpoint, {
        method: "POST",
        headers: {
            "Content-Type": "application/json"
        },
        body: JSON.stringify({ email, password })
    });

    const result = await response.json();

    if (!response.ok) {
        throw new Error(result.error || "Request failed");
    }

    return result;
}


// REGISTER
const registerForm = document.getElementById("registerForm");

if (registerForm) {
    registerForm.addEventListener("submit", async (event) => {
        event.preventDefault();

        const email = document.getElementById("fusername").value;
        const password = document.getElementById("fpassword").value;

        try {
            await sendAuthRequest("/api/register", email, password);

            alert("Registration successful! Please login.");
            window.location.href = "/login.html";

        } catch (error) {
            alert(error.message);
        }
    });
}


// LOGIN
const loginForm = document.getElementById("loginForm");

if (loginForm) {
    loginForm.addEventListener("submit", async (event) => {
        event.preventDefault();

        const email = document.getElementById("fusername").value;
        const password = document.getElementById("fpassword").value;

        try {
            await sendAuthRequest("/api/login", email, password);

            alert("Login successful!");
            window.location.href = "/";

        } catch (error) {
            alert(error.message);
        }
    });
}


// LOGOUT
const logoutLink = document.getElementById("logoutLink");

if (logoutLink) {
    logoutLink.addEventListener("click", async (event) => {
        event.preventDefault();

        try {
            const response = await fetch("/api/logout", {
                method: "POST"
            });

            if (!response.ok) {
                throw new Error("Logout failed");
            }

            window.location.href = "/login.html";
        } catch (error) {
            alert(error.message);
        }
    });
}
