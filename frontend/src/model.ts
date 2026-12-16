import type { HassEntity, HomeAssistant, LocalizeFunc } from "./types";

/** Replaced by the version from manifest.json when rollup builds the bundle. */
declare const __CARD_VERSION__: string;

export const DOMAIN = "clt_wortuhr";
export const CARD_VERSION = __CARD_VERSION__;

export interface ClockColor {
  key: string;
  css: string;
  hs?: [number, number];
}

export const COLORS: ClockColor[] = [
  { key: "red", css: "#e53935", hs: [0, 100] },
  { key: "green", css: "#43a047", hs: [120, 100] },
  { key: "dark_blue", css: "#3949ab", hs: [240, 100] },
  { key: "pink", css: "#d81b60", hs: [320, 100] },
  { key: "white", css: "#f5f5f5", hs: [0, 0] },
  { key: "light_blue", css: "#29b6f6", hs: [200, 100] },
  { key: "yellow", css: "#fdd835", hs: [60, 100] },
  {
    key: "rainbow",
    css: "conic-gradient(#e53935, #fdd835, #43a047, #29b6f6, #3949ab, #d81b60, #e53935)",
  },
];

export const TRANSITIONS = ["normal", "fade", "matrix", "slide"] as const;

/** Label of a transition option: "fade" -> "Fade". */
export function transitionLabel(option: string): string {
  return option[0].toUpperCase() + option.slice(1);
}

/** Options of the region select, in the order the clock cycles through them. */
export const REGIONS = ["de", "de_sw", "de_ba", "de_sa", "ch", "ch_x", "en", "fr", "it", "nl", "es"] as const;

/** Label as the clock shows it: "de_sw" -> "DE SW". */
export function regionLabel(option: string): string {
  return option.toUpperCase().replace("_", " ");
}

export interface ClockEntities {
  light?: string;
  transition?: string;
  region?: string;
  ldr?: string;
  /** Button entities by translation key, e.g. seconds, time, hour_plus. */
  buttons: Record<string, string>;
}

/** Find the entities of one clock through the entity registry. */
export function findEntities(hass: HomeAssistant, deviceId: string | undefined): ClockEntities {
  const result: ClockEntities = { buttons: {} };
  if (!deviceId) return result;
  for (const entry of Object.values(hass.entities)) {
    if (entry.platform !== DOMAIN || entry.device_id !== deviceId) continue;
    const domain = entry.entity_id.split(".")[0];
    const key = entry.translation_key ?? "";
    if (domain === "light") result.light = entry.entity_id;
    else if (domain === "select" && key === "transition") result.transition = entry.entity_id;
    else if (domain === "select" && key === "region") result.region = entry.entity_id;
    else if (domain === "switch" && key === "ldr") result.ldr = entry.entity_id;
    else if (domain === "button" && key) result.buttons[key] = entry.entity_id;
  }
  return result;
}

/** Caches findEntities per entity registry object and device. */
export class EntityCache {
  private _entities?: HomeAssistant["entities"];
  private _deviceId?: string;
  private _result: ClockEntities = { buttons: {} };

  get(hass: HomeAssistant, deviceId: string | undefined): ClockEntities {
    if (hass.entities !== this._entities || deviceId !== this._deviceId) {
      this._entities = hass.entities;
      this._deviceId = deviceId;
      this._result = findEntities(hass, deviceId);
    }
    return this._result;
  }
}

/** Buttons the integration makes unavailable while the light sensor sets the brightness. */
export const MANUAL_ONLY_BUTTONS = ["brighter", "darker"] as const;

/** Entities whose state the remote card shows, for hassChanged. */
export function remoteEntities(ents: ClockEntities): Array<string | undefined> {
  return [ents.light, ents.transition, ents.region, ents.ldr, ...MANUAL_ONLY_BUTTONS.map((key) => ents.buttons[key])];
}

/** True when the key of a button entity cannot be pressed: the entity is missing or unavailable. */
export function buttonDisabled(hass: HomeAssistant, entityId: string | undefined): boolean {
  return !entityId || hass.states[entityId]?.state === "unavailable";
}

/** True when a hass update matters to a card that shows the given entities. */
export function hassChanged(
  old: HomeAssistant | undefined,
  hass: HomeAssistant | undefined,
  entityIds: Array<string | undefined>,
): boolean {
  if (!old || !hass) return true;
  if (
    old.entities !== hass.entities ||
    old.devices !== hass.devices ||
    old.language !== hass.language ||
    old.themes !== hass.themes
  ) {
    return true;
  }
  return entityIds.some((id) => id !== undefined && old.states[id] !== hass.states[id]);
}

export function firstClockDevice(hass: HomeAssistant): string | undefined {
  return Object.values(hass.entities ?? {}).find((e) => e.platform === DOMAIN && e.device_id)?.device_id ?? undefined;
}

export function deviceName(hass: HomeAssistant, deviceId?: string): string {
  const device = deviceId ? hass.devices[deviceId] : undefined;
  return device?.name_by_user || device?.name || "CLT Wortuhr";
}

export function colorOf(light?: HassEntity): ClockColor | undefined {
  const key = light?.attributes.clock_color;
  return COLORS.find((c) => c.key === key);
}

/** UI accent from the clock color, slightly desaturated. None for white and rainbow. */
export function accentOf(color?: ClockColor): string | undefined {
  if (!color?.hs || color.hs[1] === 0) return undefined;
  return `hsl(${color.hs[0]} ${Math.round(color.hs[1] * 0.7)}% 55%)`;
}

export function isAvailable(entity?: HassEntity): boolean {
  return !!entity && entity.state !== "unavailable";
}

interface ServiceError {
  message?: string;
  translation_domain?: string;
  translation_key?: string;
  translation_placeholders?: Record<string, unknown>;
}

/**
 * Message for a failed service call: translated exception, raw message, generic text.
 * loaded is the localize function from loadBackendTranslation; it is asked when hass.localize
 * does not know the exception yet.
 */
export function errorText(hass: HomeAssistant | undefined, err: unknown, loaded?: LocalizeFunc): string {
  const e = (err ?? {}) as ServiceError;
  if (e.translation_key) {
    const key = `component.${e.translation_domain ?? DOMAIN}.exceptions.${e.translation_key}.message`;
    for (const localize of [hass?.localize, loaded]) {
      const text = localize?.(key, e.translation_placeholders);
      if (text) return text;
    }
  }
  return e.message || t(hass, "error_unknown");
}

/**
 * Error texts of one card. The frontend loads exception translations only on request,
 * so the first error loads those of the integration; later errors reuse the result.
 */
export class ErrorTexts {
  private _loaded?: Promise<LocalizeFunc | undefined>;

  async text(hass: HomeAssistant | undefined, err: unknown): Promise<string> {
    if (hass?.loadBackendTranslation && !this._loaded) {
      this._loaded = hass.loadBackendTranslation("exceptions", DOMAIN).catch(() => undefined);
    }
    return errorText(hass, err, await this._loaded);
  }
}

const TEXT: Record<string, Record<string, string>> = {
  de: {
    choose_device: "Im Karteneditor eine Uhr wählen.",
    no_entities: "Keine Entitäten zu dieser Uhr gefunden. Im Karteneditor eine andere Uhr wählen.",
    unavailable: "Nicht erreichbar",
    assumed: "angenommen",
    assumed_state: "angenommener Zustand",
    assumed_hint: "Die Uhr meldet keinen Zustand. Abweichungen über das Menü abgleichen.",
    sync: "Zustand abgleichen",
    sync_hint: "Korrigiert nur, was Home Assistant annimmt. Es wird nichts gesendet.",
    save: "Übernehmen",
    on: "An",
    power: "Ein/Aus",
    brighter: "Heller",
    darker: "Dunkler",
    ldr: "Lichtsensor (automatisch)",
    seconds: "Sekunden",
    seconds_hint: "Zeigt kurz die Sekunden",
    color: "Farbe",
    transition: "Übergang",
    level: "Helligkeitsstufe",
    region: "Region",
    mode: "Mode",
    mode_hint: "Öffnet das Einstellungsmenü der Uhr, Zeit schließt es",
    time: "Zeit",
    hour: "Std",
    minute: "Min",
    device: "Uhr",
    name: "Name (optional)",
    name_helper: "Leer lassen, um den Gerätenamen zu zeigen.",
    show_time: "Tasten zum Stellen der Uhrzeit zeigen",
    unchanged: "unverändert",
    off: "Aus",
    open_remote: "Fernbedienung öffnen",
    close: "Schließen",
    error_unknown: "Befehl fehlgeschlagen.",
    color_red: "Rot",
    color_green: "Grün",
    color_dark_blue: "Dunkelblau",
    color_pink: "Pink",
    color_white: "Weiß",
    color_light_blue: "Hellblau",
    color_yellow: "Gelb",
    color_rainbow: "Regenbogen",
  },
  en: {
    choose_device: "Choose a clock in the card editor.",
    no_entities: "No entities found for this clock. Choose another clock in the card editor.",
    unavailable: "Unavailable",
    assumed: "assumed",
    assumed_state: "assumed state",
    assumed_hint: "The clock reports no state. Correct differences from the menu.",
    sync: "Correct state",
    sync_hint: "Only corrects what Home Assistant assumes. Nothing is sent.",
    save: "Apply",
    on: "On",
    power: "Power",
    brighter: "Brighter",
    darker: "Darker",
    ldr: "Light sensor (automatic)",
    seconds: "Seconds",
    seconds_hint: "Shows the seconds briefly",
    color: "Color",
    transition: "Transition",
    level: "Brightness level",
    region: "Region",
    mode: "Mode",
    mode_hint: "Opens the clock's settings menu, Time closes it",
    time: "Time",
    hour: "Hr",
    minute: "Min",
    device: "Clock",
    name: "Name (optional)",
    name_helper: "Leave empty to show the device name.",
    show_time: "Show time setting keys",
    unchanged: "unchanged",
    off: "Off",
    open_remote: "Open remote",
    close: "Close",
    error_unknown: "Command failed.",
    color_red: "Red",
    color_green: "Green",
    color_dark_blue: "Dark blue",
    color_pink: "Pink",
    color_white: "White",
    color_light_blue: "Light blue",
    color_yellow: "Yellow",
    color_rainbow: "Rainbow",
  },
};

export function t(hass: HomeAssistant | undefined, key: string): string {
  const lang = hass?.language?.startsWith("de") ? "de" : "en";
  return TEXT[lang][key] ?? key;
}
