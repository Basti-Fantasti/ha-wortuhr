import { LitElement, css, html, noChange, nothing, type PropertyValues } from "lit";
import { live } from "lit/directives/live.js";
import type { CardConfig, HomeAssistant } from "./types";
import {
  COLORS,
  DOMAIN,
  REGIONS,
  TRANSITIONS,
  type ClockEntities,
  accentOf,
  colorOf,
  deviceName,
  findEntities,
  firstClockDevice,
  isAvailable,
  regionLabel,
  t,
} from "./model";

const ERROR_TIMEOUT_MS = 6000;

interface KeyOptions {
  /** Visible text; icon keys use label instead. */
  text?: string;
  icon?: string;
  /** Accessible name for icon keys, tooltip for all keys. */
  label?: string;
  /** Toggle state: sets the active look and aria-pressed. */
  pressed?: boolean;
  /** The entity behind the key does not exist. */
  missing?: boolean;
  extraClass?: string;
  run: () => void;
}

interface ServiceError {
  message?: string;
  translation_domain?: string;
  translation_key?: string;
  translation_placeholders?: Record<string, unknown>;
}

export class CltWortuhrRemoteCard extends LitElement {
  static properties = {
    hass: { attribute: false },
    _config: { state: true },
    _syncOpen: { state: true },
    _busy: { state: true },
    _error: { state: true },
  };

  hass?: HomeAssistant;
  private _config?: CardConfig;
  private _syncOpen = false;
  /** Keys whose service call is still running. */
  private _busy: ReadonlySet<string> = new Set();
  private _error?: string;
  private _errorTimer?: number;
  private _cache?: { entities: HomeAssistant["entities"]; deviceId?: string; result: ClockEntities };

  static getConfigElement(): HTMLElement {
    return document.createElement("clt-wortuhr-card-editor");
  }

  static getStubConfig(hass: HomeAssistant): Partial<CardConfig> {
    return { device_id: firstClockDevice(hass), show_time: true };
  }

  setConfig(config: CardConfig): void {
    if (!config || typeof config !== "object") throw new Error("Invalid configuration");
    if (config.device_id !== undefined && typeof config.device_id !== "string") {
      throw new Error("device_id must be a string");
    }
    if (config.name !== undefined && typeof config.name !== "string") throw new Error("name must be a string");
    if (config.show_time !== undefined && typeof config.show_time !== "boolean") {
      throw new Error("show_time must be true or false");
    }
    this._config = { show_time: true, ...config };
  }

  getCardSize(): number {
    return 8;
  }

  getGridOptions() {
    return { columns: 12, min_columns: 6, rows: "auto" };
  }

  disconnectedCallback(): void {
    window.clearTimeout(this._errorTimer);
    this._error = undefined;
    super.disconnectedCallback();
  }

  /** Entities of the configured clock, cached per entity registry and device. */
  private _entities(): ClockEntities {
    const hass = this.hass!;
    const deviceId = this._config?.device_id;
    const cache = this._cache;
    if (!cache || cache.entities !== hass.entities || cache.deviceId !== deviceId) {
      this._cache = { entities: hass.entities, deviceId, result: findEntities(hass, deviceId) };
    }
    return this._cache!.result;
  }

  /** Render only when the config, the card's own state or one of the clock's entities changed. */
  protected shouldUpdate(changed: PropertyValues): boolean {
    if (!changed.has("hass") || changed.size > 1) return true;
    const old = changed.get("hass") as HomeAssistant | undefined;
    const hass = this.hass;
    if (!old || !hass) return true;
    if (
      old.entities !== hass.entities ||
      old.devices !== hass.devices ||
      old.language !== hass.language ||
      old.themes !== hass.themes
    ) {
      return true;
    }
    const ents = this._entities();
    return [ents.light, ents.transition, ents.region, ents.ldr].some(
      (id) => id !== undefined && old.states[id] !== hass.states[id],
    );
  }

  /** The value binding runs before the options exist on first render; set it again afterwards. */
  protected updated(): void {
    const select = this.renderRoot.querySelector<HTMLSelectElement>("select.region");
    const region = this._cache?.result.region;
    if (!select || !region || this._busy.has("region")) return;
    const value = this.hass?.states[region]?.state ?? "";
    if (select.value !== value && (value === "" || [...select.options].some((o) => o.value === value))) {
      select.value = value;
    }
  }

  /** Call a service for one key: the key is busy until HA answers, errors show inline. */
  private async _run(key: string, domain: string, service: string, data: Record<string, unknown>): Promise<boolean> {
    if (!this.hass || this._busy.has(key)) return false;
    this._busy = new Set(this._busy).add(key);
    try {
      await this.hass.callService(domain, service, data, undefined, false);
      return true;
    } catch (err) {
      this._showError(err);
      return false;
    } finally {
      const next = new Set(this._busy);
      next.delete(key);
      this._busy = next;
    }
  }

  private _errorText(err: unknown): string {
    const e = (err ?? {}) as ServiceError;
    if (e.translation_key && this.hass?.localize) {
      const text = this.hass.localize(
        `component.${e.translation_domain ?? DOMAIN}.exceptions.${e.translation_key}.message`,
        e.translation_placeholders,
      );
      if (text) return text;
    }
    return e.message || t(this.hass, "error_unknown");
  }

  private _showError(err: unknown): void {
    this._error = this._errorText(err);
    window.clearTimeout(this._errorTimer);
    this._errorTimer = window.setTimeout(() => (this._error = undefined), ERROR_TIMEOUT_MS);
  }

  private _press(key: string): void {
    const entityId = this._entities().buttons[key];
    if (entityId) this._run(key, "button", "press", { entity_id: entityId });
  }

  /** One key. Busy keys stay focusable (aria-disabled), missing entities disable the key. */
  private _key(id: string, o: KeyOptions) {
    const busy = this._busy.has(id);
    const classes = [
      "key",
      o.text !== undefined ? "text" : "",
      o.pressed ? "active" : "",
      busy ? "busy" : "",
      o.extraClass ?? "",
    ].join(" ");
    return html`<button
      class=${classes}
      ?disabled=${!!o.missing}
      aria-disabled=${busy ? "true" : "false"}
      aria-label=${o.text === undefined && o.label ? o.label : nothing}
      aria-pressed=${o.pressed === undefined ? nothing : o.pressed ? "true" : "false"}
      title=${o.label ?? nothing}
      @click=${o.run}
    >
      ${o.icon ? html`<ha-icon icon=${o.icon}></ha-icon>` : o.text}
    </button>`;
  }

  /** Key that presses one button entity of the clock. */
  private _button(ents: ClockEntities, key: string, o: Omit<KeyOptions, "run" | "missing">) {
    return this._key(key, { ...o, missing: !ents.buttons[key], run: () => this._press(key) });
  }

  private _empty(text: string) {
    return html`<ha-card>
      <div class="empty">
        <span class="empty-icon"><ha-icon icon="mdi:clock-digital"></ha-icon></span>
        <span>${text}</span>
      </div>
    </ha-card>`;
  }

  protected render() {
    if (!this.hass || !this._config) return nothing;
    if (!this._config.device_id) return this._empty(t(this.hass, "choose_device"));
    const ents = this._entities();
    const lightId = ents.light;
    if (!lightId) return this._empty(t(this.hass, "no_entities"));
    const hass = this.hass;
    const light = hass.states[lightId];
    const available = isAvailable(light);
    const on = light?.state === "on";
    const assumed = !!light?.attributes.assumed_state;
    const active = colorOf(light);
    const accent = accentOf(active);
    const transition = ents.transition ? hass.states[ents.transition]?.state : undefined;
    const ldrOn = ents.ldr ? hass.states[ents.ldr]?.state === "on" : false;
    const region = ents.region ? hass.states[ents.region]?.state : undefined;
    const level: number | null = light?.attributes.brightness_level ?? null;
    const steps: number = light?.attributes.brightness_steps ?? 10;
    const name = this._config.name || deviceName(hass, this._config.device_id);
    const regionBusy = this._busy.has("region");

    return html`
      <ha-card>
        <div class="card" style=${accent ? `--clt-accent:${accent}` : ""}>
          <div class="header">
            <span class="dot ${available ? "ok" : ""}"></span>
            <span class="name">${name}</span>
            ${available && assumed
              ? html`<span class="assumed" title=${t(hass, "assumed_hint")} aria-describedby="assumed-hint"
                    >${t(hass, "assumed")}</span
                  ><span id="assumed-hint" class="sr-only">${t(hass, "assumed_hint")}</span>`
              : nothing}
            <button
              class="icon-btn"
              title=${t(hass, "sync")}
              aria-label=${t(hass, "sync")}
              aria-expanded=${this._syncOpen ? "true" : "false"}
              @click=${() => (this._syncOpen = !this._syncOpen)}
            >
              <ha-icon icon="mdi:dots-vertical"></ha-icon>
            </button>
          </div>
          ${available
            ? nothing
            : html`<p class="line status"><ha-icon icon="mdi:bluetooth-off"></ha-icon>${t(hass, "unavailable")}</p>`}
          ${this._syncOpen ? this._renderSync(on, active?.key, level, transition, ldrOn, region, steps) : nothing}
          <div class="body ${available ? "" : "disabled"}" ?inert=${!available}>
            <div class="row four">
              ${this._config.show_time
                ? this._button(ents, "time", { icon: "mdi:clock-outline", label: t(hass, "time") })
                : html`<span></span>`}
              <select
                class="key text region ${regionBusy ? "busy" : ""}"
                ?disabled=${!ents.region}
                aria-disabled=${regionBusy ? "true" : "false"}
                title=${t(hass, "region")}
                aria-label=${t(hass, "region")}
                .value=${regionBusy ? noChange : live(region ?? "")}
                @change=${(ev: Event) =>
                  ents.region &&
                  this._run("region", "select", "select_option", {
                    entity_id: ents.region,
                    option: (ev.target as HTMLSelectElement).value,
                  })}
              >
                <option value="" hidden ?selected=${!region}></option>
                ${REGIONS.map((o) => html`<option value=${o} ?selected=${o === region}>${regionLabel(o)}</option>`)}
              </select>
              ${this._button(ents, "seconds", { text: t(hass, "seconds"), label: t(hass, "seconds_hint") })}
              ${this._key("power", {
                icon: "mdi:power",
                label: t(hass, "power"),
                pressed: on,
                extraClass: "power",
                run: () => this._run("power", "light", on ? "turn_off" : "turn_on", { entity_id: lightId }),
              })}
            </div>

            <div class="panel colors">
              ${COLORS.map((c) => {
                const id = `color_${c.key}`;
                const busy = this._busy.has(id);
                const selected = active?.key === c.key;
                return html`<button
                  class="swatch ${selected ? "selected" : ""} ${busy ? "busy" : ""}"
                  style="background:${c.css}"
                  aria-disabled=${busy ? "true" : "false"}
                  aria-label=${t(hass, id)}
                  aria-pressed=${selected ? "true" : "false"}
                  title=${t(hass, id)}
                  @click=${() =>
                    this._run(
                      id,
                      "light",
                      "turn_on",
                      c.hs ? { entity_id: lightId, hs_color: c.hs } : { entity_id: lightId, effect: "rainbow" },
                    )}
                ></button>`;
              })}
            </div>

            <div class="panel row four">
              ${TRANSITIONS.map((option) =>
                this._key(`transition_${option}`, {
                  text: option[0].toUpperCase() + option.slice(1),
                  pressed: transition === option,
                  missing: !ents.transition,
                  run: () =>
                    ents.transition &&
                    this._run(`transition_${option}`, "select", "select_option", {
                      entity_id: ents.transition,
                      option,
                    }),
                }),
              )}
            </div>

            <div class="row bottom ${this._config.show_time ? "" : "no-time"}">
              ${this._config.show_time
                ? html`<div class="panel grid2">
                    ${this._button(ents, "hour_plus", { text: `${t(hass, "hour")} +` })}
                    ${this._button(ents, "minute_plus", { text: `${t(hass, "minute")} +` })}
                    ${this._button(ents, "hour_minus", { text: `${t(hass, "hour")} −` })}
                    ${this._button(ents, "minute_minus", { text: `${t(hass, "minute")} −` })}
                  </div>`
                : nothing}
              <div class="panel stack">
                ${this._button(ents, "brighter", { icon: "mdi:brightness-7", label: t(hass, "brighter") })}
                ${this._button(ents, "darker", { icon: "mdi:brightness-5", label: t(hass, "darker") })}
              </div>
              <div class="panel stack">
                ${this._key("ldr", {
                  text: "LDR",
                  label: t(hass, "ldr"),
                  pressed: ldrOn,
                  missing: !ents.ldr,
                  run: () => ents.ldr && this._run("ldr", "switch", "toggle", { entity_id: ents.ldr }),
                })}
                ${this._button(ents, "mode", { text: t(hass, "mode"), label: t(hass, "mode_hint") })}
              </div>
            </div>

            <div
              class="level"
              role="meter"
              aria-label=${t(hass, "level")}
              aria-valuemin="0"
              aria-valuemax=${steps}
              aria-valuenow=${level ?? 0}
              title="${level ?? "?"}/${steps}"
            >
              <div class="level-fill" style="transform:scaleX(${level ? level / steps : 0})"></div>
            </div>
          </div>
          <p class="line error ${this._error ? "shown" : ""}" role="status" aria-live="polite">${this._error
              ? html`<ha-icon icon="mdi:alert-circle-outline"></ha-icon>${this._error}`
              : nothing}</p>
        </div>
      </ha-card>
    `;
  }

  private _renderSync(
    on: boolean,
    color: string | undefined,
    level: number | null,
    transition: string | undefined,
    ldr: boolean,
    region: string | undefined,
    steps: number,
  ) {
    const submit = async (ev: Event) => {
      ev.preventDefault();
      const data = new FormData(ev.target as HTMLFormElement);
      const payload: Record<string, unknown> = {
        device_id: this._config!.device_id,
        power: data.get("power") === "on",
        ldr: data.get("ldr") === "on",
      };
      for (const key of ["region", "color", "transition"]) {
        const value = data.get(key);
        if (value) payload[key] = value;
      }
      const lvl = Number(data.get("level"));
      if (lvl >= 1) payload.brightness_level = lvl;
      if (await this._run("sync", DOMAIN, "set_assumed_state", payload)) this._syncOpen = false;
    };
    const unchanged = html`<option value="">${t(this.hass, "unchanged")}</option>`;
    return html`
      <form class="sync" @submit=${submit}>
        <p class="muted">${t(this.hass, "sync_hint")}</p>
        <label class="check"><input type="checkbox" name="power" ?checked=${on} /> ${t(this.hass, "on")}</label>
        <label class="check"><input type="checkbox" name="ldr" ?checked=${ldr} /> ${t(this.hass, "ldr")}</label>
        <label class="field"
          >${t(this.hass, "region")}
          <select name="region">
            ${unchanged}
            ${REGIONS.map((o) => html`<option value=${o} ?selected=${o === region}>${regionLabel(o)}</option>`)}
          </select>
        </label>
        <label class="field"
          >${t(this.hass, "color")}
          <select name="color">
            ${unchanged}
            ${COLORS.map(
              (c) => html`<option value=${c.key} ?selected=${c.key === color}>${t(this.hass, `color_${c.key}`)}</option>`,
            )}
          </select>
        </label>
        <label class="field"
          >${t(this.hass, "transition")}
          <select name="transition">
            ${unchanged}
            ${TRANSITIONS.map((o) => html`<option value=${o} ?selected=${o === transition}>${o}</option>`)}
          </select>
        </label>
        <label class="field"
          >${t(this.hass, "level")}
          <input type="number" name="level" min="1" max=${steps} .value=${level ? String(level) : ""} />
        </label>
        <button
          type="submit"
          class="key text ${this._busy.has("sync") ? "busy" : ""}"
          aria-disabled=${this._busy.has("sync") ? "true" : "false"}
        >
          ${t(this.hass, "save")}
        </button>
      </form>
    `;
  }

  static styles = css`
    :host {
      --clt-accent: var(--primary-color);
      --clt-ease: cubic-bezier(0.16, 1, 0.3, 1);
      --clt-gap: 12px;
      --clt-key: 56px;
      --clt-hover: color-mix(in srgb, var(--primary-text-color) 6%, var(--card-background-color));
    }
    ha-card {
      padding: 16px;
    }
    .card {
      container-type: inline-size;
    }
    .sr-only {
      position: absolute;
      width: 1px;
      height: 1px;
      overflow: hidden;
      clip-path: inset(50%);
      white-space: nowrap;
    }
    .empty {
      display: grid;
      grid-template-columns: auto 1fr;
      align-items: center;
      gap: 12px;
      color: var(--secondary-text-color);
    }
    .empty-icon {
      display: grid;
      place-items: center;
      width: 40px;
      height: 40px;
      border-radius: 50%;
      background: var(--secondary-background-color);
      color: var(--state-icon-color);
    }
    .header {
      display: grid;
      grid-template-columns: auto minmax(0, 1fr);
      grid-auto-flow: column;
      grid-auto-columns: auto;
      align-items: center;
      gap: 8px;
      margin-bottom: var(--clt-gap);
    }
    .name {
      font-weight: 500;
      overflow: hidden;
      text-overflow: ellipsis;
      white-space: nowrap;
    }
    .muted {
      margin: 0;
      color: var(--secondary-text-color);
      font-size: 0.85em;
    }
    .assumed {
      padding: 0 8px;
      border-radius: 999px;
      box-shadow: inset 0 0 0 1px var(--divider-color);
      color: var(--secondary-text-color);
      font-size: 0.75em;
      line-height: 20px;
    }
    .dot {
      width: 8px;
      height: 8px;
      border-radius: 50%;
      background: var(--error-color);
    }
    .dot.ok {
      background: var(--success-color, var(--state-icon-color));
    }
    .line {
      display: flex;
      align-items: center;
      gap: 8px;
      margin: 0 0 var(--clt-gap);
      font-size: 0.85em;
      --mdc-icon-size: 18px;
    }
    .status {
      color: var(--secondary-text-color);
    }
    .error {
      margin: 0;
      color: var(--error-color);
    }
    .error.shown {
      margin-top: var(--clt-gap);
    }
    .body.disabled {
      opacity: 0.4;
    }
    .row {
      display: grid;
      gap: var(--clt-gap);
      margin-bottom: var(--clt-gap);
    }
    .four {
      grid-template-columns: repeat(4, minmax(0, 1fr));
    }
    .panel {
      background: var(--secondary-background-color);
      border-radius: 16px;
      padding: 12px;
      margin-bottom: var(--clt-gap);
    }
    .colors {
      display: grid;
      grid-template-columns: repeat(4, minmax(0, 1fr));
      gap: var(--clt-gap);
      justify-items: center;
    }
    .bottom {
      grid-template-columns: 2fr 1fr 1fr;
      align-items: stretch;
    }
    .bottom.no-time {
      grid-template-columns: 1fr 1fr;
    }
    .grid2 {
      display: grid;
      grid-template-columns: 1fr 1fr;
      gap: 8px;
      margin: 0;
    }
    .stack {
      display: grid;
      gap: 8px;
      margin: 0;
    }
    button {
      font: inherit;
      color: inherit;
      cursor: pointer;
      border: none;
    }
    .key {
      min-height: 44px;
      min-width: 0;
      border-radius: 999px;
      background-color: var(--card-background-color);
      color: var(--primary-text-color);
      box-shadow: inset 0 0 0 1px var(--divider-color);
      display: flex;
      align-items: center;
      justify-content: center;
      transition:
        transform 200ms var(--clt-ease),
        opacity 200ms var(--clt-ease),
        background-color 200ms var(--clt-ease);
    }
    .key.text {
      font-weight: 500;
      font-size: 0.9em;
    }
    select.key {
      appearance: none;
      font: inherit;
      border: none;
      text-align: center;
      text-align-last: center;
      padding: 0 8px;
      cursor: pointer;
    }
    .key.active {
      background-color: color-mix(in srgb, var(--clt-accent) 24%, var(--card-background-color));
      box-shadow: inset 0 0 0 1px color-mix(in srgb, var(--clt-accent) 60%, transparent);
    }
    .key:disabled {
      opacity: 0.4;
      cursor: not-allowed;
    }
    @media (hover: hover) {
      .key:not(.active):not(:disabled):not([aria-disabled="true"]):hover,
      .icon-btn:hover {
        background-color: var(--clt-hover);
      }
      .key.active:not([aria-disabled="true"]):hover,
      .swatch:not([aria-disabled="true"]):hover {
        opacity: 0.85;
      }
    }
    .key:not(:disabled):active,
    .swatch:active,
    .icon-btn:active {
      transform: scale(0.97);
    }
    [aria-disabled="true"] {
      cursor: progress;
    }
    .key:focus-visible,
    .swatch:focus-visible,
    .icon-btn:focus-visible {
      outline: 2px solid var(--clt-accent, var(--primary-color));
      outline-offset: 2px;
    }
    .busy {
      animation: clt-busy 800ms ease-in-out infinite;
    }
    @keyframes clt-busy {
      50% {
        opacity: 0.45;
      }
    }
    .icon-btn {
      display: grid;
      place-items: center;
      min-width: 44px;
      min-height: 44px;
      margin: -8px -8px -8px 0;
      background-color: transparent;
      border-radius: 50%;
      color: var(--secondary-text-color);
      transition:
        transform 200ms var(--clt-ease),
        background-color 200ms var(--clt-ease);
    }
    .swatch {
      width: min(var(--clt-key), 100%);
      aspect-ratio: 1;
      border-radius: 50%;
      box-shadow: inset 0 0 0 1px var(--divider-color);
      transition:
        transform 200ms var(--clt-ease),
        opacity 200ms var(--clt-ease);
    }
    .swatch.selected {
      outline: 2px solid var(--primary-text-color);
      outline-offset: 3px;
    }
    .level {
      height: 4px;
      border-radius: 2px;
      background: var(--divider-color);
      overflow: hidden;
    }
    .level-fill {
      height: 100%;
      background-color: var(--clt-accent);
      transform-origin: left;
      transition:
        transform 200ms var(--clt-ease),
        background-color 200ms var(--clt-ease);
    }
    .sync {
      display: grid;
      gap: 8px;
      padding: 12px;
      margin-bottom: var(--clt-gap);
      border-radius: 16px;
      background: var(--secondary-background-color);
    }
    .sync .check {
      display: flex;
      align-items: center;
      gap: 8px;
    }
    .sync .field {
      display: grid;
      gap: 4px;
      font-size: 0.85em;
      color: var(--secondary-text-color);
    }
    .sync select,
    .sync input[type="number"] {
      font: inherit;
      font-size: 1rem;
      min-height: 36px;
      padding: 0 8px;
      border: none;
      border-radius: 8px;
      background-color: var(--card-background-color);
      color: var(--primary-text-color);
      box-shadow: inset 0 0 0 1px var(--divider-color);
    }
    @container (max-width: 320px) {
      .row,
      .colors {
        gap: 8px;
      }
      .panel {
        padding: 8px;
      }
      .four,
      .bottom,
      .bottom.no-time {
        grid-template-columns: repeat(2, minmax(0, 1fr));
      }
      .bottom .grid2 {
        grid-column: 1 / -1;
      }
    }
    @media (prefers-reduced-motion: reduce) {
      .key,
      .swatch,
      .icon-btn,
      .level-fill {
        transition: none;
      }
      .key:active,
      .swatch:active,
      .icon-btn:active {
        transform: none;
      }
      .busy {
        animation: none;
        opacity: 0.6;
      }
    }
  `;
}
