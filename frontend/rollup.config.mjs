import resolve from "@rollup/plugin-node-resolve";
import typescript from "@rollup/plugin-typescript";
import terser from "@rollup/plugin-terser";

export default {
  input: "src/index.ts",
  output: {
    file: "../custom_components/clt_wortuhr/www/clt-wortuhr-cards.js",
    format: "es",
  },
  plugins: [resolve(), typescript({ noEmit: false, outDir: undefined }), terser()],
};
