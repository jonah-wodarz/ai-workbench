# Changelog

Changes to the `ai-workbench` plugin and the repository around it. Versions follow [SemVer](https://semver.org/); while the version is 0.x, any release may change behaviour. doc-kit and the creative-design bundle keep their own changelogs.

## 0.1.0 — Plugin marketplace
The repository installs as a Claude Code plugin.

- **Added**
  - `.claude-plugin/plugin.json` — plugin `ai-workbench`; Claude Code finds every skill in `skills/`. No hooks.
  - `.claude-plugin/marketplace.json` — one-plugin marketplace `ai-workbench`, source the repository root.
  - `CHANGELOG.md` — this file.
- **Changed**
  - `README.md` — plugin install commands, the `.claude-plugin/` row in *Contents*, the manifest check in *Checks*; overlap with `creative-design` noted.
