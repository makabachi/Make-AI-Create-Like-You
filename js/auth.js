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

registerPassword.addEventListener("input", () => {
  confirmPassword();
});
registerConfirmPassword.addEventListener("input", () => {
  confirmPassword();
});
