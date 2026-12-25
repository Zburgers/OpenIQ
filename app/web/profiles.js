// Who is using the app. Each profile keeps its own tests, results and history.
import { call, post } from "./api.js";
import { forget } from "./data.js";
import { button, h } from "./dom.js";
import { confirmDialog, go, page, plural, reason, show, when } from "./ui.js";

const NAME_MAX = 40;

const holds = (p) => {
  const parts = [
    p.n_reasoning && plural(p.n_reasoning, "reasoning test"),
    p.n_personality && plural(p.n_personality, "personality result"),
    p.n_tasks && plural(p.n_tasks, "cognitive test"),
    p.unfinished && "one unfinished test",
  ].filter(Boolean);
  return parts.length ? parts.join(", ") : "Nothing saved yet";
};

export async function profiles(alive) {
  const rows = await call("/profiles");
  if (!alive()) return;

  const notice = h("p", { class: "notice", role: "alert" });
  const attempt = async (work, path) => {
    notice.textContent = "";
    try {
      await work();
      if (alive()) go(path);
    } catch (err) {
      if (alive()) notice.textContent = reason(err);
    }
  };

  async function remove(p) {
    const empty = !p.n_reasoning && !p.n_personality && !p.n_tasks && !p.unfinished;
    const text = empty ? "It has nothing saved in it."
      : `This permanently deletes ${holds(p)}. It cannot be undone.`;
    if (!await confirmDialog(`Delete ${p.name}?`, text, "Delete", "Keep it")) return;
    await attempt(async () => {
      await call(`/profiles/${encodeURIComponent(p.id)}`, { method: "DELETE" });
      forget(p.id);
    }, "profiles");
  }

  const name = h("input", { id: "new-profile", type: "text", maxlength: NAME_MAX, required: true, autocomplete: "off" });
  const form = h("form", {
    class: "add-profile",
    onsubmit: (e) => {
      e.preventDefault();
      if (name.value.trim()) attempt(() => post("/profiles", { name: name.value }), "");
    },
  },
  h("label", { for: "new-profile" }, "Name"),
  h("div", { class: "row" }, name, h("button", { type: "submit", class: "btn btn-primary" }, "Add and switch")));

  show(page(
    h("h1", {}, "Profiles"),
    h("p", { class: "lead" }, "One for each person. Each keeps its own tests, results and history. There are no passwords, so anyone on this computer can open any of them."),
    notice,
    h("ul", { class: "profiles" }, rows.map((p) => h("li", { class: p.active ? "active" : undefined },
      h("div", {},
        h("h2", {}, p.name),
        h("p", { class: "small muted" }, `${holds(p)}. Added ${when(p.created_at_ist)}.`)),
      h("div", { class: "row" },
        p.active ? h("strong", { class: "using" }, "In use")
          : button("Switch", () => attempt(() => post(`/profiles/${encodeURIComponent(p.id)}/switch`), ""), { "aria-label": `Switch to ${p.name}` }),
        button("Delete", () => remove(p), { class: "btn btn-quiet", "aria-label": `Delete ${p.name}` }))))),
    h("section", {}, h("h2", {}, "Add a profile"), form),
  ), { title: "Profiles" });
}
