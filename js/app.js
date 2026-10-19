const newProfileField = document.getElementById("newProfile");
const reuseProfileField = document.getElementById("reuseProfile");
const profileRadio = document.querySelectorAll(
  'input[name="writingStyleRadio"]',
);
const promptCheckbox = document.getElementById("prompt-checkbox");
const promptContainer = document.querySelector(".prompt-container");

profileRadio.forEach((radio) => {
  radio.addEventListener("change", (event) => {
    if (event.target.value == "new") {
      newProfileField.style.display = "block";
      reuseProfileField.style.display = "none";
      document.getElementById("prompt-checkboxContainer").style.display =
        "block";
    } else {
      newProfileField.style.display = "none";
      reuseProfileField.style.display = "block";
      document.getElementById("prompt-checkboxContainer").style.display =
        "none";
    }
  });
});

promptCheckbox.addEventListener("change", () => {
  if (promptCheckbox.checked) {
    promptContainer.style.display = "none";
    document.getElementById("radio-reuseProfile").disabled = true;
    document.getElementById("radio-reuseProfileContainer").style.color =
      "rgba(0,0,0,0.3)";
  } else {
    promptContainer.style.display = "block";
    document.getElementById("radio-reuseProfile").disabled = false;
    document.getElementById("radio-reuseProfileContainer").style.color =
      "#494949";
  }
});
