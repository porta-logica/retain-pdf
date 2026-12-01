> English translation of [frontend/desktop/src/main/vendor/cordis/README.md](../../../../../../../../frontend/desktop/src/main/vendor/cordis/README.md). The Chinese original is authoritative.

# vendor/cordis

This directory contains the [Cordis](https://github.com/cordiverse/cordis) plugin framework, which is used by the main process of the desktop shell. It is included here as-is, without being installed as an npm dependency.
The main process only references it through `src/main/cordis.js`. The reasons for this approach and its use are explained in `docs/ops/planning/desktop-cordis-pilot/20261022-桌面壳主进程用Cordis试点.md`.

## Versions and Sources

| File | Source | npm integrity | Upstream file SHA256 |
|---|---|---|---|
| `cordis.mjs` | `lib/index.js` from `cordis@4.0.0-rc.12` | `sha512-/ZtRivYxr5sffTULPewHuX5kEy5sWi8oADHSpnt0KjAd8uKRIj+kv4fh3lxtutIfVlgwJVFVXWOQp/gYa+kIOQ==` | `cabbe279876480eddd84e344c2fdc8e7e5eb32580a4e1ea24b0e05a46ad0c2ed` |
| `cosmokit.mjs` | `lib/index.mjs` from `cosmokit@1.8.1` | `sha512-PDBv4l90xZKrUsZ0vtoycgZpO/j4iFsqJXrAxsyBDsnQRI7ZMJXIjgDJsKNjd5L8jnVnnlrDCdhkFbTncgCVjQ==` | `8c493c6ab7e44ab7608e407e84a79e86dfb6c17b8067cbccfcf29c011285f72a` |
| `LICENSE` | LICENSE from the cordiverse/cordis repository (MIT, same author and license as cosmokit) | | |

## Modifications

Only one modification was made: in `cordis.mjs`, seven instances of `from "cosmokit";` were changed to `from "./cosmokit.mjs";` to allow cosmokit to be found without going through `node_modules`. `src/main/vendor-cordis.test.mjs` reverts this change and compares against the upstream SHA256. Any other byte changes will cause the tests to fail.

The `cordis` dependency `@standard-schema/spec` only includes type definitions and is not required at runtime.

## Upgrade

```sh
npm pack cordis@<version> cosmokit@<version>
# After unpacking:
cp <cosmokit>/package/lib/index.mjs cosmokit.mjs
sed 's#from "cosmokit";#from "./cosmokit.mjs";#' <cordis>/package/lib/index.js > cordis.mjs
```

Then, update the versions and SHA256 values in the table above and in `vendor-cordis.test.mjs`. Cordis 4 is still a candidate release, and the upstream README states that the API may change at any time. After upgrading, run `npm test` and actually start the desktop application once to verify.