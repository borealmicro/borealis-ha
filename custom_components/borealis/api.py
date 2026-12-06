from __future__ import annotations

import aiohttp

from .const import DEFAULT_PORT


class BorealisCannotConnectError(Exception):
    pass


class BorealisApiError(Exception):
    def __init__(self, status: int, message: str) -> None:
        super().__init__(message)
        self.status = status


class BorealisApiClient:
    def __init__(self, host: str, session: aiohttp.ClientSession, port: int = DEFAULT_PORT) -> None:
        if ":" in host and not host.startswith("["):
            host = f"[{host}]"  # an IPv6 address
        self._base = f"http://{host}:{port}/api/v1"
        self._session = session

    async def _request(self, method: str, path: str, payload: dict | None = None) -> dict:
        try:
            async with self._session.request(
                method,
                f"{self._base}{path}",
                json=payload,
                timeout=aiohttp.ClientTimeout(total=10),
            ) as resp:
                if not resp.ok:
                    # The light's errors are {"error": ..., "code": ...};
                    # anything else (e.g. an unknown path) has a plain body.
                    try:
                        message = (await resp.json()).get("error", str(resp.status))
                    except (aiohttp.ContentTypeError, ValueError, AttributeError):
                        message = str(resp.status)
                    raise BorealisApiError(resp.status, message)
                return await resp.json()
        except aiohttp.ClientError as exc:
            raise BorealisCannotConnectError(str(exc)) from exc
        except TimeoutError as exc:
            raise BorealisCannotConnectError("Timeout") from exc

    async def _get(self, path: str) -> dict:
        return await self._request("GET", path)

    async def _post(self, path: str, payload: dict) -> dict:
        return await self._request("POST", path, payload)

    async def _put(self, path: str, payload: dict) -> dict:
        return await self._request("PUT", path, payload)

    async def get_diagnostics(self) -> dict:
        return await self._get("/diagnostics")

    async def set_name(self, name: str) -> str:
        """Rename the light; returns the name it now has."""
        return (await self._put("/device", {"name": name}))["name"]

    async def get_lights(self) -> dict:
        return await self._get("/lights")

    async def set_power(self, on: bool) -> dict:
        return await self._post("/lights/power", {"on": on})

    async def set_brightness(self, brightness: int) -> dict:
        return await self._post("/lights/brightness", {"brightness": int(brightness)})

    async def set_color(self, r: int, g: int, b: int) -> dict:
        return await self._post("/lights/color", {"r": int(r), "g": int(g), "b": int(b)})

    async def get_scenes(self) -> dict:
        return await self._get("/scenes")

    async def activate_scene(self, scene_id: int) -> None:
        await self._post("/scenes/activate", {"scene_id": scene_id})
