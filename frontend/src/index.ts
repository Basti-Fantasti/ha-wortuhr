import { CltWortuhrRemoteCard } from "./remote-card";
import { CARD_VERSION } from "./model";
import { CltWortuhrDialog, CltWortuhrTileCard } from "./tile-card";
import { CltWortuhrCardEditor } from "./editor";

declare global {
  interface Window {
    customCards?: Array<Record<string, unknown>>;
  }
}

function define(name: string, ctor: CustomElementConstructor): void {
  if (!customElements.get(name)) customElements.define(name, ctor);
}

/** Announce a card in the card picker once, even if the bundle loads twice. */
function registerCard(card: Record<string, unknown>): void {
  window.customCards = window.customCards || [];
  if (!window.customCards.some((c) => c.type === card.type)) window.customCards.push(card);
}

define("clt-wortuhr-remote-card", CltWortuhrRemoteCard);

registerCard({
  type: "clt-wortuhr-remote-card",
  name: "CLT Wortuhr Remote",
  description: "All keys of the CLT remote with state display.",
  preview: true,
});

define("clt-wortuhr-card-editor", CltWortuhrCardEditor);
define("clt-wortuhr-dialog", CltWortuhrDialog);
define("clt-wortuhr-tile-card", CltWortuhrTileCard);

registerCard({
  type: "clt-wortuhr-tile-card",
  name: "CLT Wortuhr Tile",
  description: "Compact tile with power key. Tap to open the remote.",
  preview: true,
});

console.info(`%c CLT-WORTUHR-CARDS %c ${CARD_VERSION} `, "background:#3949ab;color:#fff", "");
