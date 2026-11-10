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

// delete writing profile
if (deleteBtn) {
  deleteBtn.addEventListener("click", async () => {
    let checkedIDs = [];
    profileCheckboxes.forEach((element) => {
      if (element.checked) {
        checkedIDs.push(parseInt(element.value));
      }
    });
    if (confirm("Are you sure you want to delete?")) {
      try {
        const response = await fetch("/profile/delete", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ ids: checkedIDs }),
        });
        if (!response.ok) {
          alert("Failed to retrieve generated text");
          return;
        }

        const data = await response.json();
        alert(data.message);
        window.location.reload();
      } catch (error) {
        alert("error: ", error);
        console.log(error);
        return;
      }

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
      } else {
        deleteBtn.disabled = true;
        deleteBtn.style.opacity = 0.2;
      }
    });
  });
}

// moving between tabs
const profileTab = document.getElementById("profile-tab");
const historyTab = document.getElementById("history-tab");
const generatedTextTab = document.getElementById("generatedText-tab");
const accountTab = document.getElementById("account-tab");
tabs = [profileTab, historyTab, generatedTextTab, accountTab];

function openTab(target) {
  tabs.forEach((tab) => {
    tab.classList.remove("active");
  });

  target.classList.add("active");
}

const profTabBtn = document.getElementById("profTab-btn");
const histTabBtn = document.getElementById("histTab-btn");
const accTabBtn = document.getElementById("accTab-btn");

if (profTabBtn) {
  profTabBtn.addEventListener("click", () => {
    openTab(profileTab);
  });
}
if (histTabBtn) {
  histTabBtn.addEventListener("click", () => {
    openTab(historyTab);
  });
}
if (accTabBtn) {
  accTabBtn.addEventListener("click", () => {
    openTab(accountTab);
  });
}

// history tab
const historyLinks = document.querySelectorAll(".history-link");
if (historyLinks) {
  historyLinks.forEach((element) => {
    element.addEventListener("click", async (event) => {
      event.preventDefault();
      try {
        const url = `/profile/${element.id}`;
        const response = await fetch(url);
        if (!response.ok) {
          alert("Failed to retrieve generated text");
          return;
        }

        const data = await response.json();
        const box = document.getElementById("generatedText");
        if (box) {
          box.innerText = data.text || "No text found";
        }
        const prompt = document.getElementById("generatedText-tab-prompt");
        if (prompt) {
          prompt.innerText = data.prompt || "History";
        }

        openTab(generatedTextTab);
      } catch (error) {
        console.log(error);
      }
    });
  });
}

const copyIcon = document.getElementById("copyIcon");
const checkIcon = document.getElementById("checkIcon");
if (copyIcon) {
  copyIcon.addEventListener("click", () => {
    navigator.clipboard
      .writeText(document.getElementById("generatedText").innerText)
      .then(() => {
        copyIcon.style.display = "none";
        checkIcon.style.display = "block";
      });
  });
}

const generatedBackBtn = document.getElementById("backBtn");
if (generatedBackBtn) {
  generatedBackBtn.addEventListener("click", () => {
    copyIcon.style.display = "block";
    checkIcon.style.display = "none";
    openTab(historyTab);
  });
}
