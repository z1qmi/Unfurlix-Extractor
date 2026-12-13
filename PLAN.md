# Implementation plan

1. Create a local Git project, isolated Python environment, pinned runtime and Windows build tools.
2. Build a keyboard-accessible PySide6 window with file pickers, drag and drop, settings, live activity and cancel controls.
3. Check the upstream Windows binary help and matching source. Wrap only supported commands in QProcess with safe status events.
4. Inspect package content metadata, resolve NCAs, discover partitions and verify base output in a unique work directory.
5. Match patch metadata and Program indices and test access to both archives before merging.
6. Group add-on content by ID, reject mismatches and verify each output.
7. Check free space, handle failures and interruption, publish by a non-replacing rename, then optionally clean up.
8. Review native rendering at different sizes in both themes.
9. Run repeatable offline tests and real backend tests with generated, non-game data. Document gaps.
10. Package and smoke-test a portable x64 executable and ship setup notes and source.

## Interface direction

A Windows file utility for people organizing local dumps. Energy 2, rhythm 2, motion 1.
Use a cartridge mark for file recognition, a quiet graphite or paper workspace and teal for selected controls and the primary action.
Segoe UI matches Windows pickers. Keep source fields together, give the destination and options a narrower column, and let the live log span both.
Reserve animation for indeterminate activity so large operations never suggest an invented completion time.
