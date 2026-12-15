import resolve from "@rollup/plugin-node-resolve";
import typescript from "@rollup/plugin-typescript";
import terser from "@rollup/plugin-terser";
import { readFileSync } from "node:fs";

// The card version comes from the integration manifest, so the two cannot drift apart.
const manifest = JSON.parse(
  readFileSync(new URL("../custom_components/clt_wortuhr/manifest.json", import.meta.url), "utf8"),
);

/** Replaces __CARD_VERSION__ in the sources with the manifest version. */
function cardVersion() {
  return {
    name: "card-version",
    transform(code) {
      if (!code.includes("__CARD_VERSION__")) return null;
      return { code: code.replaceAll("__CARD_VERSION__", JSON.stringify(manifest.version)), map: null };
    },
  };
}

export default {
  input: "src/index.ts",
  output: {
    file: "../custom_components/clt_wortuhr/www/clt-wortuhr-cards.js",
    format: "es",
  },
  plugins: [resolve(), typescript({ noEmit: false, outDir: undefined }), cardVersion(), terser()],
};
