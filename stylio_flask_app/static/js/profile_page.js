const editBtn = document.getElementById("profile-editBtn");
const profileCheckboxes = document.querySelectorAll(".profileCheckbox");
const deleteBtn = document.getElementById("profile-deleteBtn");
let isEdit = false;
if (editBtn) {
  editBtn.addEventListener("click", () => {
    isEdit = !isEdit;

    profileCheckboxes.forEach((element) => {
      isEdit
        ? (element.style.display = "block")
        : ((element.style.display = "none"), (element.checked = false));
    });
    isEdit
      ? (editBtn.innerText = "Discard Changes")
      : (editBtn.innerText = "Edit");

    isEdit
      ? (deleteBtn.style.display = "block")
      : (deleteBtn.style.display = "none");

    deleteBtn.disabled = true;
    deleteBtn.style.opacity = 0.2;
  });
}

if (deleteBtn) {
  deleteBtn.addEventListener("click", () => {
    if (confirm("Delete this profile?")) {
      // delete profile data

      // delete div

      window.location.reload();
    }
  });
}

if (profileCheckboxes) {
  profileCheckboxes.forEach((box) => {
    box.addEventListener("change", () => {
      const checked = document.querySelector(".profileCheckbox:checked");
      if (checked) {
        deleteBtn.disabled = false;
        deleteBtn.style.opacity = 1;
      }
    });
  });
}
