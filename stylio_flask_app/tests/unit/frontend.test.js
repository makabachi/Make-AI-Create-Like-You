import { describe, it, expect, beforeEach, afterEach, vi } from "vitest";
import fs from "node:fs";
import path from "node:path";

const htmlSource = fs.readFileSync(
  path.resolve("templates/index.html"),
  "utf-8",
);

const appSource = fs.readFileSync(path.resolve("static/js/app.js"), "utf-8");
const authSource = fs.readFileSync(path.resolve("static/js/auth.js"), "utf-8");
const profileSource = fs.readFileSync(
  path.resolve("static/js/profile_page.js"),
  "utf-8",
);

function loadApp() {
  return new Function(
    `${appSource}\nreturn { createWritingProfile, updateLayout };`,
  )();
}
function loadAuth() {
  return new Function(`${authSource}\nreturn { sendAuthRequest };`)();
}
function loadProfilePage() {
  new Function(profileSource)();
}

function setupAnalysisPage() {
  document.body.innerHTML = htmlSource;

  // Set default test data
  document.querySelector("#profileName").value = "Academic";
  document.querySelector("#learningRate").value = "0.0001";
  document.querySelector("#epochs").value = "7";

  // Simulate a saved writing profile
  document.querySelector("#reuseProfile").innerHTML = `
        <input type="radio"
               name="reuseProfile-item"
               value="42"
               checked>
    `;
}

const response = (payload, ok = true) => ({
  ok,
  json: vi.fn().mockResolvedValue(payload),
});

const pendingResponse = () => new Promise(() => {});

beforeEach(() => {
  document.body.innerHTML = "";
  vi.stubGlobal("fetch", vi.fn());
  vi.stubGlobal("alert", vi.fn());
  vi.stubGlobal(
    "confirm",
    vi.fn(() => true),
  );
});

afterEach(() => {
  vi.unstubAllGlobals();
  vi.restoreAllMocks();
});

describe("Stylio frontend unit tests", () => {
  it("New Profile Layout", () => {
    setupAnalysisPage();
    loadApp();
    expect(document.querySelector("#newProfile").style.display).toBe("block");
    expect(document.querySelector("#reuseProfile").style.display).toBe("none");
    expect(document.querySelector(".prompt-container").style.display).toBe(
      "none",
    );
    expect(document.querySelector("#prompt").required).toBe(false);
  });

  it("Reuse Profile Layout", () => {
    setupAnalysisPage();
    loadApp();
    const reuseRadio = document.querySelector("#radio-reuseProfile");
    reuseRadio.checked = true;
    reuseRadio.dispatchEvent(new Event("change", { bubbles: true }));
    expect(document.querySelector("#newProfile").style.display).toBe("none");
    expect(document.querySelector("#reuseProfile").style.display).toBe("block");
    expect(document.querySelector(".prompt-container").style.display).toBe(
      "block",
    );
    expect(document.querySelector("#prompt").required).toBe(true);
  });

  it("Retrain Mode", () => {
    setupAnalysisPage();
    loadApp();
    document.querySelector("#retrainBtn").click();
    expect(document.querySelector("#homePageForm").dataset.mode).toBe(
      "retrain",
    );
    expect(document.querySelector(".writingStyleRadio").style.display).toBe(
      "none",
    );
    expect(
      document.querySelector(".profile-name-container").style.display,
    ).toBe("none");
    expect(document.querySelector(".prompt-container").style.display).toBe(
      "none",
    );
    expect(document.querySelector("#retrainModeSubtitle").style.display).toBe(
      "block",
    );
    expect(document.querySelector("#reuseProfile").style.display).toBe("block");
  });

  it("Create Writing Profile", async () => {
    setupAnalysisPage();
    const { createWritingProfile } = loadApp();
    fetch.mockResolvedValue(response({ profile_id: 42 }));
    const id = await createWritingProfile("Academic");
    expect(id).toBe(42);
    expect(fetch).toHaveBeenCalledWith("/api/profiles", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ name: "Academic" }),
    });
  });

  it("Training Uploaded Files", async () => {
    setupAnalysisPage();
    document.querySelector("#sampleData1").value = "A writing sample.";
    fetch.mockResolvedValueOnce(response({ profile_id: 42 }));
    fetch.mockImplementationOnce(pendingResponse);
    loadApp();
    document
      .querySelector("#homePageForm")
      .dispatchEvent(new Event("submit", { bubbles: true, cancelable: true }));
    await vi.waitFor(() => expect(fetch).toHaveBeenCalledTimes(2));
    const [url, options] = fetch.mock.calls[1];
    expect(url).toBe("/api/profiles/42/train");
    expect(options.method).toBe("POST");
    expect(options.body).toBeInstanceOf(FormData);
    expect(options.body.getAll("sample")).toContain("A writing sample.");
    expect(options.body.get("learning_rate")).toBe("0.0001");
    expect(options.body.get("epochs")).toBe("7");
  });

  it("Generation Text", async () => {
    setupAnalysisPage();
    loadApp();
    const reuseRadio = document.querySelector("#radio-reuseProfile");
    reuseRadio.checked = true;
    reuseRadio.dispatchEvent(new Event("change", { bubbles: true }));
    document.querySelector("#prompt").value = "Write a short introduction";
    fetch.mockImplementationOnce(pendingResponse);
    document
      .querySelector("#homePageForm")
      .dispatchEvent(new Event("submit", { bubbles: true, cancelable: true }));
    await vi.waitFor(() => expect(fetch).toHaveBeenCalledTimes(1));
    const [url, options] = fetch.mock.calls[0];
    expect(url).toBe("/api/generate");
    expect(options.method).toBe("POST");
    expect(options.body.get("profile_id")).toBe("42");
    expect(options.body.get("prompt")).toBe("Write a short introduction");
  });

  it("Success Authentication Request", async () => {
    document.body.innerHTML = '<input id="femail"><input id="fpassword">';
    const { sendAuthRequest } = loadAuth();

    fetch.mockResolvedValueOnce(response({ message: "Logged in" }));

    await expect(
      sendAuthRequest("/api/login", "test@example.com", "secret"),
    ).resolves.toEqual({ message: "Logged in" });

    expect(fetch).toHaveBeenCalledWith("/api/login", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ email: "test@example.com", password: "secret" }),
    });
  });

  it("Failed Authentication Request", async () => {
    document.body.innerHTML = '<input id="femail"><input id="fpassword">';
    const { sendAuthRequest } = loadAuth();

    fetch.mockResolvedValueOnce(
      response({ error: "Invalid credentials" }, false),
    );

    await expect(
      sendAuthRequest("/api/login", "test@example.com", "wrong"),
    ).rejects.toThrow("Invalid credentials");
  });

  it("Delete Writing Profile", async () => {
    document.body.innerHTML = `
      <button id="profile-editBtn">Edit</button>
      <button id="profile-deleteBtn">Delete</button>
      <input class="profileCheckbox" type="checkbox" value="12" checked>
      <input class="profileCheckbox" type="checkbox" value="34" checked>
      <div id="profile-tab"></div><div id="history-tab"></div>
      <div id="generatedText-tab"></div><div id="account-tab"></div>`;
    fetch.mockImplementationOnce(pendingResponse);
    loadProfilePage();
    document.querySelector("#profile-deleteBtn").click();
    await vi.waitFor(() => expect(fetch).toHaveBeenCalledTimes(1));
    const [url, options] = fetch.mock.calls[0];
    expect(confirm).toHaveBeenCalled();
    expect(url).toBe("/api/profile/delete");
    expect(options.method).toBe("DELETE");
    expect(JSON.parse(options.body)).toEqual({ ids: [12, 34] });
  });

  it("Delete Generated Text", async () => {
    document.body.innerHTML = `
      <button id="history-editBtn">Edit</button>
      <button id="history-deleteBtn">Delete</button>
      <input class="histCheckbox" type="checkbox" value="12" checked>
      <input class="histCheckbox" type="checkbox" value="34" checked>
      <div id="profile-tab"></div><div id="history-tab"></div>
      <div id="generatedText-tab"></div><div id="account-tab"></div>`;
    fetch.mockImplementationOnce(pendingResponse);
    loadProfilePage();
    document.querySelector("#history-deleteBtn").click();
    await vi.waitFor(() => expect(fetch).toHaveBeenCalledTimes(1));
    const [url, options] = fetch.mock.calls[0];
    expect(confirm).toHaveBeenCalled();
    expect(url).toBe("/api/history/delete");
    expect(options.method).toBe("DELETE");
    expect(JSON.parse(options.body)).toEqual({ ids: [12, 34] });
  });
});
