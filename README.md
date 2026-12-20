# Path of Exile 2 Campaign Tracker

A Windows desktop split timer for the six-act Path of Exile 2 campaign. The tracker reads the game's local log and accepts manual splits. It supports Hardcore and Softcore, recoverable runs, historical comparisons, and separate records for campaign segments and both ascendancy trials.

## Download for Windows

Download **PoE2CampaignTracker.exe** under **Assets** on the [latest GitHub release](https://github.com/LatinaEnjoyer/Poe2-Speedrun-Tracker/releases/latest). Open it on 64-bit Windows. The executable includes Python, Qt, and the campaign configuration.

If you built the tracker locally, open `PoE2CampaignTracker.exe` in the project root.

## Configure and run

1. Open **Settings**, choose **Browse**, and select the game installation's live `logs\Client.txt`. The location depends on where you installed the game.
2. Select **Save Settings**. The sidebar reports whether the log can be read. The monitor begins at the end of the file.
3. In **Live Run**, select **New Run**, then choose your league and mode. Select **Start** when ready. Leave both character fields blank to link the name and class from the first level-up logged after starting, or enter both fields to link the character immediately. The default game mode is Hardcore.
4. Use **Pause** and **Resume** between sessions. A restored active run starts paused and retains the most recent checkpoint.
5. Use **Manual Split** for the suggested pending milestone. Double-click a row to complete that milestone, including a skipped one. Right-click a segment heading to start its timer manually. Use **Actions** or a trial row's context menu to manage trial attempts, and **Actions → Register Death** for the death fallback.

A Hardcore death stops the timer and shows a red banner. Select **Continue as Softcore** in the banner or Run History, then **Resume**, to keep the same run and all its times. From then on it qualifies for Softcore records and is marked **Started in Hardcore** in Run History. In Softcore, one banner shows the total deaths and the location and time of the latest death while the timer continues.

Use **Active Runs** to switch between unfinished runs of any type. Creating or switching to a run pauses the previous one. When your character is ready in the game, select **Start** or **Resume** on the chosen run. Only that running timer receives live progression. Unfinished runs are saved across restarts.

The gold stopwatch icon has a green dot in its top-right corner while the timer is running.

Enable the timer overlay in **Settings → Timer Overlay** to show the selected run's time while Path of Exile 2 is in focus. To move it, clear **Lock overlay position**, save, return to the game, and drag the timer. Lock it again to let clicks pass through. Switching away from the game hides the overlay and leaves the timer running. The Hooded One's post-fight line after The Beast in Nexus of Nightmare ends Act 6 and the campaign, and the overlay hides.

The tracker warns if it detects combat activity or a pending milestone while the selected timer is stopped. The warning leaves the timer and splits untouched. Closing the tracker with a running timer asks for confirmation.
6. If a route bypasses a boundary or the log misses one, manually complete that transition milestone before recording the next act. Manual corrections use the elapsed time shown at the time of the correction. When an automatic split has been undone, reapply it manually if needed.
7. Click an act card to inspect its progression. **Return to current act** exits inspection. **Go to current split** restores scroll following after manual scrolling.

Default Windows hotkeys are F6 for start, pause or resume, F7 for a manual split, F8 for undo, and F9 to abandon the run with confirmation. Settings accepts combinations such as `Ctrl+Shift+F7`. Clearing a binding disables it. Registration errors appear in Settings.

Use **Simple Run → New Run** to time the campaign and Act completions without tracking boss splits, segments, or trials. Simple and detailed runs share Act and campaign personal bests within each game mode. When a Simple Run leads the campaign records, detailed milestone comparisons use the fastest completed detailed run.

Under **Live Run → New Run**, choose **Objectives based** for campaign milestones or **Zone based** for the first logged entry in each zone, including towns and side areas. Use **Settings → Preferred milestone type** to preselect a type for future runs. Both types use the same campaign finish, Act timers, segment timers, and trial attempt timers. They share campaign and Act records within the same game mode.

In **Zone based**, the milestone list starts in expected route order for each Act. Visited zones move above pending zones in the order you first entered them. A zone outside the list appears when the log first records it. The bundled zone list uses in-game log names and the [1.0 campaign area index](https://metabot.gg/en/path-of-exile-2/campaign).

**Run History** includes filtering, act and objective details, individual death entries, side-by-side run comparisons, and deletion. **Personal Bests** links act, segment, and successful trial records to their historical runs. The Live Run time selector switches between act-relative and campaign-relative milestone comparisons.

Local data is stored in `%LOCALAPPDATA%\PoE2CampaignTracker`. Active and terminal runs share one atomically replaced `runs.json`, so a completed run cannot be written to history while leaving a separate active save behind. Settings are stored in `settings.json`. Checkpoints occur every five seconds while running. If a save cannot be read, the tracker reports the problem and preserves the file for recovery.

See the [trigger registry](docs/log_triggers.md) for all automatic and manual objectives and the replay findings. Campaign definitions are saved with each run so later edits to [the configuration](config/campaign_definition.json) retain the names, IDs, and conditions used by older runs.

## Run from source

Install 64-bit Python 3.11 or newer. From PowerShell in the project root:

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe main.py
```

## Tests

```powershell
.\.venv\Scripts\python.exe -m pytest -q
```

The tests use synthetic clocks and sanitized log fixtures. UI tests cover compact and wide layouts, Act inspection, Simple Run, run history, and recovery.

## Build a standalone executable

Build on Windows with the same architecture as the intended target. From the project root:

```powershell
.\.venv\Scripts\python.exe -m pip install PyInstaller
.\.venv\Scripts\python.exe -m PyInstaller --noconfirm --distpath . PoE2CampaignTracker.spec
```

Launch `PoE2CampaignTracker.exe` from the project root. The build includes the campaign configuration. The client log and local app data stay outside the executable.
