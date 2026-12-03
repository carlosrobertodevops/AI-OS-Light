# AI OS Light · 1.1.2-preview.4

Give the downloaded ZIP to your local Codex or Claude Code session and paste this:

> Set up AI OS Light from this ZIP. Follow INSTALL.md, back up my current dashboard automatically, and show me how to switch back.

To return later, tell the same assistant:

> Take me back to my 1.1.1 dashboard.

## For the setup assistant

Use the ZIP checksum from Builder Start Here. Extract to a new, permanent folder outside the old dashboard and notes. Use an installed Python 3.11 or newer. On Windows use `py -3` in place of `python3`. Run these commands from the extracted AI-OS-Light folder. Keep the local server process available after handing back its browser tab.

**New installation (Mac, Windows or Linux).** Run `python3 -I -B install.py new`. Use the same installation folder and command to reopen it. If the user already installed preview.3 as a separate fresh dashboard, stop its known session and run `python3 -I -B install.py new --from-preview "<existing AI-OS-Light folder>"` from the new package. Reuse this same command to keep its imported workspace and browser preferences. On Windows this release offers a separate fresh dashboard. Keep an existing Windows 1.1.1 installation as the user's original dashboard. This release cannot transfer a Windows 1.1.1 installation.

**Existing 1.1.1 (Mac or Linux).** Use the actual 1.1.1 folder, browser profile, and exact origin including hostname and port from the user's usual tab. Ask which one only if ambiguous. If the old server is running, stop it through its own known terminal session. If you cannot identify it safely, ask the user to close that server. Never kill a process identified only by port. Leave the original files and browser storage in place.

Run `python3 -I -B install.py upgrade --old "<1.1.1 folder>" --origin "<exact old origin>"`. Setup opens a local page that saves the dashboard's four persistent browser settings automatically. If the old tab is in a different browser/profile from the system default, use `--no-open` and navigate the original tab to the printed **Browser backup URL**. After verification, open the printed **Light preview** URL in the same profile. Do not use a temporary browser profile, take screenshots as backups, copy browser databases or request an export. If the profile or backup cannot be verified, stop. Never substitute a fresh install for a failed upgrade.

Setup copies the old installation and its linked notes, checks a trial restore, then opens Light with the saved layout. It needs space for the backup and the trial copy. Other websites' preferences, other profiles and temporary tab state are outside the backup. Keep the backup folder private. The original and Light keep their own layouts.

**Already using the upgraded preview.** Use `python3 -I -B install.py reopen` from this new package with the same workspace. This reuses the saved preview address, backup, and layout, including work done in preview.2 and preview.3. For a custom workspace, supply its existing `--root "<workspace>"` on reopen, rollback and restore. Do not upgrade from 1.1.1 again or extract over an existing package. If the previous preview is still running, stop its known session before reopening with the new package.

**Return.** The **Return to 1.1.1** button works inside Light. From the new package, `python3 -I -B install.py rollback` opens the original dashboard even after Light has stopped. Open it in the same browser profile as before. Existing settings take priority. A cleared profile receives the four backed-up preferences when you open the printed return link. If the original folder was moved, the command can show the saved copy read-only. If the original dashboard is already running on its usual address, use that tab. Light's own layout is available again through `reopen`.

**Independent file recovery.** Run `python3 -I -B install.py restore --restore-to "<new folder>"` to reconstruct the original files and saved browser settings separately without overwriting anything. Keep the package, Light workspace and verified backup. Report any errors in plain language.
