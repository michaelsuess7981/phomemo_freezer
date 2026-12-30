const TRANSLATIONS = {
  de: {
    defaultTitle: "Tiefkühler & Phomemo M220",
    inStock: "Im Bestand",
    lastLabel: "Letztes Etikett",
    none: "—",
    previewSection: "Label-Vorschau (40×30 mm)",
    downloadBtn: "PNG herunterladen",
    printSection: "Neues Etikett (40×30 mm)",
    itemName: "Warenbezeichnung",
    itemPlaceholder: "z. B. Bolognese",
    quantity: "Menge",
    compartment: "Fach / Schublade",
    compartmentPlaceholder: "z. B. Schublade 1",
    freezeDate: "Einfrierdatum",
    printBtn: "Etikett drucken",
    printOk: "Druckauftrag gesendet!",
    quickSection: "QR-Schnellcode",
    codePlaceholder: "FZ:OUT:a1b2c3d4",
    applyBtn: "Buchen",
    codeOk: "Code verarbeitet!",
    inventorySection: "Bestand",
    searchPlaceholder: "Artikel oder Fach suchen...",
    emptyInventory: "Aktuell sind keine Artikel eingelagert.",
    noMatches: "Keine Treffer für die Suche.",
    takeOut: "Entnehmen",
    removedOk: "Entnommen:",
    errRequired: "Bitte Warenbezeichnung eingeben.",
    errCodeRequired: "Bitte einen Code eingeben.",
    errPrefix: "Fehler:",
  },
  en: {
    defaultTitle: "Freezer & Phomemo M220",
    inStock: "In Stock",
    lastLabel: "Last Label",
    none: "—",
    previewSection: "Label Preview (40×30 mm)",
    downloadBtn: "Download PNG",
    printSection: "New Label (40×30 mm)",
    itemName: "Item name",
    itemPlaceholder: "e.g. Bolognese",
    quantity: "Quantity",
    compartment: "Compartment / Drawer",
    compartmentPlaceholder: "e.g. Drawer 1",
    freezeDate: "Freeze date",
    printBtn: "Print label",
    printOk: "Print job sent!",
    quickSection: "QR Quick Code",
    codePlaceholder: "FZ:OUT:a1b2c3d4",
    applyBtn: "Apply",
    codeOk: "Code processed!",
    inventorySection: "Inventory",
    searchPlaceholder: "Search item or drawer...",
    emptyInventory: "No items currently stored.",
    noMatches: "No matching items found.",
    takeOut: "Check out",
    removedOk: "Checked out:",
    errRequired: "Please enter an item name.",
    errCodeRequired: "Please enter a code.",
    errPrefix: "Error:",
  },
};

class PhomemoFreezerCard extends HTMLElement {
  constructor() {
    super();
    this.attachShadow({ mode: "open" });
    this._config = {};
    this._hass = null;
    this._search = "";
    this._statusTimer = null;
    this._lastRenderKey = "";
  }

  static getStubConfig() {
    return {
      title: "",
      language: "auto",
      count_entity: "sensor.phomemo_m220_tiefkuhler_bestand",
      last_label_entity: "sensor.phomemo_m220_tiefkuhler_letztes_etikett",
    };
  }

  setConfig(config) {
    this._config = {
      title: config.title || "",
      language: config.language || "auto",
      count_entity: config.count_entity || "sensor.phomemo_m220_tiefkuhler_bestand",
      last_label_entity: config.last_label_entity || "sensor.phomemo_m220_tiefkuhler_letztes_etikett",
    };
    this._buildShell();
    this._updateDynamic();
  }

  set hass(hass) {
    this._hass = hass;
    if (!this.shadowRoot.innerHTML) this._buildShell();
    const key = this._getRenderKey();
    if (key !== this._lastRenderKey) {
      this._lastRenderKey = key;
      this._updateDynamic();
    }
  }

  getCardSize() { return 7; }

  _lang() {
    const pref = this._config.language || "auto";
    if (pref === "de" || pref === "en") return pref;
    return ((this._hass?.language || navigator.language || "de").toLowerCase().startsWith("de")) ? "de" : "en";
  }

  _t(key) { return TRANSLATIONS[this._lang()][key] || TRANSLATIONS.en[key] || key; }

  _getRenderKey() {
    const countObj = this._hass?.states?.[this._config.count_entity];
    const lastObj = this._hass?.states?.[this._config.last_label_entity];
    return JSON.stringify({
      lang: this._lang(),
      count: countObj?.state,
      items: countObj?.attributes?.stored_items || [],
      last: lastObj?.state,
      preview: lastObj?.attributes?.preview_url || "",
      search: this._search,
    });
  }

  _showStatus(message, type = "ok") {
    const banner = this.shadowRoot.getElementById("status-banner");
    if (!banner) return;
    banner.textContent = message;
    banner.className = `status-banner show ${type}`;
    clearTimeout(this._statusTimer);
    this._statusTimer = setTimeout(() => { banner.className = "status-banner"; }, 3200);
  }

  _today() { return new Date().toISOString().slice(0, 10); }

  _buildShell() {
    const t = TRANSLATIONS[this._lang()];
    const title = this._config.title || t.defaultTitle;
    this.shadowRoot.innerHTML = `
      <style>
        :host { display: block; font-family: var(--primary-font-family, Roboto, sans-serif); }
        ha-card { padding: 18px; border-radius: var(--ha-card-border-radius, 18px); background: var(--card-background-color, #fff); box-shadow: var(--ha-card-box-shadow, 0 2px 12px rgba(0,0,0,0.08)); color: var(--primary-text-color, #1a1a1a); overflow: hidden; }
        .header { display: flex; align-items: center; justify-content: space-between; margin-bottom: 14px; }
        .title-wrap { display: flex; align-items: center; gap: 10px; }
        .icon-badge { width: 38px; height: 38px; border-radius: 12px; display: grid; place-items: center; background: color-mix(in srgb, var(--primary-color, #03a9f4) 16%, transparent); color: var(--primary-color, #03a9f4); }
        h2 { margin: 0; font-size: 1.08rem; font-weight: 600; }
        .format-pill { font-size: 0.72rem; font-weight: 600; padding: 4px 10px; border-radius: 999px; background: color-mix(in srgb, var(--primary-color, #03a9f4) 14%, transparent); color: var(--primary-color, #03a9f4); }
        .stats { display: grid; grid-template-columns: 1fr 1fr; gap: 10px; margin-bottom: 16px; }
        .stat-card { padding: 12px 14px; border-radius: 14px; background: var(--secondary-background-color, rgba(127,127,127,0.08)); }
        .stat-label { font-size: 0.74rem; color: var(--secondary-text-color, #666); margin-bottom: 4px; }
        .stat-value { font-size: 1.35rem; font-weight: 700; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
        .section { margin-top: 14px; padding-top: 14px; border-top: 1px solid var(--divider-color, rgba(127,127,127,0.18)); }
        .section-title { font-size: 0.82rem; font-weight: 600; text-transform: uppercase; letter-spacing: 0.04em; color: var(--secondary-text-color, #666); margin: 0 0 10px 0; }
        .preview-box { display: none; flex-direction: column; align-items: center; gap: 10px; padding: 12px; border-radius: 14px; background: var(--secondary-background-color, rgba(127,127,127,0.08)); }
        .preview-box.visible { display: flex; }
        .preview-box img { max-width: 100%; width: 260px; height: auto; border-radius: 8px; border: 1px solid var(--divider-color, rgba(127,127,127,0.28)); background: #fff; image-rendering: pixelated; }
        .btn-download { text-decoration: none; border-radius: 10px; padding: 8px 14px; font-size: 0.84rem; font-weight: 600; display: inline-flex; align-items: center; justify-content: center; gap: 6px; background: color-mix(in srgb, var(--primary-color, #03a9f4) 15%, transparent); color: var(--primary-color, #03a9f4); }
        .grid-2 { display: grid; grid-template-columns: 1fr 90px; gap: 8px; margin-bottom: 8px; }
        .grid-2-equal { display: grid; grid-template-columns: 1fr 1fr; gap: 8px; margin-bottom: 10px; }
        .field label { display: block; font-size: 0.72rem; color: var(--secondary-text-color, #666); margin-bottom: 4px; }
        input { width: 100%; box-sizing: border-box; padding: 9px 11px; border-radius: 10px; border: 1px solid var(--divider-color, rgba(127,127,127,0.28)); background: var(--secondary-background-color, rgba(127,127,127,0.06)); color: var(--primary-text-color, #1a1a1a); font-size: 0.9rem; outline: none; }
        button { border: none; border-radius: 10px; padding: 10px 14px; font-size: 0.88rem; font-weight: 600; cursor: pointer; display: inline-flex; align-items: center; justify-content: center; gap: 6px; }
        .btn-primary { width: 100%; background: var(--primary-color, #03a9f4); color: #fff; }
        .btn-secondary { background: color-mix(in srgb, var(--primary-color, #03a9f4) 15%, transparent); color: var(--primary-color, #03a9f4); white-space: nowrap; }
        .quick-row { display: flex; gap: 8px; }
        .status-banner { max-height: 0; opacity: 0; overflow: hidden; transition: all 0.25s ease; border-radius: 10px; font-size: 0.82rem; font-weight: 500; text-align: center; }
        .status-banner.show { max-height: 44px; opacity: 1; padding: 8px 12px; margin-top: 10px; }
        .status-banner.ok { background: rgba(76,175,80,0.16); color: #2e7d32; }
        .status-banner.err { background: rgba(244,67,54,0.15); color: #c62828; }
        .inventory-list { display: flex; flex-direction: column; gap: 8px; margin-top: 10px; max-height: 260px; overflow-y: auto; }
        .item-row { display: flex; align-items: center; justify-content: space-between; gap: 10px; padding: 10px 12px; border-radius: 12px; background: var(--secondary-background-color, rgba(127,127,127,0.06)); }
        .item-actions { display: flex; align-items: center; gap: 6px; flex-shrink: 0; }
        .icon-btn { width: 32px; height: 32px; border-radius: 8px; display: inline-grid; place-items: center; background: color-mix(in srgb, var(--primary-color, #03a9f4) 14%, transparent); color: var(--primary-color, #03a9f4); text-decoration: none; }
        .item-name { font-weight: 600; font-size: 0.92rem; }
        .item-sub { font-size: 0.74rem; color: var(--secondary-text-color, #666); margin-top: 2px; }
        .btn-take { padding: 7px 11px; font-size: 0.76rem; border-radius: 8px; background: rgba(244,67,54,0.12); color: #d32f2f; }
        .empty { text-align: center; font-size: 0.84rem; color: var(--secondary-text-color, #666); padding: 16px 8px; }
      </style>
      <ha-card>
        <div class="header">
          <div class="title-wrap">
            <div class="icon-badge"><ha-icon icon="mdi:fridge-outline"></ha-icon></div>
            <h2>${title}</h2>
          </div>
          <span class="format-pill">40×30 mm</span>
        </div>
        <div class="stats">
          <div class="stat-card"><div class="stat-label">${t.inStock}</div><div class="stat-value" id="stat-count">0</div></div>
          <div class="stat-card"><div class="stat-label">${t.lastLabel}</div><div class="stat-value" id="stat-last" style="font-size:1rem;">${t.none}</div></div>
        </div>
        <div class="section" id="preview-section" style="display:none;">
          <p class="section-title">${t.previewSection}</p>
          <div class="preview-box" id="preview-box">
            <img id="preview-img" alt="Label Preview" />
            <a id="preview-download" class="btn-download" download="phomemo-label.png">
              <ha-icon icon="mdi:download" style="--mdc-icon-size:18px;"></ha-icon>
              <span>${t.downloadBtn}</span>
            </a>
          </div>
        </div>
        <div class="section">
          <p class="section-title">${t.printSection}</p>
          <div class="grid-2">
            <div class="field"><label>${t.itemName}</label><input id="inp-name" type="text" placeholder="${t.itemPlaceholder}" /></div>
            <div class="field"><label>${t.quantity}</label><input id="inp-qty" type="number" min="1" max="50" value="1" /></div>
          </div>
          <div class="grid-2-equal">
            <div class="field"><label>${t.compartment}</label><input id="inp-comp" type="text" placeholder="${t.compartmentPlaceholder}" /></div>
            <div class="field"><label>${t.freezeDate}</label><input id="inp-date" type="date" value="${this._today()}" /></div>
          </div>
          <button class="btn-primary" id="btn-print"><ha-icon icon="mdi:printer" style="--mdc-icon-size:18px;"></ha-icon><span>${t.printBtn}</span></button>
        </div>
        <div class="section">
          <p class="section-title">${t.quickSection}</p>
          <div class="quick-row"><input id="inp-code" type="text" placeholder="${t.codePlaceholder}" /><button class="btn-secondary" id="btn-scan">${t.applyBtn}</button></div>
        </div>
        <div id="status-banner" class="status-banner"></div>
        <div class="section">
          <p class="section-title">${t.inventorySection}</p>
          <input id="inp-search" type="search" placeholder="${t.searchPlaceholder}" />
          <div class="inventory-list" id="inventory-list"></div>
        </div>
      </ha-card>
    `;
    this.shadowRoot.getElementById("btn-print").addEventListener("click", () => this._handlePrint());
    this.shadowRoot.getElementById("btn-scan").addEventListener("click", () => this._handleScan());
    this.shadowRoot.getElementById("inp-search").addEventListener("input", (e) => {
      this._search = e.target.value.trim().toLowerCase();
      this._updateDynamic();
    });
    this.shadowRoot.getElementById("inventory-list").addEventListener("click", (e) => {
      const btn = e.target.closest("button[data-id]");
      if (btn) this._handleTakeOut(btn.dataset.id, btn.dataset.name);
    });
  }

  _updateDynamic() {
    if (!this._hass) return;
    const countState = this._hass.states[this._config.count_entity];
    const lastState = this._hass.states[this._config.last_label_entity];
    const statCount = this.shadowRoot.getElementById("stat-count");
    const statLast = this.shadowRoot.getElementById("stat-last");
    const previewSection = this.shadowRoot.getElementById("preview-section");
    const previewBox = this.shadowRoot.getElementById("preview-box");
    const previewImg = this.shadowRoot.getElementById("preview-img");
    const previewDownload = this.shadowRoot.getElementById("preview-download");
    const listEl = this.shadowRoot.getElementById("inventory-list");
    if (!statCount || !statLast || !listEl) return;

    const items = countState?.attributes?.stored_items || [];
    statCount.textContent = countState ? countState.state : "0";
    statLast.textContent = (lastState && lastState.state && lastState.state !== "unknown") ? lastState.state : this._t("none");

    const lastPreview = lastState?.attributes?.preview_url || (items.length ? items[items.length - 1].preview_url : "");
    if (previewSection && previewBox && previewImg && previewDownload) {
      if (lastPreview) {
        const fileName = lastPreview.split("/").pop() || "phomemo-label.png";
        previewSection.style.display = "block";
        previewBox.classList.add("visible");
        previewImg.src = lastPreview;
        previewDownload.href = lastPreview;
        previewDownload.download = fileName;
      } else {
        previewSection.style.display = "none";
        previewBox.classList.remove("visible");
      }
    }

    const filtered = items.filter((item) => !this._search || (item.name || "").toLowerCase().includes(this._search) || (item.compartment || "").toLowerCase().includes(this._search) || (item.id || "").toLowerCase().includes(this._search));
    if (items.length === 0) { listEl.innerHTML = `<div class="empty">${this._t("emptyInventory")}</div>`; return; }
    if (filtered.length === 0) { listEl.innerHTML = `<div class="empty">${this._t("noMatches")}</div>`; return; }

    listEl.innerHTML = filtered.map((item) => {
      const dlUrl = item.preview_url || "";
      const dlBtn = dlUrl
        ? `<a class="icon-btn" href="${this._escape(dlUrl)}" download="${this._escape(item.id)}.png" title="${this._escape(this._t("downloadBtn"))}"><ha-icon icon="mdi:download" style="--mdc-icon-size:18px;"></ha-icon></a>`
        : "";
      return `
      <div class="item-row">
        <div><div class="item-name">${this._escape(item.name)}</div><div class="item-sub">${this._escape(item.freeze_date || "")}${item.compartment ? ` • ${this._escape(item.compartment)}` : ""} • ${this._escape(item.id)}</div></div>
        <div class="item-actions">
          ${dlBtn}
          <button class="btn-take" data-id="${this._escape(item.id)}" data-name="${this._escape(item.name)}">${this._t("takeOut")}</button>
        </div>
      </div>`;
    }).join("");
  }

  _escape(str) { return String(str ?? "").replaceAll("&", "&amp;").replaceAll("<", "&lt;").replaceAll(">", "&gt;").replaceAll('"', "&quot;"); }

  async _handlePrint() {
    const nameEl = this.shadowRoot.getElementById("inp-name");
    const qtyEl = this.shadowRoot.getElementById("inp-qty");
    const compEl = this.shadowRoot.getElementById("inp-comp");
    const dateEl = this.shadowRoot.getElementById("inp-date");
    const itemName = nameEl.value.trim();
    if (!itemName) { this._showStatus(this._t("errRequired"), "err"); return; }
    try {
      await this._hass.callService("phomemo_freezer", "create_and_print_label", {
        item_name: itemName,
        quantity: Math.max(1, parseInt(qtyEl.value || "1", 10)),
        compartment: compEl.value.trim(),
        freeze_date: dateEl.value || this._today(),
      });
      nameEl.value = "";
      qtyEl.value = "1";
      this._showStatus(this._t("printOk"), "ok");
    } catch (err) { this._showStatus(`${this._t("errPrefix")} ${err.message || err}`, "err"); }
  }

  async _handleScan() {
    const codeEl = this.shadowRoot.getElementById("inp-code");
    const code = codeEl.value.trim();
    if (!code) { this._showStatus(this._t("errCodeRequired"), "err"); return; }
    try {
      await this._hass.callService("phomemo_freezer", "scan_code", { code });
      codeEl.value = "";
      this._showStatus(this._t("codeOk"), "ok");
    } catch (err) { this._showStatus(`${this._t("errPrefix")} ${err.message || err}`, "err"); }
  }

  async _handleTakeOut(id, name) {
    try {
      await this._hass.callService("phomemo_freezer", "check_out", { code: `FZ:OUT:${id}` });
      this._showStatus(`${this._t("removedOk")} ${name}`, "ok");
    } catch (err) { this._showStatus(`${this._t("errPrefix")} ${err.message || err}`, "err"); }
  }
}

customElements.define("phomemo-freezer-card", PhomemoFreezerCard);
window.customCards = window.customCards || [];
window.customCards.push({
  type: "phomemo-freezer-card",
  name: "Phomemo Freezer Card",
  description: "Modern bilingual (DE/EN) card for Phomemo M220 freezer labels and inventory.",
});
