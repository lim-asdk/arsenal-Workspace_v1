const state = {
  data: null,
  setup: null,
  health: null,
  bridge: null,
  bootstrapDone: false,
  bootstrapBusy: false,
  bootstrapStartedAt: 0,
  bootstrapAttempts: 0,
  lastBootstrapError: "",
  bootstrapRetryTimer: null,
  runtimeSyncTimer: null,
  runtimeSyncBusy: false,
  runtimeSyncStartedAt: 0,
};

const els = {
  launchBadge: document.getElementById("launch-badge"),
  launchCopy: document.getElementById("launch-copy"),
  profileSelect: document.getElementById("profile-select"),
  serverSelect: document.getElementById("server-select"),
  profileSummary: document.getElementById("profile-summary"),
  serverSummary: document.getElementById("server-summary"),
  pathsCard: document.getElementById("paths-card"),
  chatLog: document.getElementById("chat-log"),
  messageInput: document.getElementById("message-input"),
  toolList: document.getElementById("tool-list"),
  toolSelect: document.getElementById("tool-select"),
  toolArgs: document.getElementById("tool-args"),
  toolResult: document.getElementById("tool-result"),
  toolEvents: document.getElementById("tool-events"),
  statusPill: document.getElementById("status-pill"),
  toast: document.getElementById("toast"),
  setupSummary: document.getElementById("setup-summary"),
  setupProfilePath: document.getElementById("setup-profile-path"),
  setupServerPath: document.getElementById("setup-server-path"),
  profileEditor: document.getElementById("profile-json-editor"),
  serverEditor: document.getElementById("server-json-editor"),
};

function sleep(ms) {
  return new Promise((resolve) => window.setTimeout(resolve, ms));
}

function withTimeout(promise, timeoutMs, label) {
  return Promise.race([
    promise,
    new Promise((_, reject) => {
      window.setTimeout(() => {
        reject(new Error(label));
      }, timeoutMs);
    }),
  ]);
}

function clearRuntimeSyncTimer() {
  if (state.runtimeSyncTimer) {
    window.clearInterval(state.runtimeSyncTimer);
    state.runtimeSyncTimer = null;
  }
  state.runtimeSyncStartedAt = 0;
}

function clearBootstrapRetryTimer() {
  if (state.bootstrapRetryTimer) {
    window.clearTimeout(state.bootstrapRetryTimer);
    state.bootstrapRetryTimer = null;
  }
}

function showToast(message, kind = "info") {
  els.toast.textContent = message;
  els.toast.className = `toast ${kind}`;
  window.setTimeout(() => {
    els.toast.className = "toast hidden";
  }, 2800);
}

function escapeHtml(value) {
  return String(value)
    .replaceAll("&", "&amp;")
    .replaceAll("<", "&lt;")
    .replaceAll(">", "&gt;");
}

async function protect(action, fallbackMessage) {
  try {
    return await action();
  } catch (error) {
    showToast(error.message || fallbackMessage, "error");
    return null;
  }
}

function createPywebviewBridge(api) {
  return {
    kind: "desktop",
    async get_health() {
      if (typeof api.get_health === "function") {
        return await api.get_health();
      }
      return {
        status: "ok",
        launch_mode: "desktop",
        launch_label: "Desktop v0.1",
        transport: "pywebview",
      };
    },
    get_bootstrap_state: (...args) => api.get_bootstrap_state(...args),
    refresh_state: (...args) => api.refresh_state(...args),
    set_active_profile: (...args) => api.set_active_profile(...args),
    connect_server: (...args) => api.connect_server(...args),
    disconnect_server: (...args) => api.disconnect_server(...args),
    test_server: (...args) => api.test_server(...args),
    test_profile: (...args) => api.test_profile(...args),
    send_message: (...args) => api.send_message(...args),
    clear_conversation: (...args) => api.clear_conversation(...args),
    get_setup_bundle: (...args) => api.get_setup_bundle(...args),
    save_profile_json: (...args) => api.save_profile_json(...args),
    save_server_json: (...args) => api.save_server_json(...args),
    import_legacy_grok_profile: (...args) => api.import_legacy_grok_profile(...args),
    call_tool: (...args) => api.call_tool(...args),
  };
}

function createHttpBridge(baseUrl) {
  async function request(path, options = {}) {
    const response = await fetch(`${baseUrl}${path}`, {
      headers: {
        Accept: "application/json",
        "Content-Type": "application/json",
      },
      ...options,
    });

    const text = await response.text();
    const contentType = response.headers.get("content-type") || "";
    if (text && !contentType.includes("application/json")) {
      const preview = text.trim().slice(0, 120);
      throw new Error(
        `Workspace API returned non-JSON from ${path} (${response.status} ${response.statusText}). ` +
          `Body starts with: ${preview}`
      );
    }
    const payload = text ? JSON.parse(text) : {};
    if (!response.ok) {
      throw new Error(payload.message || payload.detail || `HTTP ${response.status}`);
    }
    return payload;
  }

  return {
    kind: "browser",
    get_health: () => request("/api/health"),
    get_bootstrap_state: () => request("/api/bootstrap-state"),
    refresh_state: () => request("/api/refresh-state", { method: "POST", body: "{}" }),
    set_active_profile: (profileId) =>
      request("/api/profiles/active", {
        method: "POST",
        body: JSON.stringify({ profile_id: profileId }),
      }),
    connect_server: (serverId) => request(`/api/servers/${encodeURIComponent(serverId)}/connect`, {
      method: "POST",
      body: "{}",
    }),
    disconnect_server: (serverId) => request(`/api/servers/${encodeURIComponent(serverId)}/disconnect`, {
      method: "POST",
      body: "{}",
    }),
    test_server: (serverId) => request(`/api/servers/${encodeURIComponent(serverId)}/test`, {
      method: "POST",
      body: "{}",
    }),
    test_profile: (profileId) => request(`/api/profiles/${encodeURIComponent(profileId)}/test`, {
      method: "POST",
      body: "{}",
    }),
    send_message: (text) =>
      request("/api/chat/send", {
        method: "POST",
        body: JSON.stringify({ text }),
      }),
    clear_conversation: () => request("/api/chat/clear", { method: "POST", body: "{}" }),
    get_setup_bundle: (profileId, serverId) => {
      const query = new URLSearchParams();
      if (profileId) {
        query.set("profile_id", profileId);
      }
      if (serverId) {
        query.set("server_id", serverId);
      }
      const suffix = query.toString() ? `?${query.toString()}` : "";
      return request(`/api/setup-bundle${suffix}`);
    },
    save_profile_json: (jsonText) =>
      request("/api/setup/profile-json", {
        method: "POST",
        body: JSON.stringify({ json_text: jsonText }),
      }),
    save_server_json: (serverId, jsonText) =>
      request("/api/setup/server-json", {
        method: "POST",
        body: JSON.stringify({ server_id: serverId, json_text: jsonText }),
      }),
    import_legacy_grok_profile: () =>
      request("/api/setup/import-legacy-grok", { method: "POST", body: "{}" }),
    call_tool: (toolName, argumentsText, serverId) =>
      request("/api/tools/call", {
        method: "POST",
        body: JSON.stringify({
          tool_name: toolName,
          arguments_text: argumentsText,
          server_id: serverId || null,
        }),
      }),
  };
}

function isDesktopShellExpected() {
  const query = new URLSearchParams(window.location.search);
  if (query.get("desktop") === "1") {
    return true;
  }
  return window.navigator.userAgent.toLowerCase().includes("pywebview");
}

function getCandidateBridge() {
  if (window.pywebview?.api) {
    return createPywebviewBridge(window.pywebview.api);
  }

  // Only browser/server mode should fall back to the HTTP bridge. In the
  // desktop shell we must wait for pywebview.api instead of calling the page
  // origin, which can return HTML and look like broken JSON.
  if (window.pywebview || isDesktopShellExpected()) {
    return null;
  }

  if (window.location.protocol.startsWith("http")) {
    if (!window.__limWorkspaceHttpBridge) {
      window.__limWorkspaceHttpBridge = createHttpBridge(window.location.origin);
    }
    return window.__limWorkspaceHttpBridge;
  }

  return null;
}

async function waitForApi(maxWaitMs = 30000) {
  if (
    state.bridge &&
    !(state.bridge.kind === "browser" && isDesktopShellExpected())
  ) {
    return state.bridge;
  }

  if (state.bridge?.kind === "browser" && isDesktopShellExpected()) {
    state.bridge = null;
  }

  const started = Date.now();
  while (Date.now() - started < maxWaitMs) {
    const bridge = getCandidateBridge();
    if (bridge) {
      state.bridge = bridge;
      return bridge;
    }
    await sleep(150);
  }
  throw new Error("Workspace bridge did not become ready in time.");
}

// pywebview desktop calls are more reliable when requested sequentially
// instead of in parallel during early startup.
async function loadBootstrapPayload(api, serverId) {
  const health = await api.get_health();
  const bootstrapState = await api.get_bootstrap_state();
  const setupBundle = await api.get_setup_bundle(undefined, serverId);
  return { health, bootstrapState, setupBundle };
}

async function loadRuntimeSnapshot(api) {
  const health = await api.get_health();
  const bootstrapState = await api.get_bootstrap_state();
  return { health, bootstrapState };
}

function getMcpSummaryCounts() {
  const mcp = state.health?.mcp || {};
  const serverStates = state.data?.servers || [];
  const connected = Number.isFinite(mcp.connected_servers)
    ? mcp.connected_servers
    : serverStates.filter((server) => server.status === "connected").length;
  const connecting = Number.isFinite(mcp.connecting_servers)
    ? mcp.connecting_servers
    : serverStates.filter((server) => server.status === "connecting").length;
  const failed = Number.isFinite(mcp.failed_servers)
    ? mcp.failed_servers
    : serverStates.filter((server) => server.status === "error").length;
  const configured = Number.isFinite(mcp.configured_servers)
    ? mcp.configured_servers
    : serverStates.length;
  return { connected, connecting, failed, configured };
}

function formatMcpSummaryText() {
  const { configured, connected, connecting, failed } = getMcpSummaryCounts();
  if (configured <= 0) {
    return "No MCP servers configured";
  }
  const parts = [`${connected} connected`];
  if (connecting > 0) {
    parts.push(`${connecting} connecting`);
  }
  if (failed > 0) {
    parts.push(`${failed} failed`);
  }
  return parts.join(", ");
}

function renderLaunchInfo() {
  const health = state.health || {};
  const launchMode = health.launch_mode || (state.bridge?.kind === "browser" ? "browser-server" : "desktop");
  const isBrowser = launchMode === "browser-server";
  const launchLabel = health.launch_label || (isBrowser ? "Browser v0.1" : "Desktop v0.1");
  const launchCopy = isBrowser
    ? `Chrome / Browser launcher ready at ${health.server_url || window.location.origin}`
    : "Embedded desktop shell running through pywebview.";
  const mcpSummary = formatMcpSummaryText();

  els.launchBadge.textContent = launchLabel;
  els.launchCopy.textContent = mcpSummary ? `${launchCopy} MCP status: ${mcpSummary}.` : launchCopy;
  document.title = isBrowser ? "Lim Workspace Browser" : "Lim Workspace Desktop";
}

function renderBootstrapError(message) {
  els.launchBadge.textContent = "Startup error";
  els.launchCopy.textContent = message;
  els.statusPill.textContent = "Startup error";
  els.chatLog.innerHTML = `
    <article class="message assistant">
      <div class="message-meta">System</div>
      <div class="message-body">${escapeHtml(message)}</div>
    </article>
  `;
}

function renderBootstrapWaiting(message) {
  els.launchBadge.textContent = "Starting";
  els.launchCopy.textContent = message;
  els.statusPill.textContent = "Starting";
}

function renderProfiles() {
  const profiles = state.data.profiles || [];
  const previousValue = els.profileSelect.value || state.data.active_profile_id;

  els.profileSelect.innerHTML = profiles.length
    ? profiles
        .map((profile) => {
          const selected = profile.id === previousValue ? "selected" : "";
          return `<option value="${profile.id}" ${selected}>${escapeHtml(
            profile.label
          )} (${escapeHtml(profile.model)})</option>`;
        })
        .join("")
    : "<option value=''>No profile</option>";

  const active = profiles.find((profile) => profile.id === els.profileSelect.value)
    || profiles.find((profile) => profile.id === state.data.active_profile_id)
    || null;

  if (!active) {
    els.profileSummary.innerHTML = "<p class='muted'>활성 AI 프로필이 없습니다.</p>";
    return;
  }

  els.profileSummary.innerHTML = `
    <div class="stat-line"><span>Provider</span><strong>${escapeHtml(active.provider)}</strong></div>
    <div class="stat-line"><span>Model</span><strong>${escapeHtml(active.model)}</strong></div>
    <div class="stat-line"><span>API Key</span><strong>${active.has_api_key ? "Configured" : "Missing"}</strong></div>
    <div class="stat-line"><span>Base URL</span><strong>${escapeHtml(active.resolved_base_url || active.base_url || "-")}</strong></div>
  `;
}

function renderServers() {
  const servers = state.data.servers || [];
  const previousValue = els.serverSelect.value || servers[0]?.id || "";

  els.serverSelect.innerHTML = servers.length
    ? servers
        .map((server) => {
          const selected = server.id === previousValue ? "selected" : "";
          return `<option value="${server.id}" ${selected}>${escapeHtml(
            server.label
          )} (${escapeHtml(server.transport)})</option>`;
        })
        .join("")
    : "<option value=''>No server</option>";

  const selected = servers.find((server) => server.id === els.serverSelect.value)
    || servers[0]
    || null;

  if (!selected) {
    els.serverSummary.innerHTML = "<p class='muted'>설정된 MCP 서버가 없습니다.</p>";
    return;
  }

  els.serverSummary.innerHTML = `
    <div class="stat-line"><span>Status</span><strong>${escapeHtml(selected.status)}</strong></div>
    <div class="stat-line"><span>Transport</span><strong>${escapeHtml(selected.transport)}</strong></div>
    <div class="stat-line"><span>Tools</span><strong>${selected.tool_count}</strong></div>
    <div class="stat-line"><span>Source</span><strong>${escapeHtml(selected.display_source_path || selected.source_path)}</strong></div>
    ${selected.error_message ? `<p class="error-text">${escapeHtml(selected.error_message)}</p>` : ""}
  `;
}

function renderChat() {
  const messages = state.data.messages || [];
  if (!messages.length) {
    els.chatLog.innerHTML = `
      <article class="message assistant">
        <div class="message-meta">System</div>
        <div class="message-body">
          워크스페이스가 준비되었습니다. 먼저 Setup Studio에서 AI/MCP JSON을 확인하고,
          이어서 AI 연결 테스트와 MCP 연결을 점검하세요.
        </div>
      </article>
    `;
    return;
  }

  els.chatLog.innerHTML = messages
    .map(
      (message) => `
        <article class="message ${escapeHtml(message.role)}">
          <div class="message-meta">${escapeHtml(message.role)}</div>
          <div class="message-body">${escapeHtml(message.content)}</div>
        </article>
      `
    )
    .join("");
  els.chatLog.scrollTop = els.chatLog.scrollHeight;
}

function renderTools() {
  const tools = state.data.tools || [];
  els.toolList.innerHTML = tools.length
    ? tools
        .map(
          (tool) => `
            <article class="tool-card">
              <div class="tool-top">
                <strong>${escapeHtml(tool.name)}</strong>
                <span>${escapeHtml(tool.server_label)}</span>
              </div>
              <p>${escapeHtml((tool.description || "").trim() || "설명이 없습니다.")}</p>
            </article>
          `
        )
        .join("")
    : "<p class='muted'>현재 연결된 툴이 없습니다.</p>";

  const previousTool = els.toolSelect.value;
  els.toolSelect.innerHTML = tools.length
    ? tools
        .map((tool) => {
          const selected = tool.name === previousTool ? "selected" : "";
          return `<option value="${tool.name}" data-server="${tool.server_id}" ${selected}>${escapeHtml(
            tool.name
          )} (${escapeHtml(tool.server_label)})</option>`;
        })
        .join("")
    : "<option value=''>No tool</option>";

  const selectedTool = tools.find((tool) => tool.name === els.toolSelect.value) || tools[0];
  if (!selectedTool) {
    els.toolArgs.value = "{}";
    return;
  }

  const schema = selectedTool.inputSchema || { properties: {} };
  const sampleArgs = {};
  Object.keys(schema.properties || {}).forEach((key) => {
    sampleArgs[key] = key === "ticker" ? "AAPL" : "";
  });

  if (!els.toolArgs.dataset.userEdited) {
    els.toolArgs.value = JSON.stringify(sampleArgs, null, 2);
  }
}

function renderToolEvents() {
  const events = state.data.tool_events || [];
  els.toolEvents.innerHTML = events.length
    ? events
        .map(
          (event) => `
            <article class="event-card">
              <div class="tool-top">
                <strong>${escapeHtml(event.tool_name)}</strong>
                <span>${escapeHtml(event.server_label)}</span>
              </div>
              <pre>${escapeHtml(event.result_preview || "")}</pre>
            </article>
          `
        )
        .join("")
    : "<p class='muted'>아직 실행된 툴 이벤트가 없습니다.</p>";
}

function renderPaths() {
  const paths = state.data.config_paths || {};
  els.pathsCard.innerHTML = `
    <div class="stat-line"><span>Public Profiles</span><strong>${escapeHtml(paths.public_profiles || "-")}</strong></div>
    <div class="stat-line"><span>Public MCP</span><strong>${escapeHtml(paths.public_mcp || "-")}</strong></div>
    <div class="stat-line"><span>Local Profiles</span><strong>${escapeHtml(paths.local_profiles || "-")}</strong></div>
    <div class="stat-line"><span>Local MCP</span><strong>${escapeHtml(paths.local_mcp || "-")}</strong></div>
  `;
}

function renderSetup() {
  const setup = state.setup;
  if (!setup) {
    els.setupSummary.innerHTML = "<p class='muted'>셋업 정보를 불러오는 중입니다.</p>";
    return;
  }

  const summary = state.data?.setup || {};
  const warnings = state.data?.config_warnings || [];
  const mcp = getMcpSummaryCounts();
  const failedServers = (state.data?.servers || []).filter((server) => server.status === "error");
  const warningHtml = warnings.length
    ? `
      <div class="warning-block">
        <p class="warning-title">Config Warnings</p>
        ${warnings
          .map(
            (warning) => `
              <p class="warning-text">
                <strong>${escapeHtml(warning.display_path || warning.path || "unknown")}</strong><br>
                ${escapeHtml(warning.message || "Unknown configuration warning")}
              </p>
            `
          )
          .join("")}
      </div>
    `
    : "";
  const startupHtml = mcp.connecting > 0 || mcp.failed > 0
    ? `
      <div class="warning-block">
        <p class="warning-title">MCP Startup</p>
        <p class="warning-text">
          ${mcp.connected}/${mcp.configured} MCP servers are ready. The workspace stays usable while the remaining servers retry in the background.
        </p>
        ${mcp.connecting > 0 ? `<p class="warning-text"><strong>Connecting:</strong> ${mcp.connecting}</p>` : ""}
        ${failedServers.length
          ? failedServers
              .map(
                (server) => `
                  <p class="warning-text">
                    <strong>${escapeHtml(server.label || server.id || "Unknown server")}</strong><br>
                    ${escapeHtml(server.error_message || "MCP connection failed")}
                  </p>
                `
              )
              .join("")
          : ""}
      </div>
    `
    : "";
  els.setupSummary.innerHTML = `
    <div class="stat-line"><span>Profile File</span><strong>${escapeHtml(summary.profile_path || "없음")}</strong></div>
    <div class="stat-line"><span>MCP File</span><strong>${escapeHtml(summary.server_path || "없음")}</strong></div>
    <div class="stat-line"><span>Legacy Import</span><strong>${summary.legacy_import_available ? "Available" : "Unavailable"}</strong></div>
    <div class="stat-line"><span>MCP Startup</span><strong>${escapeHtml(formatMcpSummaryText())}</strong></div>
    ${startupHtml}
    ${warningHtml}
  `;

  els.setupProfilePath.textContent = setup.profile?.display_path || setup.profile?.path || "No profile JSON loaded";
  els.setupServerPath.textContent = setup.server?.display_path || setup.server?.path || "No MCP JSON loaded";

  setEditorValue(els.profileEditor, setup.profile?.json_text || "");
  setEditorValue(els.serverEditor, setup.server?.json_text || "");
}

function renderStatus() {
  const active = (state.data.profiles || []).find(
    (profile) => profile.id === state.data.active_profile_id
  );
  const mcp = getMcpSummaryCounts();
  const toolCount = (state.data.tools || []).length;
  const profileState = active?.has_api_key ? "AI Ready" : "AI Key Missing";
  const parts = [`${mcp.connected} connected`];
  if (mcp.connecting > 0) {
    parts.push(`${mcp.connecting} connecting`);
  }
  if (mcp.failed > 0) {
    parts.push(`${mcp.failed} failed`);
  }
  els.statusPill.textContent = `${profileState} / MCP ${parts.join(", ")} / Tools ${toolCount}`;
}

async function syncRuntimeSnapshot() {
  if (state.runtimeSyncBusy || !state.bootstrapDone) {
    return;
  }
  if (!state.bridge) {
    return;
  }

  state.runtimeSyncBusy = true;
  try {
    const api = state.bridge;
    const snapshot = await withTimeout(
      loadRuntimeSnapshot(api),
      8000,
      "Runtime sync timed out while waiting for the desktop bridge."
    );
    state.health = snapshot.health;
    state.data = snapshot.bootstrapState;
    render();
  } catch (error) {
    // Keep the UI usable even if one background sync tick fails.
  } finally {
    state.runtimeSyncBusy = false;
    const { connecting } = getMcpSummaryCounts();
    if (connecting <= 0 || Date.now() - state.runtimeSyncStartedAt > 60000) {
      clearRuntimeSyncTimer();
    }
  }
}

function startRuntimeSync() {
  const { connecting } = getMcpSummaryCounts();
  if (connecting <= 0) {
    clearRuntimeSyncTimer();
    return;
  }
  if (state.runtimeSyncTimer) {
    return;
  }

  state.runtimeSyncStartedAt = Date.now();
  state.runtimeSyncTimer = window.setInterval(() => {
    void syncRuntimeSnapshot();
  }, 2000);
  void syncRuntimeSnapshot();
}

function setEditorValue(editor, value) {
  if (!editor.dataset.userEdited) {
    editor.value = value;
  }
}

function render() {
  if (!state.data) {
    return;
  }

  renderLaunchInfo();
  renderProfiles();
  renderServers();
  renderChat();
  renderTools();
  renderToolEvents();
  renderPaths();
  renderSetup();
  renderStatus();
  startRuntimeSync();

  window.__limWorkspaceReady = true;
  window.__limWorkspaceState = state.data;
  window.__limWorkspaceSetup = state.setup;
  window.__limWorkspaceHealth = state.health;
  window.__limWorkspaceBridgeMode = state.health?.launch_mode || state.bridge?.kind || "unknown";
}

async function refreshSetupBundle() {
  const result = await protect(async () => {
    const api = await waitForApi();
    const profileId = state.data?.active_profile_id;
    const serverId = els.serverSelect.value || undefined;
    return await api.get_setup_bundle(profileId, serverId);
  }, "셋업 JSON을 불러오지 못했습니다.");
  if (result) {
    state.setup = result;
  }
}

async function bootstrap() {
  if (state.bootstrapDone || state.bootstrapBusy) {
    return;
  }
  state.bootstrapBusy = true;
  state.bootstrapAttempts += 1;
  if (!state.bootstrapStartedAt) {
    state.bootstrapStartedAt = Date.now();
  }
  clearBootstrapRetryTimer();

  const result = await protect(async () => {
    const api = await waitForApi(8000);
    const serverId = els.serverSelect.value || undefined;
    return await withTimeout(
      loadBootstrapPayload(api, serverId),
      12000,
      "Desktop bootstrap timed out while loading the initial workspace state."
    );
  }, "초기 로딩에 실패했습니다.");

  if (!result) {
    if (state.bridge?.kind === "browser" && isDesktopShellExpected()) {
      state.bridge = null;
    }
    state.lastBootstrapError = els.toast.textContent || "Bootstrap failed";
    window.__limWorkspaceBootstrapDebug = {
      attempts: state.bootstrapAttempts,
      lastError: state.lastBootstrapError,
    };
    const elapsedMs = Date.now() - state.bootstrapStartedAt;
    if (elapsedMs < 180000) {
      renderBootstrapWaiting(
        "Lim Workspace is still starting. Waiting for the desktop bridge and MCP servers to finish connecting."
      );
      state.bootstrapRetryTimer = window.setTimeout(() => {
        state.bootstrapBusy = false;
        void bootstrap();
      }, 2000);
    } else {
      renderBootstrapError(
        "Lim Workspace desktop startup did not finish. Check pywebview, local MCP launch, and permissions, then restart."
      );
    }
    state.bootstrapBusy = false;
    return;
  }

  state.health = result.health;
  state.data = result.bootstrapState;
  state.setup = result.setupBundle;
  state.bootstrapDone = true;
  state.bootstrapBusy = false;
  state.lastBootstrapError = "";
  clearBootstrapRetryTimer();
  render();
  window.__limWorkspaceBootstrapDebug = {
    attempts: state.bootstrapAttempts,
    lastError: "",
  };
  const hasMcpWarnings = (result.health?.mcp?.failed_servers || 0) > 0;
  showToast(
    hasMcpWarnings ? "Lim Workspace is ready with MCP warnings." : "Lim Workspace is ready.",
    hasMcpWarnings ? "info" : "success"
  );
}

async function refreshAll() {
  const result = await protect(async () => {
    const api = await waitForApi();
    const refreshed = await api.refresh_state();
    const health = await api.get_health();
    return { health, refreshed };
  }, "JSON 설정을 다시 불러오지 못했습니다.");
  if (!result) {
    return;
  }
  state.health = result.health;
  state.data = result.refreshed;
  delete els.profileEditor.dataset.userEdited;
  delete els.serverEditor.dataset.userEdited;
  await refreshSetupBundle();
  render();
  showToast("JSON 설정을 다시 불러왔습니다.", "success");
}

async function sendMessage() {
  const text = els.messageInput.value.trim();
  if (!text) {
    showToast("메시지를 입력해 주세요.", "error");
    return;
  }

  const result = await protect(async () => {
    const api = await waitForApi();
    return await api.send_message(text);
  }, "메시지 전송에 실패했습니다.");
  if (!result) {
    return;
  }
  if (result.status !== "ok") {
    showToast(result.message || "메시지 전송에 실패했습니다.", "error");
    return;
  }

  els.messageInput.value = "";
  state.data = result.state;
  render();
}

async function testActiveProfile() {
  const profileId = els.profileSelect.value;
  const result = await protect(async () => {
    const api = await waitForApi();
    return await api.test_profile(profileId);
  }, "AI 연결 테스트에 실패했습니다.");
  if (!result) {
    return;
  }
  if (result.status !== "ok") {
    showToast(result.message || "AI 연결 테스트에 실패했습니다.", "error");
    return;
  }
  showToast(`AI 응답: ${result.result.message}`, "success");
}

async function testSelectedServer() {
  const serverId = els.serverSelect.value;
  const result = await protect(async () => {
    const api = await waitForApi();
    return await api.test_server(serverId);
  }, "MCP 서버 테스트에 실패했습니다.");
  if (!result) {
    return;
  }
  if (result.status !== "ok") {
    showToast(result.message || "MCP 서버 테스트에 실패했습니다.", "error");
    return;
  }
  state.data = result.state;
  if (result.health) {
    state.health = result.health;
  }
  await refreshSetupBundle();
  render();
  showToast(`MCP 도구 ${result.server.tool_count}개 확인`, "success");
}

async function connectSelectedServer() {
  const serverId = els.serverSelect.value;
  const result = await protect(async () => {
    const api = await waitForApi();
    return await api.connect_server(serverId);
  }, "서버 연결에 실패했습니다.");
  if (!result) {
    return;
  }
  if (result.status !== "ok") {
    showToast(result.message || "서버 연결에 실패했습니다.", "error");
    return;
  }
  state.data = result.state;
  if (result.health) {
    state.health = result.health;
  }
  await refreshSetupBundle();
  render();
  showToast("서버 연결을 시도했습니다.", "success");
}

async function disconnectSelectedServer() {
  const serverId = els.serverSelect.value;
  const result = await protect(async () => {
    const api = await waitForApi();
    return await api.disconnect_server(serverId);
  }, "서버 해제에 실패했습니다.");
  if (!result) {
    return;
  }
  if (result.status !== "ok") {
    showToast(result.message || "서버 해제에 실패했습니다.", "error");
    return;
  }
  state.data = result.state;
  if (result.health) {
    state.health = result.health;
  }
  await refreshSetupBundle();
  render();
  showToast("서버 연결을 해제했습니다.");
}

async function runSelectedTool() {
  const toolName = els.toolSelect.value;
  const option = els.toolSelect.options[els.toolSelect.selectedIndex];
  const serverId = option?.dataset.server;
  const result = await protect(async () => {
    const api = await waitForApi();
    return await api.call_tool(toolName, els.toolArgs.value, serverId);
  }, "툴 실행에 실패했습니다.");
  if (!result) {
    return;
  }
  if (result.status !== "ok") {
    showToast(result.message || "툴 실행에 실패했습니다.", "error");
    return;
  }
  els.toolResult.textContent = result.result.content_text || JSON.stringify(result.result.content_json, null, 2);
  state.data = result.state;
  render();
  showToast("툴 실행 완료", "success");
}

async function saveProfileJson() {
  const result = await protect(async () => {
    const api = await waitForApi();
    return await api.save_profile_json(els.profileEditor.value);
  }, "AI JSON 저장에 실패했습니다.");
  if (!result) {
    return;
  }
  if (result.status !== "ok") {
    showToast(result.message || "AI JSON 저장에 실패했습니다.", "error");
    return;
  }
  delete els.profileEditor.dataset.userEdited;
  state.data = result.state;
  state.setup = result.setup;
  if (result.health) {
    state.health = result.health;
  }
  render();
  showToast("AI JSON 저장 완료", "success");
}

async function saveServerJson() {
  const serverId = els.serverSelect.value;
  const result = await protect(async () => {
    const api = await waitForApi();
    return await api.save_server_json(serverId, els.serverEditor.value);
  }, "MCP JSON 저장에 실패했습니다.");
  if (!result) {
    return;
  }
  if (result.status !== "ok") {
    showToast(result.message || "MCP JSON 저장에 실패했습니다.", "error");
    return;
  }
  delete els.serverEditor.dataset.userEdited;
  state.data = result.state;
  state.setup = result.setup;
  if (result.health) {
    state.health = result.health;
  }
  render();
  showToast("MCP JSON 저장 완료", "success");
}

async function importLegacyGrok() {
  const result = await protect(async () => {
    const api = await waitForApi();
    return await api.import_legacy_grok_profile();
  }, "기존 Grok 가져오기에 실패했습니다.");
  if (!result) {
    return;
  }
  if (result.status !== "ok") {
    showToast(result.message || "기존 Grok 가져오기에 실패했습니다.", "error");
    return;
  }
  delete els.profileEditor.dataset.userEdited;
  state.data = result.state;
  state.setup = result.setup;
  if (result.health) {
    state.health = result.health;
  }
  render();
  showToast("기존 Grok 로컬 설정을 가져왔습니다.", "success");
}

document.getElementById("refresh-btn").addEventListener("click", refreshAll);
document.getElementById("clear-btn").addEventListener("click", async () => {
  const result = await protect(async () => {
    const api = await waitForApi();
    return await api.clear_conversation();
  }, "대화를 비우지 못했습니다.");
  if (!result) {
    return;
  }
  state.data = result.state;
  render();
  showToast("대화를 비웠습니다.");
});
document.getElementById("send-btn").addEventListener("click", sendMessage);
document.getElementById("test-ai-btn").addEventListener("click", testActiveProfile);
document.getElementById("test-server-btn").addEventListener("click", testSelectedServer);
document.getElementById("connect-server-btn").addEventListener("click", connectSelectedServer);
document.getElementById("disconnect-server-btn").addEventListener("click", disconnectSelectedServer);
document.getElementById("run-tool-btn").addEventListener("click", runSelectedTool);
document.getElementById("setup-refresh-btn").addEventListener("click", async () => {
  delete els.profileEditor.dataset.userEdited;
  delete els.serverEditor.dataset.userEdited;
  await refreshSetupBundle();
  render();
  showToast("셋업 JSON을 다시 불러왔습니다.", "success");
});
document.getElementById("save-profile-btn").addEventListener("click", saveProfileJson);
document.getElementById("save-server-btn").addEventListener("click", saveServerJson);
document.getElementById("setup-import-btn").addEventListener("click", importLegacyGrok);

els.profileSelect.addEventListener("change", async (event) => {
  const profileId = event.target.value;
  const result = await protect(async () => {
    const api = await waitForApi();
    return await api.set_active_profile(profileId);
  }, "활성 프로필 전환에 실패했습니다.");
  if (!result) {
    return;
  }
  state.data.active_profile_id = profileId;
  delete els.profileEditor.dataset.userEdited;
  await refreshSetupBundle();
  render();
});

els.serverSelect.addEventListener("change", async () => {
  delete els.serverEditor.dataset.userEdited;
  await refreshSetupBundle();
  render();
});

els.toolSelect.addEventListener("change", () => {
  delete els.toolArgs.dataset.userEdited;
  renderTools();
});

els.toolArgs.addEventListener("input", () => {
  els.toolArgs.dataset.userEdited = "true";
});

els.profileEditor.addEventListener("input", () => {
  els.profileEditor.dataset.userEdited = "true";
});

els.serverEditor.addEventListener("input", () => {
  els.serverEditor.dataset.userEdited = "true";
});

els.messageInput.addEventListener("keydown", (event) => {
  if (event.key === "Enter" && (event.ctrlKey || event.metaKey)) {
    sendMessage();
  }
});

window.addEventListener("pywebviewready", bootstrap);
window.addEventListener("load", () => {
  window.setTimeout(bootstrap, 200);
});
