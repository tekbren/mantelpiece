# Changes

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
