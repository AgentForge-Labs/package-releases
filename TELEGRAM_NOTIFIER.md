# Telegram Notifier npm release

This channel handles only `agentforge-telegram-notifier`, `agentforge-telegram-notifier-cli`, and `agentforge-telegram-notifier-mcp`. It never handles SnapForge, the self-hosted Community Edition, server images, or source packages. These clients require a verified account/API key, including on Free. The public package contains executable client JavaScript and type declarations, not the TypeScript source tree, server or source maps.

1. Build and test the three clients from an approved product commit. Use `python3 telegram-notifier/prepare.py <built-npm-dir> <new-output-dir> <version>`; run the archive verifier and perform an isolated clean install (including the npm bin launcher and anonymous auth rejection).
2. Do not publish the old scoped release draft. After the unscoped workflow is on protected main, only use the newly verified, unscoped archives. In this repository, create a release draft for `telegram-notifier-vX.Y.Z` pointing to the current protected `main`. Upload only the three prepared tarballs. The owner publishes it. Releases with another product's tag or package manifest cannot enter this publisher.
3. For an npm package that does not exist yet, complete npm's authorized initial publication before configuring Trusted Publishing. Configure each of the three packages with repository `AgentForge-Labs/package-releases`, workflow `telegram-notifier-npm.yml`, environment `telegram-notifier-npm`, with direct publish permission. After verifying all bindings, set the repository variable `TELEGRAM_NOTIFIER_NPM_ENABLED=true`. No persistent npm write token is used.
4. Existing versions are not overwritten. A matching digest is accepted on re-verification; a different digest is a hard failure. Verify public install after npm completes processing.

## NuGet (.NET)

The NuGet release is independent of Telegram Notifier npm and SnapForge.
Use an owner-published immutable release with tag
`telegram-notifier-dotnet-vX.Y.Z`, exactly one
`AgentForge.TelegramNotifier.X.Y.Z.nupkg`, and the corresponding SHA-256
allowlist entry in `telegram-notifier-nuget/` on protected main.
Package builds, SDK source, PDBs, and symbols packages do not ship here.

The NuGet Trusted Publishing policy is scoped to this repository,
`telegram-notifier-nuget.yml`, environment `telegram-notifier-nuget`,
and package `AgentForge.TelegramNotifier`. The environment requires
the repository owner's approval and disallows admin bypass.
