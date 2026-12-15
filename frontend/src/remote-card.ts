import { LitElement, css, html, nothing } from "lit";
import type { CardConfig, HomeAssistant } from "./types";
import {
  COLORS,
  REGIONS,
  TRANSITIONS,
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

  static getConfigElement(): HTMLElement {
    return document.createElement("clt-wortuhr-card-editor");
  }

  static getStubConfig(hass: HomeAssistant): Partial<CardConfig> {
    return { device_id: firstClockDevice(hass), show_time: true };
  }

  setConfig(config: CardConfig): void {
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
    super.disconnectedCallback();
  }

  /** Call a service for one key: the key is busy until HA answers, errors show inline. */
  private async _run(key: string, domain: string, service: string, data: Record<string, unknown>): Promise<void> {
    if (!this.hass || this._busy.has(key)) return;
    this._busy = new Set(this._busy).add(key);
    try {
      await this.hass.callService(domain, service, data);
    } catch (err) {
      this._showError(err);
    } finally {
      const next = new Set(this._busy);
      next.delete(key);
      this._busy = next;
    }
  }

  private _showError(err: unknown): void {
    const message = (err as { message?: string } | undefined)?.message;
    this._error = message || String(err);
    window.clearTimeout(this._errorTimer);
    this._errorTimer = window.setTimeout(() => (this._error = undefined), ERROR_TIMEOUT_MS);
  }

  private _press(key: string): void {
    const entityId = findEntities(this.hass!, this._config?.device_id).buttons[key];
    if (entityId) this._run(key, "button", "press", { entity_id: entityId });
  }

  /** Class suffix for a key that waits for its service call. */
  private _state(key: string): string {
    return this._busy.has(key) ? "busy" : "";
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
    const ents = findEntities(this.hass, this._config.device_id);
    if (!ents.light) return this._empty(t(this.hass, "no_entities"));
    const light = this.hass.states[ents.light];
    const available = isAvailable(light);
    const on = light?.state === "on";
    const assumed = !!light?.attributes.assumed_state;
    const active = colorOf(light);
    const accent = accentOf(active);
    const transition = ents.transition ? this.hass.states[ents.transition]?.state : undefined;
    const ldrOn = ents.ldr ? this.hass.states[ents.ldr]?.state === "on" : false;
    const region = ents.region ? this.hass.states[ents.region]?.state : undefined;
    const level: number | null = light?.attributes.brightness_level ?? null;
    const steps: number = light?.attributes.brightness_steps ?? 10;
    const name = this._config.name || deviceName(this.hass, this._config.device_id);

    return html`
      <ha-card>
        <div class="card" style=${accent ? `--clt-accent:${accent}` : ""}>
          <div class="header">
            <span class="dot ${available ? "ok" : ""}"></span>
            <span class="name">${name}</span>
            ${available && assumed
              ? html`<span class="assumed" title=${t(this.hass, "assumed_hint")}>${t(this.hass, "assumed")}</span>`
              : nothing}
            <button
              class="icon-btn"
              title=${t(this.hass, "sync")}
              aria-label=${t(this.hass, "sync")}
              aria-expanded=${this._syncOpen ? "true" : "false"}
              @click=${() => (this._syncOpen = !this._syncOpen)}
            >
              <ha-icon icon="mdi:dots-vertical"></ha-icon>
            </button>
          </div>
          ${available
            ? nothing
            : html`<p class="line status"><ha-icon icon="mdi:bluetooth-off"></ha-icon>${t(this.hass, "unavailable")}</p>`}
          ${this._syncOpen ? this._renderSync(on, active?.key, level, transition, ldrOn, region, steps) : nothing}
          <div class="body ${available ? "" : "disabled"}">
            <div class="row four">
              ${this._config.show_time
                ? html`<button
                    class="key ${this._state("time")}"
                    ?disabled=${this._busy.has("time")}
                    title=${t(this.hass, "time")}
                    aria-label=${t(this.hass, "time")}
                    @click=${() => this._press("time")}
                  >
                    <ha-icon icon="mdi:clock-outline"></ha-icon>
                  </button>`
                : html`<span></span>`}
              <select
                class="key text region ${this._state("region")}"
                ?disabled=${this._busy.has("region")}
                title=${t(this.hass, "region")}
                aria-label=${t(this.hass, "region")}
                @change=${(ev: Event) =>
                  ents.region &&
                  this._run("region", "select", "select_option", {
                    entity_id: ents.region,
                    option: (ev.target as HTMLSelectElement).value,
                  })}
              >
                ${REGIONS.map((o) => html`<option value=${o} ?selected=${o === region}>${regionLabel(o)}</option>`)}
              </select>
              <button
                class="key text ${this._state("seconds")}"
                ?disabled=${this._busy.has("seconds")}
                title=${t(this.hass, "seconds_hint")}
                @click=${() => this._press("seconds")}
              >
                ${t(this.hass, "seconds")}
              </button>
              <button
                class="key power ${on ? "active" : ""} ${this._state("power")}"
                ?disabled=${this._busy.has("power")}
                aria-label=${t(this.hass, "power")}
                aria-pressed=${on ? "true" : "false"}
                @click=${() => this._run("power", "light", on ? "turn_off" : "turn_on", { entity_id: ents.light })}
              >
                <ha-icon icon="mdi:power"></ha-icon>
              </button>
            </div>

            <div class="panel colors">
              ${COLORS.map(
                (c) => html`<button
                  class="swatch ${active?.key === c.key ? "selected" : ""} ${this._state(`color_${c.key}`)}"
                  style="background:${c.css}"
                  ?disabled=${this._busy.has(`color_${c.key}`)}
                  aria-label=${c.key}
                  aria-pressed=${active?.key === c.key ? "true" : "false"}
                  @click=${() =>
                    this._run(
                      `color_${c.key}`,
                      "light",
                      "turn_on",
                      c.hs ? { entity_id: ents.light, hs_color: c.hs } : { entity_id: ents.light, effect: "rainbow" },
                    )}
                ></button>`,
              )}
            </div>

            <div class="panel row four">
              ${TRANSITIONS.map(
                (option) => html`<button
                  class="key text ${transition === option ? "active" : ""} ${this._state(`transition_${option}`)}"
                  ?disabled=${this._busy.has(`transition_${option}`)}
                  aria-pressed=${transition === option ? "true" : "false"}
                  @click=${() =>
                    ents.transition &&
                    this._run(`transition_${option}`, "select", "select_option", {
                      entity_id: ents.transition,
                      option,
                    })}
                >
                  ${option[0].toUpperCase() + option.slice(1)}
                </button>`,
              )}
            </div>

            <div class="row bottom ${this._config.show_time ? "" : "no-time"}">
              ${this._config.show_time
                ? html`<div class="panel grid2">
                    ${(
                      [
                        ["hour_plus", `${t(this.hass, "hour")} +`],
                        ["minute_plus", `${t(this.hass, "minute")} +`],
                        ["hour_minus", `${t(this.hass, "hour")} −`],
                        ["minute_minus", `${t(this.hass, "minute")} −`],
                      ] as const
                    ).map(
                      ([key, label]) => html`<button
                        class="key text ${this._state(key)}"
                        ?disabled=${this._busy.has(key)}
                        @click=${() => this._press(key)}
                      >
                        ${label}
                      </button>`,
                    )}
                  </div>`
                : nothing}
              <div class="panel stack">
                <button
                  class="key ${this._state("brighter")}"
                  ?disabled=${this._busy.has("brighter")}
                  title=${t(this.hass, "brighter")}
                  aria-label=${t(this.hass, "brighter")}
                  @click=${() => this._press("brighter")}
                >
                  <ha-icon icon="mdi:brightness-7"></ha-icon>
                </button>
                <button
                  class="key ${this._state("darker")}"
                  ?disabled=${this._busy.has("darker")}
                  title=${t(this.hass, "darker")}
                  aria-label=${t(this.hass, "darker")}
                  @click=${() => this._press("darker")}
                >
                  <ha-icon icon="mdi:brightness-5"></ha-icon>
                </button>
              </div>
              <div class="panel stack">
                <button
                  class="key text ${ldrOn ? "active" : ""} ${this._state("ldr")}"
                  ?disabled=${this._busy.has("ldr")}
                  title=${t(this.hass, "ldr")}
                  aria-pressed=${ldrOn ? "true" : "false"}
                  @click=${() => ents.ldr && this._run("ldr", "switch", "toggle", { entity_id: ents.ldr })}
                >
                  LDR
                </button>
                <button
                  class="key text ${this._state("mode")}"
                  ?disabled=${this._busy.has("mode")}
                  title=${t(this.hass, "mode_hint")}
                  @click=${() => this._press("mode")}
                >
                  ${t(this.hass, "mode")}
                </button>
              </div>
            </div>

            <div
              class="level"
              role="meter"
              aria-label=${t(this.hass, "level")}
              aria-valuemin="0"
              aria-valuemax=${steps}
              aria-valuenow=${level ?? 0}
              title="${level ?? "?"}/${steps}"
            >
              <div class="level-fill" style="transform:scaleX(${level ? level / steps : 0})"></div>
            </div>
          </div>
          ${this._error
            ? html`<p class="line error" role="status">
                <ha-icon icon="mdi:alert-circle-outline"></ha-icon>${this._error}
              </p>`
            : nothing}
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
    const submit = (ev: Event) => {
      ev.preventDefault();
      const form = ev.target as HTMLFormElement;
      const data = new FormData(form);
      const payload: Record<string, unknown> = {
        device_id: this._config!.device_id,
        power: data.get("power") === "on",
        ldr: data.get("ldr") === "on",
        region: data.get("region"),
        color: data.get("color"),
        transition: data.get("transition"),
      };
      const lvl = Number(data.get("level"));
      if (lvl >= 1) payload.brightness_level = lvl;
      this._syncOpen = false;
      this._run("sync", "clt_wortuhr", "set_assumed_state", payload);
    };
    return html`
      <form class="sync" @submit=${submit}>
        <p class="muted">${t(this.hass, "sync_hint")}</p>
        <label class="check"><input type="checkbox" name="power" ?checked=${on} /> ${t(this.hass, "on")}</label>
        <label class="check"><input type="checkbox" name="ldr" ?checked=${ldr} /> ${t(this.hass, "ldr")}</label>
        <label class="field"
          >${t(this.hass, "region")}
          <select name="region">
            ${REGIONS.map((o) => html`<option value=${o} ?selected=${o === region}>${regionLabel(o)}</option>`)}
          </select>
        </label>
        <label class="field"
          >${t(this.hass, "color")}
          <select name="color">
            ${COLORS.map((c) => html`<option value=${c.key} ?selected=${c.key === color}>${c.key}</option>`)}
          </select>
        </label>
        <label class="field"
          >${t(this.hass, "transition")}
          <select name="transition">
            ${TRANSITIONS.map((o) => html`<option value=${o} ?selected=${o === transition}>${o}</option>`)}
          </select>
        </label>
        <label class="field"
          >${t(this.hass, "level")}
          <input type="number" name="level" min="1" max=${steps} .value=${level ? String(level) : ""} />
        </label>
        <button type="submit" class="key text">${t(this.hass, "save")}</button>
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
      display: flex;
      align-items: center;
      gap: 8px;
      margin-bottom: var(--clt-gap);
    }
    .name {
      font-weight: 500;
      flex: 1;
      min-width: 0;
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
      flex: none;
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
      margin: var(--clt-gap) 0 0;
      color: var(--error-color);
    }
    .body.disabled {
      opacity: 0.4;
      pointer-events: none;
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
    @media (hover: hover) {
      .key:not(.active):not(:disabled):hover {
        background-color: var(--clt-hover);
      }
      .key.active:not(:disabled):hover,
      .swatch:not(:disabled):hover {
        opacity: 0.85;
      }
    }
    .key:active,
    .swatch:active {
      transform: scale(0.97);
    }
    .key:disabled,
    .swatch:disabled {
      cursor: progress;
    }
    .key:focus-visible,
    .swatch:focus-visible,
    .icon-btn:focus-visible {
      outline: 2px solid var(--primary-color);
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
      background: none;
      padding: 4px;
      border-radius: 50%;
      color: var(--secondary-text-color);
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
      .level-fill {
        transition: none;
      }
      .key:active,
      .swatch:active {
        transform: none;
      }
      .busy {
        animation: none;
        opacity: 0.6;
      }
    }
  `;
}
