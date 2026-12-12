# GitHub publication review

**Status:** Public portfolio target; local repository only, no commits or remote. The first commit still needs a curated code-first file list.

- **Code:** MIT license added for original code and documentation only; see LICENSE_SCOPE.md. It does not grant rights to data or other third-party material.
- **Data source:** OpenF1 historical API. Its documentation describes the service as unofficial and historical access as free, but it does not state a license for the underlying timing and interval values.
- **Local caches:** `data/raw/` is excluded by `.gitignore`; files remain locally available for reproducibility.
- **Replay data and HTML:** `outputs/replay_data.json` and the generated HTML contain timing/position data. Hold them out of a public release until underlying redistribution rights are confirmed. A private repo does not change source terms.
- **Interaction check:** The replay controls still need a user-side browser smoke test.
- **Branding:** This is an independent historical reconstruction, not an official broadcast or F1 product. Do not add broadcast footage, F1/team logos, or imply second-by-second official timing.
