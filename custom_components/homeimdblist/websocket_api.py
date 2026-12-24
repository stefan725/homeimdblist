"""Authenticated WebSocket endpoints for movie search and watchlist."""
from __future__ import annotations

from typing import Any, TYPE_CHECKING

import voluptuous as vol

from homeassistant.components import websocket_api
from homeassistant.core import HomeAssistant, callback

from .const import DOMAIN
if TYPE_CHECKING:
    from . import MovieList


def _list(hass: HomeAssistant) -> MovieList | None:
    """Return the configured movie list, if any."""
    instances = hass.data.get(DOMAIN, {})
    return next(iter(instances.values()), None)


@websocket_api.websocket_command(
    {vol.Required("type"): "homeimdblist/list"}
)
@callback
def ws_list(hass: HomeAssistant, connection, msg: dict[str, Any]) -> None:
    """Get stored movie list."""
    movie_list = _list(hass)
    if movie_list is None:
        connection.send_error(msg["id"], "not_configured", "Set up Home IMDb List first")
        return
    connection.send_result(msg["id"], {"items": movie_list.items})


@websocket_api.websocket_command(
    {
        vol.Required("type"): "homeimdblist/search",
        vol.Required("query"): vol.All(str, vol.Length(min=2, max=100)),
    }
)
@websocket_api.async_response
async def ws_search(hass: HomeAssistant, connection, msg: dict[str, Any]) -> None:
    """Search by movie title prefix."""
    movie_list = _list(hass)
    if movie_list is None:
        connection.send_error(msg["id"], "not_configured", "Set up Home IMDb List first")
        return
    try:
        results = await movie_list.search(msg["query"])
    except ValueError as err:
        connection.send_error(msg["id"], "search_failed", str(err))
        return
    connection.send_result(msg["id"], {"movies": results})


@websocket_api.websocket_command(
    {
        vol.Required("type"): "homeimdblist/rating",
        vol.Required("imdb_id"): vol.Match(r"tt[0-9]+"),
    }
)
@websocket_api.async_response
async def ws_rating(hass: HomeAssistant, connection, msg: dict[str, Any]) -> None:
    """Return IMDb rating only when the user selects Reveal."""
    movie_list = _list(hass)
    if movie_list is None:
        connection.send_error(msg["id"], "not_configured", "Set up Home IMDb List first")
        return
    try:
        movie = await movie_list.details(msg["imdb_id"])
    except ValueError as err:
        connection.send_error(msg["id"], "rating_failed", str(err))
        return
    connection.send_result(msg["id"], {"rating": movie["imdbRating"]})


@websocket_api.websocket_command(
    {
        vol.Required("type"): "homeimdblist/toggle",
        vol.Required("imdb_id"): vol.Match(r"tt[0-9]+"),
    }
)
@websocket_api.async_response
async def ws_toggle(hass: HomeAssistant, connection, msg: dict[str, Any]) -> None:
    """Persist an addition or removal to Home Assistant .storage."""
    movie_list = _list(hass)
    if movie_list is None:
        connection.send_error(msg["id"], "not_configured", "Set up Home IMDb List first")
        return
    try:
        items = await movie_list.toggle(msg["imdb_id"])
    except ValueError as err:
        connection.send_error(msg["id"], "toggle_failed", str(err))
        return
    connection.send_result(msg["id"], {"items": items})

    
@websocket_api.websocket_command(
    {
        vol.Required("type"): "homeimdblist/status",
        vol.Required("imdb_id"): vol.Match(r"tt[0-9]+$"),
        vol.Required("status"): vol.In(["saved", "watched"]),
        vol.Optional("preserve_watched", default=False): bool,
    }
)
@websocket_api.async_response
async def ws_status(hass: HomeAssistant, connection, msg: dict[str, Any]) -> None:
    movie_list = _list(hass)
    if movie_list is None:
        connection.send_error(msg["id"], "not_configured", "Set up Home IMDb List first")
        return
    try:
        items = await movie_list.set_status(msg["imdb_id"], msg["status"], msg["preserve_watched"])
    except ValueError as err:
        connection.send_error(msg["id"], "status_failed", str(err))
        return
    connection.send_result(msg["id"], {"items": items})


@websocket_api.websocket_command({vol.Required("type"): "homeimdblist/trending"})
@websocket_api.async_response
async def ws_trending(hass, connection, msg):
    movie_list = _list(hass)
    if movie_list is None:
        connection.send_error(msg["id"], "not_configured", "Set up Home IMDb List first")
        return
    try:
        movies = await movie_list.trending()
    except ValueError as err:
        connection.send_error(msg["id"], "trending_failed", str(err))
        return
    connection.send_result(msg["id"], {"movies": movies, "items": movie_list.items})


@callback
def register_commands(hass: HomeAssistant) -> None:
    """Register commands once per Home Assistant startup."""
    for handler in (ws_list, ws_search, ws_rating, ws_toggle, ws_status, ws_trending):
        websocket_api.async_register_command(hass, handler)
