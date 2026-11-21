// Radio buttons
const newProfileField = document.getElementById("newProfile");
const reuseProfileField = document.getElementById("reuseProfile");
const profileRadio = document.querySelectorAll(
  'input[name="writingStyleRadio"]',
);

const promptContainer = document.querySelector(".prompt-container");

const retrainBtn = document.getElementById("retrainBtn");
let isRetrain = false;
function updateLayout() {
  const selectedRadio = document.querySelector(
    "input[name='writingStyleRadio']:checked",
  );

  const isNew = selectedRadio?.value === "new";

  if (isRetrain) {
    document.querySelector(".writingStyleRadio").style.display = "none";
    document.querySelector(".profile-name-container").style.display = "none";
    document.getElementById("prompt-checkboxContainer").style.display = "none";
    document.querySelector(".prompt-container").style.display = "none";
    newProfileField.style.display = "block";
    reuseProfileField.style.display = "block";
    document.getElementById("retrainModeSubtitle").style.display = "block";
    retrainBtn.innerText = "Train >>";
    homePageForm.dataset.mode = "retrain";
    return;
  }

  document.querySelector(".writingStyleRadio").style.display = "block";
  document.querySelector(".profile-name-container").style.display = "block";
  retrainBtn.innerText = "Retrain >>";
  homePageForm.dataset.mode = "";
  document.getElementById("retrainModeSubtitle").style.display = "none";

  newProfileField.style.display = isNew ? "block" : "none";
  reuseProfileField.style.display = isNew ? "none" : "block";
  document.getElementById("prompt-checkboxContainer").style.display = isNew
    ? "block"
    : "none";
  document.querySelector(".prompt-container").style.display =
    promptCheckbox.checked ? "none" : "block";
}

if (retrainBtn) {
  retrainBtn.addEventListener("click", (event) => {
    event.preventDefault();

    isRetrain = !isRetrain;

    updateLayout();
  });
}

profileRadio.forEach((radio) => {
  radio.addEventListener("change", (event) => {
    if (radio.value === "reuse") {
      promptCheckbox.checked = false;
      promptTextarea.required = true;
      document.getElementById("radio-reuseProfile").disabled = false;
      document.getElementById("radio-reuseProfileContainer").style.color =
        "#494949";
    }
    updateLayout();
  });
});

async function createWritingProfile(name) {
  const response = await fetch("/api/profiles", {
    method: "POST",
    headers: {
      "Content-Type": "application/json",
    },
    body: JSON.stringify({ name: name }),
  });

  if (!response.ok) {
    const error = await response.json();
    throw new Error(error.error || "Failed to create profile");
  }

  const result = await response.json();

  return result.profile_id;
}

// Prompt checkbox
const promptCheckbox = document.getElementById("prompt-checkbox");
const promptTextarea = document.getElementById("prompt");
promptCheckbox.addEventListener("change", () => {
  const isChecked = promptCheckbox.checked;

  if (!isRetrain) {
    promptContainer.style.display = isChecked ? "none" : "block";
    document.querySelector(".prompt-checkbox").style.marginBottom = isChecked
      ? "0"
      : "10px";
    document.getElementById("radio-reuseProfile").disabled = isChecked;
    document.getElementById("radio-reuseProfileContainer").style.color =
      isChecked ? "rgba(0,0,0,0.3)" : "#494949";
    promptTextarea.required = !isChecked;
  }
  updateLayout();
});

// displaying uploaded files
const fileListContainer = document.getElementById("fileListContainer");
const fileList = document.getElementById("filesList");
const fileInputs = document.querySelector("#uploadFiles");

fileInputs.addEventListener("change", () => {
  fileListContainer.style.display = "block";
  for (const file of fileInputs.files) {
    if (fileList.innerText.trim() !== "") {
      fileList.innerText += `\n`;
    }
    fileList.innerText += `${file.name}`;
  }
});

// removing uploaded files
const removeFilesBtn = document.getElementById("removeFilesBtn");
if (removeFilesBtn) {
  removeFilesBtn.addEventListener("click", () => {
    if (confirm("Remove all uploaded files?")) {
      fileListContainer.style.display = "none";
      fileList.innerText = "";
      fileInputs.value = "";
    }
  });
}

// adding textareas
const textarea_plusBtn = document.getElementById("textarea_plusBtn");
let index = 2;
if (textarea_plusBtn) {
  textarea_plusBtn.addEventListener("click", () => {
    // div container for textareas for sampleData
    const parent = document.getElementById("textboxes");

    // new div
    const newDiv = document.createElement("div");
    newDiv.classList.add("textarea-innerContainer");

    // new textarea
    const newTextarea = document.createElement("textarea");
    newTextarea.classList.add("txtarea");
    newTextarea.name = "sampleData" + index;
    newTextarea.id = "sampleData" + index;
    newTextarea.cols = 100;
    newTextarea.rows = 5;

    // delete button
    const delbtn = document.createElement("button");
    delbtn.type = "button";
    delbtn.textContent = "×";
    delbtn.classList.add("textarea_btn");
    delbtn.id = "textarea_delbtn" + index;
    delbtn.style = "color: red;";

    // insert new elements
    newDiv.appendChild(newTextarea);
    newDiv.appendChild(delbtn);
    const lastChild = parent.lastChild;
    parent.insertBefore(newDiv, lastChild.nextSibling);

    // add eventlistener for delete btn
    textarea_delbtn(index);

    index++;
  });
}

function textarea_delbtn(index) {
  const textarea_delbtn = document.getElementById("textarea_delbtn" + index);
  if (textarea_delbtn) {
    textarea_delbtn.addEventListener("click", () => {
      const txtarea = document.getElementById("sampleData" + index);

      let confirmed = false;
      txtarea === null || txtarea.value.trim() === ""
        ? (confirmed = true)
        : (confirmed = confirm("Delete this text box?"));

      if (confirmed) {
        txtarea.parentElement.remove();
        txtarea.remove();
        textarea_delbtn.remove();
      }
    });
  }
}

const homePageForm = document.getElementById("homePageForm");
if (homePageForm) {
  homePageForm.addEventListener("submit", async (event) => {
    event.preventDefault();

    const selectedRadio = document.querySelector(
      'input[name="writingStyleRadio"]:checked',
    );

    let data = new FormData();
    let profileId = null;

    const isRetrain = homePageForm.dataset.mode === "retrain";

    // profile ID
    if (isRetrain || selectedRadio?.value === "reuse") {
      const reuse = document.querySelector(
        'input[name="reuseProfile-item"]:checked',
      )?.value;
      if (reuse) {
        profileId = reuse;
      } else {
        alert("Select a profile to retrain");
        return;
      }
    } else if (selectedRadio?.value === "new") {
      // new writing profile
      const profileName = document.getElementById("profileName").value.trim();
      if (!profileName) {
        alert("Please enter a writing style name.");
        return;
      }
      profileId = await createWritingProfile(profileName);
    } else {
      alert("Please select or create a writing profile");
      return;
    }

    // validate form inputs and construct data
    if (selectedRadio?.value === "new" || isRetrain) {
      const hasFiles = fileInputs.files && fileInputs.files.length > 0;

      let isempty = true;
      const textareas = document.querySelectorAll(
        ".textarea-innerContainer textarea",
      );
      textareas.forEach((sample) => {
        if (sample.value.trim() !== "") {
          isempty = false;
          data.append("sample", sample.value.trim());
        }
      });

      if (hasFiles) {
        for (const file of fileInputs.files) {
          data.append("sample", file);
        }
      }

      if (!hasFiles && isempty) {
        event.preventDefault();
        alert("Upload at least one file or enter samples in the box.");
        return;
      }
    }

    // determine endpoint based on prompt checkbox is checked (analyze only or + generate)
    const prompt = document.getElementById("prompt");
    let url_for;

    if (isRetrain || promptCheckbox.checked) {
      const learningRate = document.getElementById("learningRate").value;
      const epochs = document.getElementById("epochs").value;
      data.append("learning_rate", learningRate);
      data.append("epochs", epochs);
      url_for = `/api/profiles/${profileId}/train`;
    } else {
      if (!prompt) {
        alert("Please enter a prompt");
        return;
      }
      data.append("prompt", prompt.value.trim());
      data.append("profile_id", profileId);
      url_for = "/api/generate";
    }

    // send request
    try {
      const response = await fetch(url_for, {
        method: "POST",
        body: data,
      });

      const result = await response.json();

      if (!response.ok) {
        throw new Error("Request failed");
      }

      console.log("response: ", result["message"]);

      alert(
        "Your analysis has been requested.\nThis can take couple minutes to complete.",
      );

      window.location.reload();
    } catch (error) {
      alert(error.message);
      console.log(error);
    }
  });
}
