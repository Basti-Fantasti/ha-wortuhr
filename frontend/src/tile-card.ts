import { LitElement, css, html, nothing, type PropertyValues } from "lit";
import type { CardConfig, HomeAssistant } from "./types";
import {
  EntityCache,
  ErrorTexts,
  accentOf,
  colorOf,
  deviceName,
  firstClockDevice,
  hassChanged,
  isAvailable,
  t,
} from "./model";
import type { CltWortuhrRemoteCard } from "./remote-card";

const ERROR_TIMEOUT_MS = 6000;

/** Theme variables copied onto the dialog, which lives outside the dashboard (view themes). */
const THEME_VARS = [
  "--primary-color",
  "--accent-color",
  "--primary-text-color",
  "--secondary-text-color",
  "--text-primary-color",
  "--disabled-text-color",
  "--primary-background-color",
  "--secondary-background-color",
  "--card-background-color",
  "--ha-card-background",
  "--ha-card-border-radius",
  "--ha-card-box-shadow",
  "--ha-card-border-color",
  "--ha-card-border-width",
  "--divider-color",
  "--error-color",
  "--success-color",
  "--state-icon-color",
  "--mdc-dialog-scrim-color",
  "--ha-font-family-body",
];

/** Copy the theme variables in effect at the tile onto the dialog. */
function syncTheme(source: Element, dialog: HTMLElement): void {
  const computed = getComputedStyle(source);
  for (const name of THEME_VARS) {
    const value = computed.getPropertyValue(name);
    if (value) dialog.style.setProperty(name, value);
    else dialog.style.removeProperty(name);
  }
}

/** Modal dialog with a remote card. Appended to document.body, removes itself on close. */
export class CltWortuhrDialog extends LitElement {
  static properties = { hass: { attribute: false }, config: { attribute: false } };
  hass?: HomeAssistant;
  config?: CardConfig;
  private _downOnBackdrop = false;

  /** Close the dialog and remove it from the page. */
  close(): void {
    const dialog = this._dialog;
    if (dialog?.open) dialog.close();
    this._finish();
  }

  private get _dialog(): HTMLDialogElement | null {
    return this.renderRoot.querySelector("dialog");
  }

  /** Runs once: on close() and again, as a no-op, on the native close event. */
  private _finish = () => {
    if (!this.isConnected) return;
    this.remove();
    this.dispatchEvent(new Event("closed"));
  };

  private _onCancel = (ev: Event) => {
    ev.preventDefault();
    this.close();
  };

  /** The backdrop, plus the transparent parts of the sheet around the card and the close key. */
  private _isBackdrop(target: EventTarget | null): boolean {
    if (target === this._dialog) return true;
    return target instanceof HTMLElement && (target.classList.contains("sheet") || target.classList.contains("bar"));
  }

  private _onPointerDown = (ev: PointerEvent) => {
    this._downOnBackdrop = this._isBackdrop(ev.target);
  };

  /** Close only when the press started and ended on the backdrop (no close after a drag out of the card). */
  private _onClick = (ev: MouseEvent) => {
    const down = this._downOnBackdrop;
    this._downOnBackdrop = false;
    if (down && this._isBackdrop(ev.target)) this.close();
  };

  protected firstUpdated(): void {
    const dialog = this._dialog!;
    if (typeof dialog.showModal === "function") dialog.showModal();
    else dialog.setAttribute("open", "");
  }

  protected updated(changed: PropertyValues): void {
    if (changed.has("config") && this.config) {
      const card = this.renderRoot.querySelector("clt-wortuhr-remote-card") as CltWortuhrRemoteCard | null;
      card?.setConfig({ ...this.config, type: "custom:clt-wortuhr-remote-card" });
    }
  }

  protected render() {
    const name = this.config?.name || (this.hass ? deviceName(this.hass, this.config?.device_id) : "");
    return html`
      <dialog
        aria-label=${name}
        @cancel=${this._onCancel}
        @close=${this._finish}
        @pointerdown=${this._onPointerDown}
        @click=${this._onClick}
      >
        <div class="sheet">
          <div class="bar">
            <button class="close" autofocus aria-label=${t(this.hass, "close")} @click=${() => this.close()}>
              <ha-icon icon="mdi:close"></ha-icon>
            </button>
          </div>
          <clt-wortuhr-remote-card .hass=${this.hass}></clt-wortuhr-remote-card>
        </div>
      </dialog>
    `;
  }

  static styles = css`
    :host {
      display: contents;
      --clt-ease: cubic-bezier(0.16, 1, 0.3, 1);
    }
    dialog {
      width: min(440px, calc(100vw - 32px));
      max-width: none;
      max-height: calc(100dvh - 32px);
      padding: 0;
      border: none;
      background: transparent;
      color: var(--primary-text-color);
      font-family: var(--ha-font-family-body, inherit);
      overflow: auto;
      overscroll-behavior: contain;
    }
    dialog::backdrop {
      background: var(--mdc-dialog-scrim-color, rgb(16 16 20 / 0.5));
    }
    .sheet {
      display: grid;
      gap: 8px;
      animation: clt-rise 200ms var(--clt-ease);
    }
    .bar {
      display: grid;
      justify-content: end;
    }
    .close {
      display: grid;
      place-items: center;
      width: 44px;
      height: 44px;
      border: none;
      border-radius: 50%;
      background-color: var(--card-background-color);
      color: var(--primary-text-color);
      box-shadow: inset 0 0 0 1px var(--divider-color);
      cursor: pointer;
      transition:
        transform 200ms var(--clt-ease),
        background-color 200ms var(--clt-ease);
    }
    @media (hover: hover) {
      .close:hover {
        background-color: color-mix(in srgb, var(--primary-text-color) 6%, var(--card-background-color));
      }
    }
    .close:active {
      transform: scale(0.97);
    }
    .close:focus-visible {
      outline: 2px solid var(--primary-color);
      outline-offset: 2px;
    }
    @keyframes clt-rise {
      from {
        transform: translateY(16px);
        opacity: 0;
      }
    }
    @media (max-width: 600px) {
      dialog {
        width: 100vw;
        max-height: 90dvh;
        margin: auto 0 0;
      }
      .bar {
        padding: 0 8px;
      }
      clt-wortuhr-remote-card {
        --ha-card-border-radius: 16px 16px 0 0;
        --clt-safe-bottom: env(safe-area-inset-bottom, 0px);
      }
      @keyframes clt-rise {
        from {
          transform: translateY(32px);
          opacity: 0;
        }
      }
    }
    @media (prefers-reduced-motion: reduce) {
      .sheet {
        animation: none;
      }
      .close {
        transition: none;
      }
      .close:active {
        transform: none;
      }
    }
  `;
}

/** Compact tile: name, state and a power key. Tapping the tile opens the remote in a dialog. */
export class CltWortuhrTileCard extends LitElement {
  static properties = {
    hass: { attribute: false, noAccessor: true },
    preview: { type: Boolean },
    _config: { state: true },
    _busy: { state: true },
    _error: { state: true },
  };

  /** Set by HA in the card picker and editor: the tile must not open a dialog there. */
  preview = false;
  private _hass?: HomeAssistant;
  private _config?: CardConfig;
  private _busy = false;
  private _error?: string;
  private _errorTimer?: number;
  private _errorTexts = new ErrorTexts();
  private _dialog?: CltWortuhrDialog;
  private _lookup = new EntityCache();

  /** Forwarded to an open dialog even when the tile itself skips the render. */
  get hass(): HomeAssistant | undefined {
    return this._hass;
  }

  set hass(hass: HomeAssistant | undefined) {
    const old = this._hass;
    this._hass = hass;
    if (this._dialog) this._dialog.hass = hass;
    this.requestUpdate("hass", old);
  }

  static getConfigElement(): HTMLElement {
    return document.createElement("clt-wortuhr-card-editor");
  }

  static getStubConfig(hass: HomeAssistant): Partial<CardConfig> {
    const deviceId = firstClockDevice(hass);
    return deviceId ? { device_id: deviceId } : {};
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
    if (this._dialog) this._dialog.config = this._config;
  }

  getCardSize(): number {
    return 1;
  }

  getGridOptions() {
    return { columns: 6, min_columns: 6, rows: 1, min_rows: 1 };
  }

  /** A tile that is only moved (masonry re-layout, rotation) reconnects at once and keeps its dialog. */
  disconnectedCallback(): void {
    window.clearTimeout(this._errorTimer);
    this._error = undefined;
    super.disconnectedCallback();
    queueMicrotask(() => {
      if (this.isConnected) return;
      this._dialog?.close();
      this._dialog = undefined;
    });
  }

  protected shouldUpdate(changed: PropertyValues): boolean {
    if (!changed.has("hass") || changed.size > 1) return true;
    if (!this._hass) return true;
    const light = this._lookup.get(this._hass, this._config?.device_id).light;
    return hassChanged(changed.get("hass") as HomeAssistant | undefined, this._hass, [light]);
  }

  protected updated(changed: PropertyValues): void {
    const old = changed.get("hass") as HomeAssistant | undefined;
    if (this._dialog && changed.has("hass") && old?.themes !== this._hass?.themes) syncTheme(this, this._dialog);
  }

  private _open(): void {
    if (this._dialog || !this._config || this.preview) return;
    const dialog = document.createElement("clt-wortuhr-dialog") as CltWortuhrDialog;
    syncTheme(this, dialog);
    dialog.hass = this._hass;
    dialog.config = this._config;
    dialog.addEventListener("closed", () => {
      this._dialog = undefined;
      if (this.isConnected) this.renderRoot.querySelector<HTMLElement>("button.open")?.focus();
    });
    this._dialog = dialog;
    document.body.appendChild(dialog);
  }

  private async _toggle(lightId: string, on: boolean): Promise<void> {
    if (!this._hass || this._busy) return;
    this._busy = true;
    try {
      await this._hass.callService("light", on ? "turn_off" : "turn_on", { entity_id: lightId }, undefined, false);
    } catch (err) {
      this._error = await this._errorTexts.text(this._hass, err);
      window.clearTimeout(this._errorTimer);
      this._errorTimer = window.setTimeout(() => (this._error = undefined), ERROR_TIMEOUT_MS);
    } finally {
      this._busy = false;
    }
  }

  private _empty(text: string) {
    return html`<ha-card>
      <div class="tile empty">
        <span class="icon"><ha-icon icon="mdi:clock-digital"></ha-icon></span>
        <span class="secondary">${text}</span>
      </div>
    </ha-card>`;
  }

  protected render() {
    const hass = this._hass;
    if (!hass || !this._config) return nothing;
    if (!this._config.device_id) return this._empty(t(hass, "choose_device"));
    const lightId = this._lookup.get(hass, this._config.device_id).light;
    if (!lightId) return this._empty(t(hass, "no_entities"));
    const light = hass.states[lightId];
    const available = isAvailable(light);
    const on = light?.state === "on";
    const accent = accentOf(colorOf(light));
    const level = light?.attributes.brightness_level;
    const steps = light?.attributes.brightness_steps ?? 10;
    const assumed = available && !!light?.attributes.assumed_state;
    const name = this._config.name || deviceName(hass, this._config.device_id);
    const powerLabel = assumed ? `${t(hass, "power")} (${t(hass, "assumed_state")})` : t(hass, "power");
    const secondary = available
      ? [t(hass, on ? "on" : "off"), level ? `${level}/${steps}` : "", assumed ? t(hass, "assumed") : ""]
          .filter(Boolean)
          .join(" · ")
      : t(hass, "unavailable");

    return html`
      <ha-card>
        <div class="tile" style=${accent ? `--clt-accent:${accent}` : ""}>
          <button
            class="open"
            aria-haspopup="dialog"
            aria-label="${name}: ${t(hass, "open_remote")}"
            @click=${this._open}
          >
            <span class="icon ${on && available ? "on" : ""}"><ha-icon icon="mdi:clock-digital"></ha-icon></span>
            <span class="text">
              <span class="primary">${name}</span>
              <span class="secondary ${this._error ? "error" : ""}">${this._error ?? secondary}</span>
            </span>
          </button>
          <button
            class="power ${on ? "on" : ""} ${this._busy ? "busy" : ""}"
            ?disabled=${!available}
            aria-disabled=${this._busy ? "true" : "false"}
            aria-label=${powerLabel}
            title=${powerLabel}
            aria-pressed=${on ? "true" : "false"}
            @click=${() => this._toggle(lightId, on)}
          >
            <ha-icon icon="mdi:power"></ha-icon>
          </button>
          <span class="sr-only" role="status" aria-live="polite">${this._error ?? ""}</span>
        </div>
      </ha-card>
    `;
  }

  static styles = css`
    :host {
      --clt-accent: var(--primary-color);
      --clt-ease: cubic-bezier(0.16, 1, 0.3, 1);
      --clt-hover: color-mix(in srgb, var(--primary-text-color) 6%, var(--card-background-color));
    }
    ha-card {
      height: 100%;
      overflow: hidden;
    }
    .tile {
      display: grid;
      grid-template-columns: minmax(0, 1fr) auto;
      align-items: center;
      gap: 8px;
      height: 100%;
      padding: 0 8px 0 0;
      box-sizing: border-box;
    }
    .tile.empty {
      grid-template-columns: auto minmax(0, 1fr);
      gap: 12px;
      padding: 8px 12px;
    }
    .sr-only {
      position: absolute;
      width: 1px;
      height: 1px;
      overflow: hidden;
      clip-path: inset(50%);
      white-space: nowrap;
    }
    button {
      font: inherit;
      color: inherit;
      border: none;
      cursor: pointer;
    }
    .open {
      display: grid;
      grid-template-columns: auto minmax(0, 1fr);
      align-items: center;
      gap: 12px;
      height: 100%;
      padding: 8px 0 8px 12px;
      background-color: transparent;
      text-align: start;
      border-radius: var(--ha-card-border-radius, 12px);
      transition:
        transform 200ms var(--clt-ease),
        background-color 200ms var(--clt-ease);
    }
    .icon {
      display: grid;
      place-items: center;
      width: 40px;
      height: 40px;
      border-radius: 50%;
      background-color: var(--secondary-background-color);
      color: var(--state-icon-color);
      transition: background-color 200ms var(--clt-ease);
    }
    .icon.on {
      background-color: color-mix(in srgb, var(--clt-accent) 28%, var(--card-background-color));
      color: var(--primary-text-color);
      box-shadow: inset 0 0 0 1px color-mix(in srgb, var(--clt-accent) 60%, transparent);
    }
    .text {
      display: grid;
      min-width: 0;
    }
    .primary,
    .secondary {
      overflow: hidden;
      text-overflow: ellipsis;
      white-space: nowrap;
    }
    .primary {
      font-weight: 500;
      color: var(--primary-text-color);
    }
    .secondary {
      font-size: 0.85em;
      color: var(--secondary-text-color);
    }
    .secondary.error {
      color: var(--error-color);
    }
    .power {
      display: grid;
      place-items: center;
      width: 44px;
      height: 44px;
      border-radius: 50%;
      background-color: var(--secondary-background-color);
      color: var(--secondary-text-color);
      transition:
        transform 200ms var(--clt-ease),
        opacity 200ms var(--clt-ease),
        background-color 200ms var(--clt-ease);
    }
    .power.on {
      background-color: color-mix(in srgb, var(--clt-accent) 28%, var(--card-background-color));
      color: var(--primary-text-color);
      box-shadow: inset 0 0 0 1px color-mix(in srgb, var(--clt-accent) 60%, transparent);
    }
    .power:disabled {
      opacity: 0.4;
      cursor: not-allowed;
    }
    .power[aria-disabled="true"] {
      cursor: progress;
    }
    @media (hover: hover) {
      .open:hover {
        background-color: var(--clt-hover);
      }
      .power:not(:disabled):not([aria-disabled="true"]):hover {
        opacity: 0.85;
      }
    }
    .open:active,
    .power:not(:disabled):active {
      transform: scale(0.97);
    }
    .open:focus-visible,
    .power:focus-visible {
      outline: 2px solid var(--clt-accent, var(--primary-color));
      outline-offset: -2px;
    }
    .busy {
      animation: clt-busy 800ms ease-in-out infinite;
    }
    @keyframes clt-busy {
      50% {
        opacity: 0.45;
      }
    }
    @media (prefers-reduced-motion: reduce) {
      .open,
      .icon,
      .power {
        transition: none;
      }
      .open:active,
      .power:not(:disabled):active {
        transform: none;
      }
      .busy {
        animation: none;
        opacity: 0.6;
      }
    }
  `;
}
