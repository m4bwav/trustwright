bump: patch

- The version and the changelog now come from change files: a pull request adds `changes/<branch>.md`, and the `version` workflow sets the next version, writes CHANGELOG.md, tags the commit and publishes the release. Before, each pull request edited the version and the top of CHANGELOG.md by hand, so two open pull requests conflicted. Tests now run on every pull request. Reason: owner request 2026-12-11.
