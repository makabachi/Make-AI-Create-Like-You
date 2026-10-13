const newProfileField = document.getElementById("newProfile");
const reuseProfileField = document.getElementById("reuseProfile");
const profileRadio = document.querySelectorAll(
  'input[name="writingStyleRadio"]',
);

profileRadio.forEach((radio) => {
  radio.addEventListener("change", (event) => {
    if (event.target.value == "new") {
      newProfileField.style.display = "block";
      reuseProfileField.style.display = "none";
    } else {
      newProfileField.style.display = "none";
      reuseProfileField.style.display = "block";
    }
  });
});
