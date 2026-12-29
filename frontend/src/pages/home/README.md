# Portal illustrations

The five thumbnails, no-canvas fallback and moving view use the same geometry. The public records are [1GFL](https://www.rcsb.org/structure/1GFL), [1MBN](https://www.rcsb.org/structure/1MBN), [1UBQ](https://www.rcsb.org/structure/1UBQ), [4HHB](https://www.rcsb.org/structure/4HHB) and [1CRN](https://www.rcsb.org/structure/1CRN).

`illustrations.json` records the SHA-256 digest of each RCSB file at `https://files.rcsb.org/download/<id>.pdb`. The order of the coordinate lists follows the chain IDs in `chains`. Each row stores a Cα position in hundredths of an ångström and a drawing code. A code of 1 or 2 indicates the span of a deposited HELIX or SHEET record. Other positions use 0. Only chain A of 1GFL is shown. The renderer keeps chains and coordinate gaps separate. Ribbon width, colors, lighting and orientation are for illustration.

The first frame of each view is stored as a small PNG. To generate a new set in a clean assets directory without the five existing posters, use Node 24 from `frontend/`.

```sh
node --import ./tests/register-ts.mjs scripts/render-protein-posters.mjs
```

Run `npm test` to check each decoded PNG against the renderer. After `npm run build`, run `node scripts/check-portal-ui.mjs chrome` or `node scripts/check-portal-ui.mjs msedge` with Playwright Core available. These checks intercept all browser requests and use local fixtures for both deployment modes.
