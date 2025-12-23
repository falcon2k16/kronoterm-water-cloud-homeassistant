import logging
import asyncio
import aiohttp
import json
from datetime import timedelta
from typing import Any, Dict, List, Optional, Tuple

from aiohttp.client_exceptions import ClientError, ClientResponseError
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed
from homeassistant.core import HomeAssistant

from .const import (
    DOMAIN,
    BASE_URL,
    API_QUERIES_GET,
    DEFAULT_SCAN_INTERVAL,
    REQUEST_TIMEOUT,
    MAX_RETRY_ATTEMPTS,
    RETRY_DELAY_BASE,
)

_LOGGER = logging.getLogger(__name__)

class KronotermCoordinator(DataUpdateCoordinator):
    """Single coordinator that fetches data (main, shortcuts, loops, dhw, consumption) for Kronoterm."""

    def __init__(self, hass: HomeAssistant, session: aiohttp.ClientSession, config_entry):
        """Initialize the coordinator with the Home Assistant instance and session."""
        self.hass = hass
        self.session = session
        self.config_entry = config_entry

        # Extract credentials
        self.username = config_entry.options.get("username", config_entry.data.get("username", ""))
        self.password = config_entry.options.get("password", config_entry.data.get("password", ""))

        if not self.username or not self.password:
            _LOGGER.error("No username/password found in config entry! Authentication will fail.")

        # Store Basic Auth object to send with EVERY request (PhoneGap mode)
        self.auth = aiohttp.BasicAuth(self.username, self.password)

        # Use only the persisted runtime value from options, falling back to DEFAULT_SCAN_INTERVAL.
        scan_interval = config_entry.options.get("scan_interval", DEFAULT_SCAN_INTERVAL)
        scan_interval = max(scan_interval, 1)  # Ensure a minimum of 1 minute.
        _LOGGER.info("Kronoterm coordinator update interval set to %d minutes", scan_interval)

        super().__init__(
            hass,
            _LOGGER,
            name="kronoterm_unified_coordinator",
            update_method=self._async_update_data,
            update_interval=timedelta(minutes=scan_interval),
        )

        # Flag to track connectivity state
        self._session_valid = False

        self.shared_device_info: Dict[str, Any] = {}

    def _get_headers(self) -> Dict[str, str]:
        """
        Generate headers to mimic the Kronoterm Mobile App (PhoneGap).
        """
        try:
            from urllib.parse import urlparse
            parsed = urlparse(BASE_URL)
            root_url = f"{parsed.scheme}://{parsed.netloc}/"
        except Exception:
            root_url = BASE_URL

        return {
            "phonegap": "1.5.0",  # REQUIRED: identifies this as the mobile app
            "Accept": "*/*",
            "Accept-Language": "en-US,en;q=0.9",
            "Accept-Encoding": "gzip, deflate",
            "X-Requested-With": "XMLHttpRequest", # Critical for JSON response
            "Referer": root_url,
            "Origin": root_url.rstrip("/"),
            "Connection": "keep-alive",
        }

    async def async_initialize(self) -> None:
        """Initialize: Verify auth, then fetch info."""
        # 1. Perform explicit login/check to ensure creds are valid
        await self._perform_login()

        # 2. Fetch initial data
        await self.async_config_entry_first_refresh()

        # 3. Parse system info
        await self._async_fetch_info_once()
        _LOGGER.info("Kronoterm coordinator initialized successfully (App Mode)")

    async def _perform_login(self) -> None:
        """
        Perform the initial handshake.
        Crucially, we must call 'Menu=1' to 'prime' the server session
        with the user's heat pump configuration (hp_id), exactly like the App's LoadSite() function.
        """
        _LOGGER.debug("Performing initial handshake (Menu=1)...")
        try:
            # CHANGE: Use "main" instead of "info" for the handshake
            query_params = API_QUERIES_GET["main"]

            async with self.session.get(
                BASE_URL,
                auth=self.auth,
                params=query_params,
                headers=self._get_headers(),
                timeout=aiohttp.ClientTimeout(total=REQUEST_TIMEOUT)
            ) as response:
                if response.status == 200:
                    # Verify we got a valid session by checking if we got JSON with 'hp_id'
                    try:
                        data = await response.json()
                        if "hp_id" in data:
                            _LOGGER.info("Handshake successful. Session primed for HP ID: %s", data.get("hp_id"))
                            self._session_valid = True
                            return
                        elif "result" in data and data["result"] == "success":
                            _LOGGER.info("Reused existing valid session.")
                            self._session_valid = True
                            return
                        else:
                            _LOGGER.info("Handshake returned 200 but missing 'hp_id' or 'result' which is unexpected. Response: %s", data)
                    except Exception:
                        _LOGGER.warning("Handshake returned 200 but invalid JSON.")

                    # Fallback: If Menu=1 failed to parse, we mark as valid but warn
                    self._session_valid = True
                else:
                    _LOGGER.error("Handshake failed. Status: %s", response.status)
                    self._session_valid = False
        except Exception as e:
            _LOGGER.error("Error during handshake: %s", e)
            self._session_valid = False

    async def _async_fetch_info_once(self) -> None:
        """Fetch 'info' data once and parse system config."""
        try:
            info_data = await self._fetch_info()
            if info_data is None:
                raise UpdateFailed("No 'info' data returned from API")
            if not self.data:
                self.data = {}
            self.data["info"] = info_data

            self._parse_device_info(info_data)

            _LOGGER.debug("System config parsed successfully.")

        except Exception as e:
            _LOGGER.error("Failed to fetch 'info' data during initialization: %s", e)
            raise

    def _parse_device_info(self, info_data: Dict[str, Any]) -> None:
        """Extract device info from an 'info' response."""
        info_data_section = info_data.get("Info", {})
        device_id = info_data_section.get("wm_id", "kronoterm_water")
        pump_model = info_data_section.get("io_hp_model", "Unknown Model")
        firmware_version = info_data_section.get("wm_sw_version", "Unknown Firmware")
        hardware_version = info_data_section.get("wm_hw_version", "Unknown Hardware")

        # Create a descriptive device name
        device_name = f"Kronoterm {pump_model}" if pump_model != "Unknown Model" else "Kronoterm Water Heat Pump"

        self.shared_device_info = {
            "identifiers": {(DOMAIN, device_id)},
            "name": device_name,
            "manufacturer": "Kronoterm",
            "model": pump_model,
            "sw_version": firmware_version,
            "hw_version": hardware_version,
        }

    async def _async_update_data(self) -> Dict[str, Any]:
        # In App Mode, we don't strictly need a session cookie, but if we marked
        # session as invalid, we retry the handshake.
        if not self._session_valid:
            await self._perform_login()

        try:
            data = {}
            # fetch main data first
            results = await self._fetch_main()
            data["main"] = results

            # keep "info" if it was previously loaded
            if self.data and "info" in self.data:
                data["info"] = self.data["info"]

            return data

        except Exception as err:
            raise UpdateFailed(f"Unified update failed: {err}") from err

    # ------------------------------------------------------------------
    #  "Fetch" methods (GET or POST)
    # ------------------------------------------------------------------
    async def _fetch_main(self) -> Optional[Dict[str, Any]]:
        return await self._request_with_retries("GET", API_QUERIES_GET["main"])

    async def _fetch_info(self) -> Optional[Dict[str, Any]]:
        return await self._request_with_retries("GET", API_QUERIES_GET["info"])

    # ------------------------------------------------------------------
    #  HTTP request helpers with retries
    # ------------------------------------------------------------------
    async def _request_with_retries(
        self,
        method: str,
        query_params: Dict[str, str],
        form_data: Optional[List[Tuple[str, str]]] = None,
        attempts: int = MAX_RETRY_ATTEMPTS
    ) -> Optional[Dict[str, Any]]:
        """Make an HTTP request with automatic retries on failure."""
        for attempt_idx in range(attempts):
            try:
                if method.upper() == "GET":
                    return await self._perform_get(query_params)
                else:
                    return await self._perform_post(query_params, form_data)
            except (ClientResponseError, ClientError) as e:
                _LOGGER.warning("%s attempt %d failed: %s", method.upper(), attempt_idx + 1, e)
                # Retry logic for 401/403
                if isinstance(e, ClientResponseError) and e.status in (401, 403):
                    _LOGGER.warning("Auth failure. Re-initializing connection.")
                    await self._perform_login()
                    continue

                if attempt_idx < attempts - 1:
                    await asyncio.sleep(RETRY_DELAY_BASE ** attempt_idx)
                else:
                    raise UpdateFailed(f"Max {method} retries reached for {query_params}: {e}")
        return None

    def _get_page_cookies(self, query_params: Dict[str, str]) -> Dict[str, str]:
        """
        Extract expected page cookies from query params.
        Required even in App Mode for server state context.
        """
        cookies = {"lang": "en"}
        if "TopPage" in query_params:
            cookies["CurrentTopPage"] = query_params["TopPage"]
        if "Subpage" in query_params:
            cookies["CurrentSubPage"] = query_params["Subpage"]
        return cookies

    async def _perform_get(self, query_params: Dict[str, str]) -> Optional[Dict[str, Any]]:
        timeout = aiohttp.ClientTimeout(total=REQUEST_TIMEOUT)
        page_cookies = self._get_page_cookies(query_params)

        # App Mode: auth=self.auth must be present!
        async with self.session.get(
            BASE_URL,
            auth=self.auth,  # Authenticate every request
            params=query_params,
            headers=self._get_headers(),
            cookies=page_cookies,
            timeout=timeout
        ) as response:
            return await self._process_response(response, "GET", query_params)

    async def _perform_post(
        self,
        query_params: Dict[str, str],
        form_data: Optional[List[Tuple[str, str]]] = None,
    ) -> Optional[Dict[str, Any]]:
        timeout = aiohttp.ClientTimeout(total=REQUEST_TIMEOUT)
        page_cookies = self._get_page_cookies(query_params)

        # App Mode: auth=self.auth must be present!
        async with self.session.post(
            BASE_URL,
            auth=self.auth, # Authenticate every request
            params=query_params,
            data=form_data,
            headers=self._get_headers(),
            cookies=page_cookies,
            timeout=timeout
        ) as response:
            return await self._process_response(response, "POST", query_params)

    async def _process_response(
        self,
        response: aiohttp.ClientResponse,
        method: str,
        query_params: Dict[str, str]
    ) -> Optional[Dict[str, Any]]:

        if response.status == 401:
             _LOGGER.error("Unauthorized! Check credentials.")
             raise ClientResponseError(response.request_info, response.history, status=401, message="Unauthorized")

        if response.status != 200:
            body = await response.text()
            _LOGGER.error("HTTP %s on %s: %s", response.status, method, body)
            raise UpdateFailed(f"HTTP {response.status} for {method} {query_params}")

        raw_text = await response.text()

        # RESTORED: Log the raw text so you can compare it with the browser response
        _LOGGER.debug("Full raw response for %s %s: %s", method, query_params, raw_text)

        try:
            data = json.loads(raw_text)

            # Check for redirect (Session invalid)
            if data.get("result") == "action" and "window.location" in data.get("js", ""):
                 _LOGGER.warning("Server returned redirect despite App Mode.")
                 raise ClientResponseError(response.request_info, response.history, status=401, message="Session Redirect")

            # RESTORED: Log the parsed data
            _LOGGER.debug("Successful JSON parse for %s %s: %s", method, query_params, data)
            return data

        except json.JSONDecodeError as e:
            _LOGGER.error("Invalid JSON response: %s", raw_text[:200])
            raise UpdateFailed(f"Invalid JSON response for {method} {query_params}") from e
