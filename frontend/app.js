const el = id => document.getElementById(id);
let rows = [];
function node(tag, content, cls = "") {
  const item = document.createElement(tag);
  item.textContent = content;
  item.className = cls;
  return item;
}
function render() {
  const mode = el("filter").value;
  const stats = [["Tickets", rows.length], ["Critical", rows.filter(x => x.priority === "Critical").length],
                 ["Escalations", rows.filter(x => x.escalate).length]];
  el("stats").replaceChildren(...stats.map(([name, value]) => {
    const box = node("div", name);
    box.append(node("b", String(value).padStart(2, "0")));
    return box;
  }));
  const view = rows.filter(r => mode === "All tickets" ||
    (mode === "Critical" ? r.priority === "Critical" : r.escalate));
  const list = el("results");
  list.replaceChildren();
  if (!view.length) list.append(node("p", rows.length ? "No tickets match." :
    "Load the sample queue or enter tickets to begin.", "panel"));
  for (const row of view) {
    const item = node("details", "");
    const title = node("summary", row.id + "  /  " + row.team);
    title.append(node("span", row.priority, row.priority));
    item.append(title, node("p", row.summary), node("p", row.reason + " · " + row.review),
      node("small", "DRAFT REPLY"), node("blockquote", row.draft));
    if (row.duplicate_of) item.append(node("p", "Duplicate of " + row.duplicate_of));
    item.open = list.childElementCount === 0;
    list.append(item);
  }
}
el("filter").onchange = render;
el("demo").onclick = () => {
  el("queue").value = ["Checkout fails for every customer", "How do I change my avatar?",
    "I am frustrated and want to cancel my subscription"].join("\n");
};
el("run").onclick = async () => {
  const tickets = el("queue").value.split("\n").map(s => s.trim()).filter(Boolean)
    .map((text, i) => ({id: String(i+1), text}));
  el("run").disabled = true;
  el("status").textContent = "Analyzing…";
  rows = [];
  render();
  try {
    const response = await fetch("/api/triage", {
      method: "POST",
      headers: {"Authorization": "Bearer " + el("token").value, "Content-Type": "application/json"},
      body: JSON.stringify({tickets})
    });
    const data = await response.json();
    if (!response.ok) {
      el("status").textContent = data.error || "Unable to analyze queue.";
      return;
    }
    el("queue").value = "";
    el("filter").selectedIndex = 0;
    rows = data.tickets;
    el("status").textContent = "Review ready.";
    render();
  } catch {
    el("status").textContent = "Check the local server connection.";
  } finally {
    el("run").disabled = false;
  }
};
render();
