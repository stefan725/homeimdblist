"""Configure Home IMDb List with an OMDb API key."""
from __future__ import annotations

import asyncio

import aiohttp
import voluptuous as vol

from homeassistant import config_entries
from homeassistant.helpers.aiohttp_client import async_get_clientsession

from .const import CONF_API_KEY, DOMAIN


class HomeIMDbListConfigFlow(config_entries.ConfigFlow, domain=DOMAIN):
    """One configuration per Home Assistant instance."""

    VERSION = 1

    async def async_step_user(self, user_input=None):
        """Validate and securely save the OMDb API key."""
        await self.async_set_unique_id(DOMAIN)
        self._abort_if_unique_id_configured()
        errors = {}
        if user_input is not None:
            api_key = user_input[CONF_API_KEY].strip()
            session = async_get_clientsession(self.hass)
            try:
                async with session.get(
                    "https://www.omdbapi.com/",
                    params={"apikey": api_key, "i": "tt0095016"},
                    timeout=aiohttp.ClientTimeout(total=15),
                ) as response:
                    response.raise_for_status()
                    data = await response.json(content_type=None)
                if data.get("Response") == "True":
                    return self.async_create_entry(
                        title="Home IMDb List", data={CONF_API_KEY: api_key}
                    )
                errors["base"] = "invalid_auth"
            except (aiohttp.ClientError, asyncio.TimeoutError, ValueError):
                errors["base"] = "cannot_connect"
        return self.async_show_form(
            step_id="user",
            data_schema=vol.Schema({vol.Required(CONF_API_KEY): str}),
            errors=errors,
        )

    @staticmethod
    def async_get_options_flow(config_entry):
        return TrendingOptionsFlow()


class TrendingOptionsFlow(config_entries.OptionsFlow):
    async def async_step_init(self, user_input=None):
        errors = {}
        if user_input is not None:
            key = user_input.get("tmdb_api_key", "").strip()
            if key:
                try:
                    session = async_get_clientsession(self.hass)
                    async with session.get(
                        "https://api.themoviedb.org/3/trending/movie/day",
                        params={"api_key": key},
                        timeout=aiohttp.ClientTimeout(total=15),
                    ) as response:
                        response.raise_for_status()
                except (aiohttp.ClientError, asyncio.TimeoutError):
                    errors["base"] = "tmdb_error"
            if not errors:
                return self.async_create_entry(title="", data={"tmdb_api_key": key})
        return self.async_show_form(
            step_id="init",
            data_schema=vol.Schema({vol.Optional("tmdb_api_key", default=self.config_entry.options.get("tmdb_api_key", "")): str}),
            errors=errors,
        )
