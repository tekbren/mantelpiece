# Changes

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
