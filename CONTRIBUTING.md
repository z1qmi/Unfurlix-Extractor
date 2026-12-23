# Contributing

For a bug report, include the Unfurlix version, Windows version, input types, selected filesystems, steps to reproduce, expected output and actual result. Share a short redacted excerpt from the app log if helpful. Remove identifying paths and title IDs. Never attach keys, tickets, input archives, extracted content, settings or raw NSTool output.

For a change, branch from `main`, follow the [Windows build instructions](README.md#development) and run the [test suite](TESTING.md). Add a regression test when fixing a bug. Use only generated fixtures and ephemeral test material. Keep changes focused and explain which cases you tested.

The GUI lives in `unfurlix/window.py`. Keep process execution and raw backend output in `unfurlix/backend.py`. Add UI-safe messages for errors and preserve the rule that incomplete results stay in the work folder.

Report security concerns [privately](SECURITY.md).
