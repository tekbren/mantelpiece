# FAQ and troubleshooting

**Do I have to restart Home Assistant?**
After installing or updating, yes: the Marketplace tells you. Adding the integration, sources, accounts and ticks needs no restart.

**Mantelpiece is not in the sidebar.**
Reload the browser without its cache (or restart the phone app). Check the integration is listed under Devices & services.

**The card says "Custom element doesn't exist".**
Restart Home Assistant after installing, then reload the browser.

**The screen stays black.**
In order: the screen's user is turned on under **Set up**; an album has an owner; the owner has turned that screen on under **Photos**; the
display is signed in as the screen's user, not as you. A personal screen only shows its owner's albums.

**There is no screen to choose under my album.**
No screens are set up yet, or every screen belongs to someone else.

**I cannot sign in to my Synology account.**
Check the address the administrator approved, your password and the two-factor code. With a self-signed certificate the
administrator has to add the server with "Check the certificate" turned off. Repeated failures can get Home Assistant blocked by the NAS
(Control Panel > Security > Protection).

**My albums do not appear on the Photos page.**
Only albums you made in Synology Photos are used, not ones shared with you, unless you switch the account to Shared Space under **Your photo accounts**. The list refreshes every 10 minutes, or when the page is opened or its refresh button is tapped.

**"Not reachable" or a red cross on the screen.**
A server did not answer. Your ticks are kept. Signing in again with the same user name also keeps them.

**Can an administrator see my photos?**
Not through Mantelpiece's page or screens. An administrator of Home Assistant can still reach its stored files, including
your password. See [privacy](privacy.md).

**Google Photos, iCloud, Dropbox?**
Not built. The card also accepts `media` (a Home Assistant media folder) and `camera` sources, which other integrations can
provide, but those skip the per-person sharing rules.

**Reporting a problem**
Open an [issue](https://github.com/tekbren/mantelpiece/issues) with your Home Assistant version and what you did. To get
detail, turn on debug logging for Mantelpiece, repeat the problem and turn it off again. **Never post passwords, addresses or family photos.**
