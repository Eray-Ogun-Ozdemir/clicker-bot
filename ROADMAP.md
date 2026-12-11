# Clicker Bot roadmap

These are proposed improvements, ordered by the value they bring to recording, editing and debugging browser workflows.

| Priority | Feature | First usable version | Status |
| --- | --- | --- | --- |
| 1 | Recording inspector | Open a recording and see each step's action, target and value. Highlight the current step during playback and keep the failed step selected. | Done |
| 2 | Step editor | Edit, reorder or remove recorded steps and save a copy. Open existing JSON recordings with their original step order and viewport. | Done |
| 3 | Manual workflow builder | Enable the manual preparation option. Create a workflow from a starting URL and add click, fill and Enter steps through the same editor. | Done |
| 4 | Waits and playback controls | Add a wait for an element to become visible, a configurable timeout and a stop button that closes the playback browser. | Done |
| 5 | Assertions and failure details | Check expected text or a destination URL. Show expected and actual results alongside the failed step, with an optional local screenshot. | Done |
| 6 | Recording collections | Group saved workflows by project in the sidebar and reopen a recording by name. | Done |
| 7 | Test data variables | Supply different input values at playback time so one recording can cover multiple test cases. | Done |
| 8 | Additional browser interactions | Extend recording and playback to dropdown selections, checkboxes and new tabs, with a round-trip test for each interaction. | Done. Dropdowns, checkboxes, radio buttons, holds, drag and drop, new tabs, popups and closing them are recorded; scroll, hover, double-click, right-click and key presses can be added in the inspector |

## Next

Items 1 to 8 are done. The open work is tracked in issues:

- [#13](https://github.com/Eray-Ogun-Ozdemir/clicker-bot/issues/13): verify the Windows build and credential flow.
- [#14](https://github.com/Eray-Ogun-Ozdemir/clicker-bot/issues/14): actions inside iframes.
- [#16](https://github.com/Eray-Ogun-Ozdemir/clicker-bot/issues/16): record hover, scroll and other keys, which can already be added by hand.
- [#38](https://github.com/Eray-Ogun-Ozdemir/clicker-bot/issues/38): run collections on a schedule and report the results.
- [#39](https://github.com/Eray-Ogun-Ozdemir/clicker-bot/issues/39): import Java (Selenium) test scenarios as flows.
- [#43](https://github.com/Eray-Ogun-Ozdemir/clicker-bot/issues/43): group assets, browser scripts and packaging files into folders.
- [#44](https://github.com/Eray-Ogun-Ozdemir/clicker-bot/issues/44): split recorder.py into file format, credentials and playback modules.
- [#45](https://github.com/Eray-Ogun-Ozdemir/clicker-bot/issues/45): turn app.py's main() into a class and share the segmented control.
- [#46](https://github.com/Eray-Ogun-Ozdemir/clicker-bot/issues/46): build a field's selector once per focus instead of on every keystroke.
