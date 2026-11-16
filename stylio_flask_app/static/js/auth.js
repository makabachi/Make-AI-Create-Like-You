async function sendAuthRequest(endpoint, email, password) {
  const response = await fetch(endpoint, {
    method: "POST",
    headers: {
      "Content-Type": "application/json",
    },
    body: JSON.stringify({ email, password }),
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

    const email = document.getElementById("femail").value;
    const password = document.getElementById("fRegister-password").value;

    if (
      password !== document.getElementById("fRegister-confirmPassword").value
    ) {
      alert("Passwords do not match!");
      return;
    }

    try {
      await sendAuthRequest("/api/register", email, password);

      alert("Registration successful! Please login.");
      window.location.href = "login";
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

    const email = document.getElementById("femail").value;
    const password = document.getElementById("fpassword").value;

    try {
      await sendAuthRequest("/api/login", email, password);

      alert("Login successful!");
      window.location.href = "/analysis";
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
    console.log("logged out pressed");
    try {
      const response = await fetch("/api/logout", {
        method: "POST",
      });

      if (!response.ok) {
        throw new Error("Logout failed");
      }

      window.location.href = "login";
      alert("Logged out.");
    } catch (error) {
      alert(error.message);
    }
  });
}

// Delete Account
const deleteAccBtn = document.getElementById("deleteAccBtn");
if (deleteAccBtn) {
  deleteAccBtn.addEventListener("click", async () => {
    const confirmDel = confirm(
      "Are you sure you would like to delete this account?",
    );
    if (!confirmDel) {
      return;
    }
    try {
      const response = await fetch("/api/delete", {
        method: "DELETE",
      });
      if (!response.ok) {
        const data = await response.json().catch(() => ({}));
        throw new Error(
          data.error || "Account deletion failed.\nPlease try again",
        );
      }

      window.location.href = "/analysis";
      alert("Account deleted.");
    } catch (error) {
      alert(error.message);
    }
  });
}

email = document.getElementById("femail");
password = document.getElementById("fpassword");

function validateEmail() {
  email.setCustomValidity("");
  if (email.value.valueMissing) {
    return;
  } else if (email.value !== "" && !email.validity.valid) {
    if (email.validity.typeMismatch) {
      email.setCustomValidity("Enter a valid email address");
    }
  }
}

if (email) {
  email.addEventListener("input", () => {
    validateEmail();
    email.reportValidity();
  });
}

registerPassword = document.getElementById("fRegister-password");
registerConfirmPassword = document.getElementById("fRegister-confirmPassword");
errorText = document.getElementById("error");

function confirmPassword() {
  if (registerConfirmPassword.value === "" || registerPassword.value === "") {
    error.innerHTML = "";
    return;
  }

  if (registerPassword.value !== registerConfirmPassword.value) {
    error.innerHTML = "Passwords do not match";
  } else {
    error.innerHTML = "";
  }
}
if (registerPassword) {
  registerPassword.addEventListener("input", () => {
    confirmPassword();
  });
}

if (registerConfirmPassword) {
  registerConfirmPassword.addEventListener("input", () => {
    confirmPassword();
  });
}
