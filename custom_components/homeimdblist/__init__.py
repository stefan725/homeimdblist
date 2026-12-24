"""Home IMDb List integration: a shared Home Assistant movie watchlist."""
from __future__ import annotations

import asyncio
from pathlib import Path
from homeassistant.util import dt as dt_util
from typing import Any

import aiohttp

from homeassistant.components.frontend import add_extra_js_url, remove_extra_js_url
from homeassistant.components.http import StaticPathConfig
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers import config_validation as cv
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.helpers.storage import Store
from homeassistant.helpers.typing import ConfigType

from .const import CONF_API_KEY, DOMAIN, SCRIPT_URL, STATIC_URL
from .websocket_api import register_commands

CONFIG_SCHEMA = cv.config_entry_only_config_schema(DOMAIN)


class MovieList:
    """OMDb access and server-side persistent watchlist."""

    def __init__(self, hass: HomeAssistant, entry: ConfigEntry) -> None:
        self.hass = hass
        self.api_key = entry.data[CONF_API_KEY]
        self.entry = entry
        self.trending_lock = asyncio.Lock()
        self.trending_cache = []
        self.trending_day = None
        self.trending_key = None
        self.store = Store(hass, 1, f"{DOMAIN}_watchlist")
        self.items: list[dict[str, str]] = []
        self.lock = asyncio.Lock()

    async def async_load(self) -> None:
        """Load watchlist from .storage, outside the integration folder."""
        data = await self.store.async_load()
        if isinstance(data, dict):
            self.items = [
                {**item, "status": "watched" if item.get("status") == "watched" else "saved"} for item in data.get("items", [])
                if isinstance(item, dict) and isinstance(item.get("imdbID"), str)
            ]

    async def request(self, params: dict[str, str]) -> dict[str, Any]:
        """Make an OMDb API request from Home Assistant, keeping the key private."""
        query = {"apikey": self.api_key, **params}
        session = async_get_clientsession(self.hass)
        try:
            async with session.get(
                "https://www.omdbapi.com/", params=query,
                timeout=aiohttp.ClientTimeout(total=15),
            ) as response:
                response.raise_for_status()
                result = await response.json(content_type=None)
        except (aiohttp.ClientError, asyncio.TimeoutError, ValueError) as err:
            raise ValueError("Unable to contact OMDb") from err
        if not isinstance(result, dict):
            raise ValueError("Invalid OMDb response")
        return result

    async def trending(self):
        key = self.entry.options.get("tmdb_api_key", "")
        if not key:
            raise ValueError("Add a TMDB API key in Home IMDb List integration options.")
        async with self.trending_lock:
            today = dt_util.now().date()
            if self.trending_day == today and self.trending_key == key:
                return self.trending_cache
            session = async_get_clientsession(self.hass)
            async def get(path):
                async with session.get(
                    "https://api.themoviedb.org/3/" + path,
                    params={"api_key": key, "language": "en-US"},
                    timeout=aiohttp.ClientTimeout(total=15),
                ) as response:
                    response.raise_for_status()
                    return await response.json()
            try:
                data = await get("trending/movie/day")
                async def convert(movie, rank):
                    ids = await get(f"movie/{int(movie['id'])}/external_ids")
                    imdb = ids.get("imdb_id")
                    poster = movie.get("poster_path")
                    return {"imdbID": imdb or "", "Title": movie.get("title", ""),
                            "Year": (movie.get("release_date") or "")[:4],
                            "Poster": "https://image.tmdb.org/t/p/w342" + poster if poster else "",
                            "rank": rank}
                movies = await asyncio.gather(*(convert(m, i+1) for i, m in enumerate(data.get("results", [])[:10])))
            except (aiohttp.ClientError, asyncio.TimeoutError, ValueError, KeyError) as err:
                raise ValueError("Unable to load TMDB trending movies") from err
            self.trending_cache = movies
            self.trending_day = today
            self.trending_key = key
            return movies

    async def search(self, term: str) -> list[dict[str, str]]:
        """Search and only return films whose titles start with the given text."""
        term = term.strip()[:100]
        if len(term) < 2:
            return []
        result = await self.request({"s": term, "type": "movie"})
        if result.get("Response") == "False":
            if result.get("Error") == "Movie not found!":
                return []
            raise ValueError(str(result.get("Error", "OMDb search error")))
        movies = result.get("Search", [])
        return [
            {
                "imdbID": movie["imdbID"],
                "Title": movie["Title"],
                "Year": movie.get("Year", ""),
                "Poster": movie.get("Poster", "N/A"),
            }
            for movie in movies
            if isinstance(movie, dict)
            and isinstance(movie.get("Title"), str)
            and isinstance(movie.get("imdbID"), str)
            and movie["Title"].casefold().startswith(term.casefold())
        ]

    async def details(self, imdb_id: str) -> dict[str, str]:
        """Fetch movie details; rating is only returned on explicit request."""
        if not imdb_id.startswith("tt") or not imdb_id[2:].isdigit():
            raise ValueError("Invalid IMDb ID")
        result = await self.request({"i": imdb_id, "type": "movie"})
        if result.get("Response") != "True" or result.get("Type") != "movie":
            raise ValueError(str(result.get("Error", "Movie not found")))
        return {
            "imdbID": str(result.get("imdbID", imdb_id)),
            "Title": str(result.get("Title", "")),
            "Year": str(result.get("Year", "")),
            "Poster": str(result.get("Poster", "N/A")),
            "imdbRating": str(result.get("imdbRating", "N/A")),
        }

    async def toggle(self, imdb_id: str) -> list[dict[str, str]]:
        """Add/remove a title and persist immediately for all HA devices."""
        async with self.lock:
            if any(item["imdbID"] == imdb_id and item.get("status") == "watched" for item in self.items):
                return list(self.items)
            if any(item["imdbID"] == imdb_id for item in self.items):
                self.items = [
                    item for item in self.items if item["imdbID"] != imdb_id
                ]
            else:
                movie = await self.details(imdb_id)
                movie.pop("imdbRating", None)
                movie["status"] = "saved"
                self.items.append(movie)
            await self.store.async_save({"items": self.items})
            self.hass.bus.async_fire("homeimdblist_changed")
            return list(self.items)

    async def set_status(self, imdb_id: str, status: str, preserve_watched: bool = False) -> list[dict[str, str]]:
        """Move a movie between lists without deleting its history."""
        async with self.lock:
            existing = next((item for item in self.items if item["imdbID"] == imdb_id), None)
            if existing is not None and preserve_watched and existing.get("status") == "watched":
                return list(self.items)
            if existing is None:
                existing = await self.details(imdb_id)
                existing.pop("imdbRating", None)
                self.items.append(existing)
            existing["status"] = status
            await self.store.async_save({"items": self.items})
            self.hass.bus.async_fire("homeimdblist_changed")
            return list(self.items)


async def async_setup(hass: HomeAssistant, config: ConfigType) -> bool:
    """Expose frontend assets and register WebSocket actions."""
    hass.data.setdefault(DOMAIN, {})
    await hass.http.async_register_static_paths(
        [StaticPathConfig(
            STATIC_URL, str(Path(__file__).parent / "www"), False
        )]
    )
    register_commands(hass)
    return True


async def async_setup_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    """Start an instance after the user provides their OMDb key."""
    movie_list = MovieList(hass, entry)
    await movie_list.async_load()
    hass.data[DOMAIN][entry.entry_id] = movie_list
    add_extra_js_url(hass, SCRIPT_URL)
    return True


async def async_unload_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    """Unload and stop serving the frontend module."""
    hass.data[DOMAIN].pop(entry.entry_id, None)
    remove_extra_js_url(hass, SCRIPT_URL)
    return True
