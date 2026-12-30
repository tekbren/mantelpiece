# Setup

Words used here: a **screen** is a Home Assistant user that a display signs in as. A **source** is where pictures come from.

## 1. Administrator: first time

1. Install and add the integration (see the [README](../README.md#install)).
2. Make a Home Assistant user **without administrator rights** for each display, for example "Fridge", and sign the display in as it.
3. Open **Mantelpiece** in the sidebar and go to **Set up** (only administrators see it). It lists these steps in order.
4. **Add each screen:** pick the user it signs in as and give it a name. Then set how it looks under **Screens**.
5. **Say where photos may come from:** at least one of the kinds below.
6. **Give each shared album an owner.** Only needed for folders and a household account.

### A Synology server

Under **Synology Photos**, tap **Add a server** and give a name and the address, for example `https://nas.local:5001`.
People can only sign in to servers on this list. To change an address, remove it and add it again; accounts on it are
removed with it, so a stored password is never sent somewhere new.

### A folder or network share

Under **Folders and network shares**, tap **Add a folder** and give a folder inside a Home Assistant media folder, for
example `/media/holidays`. Mount a network share there first; you can add as many as you like. Use folders that hold only
pictures you are happy to show. Then give each one an owner in step 6.

### One household account (optional)

When adding the integration, you can give one Synology account **without administrator rights** that people share albums
with. Those albums appear in step 6 and show nowhere until you give each one an owner.

To change that account or its password, remove the integration and add it again. **This also deletes everyone's own
accounts, ticks and approved sources.**

## 2. Each person

1. Sign in to Home Assistant as yourself and open **Mantelpiece**.
2. Tap **Connect your photos**, pick the server and type your user name, password and two-factor code if you use one.
   You can add more than one account.
3. Under **Photos**, tap an album and switch on each screen that should show it.

![Photos, as one person sees it](images/page-person.png)

Only albums you made yourself are listed; albums other people shared with you are left out. Changes save by themselves.

**Shared Space.** If your photos are in Synology Photos' Shared Space, find the account under **Your photo accounts** and set **Photos from** to **Shared Space**. You then get one source, called Shared Space, holding every photo the account is allowed to see there. Limit what the account can see in Synology Photos. Switching forgets the screen choices made for that account's albums.

Google Drive, OneDrive and signing in to a network share with your own password are not available yet.

## Screen settings

Administrators set up each screen under **Screens** on the Mantelpiece page. What is set there wins over the options on the dashboard card below. The preview plays your own photos only. The person a screen belongs to can choose its play order there.

![A screen's settings](images/page-admin.png)

**Start by itself** (5 minutes unless changed, 0 = never): after that long with no touch or key, the photos cover whatever page the screen is on, and a tap closes them. It needs no card, only that the screen's user is signed in and at least one album is turned on for it. Touches inside a web page embedded in a dashboard are not seen, so such a page can be covered while someone is using it. A dialog or popup closes the photos, and they wait while one is open; alerts drawn inside a card are not noticed. The photos otherwise run until touched.

**Trimming to fit** (under More settings) runs from 100% (fill the frame) to 0% (show the whole photo).

## 3. Put it on a screen

Auto-start needs nothing on the dashboard. To have photos on a page all the time, add this card to the dashboard the screen's user sees. A view of its own in **panel** layout fills the screen.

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
