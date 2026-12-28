# Setup

Words used here: a **screen** is a Home Assistant user that a display signs in as. A **source** is where pictures come from.

## 1. Administrator: first time

1. Install and add the integration (see the [README](../README.md#install)).
2. Make a Home Assistant user **without administrator rights** for each display, for example "Fridge", and sign the display in as it.
3. Open **Mantelpiece** in the sidebar and tap **Set up**. Only administrators see it. Work down its three steps.
4. **Choose the screens:** turn on each display's user. Leave it on "Everyone's", or pick the one person whose photos it may show.
5. **Allow places photos come from:** add at least one of the kinds below.
6. **Say whose each shared album is:** only needed for folders and a household account.

![The Set up area, which only administrators see](images/page-admin.png)

### A Synology server

Under **Synology Photos**, tap **Add a server** and give a name and the address, for example `https://nas.local:5001`.
People can only sign in to servers on this list. To change an address, remove it and add it again; accounts on it are
removed with it, so a stored password is never sent somewhere new.

### A folder or network share

Under **Folders and network shares**, tap **Add a folder** and give a folder inside a Home Assistant media folder, for
example `/media/holidays`. Mount a network share there first; you can add as many as you like. Use folders that hold only
pictures you are happy to show. Then pick each one's owner in step 3.

### One household account (optional)

When adding the integration, you can give one Synology account **without administrator rights** that people share albums
with. Those albums appear in step 3 and show nowhere until you give each one an owner.

To change that account or its password, remove the integration and add it again. **This also deletes everyone's own
accounts, ticks and approved sources.**

## 2. Each person

1. Sign in to Home Assistant as yourself and open **Mantelpiece**.
2. Tap **Connect your photos**. On the **Synology Photos** card, pick the server and type your user name, password and
   two-factor code if you use one. You can add more than one account.
3. Under **My albums**, tap an album and turn on the screens that may show it.

![My albums, as one person sees it](images/page-person.png)

Only albums you made yourself are listed; albums other people shared with you are left out. Changes save by themselves.

**Shared Space.** If your photos are in Synology Photos' Shared Space, open **Connections** and set **Photos from** to **Shared Space** for that account. You then get one source, called Shared Space, holding every photo the account is allowed to see there. Limit what the account can see in Synology Photos. Switching forgets the screen choices made for that account's albums.
Under **Screens** you can see what you are showing where, and choose the play order for a screen of your own.

Google Drive, OneDrive and signing in to a network share with your own password are on the **Connections** page as "Not
available yet".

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
