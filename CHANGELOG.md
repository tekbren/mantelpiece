# Changes

## 0.8.0

The Mantelpiece page in the sidebar is rebuilt.

- **Photos:** your albums with a picture and a photo count. Tap one to choose which screens show it. Your accounts are on the same page.
- **Screens:** everything for a screen is now here, each setting with a line saying what it does, and only the settings that apply to the chosen look. A preview plays your own photos; other people's are never shown to you.
- **Set up:** four steps. Screens can be added and removed here, without going to Home Assistant's settings.
- The Configure dialog still works, with the same settings.
- After updating, restart Home Assistant and reload the page.

## 0.7.1

Fixes to auto-start and the new pages, from a review of 0.7.0:

- Photos that are up now close when the last album is turned off or auto-start is set to 0 (0.7.0 could leave a black screen), and when a dialog or popup opens.
- A small photo card on a dashboard no longer stops auto-start, and nor does a page that changes by itself.
- A swipe closes the photos as well as a tap. A screen just woken waits the full time again.
- Far fewer questions to the server from pages that are in use or are not screens.
- The clock no longer stands still while the screen is full.
- The album buttons mark shared screens, and **Screens** says when one has nothing to show.

## 0.7.0

- A screen now starts its photos by itself when left alone, on whatever page it is showing. Set the minutes per screen under **Configure** (5 by default, 0 = never). A tap closes them. It starts only when at least one album is turned on for that screen.
- **My albums:** each album has a button per screen, so showing or hiding it takes one tap. Albums are grouped by where they come from.
- **Screens:** each one says how it is set and what of yours it shows.
- **Configure:** the everyday choices come first; the rest is folded into Screen and picture, Loose pile, Tidy tiles, and Which photo comes next. It also says when a screen has nothing to show.
- "Display" and "screen" were used for the same thing: now always "screen".
- After updating and restarting Home Assistant, reload the page on each screen once.

## 0.6.2

- A display not set up before starts with the clock and weather on in its settings form, so saving it does not turn them off.

## 0.6.1

- Fixes a wording check in 0.6.0; use this one.

## 0.6.0

- Each display is now set up under **Settings > Devices & services > Mantelpiece > Configure**: whose photos, loose pile or tidy tiles, screen shape and size, columns and rows, timing, how much of a photo may be cut off, clock, weather and play order. These override the dashboard card and reach the display within a few seconds.
- Photo servers can be added and removed from the same place.

## 0.5.2

- Your own connected account now lists the albums shared with it, not only the albums it made.

## 0.5.1

- Shared Space now works for an account that may see only some folders. It is read folder by folder, and a refusal shows Synology's error number.

## 0.5.0

- Each Synology account can now read either its own albums or the **Shared Space**. Switch it on the Connections page. With Shared Space, everything that account is allowed to see there is one source.

## 0.4.0

A new Mantelpiece page, made for phones as well as computers.

- Separate areas: **My albums**, **Connections**, **Screens** and, for administrators only, **Set up**.
- A card for each kind of service. Google Drive, OneDrive and signing in to your own network share are listed as not available yet.
- First-time steps for people and for administrators.
- It asks before removing anything, says what was saved or refused, and keeps what you typed when something is refused.
- Follows the Home Assistant theme, light and dark, and has the sidebar button on phones.

## 0.3.0

Security hardening.

- Each sign-in is kept apart: no shared cookies, no redirects, nothing secret in web addresses.
- Removing the integration or deleting a Home Assistant user deletes their stored passwords.
- Failed sign-ins are limited, and a refused password is not retried.
- Only ordinary picture types are passed to screens.
- Nothing is written back after uninstalling, and large albums get longer to list.
- An unreachable server no longer stalls the screens.
- A person with their own accounts cannot be made a screen. The page warns about servers that are not encrypted or checked.

## 0.2.0

- Approved sources: an administrator lists Synology servers.
- Each person adds and removes their own account; their albums are theirs alone.
- One unreachable server no longer holds up the others for more than 30 seconds.
- Icon, guides and FAQ.

## 0.1.0

- First version: screens, sharing rules, folders, a household Synology account and the card.
