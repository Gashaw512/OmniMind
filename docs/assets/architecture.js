(() => {
  const root = document.querySelector("[data-omnimind-architecture]");
  if (!root) return;

  const flows = {
    setup: {
      status: "Implemented",
      summary: "A server-side application authenticates to OmniMind; an optional user token is verified separately against server-configured identity settings.",
      steps: [
        { text: "The application backend uses the bootstrap credential to create an organization and receive an initial API key.", nodes: ["app", "api-key"], links: ["app-key"] },
        { text: "Normal API calls carry the scoped application key in Authorization; this identifies the application credential, not the end user.", nodes: ["app", "api-key"], links: ["app-key"] },
        { text: "When supplied, the separate user token is checked against the configured issuer, audience, client binding, and JWKS before the user is accepted.", nodes: ["api-key", "user-identity", "audit"], links: ["key-policy", "identity-governance"] },
      ],
    },
    ingestion: {
      status: "Implemented",
      summary: "The API stores an uploaded document version and durable job; a separate worker extracts and chunks text for keyword search.",
      steps: [
        { text: "An application uploads a supported file through the versioned REST API using a key with knowledge:write.", nodes: ["app", "api-key", "ingestion"], links: ["app-key", "policy-knowledge"] },
        { text: "The API stores the original in the shared local file volume and commits the version, ingestion job, and audit event to PostgreSQL.", nodes: ["ingestion", "tenant-policy", "audit", "lifecycle"], links: ["policy-knowledge", "knowledge-governance"] },
        { text: "The worker claims a durable job, extracts and normalizes text, then writes version-bound chunks under tenant context.", nodes: ["ingestion", "tenant-policy", "lifecycle"], links: ["policy-knowledge", "knowledge-governance"] },
        { text: "After processing succeeds, PostgreSQL full-text search can return the current version's matching chunks and source metadata.", nodes: ["keyword", "tenant-policy", "app"], links: ["policy-knowledge", "knowledge-app"] },
      ],
    },
    retrieval: {
      status: "Partial",
      summary: "Current retrieval enforces API-key scopes and tenant/workspace RLS, but does not filter by verified user, group, or document grants.",
      steps: [
        { text: "The API authenticates the application key and checks the search:read scope.", nodes: ["app", "api-key"], links: ["app-key"] },
        { text: "PostgreSQL RLS applies organization and optional workspace scope to visible records.", nodes: ["api-key", "tenant-policy"], links: ["key-policy"] },
        { text: "PostgreSQL ranks full-text matches only among rows visible under that tenant/workspace boundary.", nodes: ["tenant-policy", "keyword"], links: ["policy-knowledge"] },
        { text: "A verified end-user identity does not narrow results yet; user-level permission-aware retrieval is planned.", nodes: ["user-identity", "user-policy", "keyword"], links: ["trust-user", "policy-knowledge"] },
      ],
    },
    rejection: {
      status: "Implemented",
      summary: "A supplied invalid user token is rejected instead of falling back to key-only access, and the check is audited with a reason code.",
      steps: [
        { text: "The application key is authenticated first, then the API receives a user token in the dedicated identity header.", nodes: ["app", "api-key", "user-identity"], links: ["app-key", "key-policy"] },
        { text: "Signature, required claims, issuer, audience, expiry, not-before time, or client binding fails verification.", nodes: ["user-identity", "tenant-policy"], links: ["key-policy", "trust-user"] },
        { text: "The request is denied with HTTP 401 and a safe identity reason code is written to the audit log.", nodes: ["user-identity", "audit"], links: ["identity-governance"] },
        { text: "A disabled or unlinked user is also denied on the next request; no user token retains the existing key-only behavior.", nodes: ["user-identity", "tenant-policy", "audit"], links: ["trust-user", "identity-governance"] },
      ],
    },
    delegation: {
      status: "Planned",
      summary: "OmniMind does not implement agent identity or delegation; an authenticated application must not implicitly confer its user's authority on an agent.",
      steps: [
        { text: "A future integration will distinguish the host application, agent workload, and end user as separate principals.", nodes: ["app", "api-key", "delegation"], links: ["app-key"] },
        { text: "A future short-lived, audience-bound delegation will bind the user and application to the specific agent operation.", nodes: ["user-identity", "delegation", "tenant-policy"], links: ["trust-user", "key-policy"] },
        { text: "Policy must authorize the delegated read before retrieval; prompt text and tool choice cannot grant additional authority.", nodes: ["delegation", "user-policy", "tenant-policy", "keyword"], links: ["policy-knowledge"] },
        { text: "Tool execution and business writes remain unavailable until explicit scopes, policy checks, and approval behavior are implemented.", nodes: ["delegation", "agents", "audit"], links: ["identity-governance"] },
      ],
    },
    revocation: {
      status: "Partial / planned",
      summary: "Key revocation and user deactivation exist. Fine-grained document grants and their immediate revocation enforcement do not exist yet.",
      steps: [
        { text: "Today, revoking an API key prevents that application credential from authenticating on later requests.", nodes: ["api-key", "lifecycle"], links: ["key-policy", "identity-governance"] },
        { text: "Today, disabling a linked user makes a later request carrying that user's token fail identity checks.", nodes: ["user-identity", "lifecycle", "audit"], links: ["identity-governance"] },
        { text: "There is no document grant to revoke today, so user-specific resource revocation is not implemented.", nodes: ["user-policy", "lifecycle"], links: ["policy-knowledge"] },
        { text: "Planned enforcement must apply current authorization before ranking and context construction, invalidate relevant caches, and test pooled connections.", nodes: ["user-policy", "tenant-policy", "keyword", "models", "audit"], links: ["policy-knowledge", "knowledge-app", "knowledge-governance"] },
      ],
    },
  };

  const select = root.querySelector("#omni-flow-select");
  const summary = root.querySelector("#omni-flow-summary");
  const stepOutput = root.querySelector("#omni-flow-step");
  const nodeElements = [...root.querySelectorAll("[data-node]")];
  const linkElements = [...root.querySelectorAll("[data-link]")];
  let flow = flows[select.value];
  let index = 0;
  let timer = 0;

  const stop = () => {
    if (timer) window.clearInterval(timer);
    timer = 0;
  };

  const render = () => {
    const step = flow.steps[index];
    summary.textContent = `${flow.status}: ${flow.summary}`;
    stepOutput.textContent = `Step ${index + 1} of ${flow.steps.length}: ${step.text}`;
    nodeElements.forEach((node) => node.classList.toggle("is-active", step.nodes.includes(node.dataset.node)));
    linkElements.forEach((link) => link.classList.toggle("is-active", step.links.includes(link.dataset.link)));
  };

  const choose = () => {
    stop();
    flow = flows[select.value];
    index = 0;
    render();
  };

  const move = (delta) => {
    index = (index + delta + flow.steps.length) % flow.steps.length;
    render();
  };

  const play = () => {
    if (timer) return;
    timer = window.setInterval(() => {
      if (index === flow.steps.length - 1) {
        stop();
        return;
      }
      move(1);
    }, 2400);
  };

  root.querySelector("#omni-play").addEventListener("click", play);
  root.querySelector("#omni-pause").addEventListener("click", stop);
  root.querySelector("#omni-back").addEventListener("click", () => { stop(); move(-1); });
  root.querySelector("#omni-next").addEventListener("click", () => { stop(); move(1); });
  root.querySelector("#omni-replay").addEventListener("click", () => {
    stop();
    index = 0;
    render();
    play();
  });
  select.addEventListener("change", choose);

  render();
})();
