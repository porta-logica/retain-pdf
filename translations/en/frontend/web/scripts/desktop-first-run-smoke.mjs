const desktopStore = {
  firstRunCompleted: false,
  closeToTrayHintShown: false,
  ocrProvider: "paddle",
  mineruToken: "",
  paddleToken: "",
  modelApiKey: "",
  developerConfig: {},
  runtimeConfig: {},
};

function buildBrowserConfig(config) {
  return {
    ocrProvider: config.ocrProvider || "paddle",
    mineruToken: config.mineruToken || "",
    paddleToken: config.paddleToken || "",
    modelApiKey: config.modelApiKey || "",
  };
}

function buildRuntimeConfig(config) {
  return {
    apiBase: "http://127.0.0.1:41000",
    xApiKey: "retain-pdf-desktop",
    ...buildBrowserConfig(config),
    model: "deepseek-flash",
    baseUrl: "https://api.deepseek.com/v1",
    developerConfig: config.developerConfig || {},
  };
}

class ElementStub {
  constructor(id = "", tagName = "div") {
    this.id = id;
    this.tagName = tagName.toUpperCase();
    this.textContent = "";
    this.dataset = {};
    this.open = false;
    this.children = [];
    this.style = {};
    // Actually, record class：showDesktopUi() Lean classList.remove("hidden") Display button，
    // An empty implementation makes it impossible to write meaningful assertions.
    const classes = new Set();
    this.classList = {
      add: (...names) => names.forEach((n) => classes.add(n)),
      remove: (...names) => names.forEach((n) => classes.delete(n)),
      toggle: (n) => (classes.has(n) ? classes.delete(n) : classes.add(n)),
      contains: (n) => classes.has(n),
    };
  }

  appendChild(child) {
    this.children.push(child);
    return child;
  }

  removeChild(child) {
    this.children = this.children.filter((item) => item !== child);
    return child;
  }

  setAttribute() {}

  removeAttribute() {}

  addEventListener() {}

  removeEventListener() {}

  close() {
    this.open = false;
  }

  showModal() {
    this.open = true;
  }
}

const elements = new Map();

function ensureElement(id) {
  if (!elements.has(id)) {
    elements.set(id, new ElementStub(id));
  }
  return elements.get(id);
}

const localStorageStore = new Map();

globalThis.window = {
  location: {
    protocol: "file:",
    href: "file:///tmp/index.html",
    origin: "null",
    hostname: "",
  },
  localStorage: {
    getItem(key) {
      return localStorageStore.has(key) ? localStorageStore.get(key) : null;
    },
    setItem(key, value) {
      localStorageStore.set(key, String(value));
    },
  },
  retainPdfDesktop: {
    platform: "linux",
    async invoke(command, args = {}) {
      if (command === "load_desktop_config") {
        return {
          firstRunCompleted: desktopStore.firstRunCompleted,
          closeToTrayHintShown: desktopStore.closeToTrayHintShown,
          browserConfig: buildBrowserConfig(desktopStore),
          developerConfig: desktopStore.developerConfig,
          runtimeConfig: buildRuntimeConfig(desktopStore),
        };
      }
      if (command === "save_desktop_config") {
        const payload = args?.payload || {};
        Object.assign(desktopStore, {
          firstRunCompleted: !!payload.firstRunCompleted,
          closeToTrayHintShown: !!payload.closeToTrayHintShown,
          ocrProvider: payload.ocrProvider || desktopStore.ocrProvider,
          mineruToken: payload.mineruToken || "",
          paddleToken: payload.paddleToken || "",
          modelApiKey: payload.modelApiKey || "",
          developerConfig: payload.developerConfig || {},
          runtimeConfig: payload.runtimeConfig || {},
        });
        return {
          firstRunCompleted: desktopStore.firstRunCompleted,
          closeToTrayHintShown: desktopStore.closeToTrayHintShown,
          browserConfig: buildBrowserConfig(desktopStore),
          developerConfig: desktopStore.developerConfig,
          runtimeConfig: buildRuntimeConfig(desktopStore),
        };
      }
      throw new Error(`unsupported command: ${command}`);
    },
    async loadDesktopConfig() {
      return this.invoke("load_desktop_config");
    },
    async saveDesktopConfig(payload = {}) {
      return this.invoke("save_desktop_config", { payload });
    },
    onStartupProgress() {
      return () => {};
    },
  },
};

// This is a fake document It's not just about desktop bootstrap My own getElementById——
// bootstrap Regulations features/credentials/domain I will translate the entire text React Import the dependency chain，其中
// sonner In**Top-level module**To execute __insertCSS()：
//     document.head || document.getElementsByTagName("head")[0]
//     document.createElement("style") → head.appendChild(style)
//     style.appendChild(document.createTextNode(code))
// If any of the steps are missing, the script will fail import Stage failure，Instead of jumping to conclusions.
const dispatchedEvents = [];
const documentHead = new ElementStub("", "head");
const documentBody = new ElementStub("", "body");

globalThis.document = {
  head: documentHead,
  body: documentBody,
  documentElement: new ElementStub("", "html"),
  getElementById(id) {
    return ensureElement(id);
  },
  getElementsByTagName(tagName) {
    const name = `${tagName}`.toLowerCase();
    if (name === "head") return [documentHead];
    if (name === "body") return [documentBody];
    return [];
  },
  querySelector() {
    return null;
  },
  querySelectorAll() {
    return [];
  },
  createElement(tagName) {
    return new ElementStub("", tagName);
  },
  createTextNode(data) {
    const node = new ElementStub("", "#text");
    node.textContent = `${data}`;
    return node;
  },
  addEventListener() {},
  removeEventListener() {},
  // openSetupDialog() It is achieved through distribution APP_EVENTS.openBrowserCredentials Open the default window
  // （React Side CredentialsDialog.tsx Monitor it）。 You need to record it in order to make a definitive statement.
  dispatchEvent(event) {
    dispatchedEvents.push({ type: event?.type, detail: event?.detail });
    return true;
  },
};

// ── Subject under test：bootstrapDesktop() ───────────────────────────────────────
//
// This script was originally used to test: `app/desktop/bootstrap.ts` of saveDesktopConfig()。
// During troubleshooting, I found that function**Production never occurs**——entry.tsx Just import bootstrapDesktop，
// And createHomeComposition of saveDesktopConfig The options have no input source，
// The "凭据" function actually uses: composition My own saveDesktopCredentialConfig。
// This function, along with closeSetupDialog / setDesktopBusy All have been deleted.
//
// Currently, we are testing the remaining active paths within this file：Launch desktop detection and open the first window.
// Covering the branch tests/home/credentials-dialog-component.test.mjs
//（"CredentialsDialog：Save(Desktop mode)"）。

const { bootstrapDesktop } = await import("../src/app/desktop/bootstrap.ts");
const { desktopBootstrapState: state } = await import("../src/platform/desktop/state.ts");

// ── Scene 1：First configuration not completed → Lift the first window ──
desktopStore.firstRunCompleted = false;
desktopStore.developerConfig = { workers: 4 };
dispatchedEvents.length = 0;
ensureElement("open-output-btn").classList.add("hidden");

await bootstrapDesktop();

if (state.desktopMode !== true) {
  throw new Error("expected state.desktopMode to be true after bootstrapDesktop");
}
if (state.desktopConfigured !== false) {
  throw new Error("expected state.desktopConfigured to stay false on first run");
}
if (ensureElement("open-output-btn").classList.contains("hidden")) {
  throw new Error("expected showDesktopUi() to unhide #open-output-btn");
}
const setupEvents = dispatchedEvents.filter(
  (e) => e.type === "retainpdf:open-browser-credentials" && e.detail?.setupMode === true,
);
if (setupEvents.length !== 1) {
  throw new Error(
    `expected exactly one setup-dialog event on first run, got ${setupEvents.length}`,
  );
}
if (JSON.stringify(state.developerConfig) !== JSON.stringify({ workers: 4 })) {
  throw new Error(
    `expected developerConfig to propagate, got ${JSON.stringify(state.developerConfig)}`,
  );
}

// ── Scene 2：Initial configuration is complete → Do not pull up the first-row window ──
desktopStore.firstRunCompleted = true;
dispatchedEvents.length = 0;

await bootstrapDesktop();

if (state.desktopConfigured !== true) {
  throw new Error("expected state.desktopConfigured to be true when already configured");
}
if (dispatchedEvents.some((e) => e.type === "retainpdf:open-browser-credentials")) {
  throw new Error("expected no setup-dialog event when first run already completed");
}

// ── Scene 3：The logo wasn't specified，However, all the necessary documents are complete → Don't stop again ──
//
// This is the most frequently used spot by real users，Previously, this was not covered：firstRunCompleted Only in the "Main Gate" area
// Write it only when you click "Save"（persistence.ts of markConfigured），Save from Settings Key I can't write it，
// The configuration file has been rebuilt（Reinstall / Change machine / userData Table of Contents has changed）They will also be lost. Therefore Key Even though everyone is present,
// All the input fields have been pre-filled，Each time I start, I have to go through a check，Force the user to re-enter information that is already displayed on the screen.
desktopStore.firstRunCompleted = false;
desktopStore.ocrProvider = "mineru";
desktopStore.mineruToken = "mineru-token-fixture";
desktopStore.modelApiKey = "translation-key-fixture";
dispatchedEvents.length = 0;

await bootstrapDesktop();

if (state.desktopConfigured !== true) {
  throw new Error("expected credentials alone to count as configured");
}
if (dispatchedEvents.some((e) => e.type === "retainpdf:open-browser-credentials")) {
  throw new Error("expected no setup-dialog event when credentials are already present");
}

// ── Scene 4：The documents only cover half → Still, you need to stop ──
// Only translation Key None OCR Evidence（Or, conversely）Cannot be started，At this point, allowing the action is equivalent to postponing failure until submission time.
desktopStore.mineruToken = "";
dispatchedEvents.length = 0;

await bootstrapDesktop();

if (state.desktopConfigured !== false) {
  throw new Error("expected a half-filled credential set to stay unconfigured");
}
if (dispatchedEvents.filter(
  (e) => e.type === "retainpdf:open-browser-credentials" && e.detail?.setupMode === true,
).length !== 1) {
  throw new Error("expected the setup dialog when OCR credentials are missing");
}

// ── Scene 5：provider Incorrect answers token Don't count ──
// Filled in MinerU But provider I chose the paddle——Still, it's impossible to submit.
desktopStore.ocrProvider = "paddle";
desktopStore.mineruToken = "mineru-token-fixture";
dispatchedEvents.length = 0;

await bootstrapDesktop();

if (state.desktopConfigured !== false) {
  throw new Error("expected a token belonging to another provider not to count");
}

console.log("desktop-first-run-smoke: ok");
