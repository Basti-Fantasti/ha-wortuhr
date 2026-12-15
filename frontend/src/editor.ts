import { LitElement, html, nothing } from "lit";
import type { CardConfig, HomeAssistant } from "./types";
import { DOMAIN, t } from "./model";

/** Optional keys that are left out of the stored config when empty. */
const OPTIONAL_TEXT_KEYS = ["device_id", "name"] as const;

type Schema = ReadonlyArray<Record<string, unknown>>;

const TILE_SCHEMA: Schema = [
  { name: "device_id", required: true, selector: { device: { filter: { integration: DOMAIN } } } },
  { name: "name", selector: { text: {} } },
];

const REMOTE_SCHEMA: Schema = [...TILE_SCHEMA, { name: "show_time", selector: { boolean: {} } }];

/** Shared visual editor for both cards, built on HA's ha-form. */
export class CltWortuhrCardEditor extends LitElement {
  static properties = { hass: { attribute: false }, _config: { state: true } };
  hass?: HomeAssistant;
  private _config?: CardConfig;

  setConfig(config: CardConfig): void {
    this._config = { ...config };
  }

  private get _isRemote(): boolean {
    return !!this._config?.type?.includes("remote");
  }

  private _label = (schema: { name: string }) => t(this.hass, schema.name === "device_id" ? "device" : schema.name);

  private _helper = (schema: { name: string }) => (schema.name === "name" ? t(this.hass, "name_helper") : undefined);

  private _changed(ev: CustomEvent): void {
    ev.stopPropagation();
    const value = ev.detail?.value as Partial<CardConfig> | undefined;
    if (!value || typeof value !== "object") return;
    // ha-form sends the complete data; a key it removed must stay removed.
    const config: Record<string, unknown> = { ...value };
    for (const key of OPTIONAL_TEXT_KEYS) {
      const value = config[key];
      if (value === undefined || value === null || (typeof value === "string" && value.trim() === "")) {
        delete config[key];
      }
    }
    if (this._config?.type) config.type = this._config.type;
    this._config = config as unknown as CardConfig;
    this.dispatchEvent(new CustomEvent("config-changed", { detail: { config }, bubbles: true, composed: true }));
  }

  protected render() {
    if (!this.hass || !this._config) return nothing;
    // The remote card defaults show_time to true; the toggle must show that default.
    const data = this._isRemote ? { show_time: true, ...this._config } : this._config;
    return html`<ha-form
      .hass=${this.hass}
      .data=${data}
      .schema=${this._isRemote ? REMOTE_SCHEMA : TILE_SCHEMA}
      .computeLabel=${this._label}
      .computeHelper=${this._helper}
      @value-changed=${this._changed}
    ></ha-form>`;
  }
}
