const alertBox = document.querySelector("#alert");
// A webhook receipt confirms storage. Wait for the worker's committed decision.
if (document.querySelector("[data-pending]")) {
  // Do not reload over a stop request or its retry prompt.
  let stopping = false;
  document.querySelector("[data-stop]")?.addEventListener("submit", () => { stopping = true; });
  const poll = async () => {
    for (let i = 0; i < 30; i++) {
      await new Promise(resolve => setTimeout(resolve, 1000));
      if (stopping) return;
      try {
        const response = await fetch(location.href, {cache:"no-store"});
        if (!response.ok) break;
        const html = new DOMParser().parseFromString(await response.text(), "text/html");
        if (stopping) return;
        if (!html.querySelector("[data-pending]")) return location.reload();
      } catch { break; }
    }
    if (!stopping) warn("Still waiting for processing. Refresh to check again.");
  };
  poll();
}
function warn(message) {
  alertBox.hidden = false;
  alertBox.querySelector("span").textContent = message;
  alertBox.scrollIntoView({block:"center"});
}

for (const form of document.querySelectorAll("[data-post]")) {
  form.addEventListener("submit", async event => {
    event.preventDefault();
    const data = new FormData(form);
    const payload = Object.fromEntries(data);
    if ("revision" in payload) payload.revision = Number(payload.revision);
    if ("unit_id" in payload) {
      payload.slot_ids = data.getAll("slot_ids");
      if (!payload.slot_ids.length) {
        const warning = form.querySelector('[role="alert"]');
        warning.hidden = false;
        warning.textContent = "Choose at least one time.";
        form.querySelector('[name="slot_ids"]').focus();
        form.onchange = () => { warning.hidden = true; };
        return;
      }
    }
    if (form.hasAttribute("data-resolve")) {
      payload.facts = [];
      for (const row of form.querySelectorAll("[data-key]")) {
        const [control, evidence] = row.querySelectorAll("input,select");
        if (!control.value && !evidence.value) continue;
        if (!control.value || !evidence.value) return warn("Complete both the value and its quote.");
        const field = row.dataset.key;
        let value = control.value;
        if (control.type === "number") value = Number(value);
        if (field === "wants_visit") value = value === "true";
        payload.facts.push({field,value,quote:evidence.value});
      }
    }
    const key = "retry:" + form.dataset.post;
    if (form.hasAttribute("data-event")) {
      const content = JSON.stringify(payload);
      const previous = JSON.parse(sessionStorage.getItem(key) || "null");
      payload.event_id = previous?.content === content ? previous.id : crypto.randomUUID();
      sessionStorage.setItem(key,JSON.stringify({id:payload.event_id,content}));
    }
    const submit = form.querySelector("button");
    submit.disabled = true;
    try {
      const response = await fetch(form.dataset.post,{
        method:"POST",headers:{"Content-Type":"application/json","X-CSRF-Token":document.body.dataset.token},
        body:JSON.stringify(payload)
      });
      if (response.ok) {
        sessionStorage.removeItem(key);
        location.reload();
        return;
      }
      const error = await response.json();
      if (response.status === 409) warn("This inquiry changed. Refresh for current options.");
      else warn(typeof error.detail === "string" ? error.detail : "Check the submitted details.");
    } catch {
      warn("Could not confirm the request. Retry with the same details.");
    }
    submit.disabled = false;
  });
}
for (const option of document.querySelectorAll("[data-suggestion]")) {
  option.onclick = () => {
    const field = document.querySelector("textarea");
    field.value = option.textContent;
    field.focus();
  };
}
for (const link of document.querySelectorAll(".fact a")) {
  link.onclick = () => { document.querySelector("details").open = true; };
}
const search = document.querySelector("#search");
if (search) {
  const tabs = document.querySelectorAll("[data-filter]");
  const rows = [...document.querySelectorAll(".inquiry")];
  function filter() {
    const key = document.querySelector('[aria-pressed="true"]').dataset.filter;
    for (const row of rows) row.hidden = (key !== "all" && row.dataset.status !== key) ||
        !row.textContent.toLowerCase().includes(search.value.toLowerCase().trim());
    const count = rows.filter(row => !row.hidden).length;
    const empty = document.querySelector("#empty");
    empty.hidden = count > 0;
    document.querySelector("#result-count").textContent =
      count ? `${count} ${count === 1 ? "inquiry" : "inquiries"} shown` : empty.textContent;
  }
  search.oninput = filter;
  for (const tab of tabs) tab.onclick = () => {
    tabs.forEach(t=>t.setAttribute("aria-pressed",String(t===tab)));
    filter();
  };
}
