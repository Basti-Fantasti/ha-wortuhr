import { LitElement, html, nothing } from "lit";
import type { CardConfig, HomeAssistant } from "./types";
import { DOMAIN, t } from "./model";

/** Optional keys that are left out of the stored config when empty. */
const OPTIONAL_TEXT_KEYS = ["device_id", "name"] as const;

/** Shared visual editor for both cards, built on HA's ha-form. */
export class CltWortuhrCardEditor extends LitElement {
  static properties = { hass: { attribute: false }, _config: { state: true } };
  hass?: HomeAssistant;
  private _config?: CardConfig;

  setConfig(config: CardConfig): void {
    this._config = { ...config };
  }

  private get _schema() {
    const schema: Array<Record<string, unknown>> = [
      { name: "device_id", required: true, selector: { device: { integration: DOMAIN } } },
      { name: "name", selector: { text: {} } },
    ];
    if (this._config?.type?.includes("remote")) {
      schema.push({ name: "show_time", selector: { boolean: {} } });
    }
    return schema;
  }

  private _label = (field: { name: string }) => t(this.hass, field.name === "device_id" ? "device" : field.name);

  private _helper = (field: { name: string }) => (field.name === "name" ? t(this.hass, "name_helper") : undefined);

  private _changed(ev: CustomEvent): void {
    ev.stopPropagation();
    // ha-form sends the complete data; a key it removed must stay removed.
    const config: Record<string, unknown> = { ...(ev.detail.value as Partial<CardConfig>) };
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
    return html`<ha-form
      .hass=${this.hass}
      .data=${this._config}
      .schema=${this._schema}
      .computeLabel=${this._label}
      .computeHelper=${this._helper}
      @value-changed=${this._changed}
    ></ha-form>`;
  }
}
