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
| 8 | Additional browser interactions | Extend recording and playback to dropdown selections, checkboxes and new tabs, with a round-trip test for each interaction. | Dropdowns, checkboxes, radio buttons, holds and drag and drop are recorded; scroll, hover, double-click, right-click and key presses can be added in the inspector; new tabs open ([#8](https://github.com/Eray-Ogun-Ozdemir/clicker-bot/issues/8)) |

## Next

Items 1 to 7 are done. The open work is tracked in issues:

- [#8](https://github.com/Eray-Ogun-Ozdemir/clicker-bot/issues/8): follow new tabs and popups during recording and playback.
- [#11](https://github.com/Eray-Ogun-Ozdemir/clicker-bot/issues/11): an automated record-and-replay test suite and CI.
- [#13](https://github.com/Eray-Ogun-Ozdemir/clicker-bot/issues/13): verify the Windows build and credential flow.
- [#14](https://github.com/Eray-Ogun-Ozdemir/clicker-bot/issues/14): actions inside iframes.
- [#15](https://github.com/Eray-Ogun-Ozdemir/clicker-bot/issues/15): selectors that survive layout changes.
- [#16](https://github.com/Eray-Ogun-Ozdemir/clicker-bot/issues/16): record hover, scroll and other keys, which can already be added by hand.
- [#17](https://github.com/Eray-Ogun-Ozdemir/clicker-bot/issues/17): playback speed and headless playback.
