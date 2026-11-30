// Radio buttons
const newProfileField = document.getElementById("newProfile");
const reuseProfileField = document.getElementById("reuseProfile");
const profileRadio = document.querySelectorAll(
  'input[name="writingStyleRadio"]',
);

const promptContainer = document.querySelector(".prompt-container");
const promptTextarea = document.getElementById("prompt");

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
    document.getElementById("linebreak").style.display = "none";

    newProfileField.style.display = "block";
    reuseProfileField.style.display = "block";

    promptContainer.style.display = "none";
    promptTextarea.required = false;

    document.getElementById("retrainModeSubtitle").style.display = "block";
    retrainBtn.innerText = "Train >>";
    homePageForm.dataset.mode = "retrain";
    return;
  }

  document.querySelector(".writingStyleRadio").style.display = "block";
  document.querySelector(".profile-name-container").style.display = "block";
  document.getElementById("linebreak").style.display = "block";

  if (retrainBtn) retrainBtn.innerText = "Retrain >>";

  homePageForm.dataset.mode = "";
  document.getElementById("retrainModeSubtitle").style.display = "none";

  newProfileField.style.display = isNew ? "block" : "none";
  reuseProfileField.style.display = isNew ? "none" : "block";

  // Show prompt only when reusing a saved profile
  promptContainer.style.display = isNew ? "none" : "block";
  promptTextarea.required = !isNew;
}

if (retrainBtn) {
  retrainBtn.addEventListener("click", (event) => {
    event.preventDefault();

    isRetrain = !isRetrain;

    updateLayout();
  });
}

profileRadio.forEach((radio) => {
  radio.addEventListener("change", () => {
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
    let profileName = "";

    const isRetrain = homePageForm.dataset.mode === "retrain";

    // profile ID
    if (isRetrain || selectedRadio?.value === "reuse") {
      const reuse = document.querySelector(
        'input[name="reuseProfile-item"]:checked',
      )?.value;
      if (reuse) {
        profileId = reuse;
      } else {
        alert("Select a profile from the box");
        return;
      }
    } else if (selectedRadio?.value === "new") {
      // new writing profile
      profileName = document.getElementById("profileName").value.trim();
      if (!profileName || profileName.length == 0) {
        alert("Please enter a writing style name.");
        return;
      }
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

          const textFile = new File(
            [sample.value.trim()],
            `${sample.id}.txt`,
            { type: "text/plain" }
          );

          data.append("sample", textFile);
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
    let url_for;
    let isGenerate = false;

    if (selectedRadio?.value === "new" && !isRetrain) {
      profileId = await createWritingProfile(profileName);
    }

    if ((isRetrain || selectedRadio?.value === "new") && profileId != null) {
      // Train new profile or retrain existing profile
      const learningRate = document.getElementById("learningRate").value;
      const epochs = document.getElementById("epochs").value;
      data.append("learning_rate", learningRate);
      data.append("epochs", epochs);
      url_for = `/api/profiles/${profileId}/train`;
    } else if (selectedRadio?.value === "reuse") {
      // Generate using existing profile
      const prompt = promptTextarea.value.trim();

      if (!prompt) {
        alert("Please enter a prompt");
        return;
      }

      data.append("prompt", prompt);
      data.append("profile_id", profileId);
      url_for = "/api/generate";
      isGenerate = true;
    }

    // send request
    try {
      const response = await fetch(url_for, {
        method: "POST",
        body: data,
      });

      if (!response.ok) {
        throw new Error("Request failed");
      }

      const result = await response.json();

      console.log("response: ", result["message"]);

      // display modal
      modal.style.display = "flex";

      if (isGenerate) {
        const genID = result.generated_id;
        if (!genID) {
          showRequestedMessage(isGenerate);
          return;
        }

        statusCheck(isGenerate, genID);
      } else {
        // status update check for training
        statusCheck(isGenerate, profileId);
      }
    } catch (error) {
      alert(error.message);
      console.log(error);
    }
  });
}

function statusCheck(isGenerate, id) {
  const url_for = isGenerate
    ? `/api/generate/${id}/status`
    : `/api/profile/${id}/status`;
  let check = 0;
  const maxCheck = 4;
  const interval = setInterval(async () => {
    check++;
    try {
      const res = await fetch(url_for, { method: "GET" });
      if (!res.ok) {
        clearInterval(interval);
        showRequestedMessage(isGenerate);
        return;
      }
      const data = await res.json();

      if (data.status == "failed") {
        modalText.innerText = "Your request has failed. Please try again.";
        clearInterval(interval);
        return;
      } else if (isGenerate && data.status == "ready") {
        modalText.innerText = "Generation complete.";
        modalMessage.style.display = "block";
        clearInterval(interval);
        return;
      }

      if (check >= maxCheck) {
        clearInterval(interval);
        showRequestedMessage(isGenerate);
      }
    } catch (error) {
      console.log(error);
    }
  }, 3000);
}

const modalText = document.getElementById("modal-innerText");
const modalMessage = document.getElementById("modal-message");
function showRequestedMessage(isGenerate) {
  const s = isGenerate ? "Text generation" : "Writing style analysis";
  modalText.innerText = `${s} has been requested.\nThis can take couple minutes to complete.`;
  modalMessage.style.display = "block";
}

// modal
const modal = document.querySelector(".modal");
const closeModalBtn = document.getElementById("modal-close");
if (closeModalBtn) {
  closeModalBtn.addEventListener("click", () => {
    modal.style.display = "none";
    window.location.reload();
  });
}

const modalLink = document.getElementById("modal-link");
if (modalLink) {
  modalLink.addEventListener("click", () => {
    modal.style.display = "none";
  });
}

updateLayout();
