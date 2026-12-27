# Mantelpiece

Family photos on the screens around your home, with Home Assistant. Each person chooses which screens may show their photos.

> **Early version (0.1).** The display and the sharing rules are tested. The Home Assistant integration, the settings page and the Synology connector **have not yet run on a real system**. Expect problems, and please report them.

## What it does
- **Two looks.** *OCD mode*: tidy tiles that may span cells (up to 2x2 on a Full HD screen, 3x3 on 4K, one photo on a small frame). Otherwise a messy pile that fades in and out, with a messiness setting.
- **Screens of any shape:** portrait, landscape, square or round.
- **Play order** per screen: in order, weighted (newer, on this day, albums equally) or random, with an optional "no repeats".
- **Private by default.** A new album shows nowhere until its owner ticks a screen. A personal screen shows only its owner's photos. The server enforces this.
- Clock and weather over the photos, a marker when a source is offline, and a cartoon when all of them are.
- No subscription.

## Sources
| Source | State |
|---|---|
| A folder in a Home Assistant media folder (mount network shares there) | Written, not yet run in Home Assistant |
| Synology Photos: albums shared with one account | Written, never run against a NAS |

## Try the look first
Open `demo.html` in a browser. It needs nothing else, and any pictures you choose stay in the browser.

## Install
1. In HACS, add `https://github.com/tekbren/mantelpiece` as a custom repository (type: Integration), install, and restart Home Assistant.
2. **Settings > Devices & services > Add integration > Mantelpiece.** For Synology, first make an account **without** administrator rights and share albums with it. Leave the address empty to use folders only.
3. Give each screen its own Home Assistant user, without administrator rights.
4. Open **Mantelpiece** in the sidebar. An administrator marks which users are screens, adds folders and says who owns each album. Owners then tick screens.
5. Add the card to the screen's dashboard:

```yaml
type: custom:mantelpiece-card
sources: [{ type: screens }]
shape: portrait      # landscape, square, circle
size: hd             # tiny, small, 4k
ocd: true            # false for the messy pile, with mess: 0 to 100
show_clock: true
show_weather: true
weather_entity: weather.home
```

## Privacy
- Photos are fetched as they are shown and not stored. "No repeats" stores photo ids only.
- Anyone who administers your Home Assistant can reach stored logins and photos.
- Folders must be inside Home Assistant's media folders, and signed-in users can browse those. For photos that must stay private, use Synology albums.

## Not yet built
Tag filtering and long press to hide, captions, video, more sources (cloud drives, web directories), quiet hours, presence sensors, starting by itself when nobody has touched the screen, more languages.

## Tests
```
node --test tests/card.test.mjs
python3 tests/test_rules.py
python3 tests/test_picking_folder.py
python3 tests/test_synology.py
```
