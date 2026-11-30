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
        const response = await fetch("/api/profile/delete", {
          method: "DELETE",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ ids: checkedIDs }),
        });
        if (!response.ok) {
          alert("Failed to delete profile");
          return;
        }

        const data = await response.json();
        alert(data.message);
        window.location.reload();
      } catch (error) {
        alert("error: ", error);
        console.log(error);
      }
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

  buttons.forEach((btn) => {
    btn.style.fontWeight = "normal";
  });

  target.classList.add("active");
}

const profTabBtn = document.getElementById("profTab-btn");
const histTabBtn = document.getElementById("histTab-btn");
const accTabBtn = document.getElementById("accTab-btn");
buttons = [profTabBtn, histTabBtn, accTabBtn];

if (profTabBtn) {
  profTabBtn.addEventListener("click", () => {
    openTab(profileTab);
    profTabBtn.style.fontWeight = "bold";
  });
}
if (histTabBtn) {
  histTabBtn.addEventListener("click", () => {
    openTab(historyTab);
    histTabBtn.style.fontWeight = "bold";
  });
}
if (accTabBtn) {
  accTabBtn.addEventListener("click", () => {
    openTab(accountTab);
    accTabBtn.style.fontWeight = "bold";
  });
}

// generated text tab
const historyLinks = document.querySelectorAll(".history-link");
if (historyLinks) {
  historyLinks.forEach((element) => {
    element.addEventListener("click", async (event) => {
      event.preventDefault();
      const eval_container = document.getElementById(
        "evaluation-result-container",
      );
      if (eval_container) {
        eval_container.style.display = "none";
      }

      try {
        const url = `/api/profile/${element.id}`;
        const response = await fetch(url);
        if (!response.ok) {
          const data = await response.json();
          alert(data.error || "Failed to retrieve generated text");
          return;
        }

        const data = await response.json();
        const box = document.getElementById("generatedText");

        if (box) {
          txt = data.text;

          if (txt && txt !== "No data generated") {
            box.innerText = txt;

            if (data.evaluation_result) {
              const below_threshold = JSON.parse(
                data.evaluation_result,
              ).below_threshold;
              const eval_result = document.getElementById("evaluation-result");
              eval_result.innerText = below_threshold
                ? "Low Style Match"
                : "Matches Writing Style";
              eval_container.style.display = "block";
            }

            if (data.profile_name) {
              document.getElementById("profile-name").innerText =
                data.profile_name;
              document.getElementById("profileName-container").style.display =
                "block";
            }
          }
        } else {
          box.innerText = "No text found";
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

// delete history
const histEditBtn = document.getElementById("history-editBtn");
const histCheckboxes = document.querySelectorAll(".histCheckbox");
const histDeleteBtn = document.getElementById("history-deleteBtn");
let isHistEdit = false;
if (histEditBtn) {
  histEditBtn.addEventListener("click", () => {
    isHistEdit = !isHistEdit;

    histCheckboxes.forEach((element) => {
      isHistEdit
        ? (element.style.display = "block")
        : ((element.style.display = "none"), (element.checked = false));
    });
    isHistEdit
      ? (histEditBtn.innerText = "Discard Changes")
      : (histEditBtn.innerText = "Edit");

    isHistEdit
      ? (histDeleteBtn.style.display = "block")
      : (histDeleteBtn.style.display = "none");

    histDeleteBtn.disabled = true;
    histDeleteBtn.style.opacity = 0.2;
  });
}

if (histCheckboxes) {
  histCheckboxes.forEach((box) => {
    box.addEventListener("change", () => {
      const checked = document.querySelector(".histCheckbox:checked");
      if (checked) {
        histDeleteBtn.disabled = false;
        histDeleteBtn.style.opacity = 1;
      } else {
        histDeleteBtn.disabled = true;
        histDeleteBtn.style.opacity = 0.2;
      }
    });
  });
}

if (histDeleteBtn) {
  histDeleteBtn.addEventListener("click", async () => {
    let checkedIDs = [];
    histCheckboxes.forEach((element) => {
      if (element.checked) {
        checkedIDs.push(parseInt(element.value));
      }
    });
    if (confirm("Are you sure you want to delete?")) {
      try {
        const response = await fetch("/api/history/delete", {
          method: "DELETE",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ ids: checkedIDs }),
        });
        if (!response.ok) {
          alert("Failed to delete selected history");
          return;
        }

        const data = await response.json();
        alert(data.message);
        window.location.reload();
      } catch (error) {
        alert("error: ", error);
        console.log(error);
      }
    }
  });
}

// generated text tab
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
