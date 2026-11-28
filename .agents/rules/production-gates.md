---
trigger: always_on
---

# Channel 2 Production Gates

Follow these non-negotiable review gates on every episode in `Video_channel2`:

1. **Script Gate:** Never generate voice or art until the user approves `idea.md` (concept + 3 hooks + verified sources) and `script.md` (clean + performance narration + shot sheet).
2. **Cast & Art Gate:** Always check `assets/LIBRARY.md` before asking for new images. Show `previews/cast_sheet.png` and wait for approval.
3. **Draft / Storyboard Gate:** Before any full 1080p Blender render, render `--draft` stills (`previews/storyboard.png` + `previews/safezones.png`) and wait for approval.
4. **Feedback Gate:** When the user gives feedback, list what you understood and your planned fixes, ask *"Any more feedback?"*, and wait for confirmation before re-rendering.
5. **Cleanup Gate:** After final approval, run `cleanup` to free heavy Blender PNG sequences (`bgr/`) and notify the user to empty Trash if needed.
