# Setup

Words used here: a **screen** is a Home Assistant user that a display signs in as. A **source** is where pictures come from.

## 1. Administrator: first time

1. Install and add the integration (see the [README](../README.md#install)).
2. Make a Home Assistant user **without administrator rights** for each display, for example "Fridge", and sign the display in as it.
3. Open **Mantelpiece** in the sidebar.
4. Under **Screens**, tick each display's user. Leave it "shared by everyone", or pick the person it belongs to.
5. Choose at least one kind of source below.

![The settings page as an administrator sees it](images/page-admin.png)

### Approve a Synology server

Under **Approved sources**, give a name and the address, for example `https://nas.local:5001`. People can only sign in to
servers on this list. To change an address, remove it and add it again; accounts on it are removed with it, so a stored
password is never sent somewhere new.

### Or add a folder

Under **Folders**, give a folder inside a Home Assistant media folder, for example `/media/holidays`. Use a folder that
holds only pictures you are happy to show. Then, under **Whose album is whose**, pick its owner.

### Or use one household account (optional)

When adding the integration, you can give one Synology account **without administrator rights** that people share albums
with. Those albums appear under **Whose album is whose** and show nowhere until you give each one an owner.

To change that account or its password, remove the integration and add it again. **This also deletes everyone's own
accounts, ticks and approved sources.**

## 2. Each person

1. Sign in to Home Assistant as yourself and open **Mantelpiece**.
2. Under **Your accounts**, pick a source and type your Synology user name, password and two-factor code if you use one.
3. Under **Your albums**, tick the screens that may show each album.

Only albums you made yourself are listed; albums other people shared with you are left out. Changes apply at once.

## 3. Put it on a screen

Add this card to the dashboard the screen's user sees. A view of its own in **panel** layout fills the screen.

```yaml
type: custom:mantelpiece-card
sources: [{ type: screens }]
shape: portrait      # landscape, square, circle
size: hd             # tiny, small, 4k
ocd: true            # false for the loose pile
show_clock: true
show_weather: true
weather_entity: weather.home
```

| Option | Default | Meaning |
|---|---|---|
| `every` | 5 | Seconds between new photos |
| `fade` | 2 | Seconds a fade takes |
| `hold` | 14 | Loose pile: seconds a photo stays fully visible |
| `ocd` | false | Tidy tiles |
| `columns`, `rows` | 0 | Tidy tiles: 0 chooses by screen; the size limits the maximum |
| `max` | 0 | Loose pile: most photos at once; 0 chooses by size |
| `mess` | 50 | Loose pile: 0 neat to 100 chaos |
| `min_size`, `max_size` | 40, 70 | Loose pile: photo width, percent of the screen |
| `gap` | 6 | Tidy tiles: pixels between photos |
