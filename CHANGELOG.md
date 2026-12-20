# Changelog

## v1.2.0

- Added a movable timer overlay that shows the selected run while Path of Exile 2 is in focus. Lock it to let clicks pass through. The timer keeps running when the overlay hides.
- Added reminders for combat activity or a pending milestone detected while the timer is paused or has yet to start. Reminders leave the timer and splits untouched. Closing the tracker with a running timer asks for confirmation.
- Act 6 and the campaign finish when The Hooded One says “And so at last... it is done!” in Nexus of Nightmare. The overlay hides on completion.
- Improved Asala, Doryani, and Tavakai dream timing. The first matching boss or rescue line ends the segment. Doryani's mid-fight line has been removed. Previously saved splits are retained.

### Known issues

- **Trial of the Sekhemas and Trial of Chaos:** The game can omit the expected start or success line or use a different line. A completed trial may therefore have no timed attempt in Run History or Personal Bests. Manual trial controls are available under **Actions** on detailed runs.
- **Character auto-detection:** In a tested run with Do Not Disturb enabled, the game omitted the level-up line the tracker uses to detect name and class. If the tracker keeps waiting, turn off Do Not Disturb and level up again, or enter the character name and class when creating the run.
- **Overlay capture:** The overlay is a separate Windows window. A capture targeting only the game window can omit it. Exclusive fullscreen has yet to be verified.

Download **PoE2CampaignTracker.exe** under **Assets** and open it on Windows x64. Python and additional downloads are unnecessary. Existing local settings and run data are retained.

## v1.1.0

- Added a gold stopwatch icon with a green indicator in the top-right corner while the run timer is active.
- Added **Active Runs** for switching between Objectives based, Zone based, and Simple runs. Switching pauses the previous run. Unfinished runs are saved across restarts.
- Added **Zone based** milestones and a preferred milestone type in Settings. The list shows expected campaign zones by Act, moves completed entries into actual visit order, and records newly encountered zones. Act, segment, and trial timing remain available.
- Added automatic character name and class detection from the first logged level-up. Manual character entry remains available.
- Added distinct Hardcore and Softcore death banners and **Continue as Softcore**, which preserves the run's times and progression.
- Updated campaign milestones. Clearfell entry replaces Beira's reward split. Existing zone entries cover the removed Sisters of Garukhan, Flame Core, and Ignagduk reward splits. Silverfist and Sacrificial Heart still use their logged skill-point rewards.

Download **PoE2CampaignTracker.exe** under **Assets** and open it on Windows x64. Python and additional downloads are unnecessary. Existing local settings and run data are retained.
