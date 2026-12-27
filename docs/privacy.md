# Privacy and security

## What is stored, and where

| What | Where |
|---|---|
| Your account's user name, **password** and device token | Home Assistant's `.storage/mantelpiece`, **not encrypted** |
| Approved servers, screens, albums, ticks | The same file |
| The household screens account, if you set one up, with its password | `.storage/core.config_entries` |
| For "no repeats": photo ids already shown | `.storage/mantelpiece_shown` |
| Photos | Not stored; fetched as they are shown |

Anyone who administers your Home Assistant, or can read its files or backups, can read stored passwords. So:

- Make a Synology account that only reads photos, without administrator rights, if you can.
- Use `https`. Over `http` your password crosses the network in the clear.
- With two-factor sign-in, the password and the "trusted device" token are stored together, so that file or a backup of it
  gets past the second factor. To revoke the token, remove the trusted device in your Synology account.
- Remove your account on the Mantelpiece page to delete the stored password. Change it on the NAS if you stop trusting the server.
- Deleting a Home Assistant user, or removing the integration, deletes the stored passwords. Old backups still hold them.
- Mantelpiece does not follow redirects and keeps no cookies. After five failed sign-ins a person waits 15 minutes; a
  password the server refuses is not tried again until its owner adds the account again.

## Who can do what

| Action | Who |
|---|---|
| Approve a server, add folders, set up screens | Administrator |
| Add or remove an account | Only its owner |
| Choose where your album shows | Only you, not even an administrator |
| Reassign an album from your account | Nobody |
| Reassign a folder or household-account album | Administrator; the ticks are cleared |

A screen user cannot add accounts. Picture links work only for the signed-in screen, expire after a minute, and stop working
when the album is unticked.

## Limits

- Folders must be inside Home Assistant's media folders, and **any signed-in user can browse those** outside Mantelpiece. For photos that must stay private, use your own account.
- A screen shows photos to whoever is in the room.
