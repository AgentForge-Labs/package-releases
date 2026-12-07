# SnapForge npm releases

The public release workflow publishes three client packages: `screenshotmcp-cli`, `screenshotmcp-sdk`, and `screenshotmcp-mcp`. The rendering service remains private, and hosted operations require an account.

1. Build and test the npm clients in the product repository. Feed only those tarballs into `python3 prepare.py <built-npm-dir> <new-output-dir> <version>`.
2. Run `python3 verify.py <output-dir> <version>`. Install the tarballs in an empty directory and check that the CLI and libraries load and refuse unauthenticated hosted work.
3. Create a GitHub Release draft in this repository pointing at the current protected `main`. Use a new `snapforge-vX.Y.Z` tag and attach exactly the three verified tarballs. No server artifacts or source maps.
4. The owner publishes the GitHub Release. The workflow qualifies the immutable release and publishes previously absent package versions to npm. Identical versions are safe to retry; conflicting versions require a new version. If a newer main commit lands before qualification runs, inspect the failed run before taking action.

The npm settings for each existing package must trust `AgentForge-Labs/package-releases`, workflow `snapforge-npm.yml`, environment `snapforge-npm`, with direct publish enabled. Configure this only when the first release is ready. Set the repository variable `SNAPFORGE_NPM_ENABLED=true` after the bindings are verified. No npm write token is stored in this repository. A registry provenance statement describes the publishing workflow; the source build happens separately.
