import { CltWortuhrRemoteCard } from "./remote-card";
import { CARD_VERSION } from "./model";

declare global {
  interface Window {
    customCards?: Array<Record<string, unknown>>;
  }
}

function define(name: string, ctor: CustomElementConstructor): void {
  if (!customElements.get(name)) customElements.define(name, ctor);
}

define("clt-wortuhr-remote-card", CltWortuhrRemoteCard);

window.customCards = window.customCards || [];
window.customCards.push({
  type: "clt-wortuhr-remote-card",
  name: "CLT Wortuhr – Fernbedienung",
  description: "Alle Tasten der CLT-Fernbedienung mit Zustandsanzeige.",
  preview: true,
});

console.info(`%c CLT-WORTUHR-CARDS %c ${CARD_VERSION} `, "background:#3949ab;color:#fff", "");
