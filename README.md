# Mantelpiece

Family photos on the screens around your home, with Home Assistant. Each person chooses which screens may show their photos.

![Tidy tiles on a portrait screen](docs/images/tidy.png)

> **Early version (0.8).** The display, the sharing rules and the account handling have automated tests. **The Synology
> connector has never run against a real NAS.** Expect problems, and please [report them](https://github.com/tekbren/mantelpiece/issues).

## What it does

- **Two looks:** a neat grid, or a photo pile that fades in and out. Each setting is explained, with a preview.
- **Any screen:** portrait, landscape, square or round; small frames to 4K.
- **Private by default:** a new album shows nowhere until its owner ticks a screen. A personal screen shows only its owner's photos. The server enforces this.
- **Your own accounts:** an administrator approves a server; each person signs in with their own account.
- **Play order** per screen: in order, weighted (newer, on this day, albums equally) or random, with an optional "no repeats".
- Starts by itself when a screen is left alone, after a time you set per screen.
- Optional clock and weather. A marker when a source is offline, and a cartoon when all of them are.
- No subscription.

![A loose pile on a landscape screen](docs/images/pile.png)

## Install

<!-- ha-marketplace:exclude-start -->
[![Open in Home Assistant](https://my.home-assistant.io/badges/hacs_repository.svg)](https://my.home-assistant.io/redirect/hacs_repository/?owner=tekbren&repository=mantelpiece&category=integration)

1. In **Settings > Marketplace** (HACS on older versions), add `https://github.com/tekbren/mantelpiece` as a custom repository of type **Integration**.
2. Download it, then restart Home Assistant when asked.
<!-- ha-marketplace:exclude-end -->

Then add it under **Settings > Devices & services > Add integration > Mantelpiece** and follow the [setup guide](docs/setup.md).
You can leave every field of that form empty.

![Albums, and which screens show them](docs/images/page-person.png)

![Setting up a screen, with a preview](docs/images/page-admin.png)

## Sources

| Source | Who sets it up | State |
|---|---|---|
| Your own Synology Photos albums | An administrator approves the server; you add your account | Never run against a NAS |
| Albums shared with one household Synology account | Administrator | Never run against a NAS |
| Folders and mounted network shares in a Home Assistant media folder | Administrator | Tested with test files only |

## Guides

- [Setup](docs/setup.md): administrator, each person, and each screen
- [FAQ and troubleshooting](docs/faq.md)
- [Privacy and security](docs/privacy.md): read this before adding an account
- [Changes](CHANGELOG.md)

Try the look without installing: download the repository and open `demo.html` in a browser.

## Not yet built

Tag filtering and long press to hide, captions, video, other services (cloud drives, web folders), quiet hours, presence
sensors, more languages.

## Tests

```
node --test tests/*.test.mjs
for t in tests/test_*.py; do python3 "$t"; done
```

## License

MIT
