REGIME — SOVEREIGN INTELLIGENCE
Approved prototype adoption pack
Source commit: b51936265c056b64b34ecae0aabab82158e8ea99
Published version: 1
Preview: https://regime-sovereign-prototype.growingcurry2048.chatgpt.site

1. Download and extract this ZIP in a dedicated folder accessible to Codex in VS Code.
2. Open the existing REGIME investment project in VS Code (not a new project).
3. Give Codex the absolute path to this extracted folder and direct it to read and execute CODEX_IMPLEMENTATION.md in full.
4. The approved-reference directory contains the byte-for-byte published HTML, CSS and JavaScript. No hosting identity, source credentials or git metadata are included. Keep these reference files unchanged.
5. To view the untouched reference locally, run a static web server in approved-reference/ (for example python3 -m http.server 8765) and open http://localhost:8765/ in your browser. This is the interactive demo, not a connected investment engine.
6. Verify source hashes from this folder using shasum -a 256 -c SHA256SUMS.txt on macOS, or sha256sum -c SHA256SUMS.txt on Linux.

The production implementation must replace saved/illustrative data with actual backend data, not alter model mathematics to match the demo.
