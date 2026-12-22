/* Waste2Worth front-end behaviour (vanilla JS, no build step) */
(function () {
  "use strict";
  const $ = (s, r) => (r || document).querySelector(s);
  const $$ = (s, r) => Array.from((r || document).querySelectorAll(s));

  /* ---------- mobile sidebar ---------- */
  const side = $("#sidebar"), scrim = $("#scrim");
  function menu(open) { if (side) { side.classList.toggle("open", open); scrim && scrim.classList.toggle("open", open); } }
  $$("[data-menu-open]").forEach((b) => b.addEventListener("click", () => menu(true)));
  $$("[data-menu-close]").forEach((b) => b.addEventListener("click", () => menu(false)));

  /* ---------- toasts ---------- */
  $$(".toast").forEach((t) => {
    const close = () => t.remove();
    $("button", t) && $("button", t).addEventListener("click", close);
    setTimeout(close, 6000);
  });

  /* ---------- modals ---------- */
  function openModal(id, trigger) {
    const m = document.getElementById(id);
    if (!m) return;
    const form = $("form", m);
    if (trigger) {
      const d = trigger.dataset;
      if (d.action && form) form.action = d.action;
      if (d.title) { const t = $("[data-modal-title]", m); if (t) t.textContent = d.title; }
      if (form) {
        form.reset();
        Object.keys(d).forEach((k) => {
          if (k.indexOf("f") === 0 && k.length > 1 && k[1] === k[1].toUpperCase() && k[1] !== k[1].toLowerCase()) {
            const name = k.slice(1).replace(/[A-Z]/g, (c) => "_" + c.toLowerCase()).replace(/^_/, "");
            const el = form.elements[name];
            if (el) el.value = d[k];
          }
        });
      }
    }
    m.classList.add("open");
    const first = $("input:not([type=hidden]), select, textarea", m);
    first && first.focus();
  }
  const closeModals = () => $$(".modal-backdrop.open").forEach((m) => m.classList.remove("open"));
  document.addEventListener("click", (e) => {
    const opener = e.target.closest("[data-modal]");
    if (opener) { e.preventDefault(); openModal(opener.dataset.modal, opener); return; }
    if (e.target.closest("[data-modal-close]")) { closeModals(); return; }
    if (e.target.classList && e.target.classList.contains("modal-backdrop")) closeModals();
  });
  document.addEventListener("keydown", (e) => { if (e.key === "Escape") closeModals(); });

  /* ---------- confirm on destructive forms ---------- */
  document.addEventListener("submit", (e) => {
    const msg = e.target.dataset && e.target.dataset.confirm;
    if (msg && !window.confirm(msg)) e.preventDefault();
  });

  /* ---------- demo account chips on login ---------- */
  $$("[data-demo-email]").forEach((b) => b.addEventListener("click", () => {
    $$("[data-demo-email]").forEach((x) => x.classList.toggle("active", x === b));
    const f = b.closest("form") || document;
    $("input[name=email]", f).value = b.dataset.demoEmail;
    $("input[name=password]", f).value = b.dataset.demoPassword;
  }));

  /* ---------- collector: live weight calculation ---------- */
  const collect = $(".collect-form");
  if (collect) {
    const total = $("#calc-total"), isSell = collect.dataset.sell === "1";
    const recalc = () => {
      let sum = 0;
      $$(".weight-input", collect).forEach((inp) => {
        const w = parseFloat(inp.value) || 0, rate = parseFloat(inp.dataset.rate) || 0;
        const line = w * rate; sum += line;
        const out = inp.closest(".weight-line").querySelector(".line-total");
        if (out) out.textContent = isSell ? "₹" + line.toFixed(2) : "";
      });
      if (total) total.textContent = "₹" + sum.toFixed(2);
    };
    collect.addEventListener("input", recalc); recalc();
  }

  /* ---------- customer: new pickup request wizard ---------- */
  const wiz = $("#request-form");
  if (wiz) {
    const data = JSON.parse($("#wizard-data").textContent);
    const mats = data.materials, init = data.initial;
    let step = data.start_step || 1, type = init.type || "SELL", hubName = "", hubPicked = init.hub || "";
    const panels = $$(".step-panel", wiz), stepBtns = $$("[data-step-btn]"), next = $("#btn-next"), back = $("#btn-back"), submit = $("#btn-submit");
    const itemsBox = $("#items"), hubBox = $("#hub-results"), pinInput = $("#pin"), hubInput = $("#hub-input"), typeInput = $("#type-input");
    let counter = 0, timer = null;

    const esc = (s) => String(s).replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
    const inr = (n) => "₹" + Math.round(n).toLocaleString("en-IN");
    const warn = (msg) => alert(msg);

    /* hubs */
    function renderHubs(list, q) {
      if (!list.length) {
        hubBox.innerHTML = '<div class="notice warn">No collection hubs found for “' + esc(q) + '”. Try another area or PIN code, or <button type="button" class="text-link" id="show-all-hubs">show all hubs</button>.</div>';
        const all = $("#show-all-hubs"); all && all.addEventListener("click", () => { pinInput.value = ""; searchHubs(); });
        return;
      }
      hubBox.innerHTML = list.map((h) =>
        '<button type="button" class="hub-option' + (String(h.hub_id) === String(hubPicked) ? " active" : "") + '" data-hub="' + h.hub_id + '" data-name="' + esc(h.hub_name) + '">' +
        '<span class="building-icon">' + $("#icon-building").innerHTML + '</span><span><strong>' + esc(h.hub_name) + '</strong><small>' + esc(h.area) + " · " + esc(h.pin_code) + " — " + esc(h.address) + '</small></span>' +
        '<span class="tick-wrap">' + $("#icon-check").innerHTML + '</span></button>').join("");
      const active = $(".hub-option.active", hubBox); if (active) hubName = active.dataset.name;
    }
    function searchHubs() {
      const q = pinInput.value.trim();
      hubBox.innerHTML = '<p class="helper">Searching nearby hubs…</p>';
      fetch("/api/hubs/?q=" + encodeURIComponent(q), { headers: { Accept: "application/json" } })
        .then((r) => r.json()).then((list) => renderHubs(list, q))
        .catch(() => { hubBox.innerHTML = '<div class="notice warn">Could not load hubs. Please try again.</div>'; });
    }
    hubBox.addEventListener("click", (e) => {
      const b = e.target.closest(".hub-option"); if (!b) return;
      hubPicked = b.dataset.hub; hubName = b.dataset.name; hubInput.value = hubPicked;
      $$(".hub-option", hubBox).forEach((x) => x.classList.toggle("active", x === b));
    });
    $("#btn-find").addEventListener("click", searchHubs);
    pinInput.addEventListener("input", () => { clearTimeout(timer); timer = setTimeout(searchHubs, 350); });

    /* type */
    function setType(t) {
      type = t; typeInput.value = t;
      $$("[data-type]").forEach((b) => b.classList.toggle("active", b.dataset.type === t));
    }
    $$("[data-type]").forEach((b) => b.addEventListener("click", () => setType(b.dataset.type)));

    /* items */
    function addItem(pre) {
      const i = counter++;
      const row = document.createElement("div");
      row.className = "item-row";
      row.innerHTML =
        '<input type="hidden" name="idx" value="' + i + '">' +
        '<select name="material_' + i + '" aria-label="Scrap material">' +
          Object.keys(mats).map((id) => '<option value="' + id + '"' + (pre && String(pre.material) === id ? " selected" : "") + ">" + esc(mats[id].name) + "</option>").join("") + "</select>" +
        '<input name="quantity_' + i + '" type="number" min="0.1" step="0.1" placeholder="Approx. quantity (kg)" aria-label="Approx. quantity in kg" value="' + (pre && pre.qty ? esc(pre.qty) : "") + '">' +
        '<label class="upload">' + $("#icon-plus").innerHTML + '<span>Add photo</span><input type="file" name="photo_' + i + '" accept="image/*"></label>' +
        '<button type="button" class="remove-item" aria-label="Remove item">' + $("#icon-x").innerHTML + "</button>";
      itemsBox.appendChild(row);
      const file = $("input[type=file]", row), label = $(".upload", row);
      file.addEventListener("change", () => {
        const f = file.files[0];
        label.classList.toggle("has-file", !!f);
        $("span", label).textContent = f ? f.name : "Add photo";
      });
      $(".remove-item", row).addEventListener("click", () => {
        if ($$(".item-row", itemsBox).length > 1) row.remove(); else warn("At least one item is required.");
      });
    }
    $("#btn-add-item").addEventListener("click", () => addItem());

    /* steps */
    function validate(s) {
      if (s === 1) {
        if (!hubInput.value) { warn("Please select a collection hub."); return false; }
      } else if (s === 2) {
        const rows = $$(".item-row", itemsBox);
        for (const r of rows) {
          const q = parseFloat($("input[type=number]", r).value);
          if (!(q > 0)) { warn("Enter an approximate quantity (kg) for every item."); return false; }
          if (!$("input[type=file]", r).files.length) { warn("Please upload a photo of each scrap item."); return false; }
        }
      } else if (s === 3) {
        if (!$("#address").value.trim()) { warn("Please enter the pickup address."); return false; }
        if (!$("#date").value) { warn("Please choose a preferred date."); return false; }
        if (!$("#slot").value) { warn("Please choose a preferred time."); return false; }
      }
      return true;
    }
    function review() {
      let est = 0, lines = [];
      $$(".item-row", itemsBox).forEach((r) => {
        const id = $("select", r).value, q = parseFloat($("input[type=number]", r).value) || 0;
        est += q * mats[id].rate; lines.push(esc(mats[id].name) + " · " + q + " kg");
      });
      const slot = $("#slot"), date = $("#date").value;
      $("#rv-from").textContent = $("#address").value.trim();
      $("#rv-hub").textContent = hubName || "—";
      $("#rv-type").textContent = type === "SELL" ? "Sell" : "Donate";
      $("#rv-when").textContent = date + " · " + slot.options[slot.selectedIndex].text;
      $("#rv-items").innerHTML = lines.join("<br>");
      $("#rv-est").textContent = type === "SELL" ? inr(est) : "No payment (donation)";
      $("#rv-note").classList.toggle("hidden", type !== "SELL");
    }
    function show(s) {
      step = s;
      panels.forEach((p) => p.classList.toggle("hidden", Number(p.dataset.step) !== s));
      stepBtns.forEach((b) => {
        const n = Number(b.dataset.stepBtn);
        b.classList.toggle("active", n <= s);
        $("i", b).innerHTML = n < s ? $("#icon-check").innerHTML : n;
      });
      back.classList.toggle("hidden", s === 1);
      next.classList.toggle("hidden", s === 4);
      submit.classList.toggle("hidden", s !== 4);
      if (s === 4) review();
      window.scrollTo({ top: 0, behavior: "smooth" });
    }
    next.addEventListener("click", () => { if (validate(step)) show(step + 1); });
    back.addEventListener("click", () => show(step - 1));
    stepBtns.forEach((b) => b.addEventListener("click", () => {
      const n = Number(b.dataset.stepBtn);
      if (n < step) show(n);
      else { for (let s = step; s < n; s++) { if (!validate(s)) return; } show(n); }
    }));
    wiz.addEventListener("keydown", (e) => { if (e.key === "Enter" && e.target.tagName !== "TEXTAREA" && step !== 4) { e.preventDefault(); if (e.target.id === "pin") searchHubs(); } });
    wiz.addEventListener("submit", (e) => { for (let s = 1; s <= 3; s++) { if (!validate(s)) { e.preventDefault(); show(s); return; } } submit.disabled = true; });

    /* init */
    pinInput.value = init.pin || "";
    hubInput.value = hubPicked; setType(type);
    (init.items && init.items.length ? init.items : [null]).forEach((it) => addItem(it));
    if (init.date) $("#date").value = init.date;
    if (init.slot) $("#slot").value = init.slot;
    searchHubs();
    show(step);
  }
})();
