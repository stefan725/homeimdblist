# Home IMDb List 🎬

A simple **Movies to Watch** card for Home Assistant. Search as you type, add movies to a shared watchlist, and **hide IMDb ratings until you click Show IMDb rating**.

## Features

- Search by the start of a movie title: typing **die** can show **Die Hard**.
- Posters, titles, and release years.
- IMDb ratings hidden by default and only fetched when requested.
- Add and remove movies using + and ✓.
- A watchlist saved in Home Assistant's .storage folder and shared across devices.
- Looks right in Home Assistant dark or light mode.
- API key is stored on the Home Assistant server, not in the card.

Only movies are shown. OMDb search is limited to its first page.

## Requirements

- Home Assistant 2025.7 or newer.
- A free API key from https://www.omdbapi.com/apikey.aspx .
- Internet access to https://www.omdbapi.com/ from your Home Assistant installation.

## Install using the Home Assistant Marketplace (2026.11+)

**Important:** The Marketplace only installs **public** GitHub repositories. Make this repository public first or use the manual installation method below.

1. Open **Settings → Marketplace** in Home Assistant.
2. Select **Add from link** and enter https://github.com/stefan725/homeimdblist .
3. Install as an **Integration**.
4. Go to **Settings → Devices & services → Add integration** and choose **Home IMDb List**.
5. Enter your OMDb API key.
6. Reload Home Assistant in your browser.
7. Edit a dashboard and add a **Manual card** with the YAML below.

```yaml
type: custom:homeimdblist-card
```

The integration automatically serves and loads the JavaScript card; no extra resource configuration is needed.

On older versions of Home Assistant with HACS, add this as a custom integration repository, then follow the same setup steps.

## Manual installation (works for private repositories too)

1. Copy the folder **custom_components/homeimdblist** into **/config/custom_components/homeimdblist** in your Home Assistant configuration.
2. Restart Home Assistant.
3. Add **Home IMDb List** in **Settings → Devices & services** and enter your OMDb key.
4. Reload Home Assistant in the browser, then add the manual card shown above.

## Privacy and storage

The integration calls OMDb from Home Assistant, keeping your key out of the browser and dashboard configuration. The list is stored in **.storage/homeimdblist_watchlist**, so it persists across browser sessions and can be backed up with Home Assistant. All authenticated users of your Home Assistant can view or change the shared list.

## Troubleshooting

- **Custom element not found:** Reload the Home Assistant browser page after configuring the integration.
- **No results:** Type at least two letters; this card shows only movie titles *starting* with your search.
- **Search failed:** Check your OMDb API key and Home Assistant internet connection.
- **Repository not found in Marketplace:** The GitHub repository needs to be public.

This is an initial version and has not yet been tested on a live Home Assistant installation.
