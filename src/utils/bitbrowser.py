from math import floor
import traceback
import random
import asyncio
import time
from operator import itemgetter
from urllib.parse import urljoin
from typing import Any, Callable, Coroutine
from httpx import AsyncClient
from playwright.async_api import BrowserContext, async_playwright

from src.config import conf
from .proxy_pool import ProxyPool
from .iprocket import Iprocket

BrowserTask = tuple[
    Callable[[BrowserContext], Coroutine[Any, Any, None]],
    Callable[[Exception], Coroutine[Any, Any, None]] | None,
]


class BitbrowserManager:
    def __init__(
        self,
        *,
        max_concurrency: int,
        proxy_pool: ProxyPool | Iprocket | None = None,
        api: str = conf.BITBROWSER_API,
    ):
        self.max_concurrency = max_concurrency
        self.api = api
        self.proxy_pool = proxy_pool
        self.client: AsyncClient | None = None

        self._queue = asyncio.Queue[BrowserTask](max_concurrency)
        self._workers = []
        self._post_rate_limit_lock = asyncio.Lock()
        self._next_post_request_at = 0.0

        self._fonts = [
            "Comic Sans MS Bold",
            "Comic Sans",
            "Caurier Regular",
            "Fixedsys Regular",
            "Gabriola Regular",
            "HoloLens MDL2 Assets Regular",
            "Impact Regular",
            "Javanese Text Regular",
            "Leelawadee UI",
            "Lucida Console Regular",
            "Lucida Sans Unicode Regular",
            "Microsoft Himalaya Regular",
            "Microsoft PhangsPa",
            "Microsoft Sans Serif Regular",
            "Microsoft YaHei UI",
            "Microsoft Yi Baiti Regular",
            "MingLiu_HKSCS-ExtB Regular",
            "MingLiu-ExtB Regular",
            "Modern Regular",
            "Mongolia Baiti Regular",
            "MS Gothic Regular",
            "MS PGothic Regular",
            "MS Sans Serif Regular",
            "MS Serif Regular",
            "MS UI Gothic Regular",
            "MV Boli Regular",
            "Nimarla UI",
            "Myanmar Tet",
            "Nirmala UI",
            "NSimSun Regular",
            "PMingLiU-ExtB Regular",
            "Roman Regular",
            "Script Regular",
            "SimSun Regular",
            "SimSun-ExtB Regular",
            "Sitka Banner",
            "Sitka Display",
            "Sitka Heading",
            "Sitka Subheading",
            "Sitka Text",
            "Small Fonts Regular",
            "Sylfaen Regular",
            "Symbol Regular",
            "System Bold",
            "Tahoma",
            "Terminal",
            "Webdings Regular",
            "Wingdings Regular",
            "Yu Gothic UI",
            "Calibri Light",
            "Courier",
            "Fixedsys",
            "Franklin Gothic Medium",
            "HoloLens MDL2 Assets",
            "Leelawadee UI Semilight",
            "MS Sans Serif",
            "MS Serif",
            "Malgun Gothic Semilight",
            "Microsoft JhengHei Light",
            "Microsoft JhengHei UI Light",
            "Microsoft YaHei Light",
            "Microsoft YaHei UI Light",
            "Modern",
            "NSimsun",
            "Nirmala UI Semilight",
            "Roman",
            "Script",
            "Small Fonts",
            "System",
            "Wingdings",
            "Yu Gothic Light",
            "Yu Gothic Medium",
            "Yu Gothic UI Light",
            "Yu Gothic UI Semibold",
            "Yu Gothic UI Semilight",
            "Al Bayan",
            "Al Nile",
            "Al Tarikh",
            "American Typewriter",
            "Andale Mono",
            "Apple Braille",
            "Apple Chancery",
            "Apple Color Emoji",
            "Apple SD Gothic Neo",
            "Apple Symbols",
            "AppleGothic",
            "AppleMyungjo",
            "Avenir Next Condensed",
            "Avenir Next",
            "Avenir",
            "Ayuthaya",
            "Baghdad",
            "Bangla MN",
            "Bangla Sangam MN",
            "Baskerville",
            "Beirut",
            "Big Caslon",
            "Bodoni Ornaments",
            "Bradley Hand",
            "Brush Script MT",
            "Chalkboard SE",
            "Chalkboard",
            "Chalkduster",
            "Cochin",
            "Copperplate",
            "Corsiva Hebrew",
            "Damascus",
            "DecoType Naskh",
            "Devanagari MT",
            "Devanagari Sangam MN",
            "Didot",
            "Diwan Kufi",
            "Diwan Thuluth",
            "Euphemia UCAS",
            "Farah",
            "Farisi",
            "Futura",
            "GB18030 Bitmap",
            "Geeza Pro",
            "Geneva",
            "Gill Sans",
            "Gujarati MT",
            "Gujarati Sangam MN",
            "Gurmukhi MN",
            "Gurmukhi MT",
            "Gurmukhi Sangam MN",
            "Heiti Sc",
            "Helvetica Neue",
            "Helvetica",
            "Herculanum",
            "Hiragino Sans GB",
            "Hiragino Sans",
            "Hoefler Text",
            "ITF Devanagari",
            "InaiMathi",
            "Kannada MN",
            "Kefa",
            "Khmer MN",
            "Khmer Sangam MN",
            "Kohinoor Bangla",
            "Kohinoor Telugu",
            "Kokonor",
            "Krungthep",
            "KufiStandardGK",
            "Lao MN",
            "Lao Sangam MN",
            "Lucida Grande",
            "Luminari",
            "Marker Felt",
            "Menlo",
            "Mishafi Gold",
            "Monaco",
            "Mshtakan",
            "Muna",
            "Nadeem",
            "New Peninim MT",
            "Noteworthy",
            "Optima",
            "Oriya Sangam MN",
            "PT Mono",
            "PT Sans Caption",
            "PT Sans Narrow",
            "PT Sans",
            "PT Serif Caption",
            "PT Serif",
            "Palatino",
            "Papyrus",
            "Phosphate",
            "PingFang HK",
            "Plantagenet Cherokee",
            "Raanana",
            "STIXGeneral",
            "STIXIntegralsD",
            "STIXIntegralsSm",
            "STIXIntegralsUp",
            "STIXIntegralsUpD",
            "STIXIntegralsUpSm",
            "STIXSizeFiveSym",
            "STIXSizeFourSym",
            "STIXSizeOneSym",
            "STIXSizeThreeSym",
            "STIXSizeTwoSym",
            "STIXVariants",
            "STSong",
            "Sana",
            "Sathu",
            "Savoye LET",
            "SignPainter",
            "Silom",
            "sinhala Sangam MN",
            "Skia",
            "Snell Roundhand",
            "Songti SC",
            "Sukhumvit Set",
            "Tamil Sangam MN",
            "Telugu Sangam MN",
            "Thonburi",
            "Trattatello",
            "Waseem",
            "Zapfino",
            "Charter",
            "DIN Alternate",
            "DIN Condensed",
            "Noto Nastaliq Urdu",
            "Rockwell",
            "Zapf Dingbats",
            "BlinkMacSystemFont",
            "Mishafi",
            "Myanmar MN",
            "Myanmar Sangam MN",
            "Oriya MN",
            "Songti TC",
            "Tamil MN",
            "Telugu MN",
        ]
        self._plugins = [
            {
                "name": "PDF Viewer",
                "description": "Portable Document Format",
                "filename": "internal-pdf-viewer",
                "mimeType": "application/pdf|text/pdf",
                "mimeDescription": "Portable Document Format|Portable Document Format",
                "suffixes": "pdf|pdf",
            },
            {
                "name": "Chrome PDF Viewer",
                "description": "Portable Document Format",
                "filename": "internal-pdf-viewer",
                "mimeType": "application/pdf|text/pdf",
                "mimeDescription": "Portable Document Format|Portable Document Format",
                "suffixes": "pdf|pdf",
            },
            {
                "name": "Chromium PDF Viewer",
                "description": "Portable Document Format",
                "filename": "internal-pdf-viewer",
                "mimeType": "application/pdf|text/pdf",
                "mimeDescription": "Portable Document Format|Portable Document Format",
                "suffixes": "pdf|pdf",
            },
            {
                "name": "Microsoft Edge PDF Viewer",
                "description": "Portable Document Format",
                "filename": "internal-pdf-viewer",
                "mimeType": "application/pdf|text/pdf",
                "mimeDescription": "Portable Document Format|Portable Document Format",
                "suffixes": "pdf|pdf",
            },
            {
                "name": "WebKit built-in PDF",
                "description": "Portable Document Format",
                "filename": "internal-pdf-viewer",
                "mimeType": "application/pdf|text/pdf",
                "mimeDescription": "Portable Document Format|Portable Document Format",
                "suffixes": "pdf|pdf",
            },
        ]

    async def __aenter__(self) -> "BitbrowserManager":
        self._workers = [asyncio.create_task(self._worker()) for _ in range(self.max_concurrency)]
        self.client = AsyncClient()
        return self

    async def __aexit__(self, *exc):
        for worker in self._workers:
            worker.cancel()
        if self._workers:
            await asyncio.gather(*self._workers, return_exceptions=True)
        if self.client is not None:
            await self.client.aclose()

    async def _worker(self):
        try:
            while True:
                func, on_error = await self._queue.get()
                proxy = None
                id = None
                try:
                    if isinstance(self.proxy_pool, ProxyPool):
                        proxy = await self.proxy_pool.test_and_get()
                    elif isinstance(self.proxy_pool, Iprocket):
                        proxy = await self.proxy_pool.pop()
                    res = await self.create_and_open(**(proxy or {"proxy_type": "noproxy"}))  # ty:ignore[invalid-argument-type]
                    id, url = itemgetter("id", "url")(res)
                    async with async_playwright() as p:
                        browser = await p.chromium.connect_over_cdp(url)
                        if browser.contexts:
                            await func(browser.contexts[0])
                        else:
                            context = await browser.new_context()
                            try:
                                await func(context)
                            finally:
                                await context.close()
                except Exception as exc:
                    print("\033[31m%s\033[0m" % traceback.format_exc(chain=False), end="")
                    if on_error:
                        try:
                            await on_error(exc)
                        except Exception:
                            print("\033[31m%s\033[0m" % traceback.format_exc(chain=False), end="")
                finally:
                    try:
                        if id:
                            await self.post("browser/delete", {"id": id})
                    except Exception:
                        print("\033[31m%s\033[0m" % traceback.format_exc(chain=False), end="")
                    finally:
                        self._queue.task_done()
        except asyncio.CancelledError:
            pass

    async def run_task(
        self,
        func: Callable[[BrowserContext], Coroutine[Any, Any, None]],
        times: int,
        cancel_event: asyncio.Event | None = None,
        on_error: Callable[[Exception], Coroutine[Any, Any, None]] | None = None,
    ) -> bool:
        """提交任务到队列并等待完成。返回 True 表示被取消。"""
        cancelled = False
        for _ in range(times):
            if cancel_event and cancel_event.is_set():
                cancelled = True
                break
            await self._queue.put((func, on_error))

        if not cancelled:
            while True:
                if cancel_event and cancel_event.is_set():
                    cancelled = True
                    break
                try:
                    await asyncio.wait_for(self._queue.join(), timeout=1.0)
                    break
                except asyncio.TimeoutError:
                    continue

        if cancelled:
            while not self._queue.empty():
                try:
                    self._queue.get_nowait()
                    self._queue.task_done()
                except asyncio.QueueEmpty:
                    break

        return cancelled

    async def post(self, endpoint: str, data: dict = {}, timeout: int = 30) -> dict[str, Any]:
        assert isinstance(self.client, AsyncClient)
        async with self._post_rate_limit_lock:
            now = time.monotonic()
            wait_seconds = self._next_post_request_at - now
            if wait_seconds > 0:
                await asyncio.sleep(wait_seconds)
                now = time.monotonic()
            self._next_post_request_at = now + 0.1

        res = await self.client.post(urljoin(self.api, endpoint), json=data, timeout=timeout)
        result: dict = res.json()
        if not result.get("success"):
            raise Exception(result["msg"])
        return result

    def random_font(self):
        return random.choice(self._fonts)

    def random_plugins(self):
        return random.choice(self._plugins)

    def gen_fingerprint(
        self,
        ip: str | None = None,
        port: int | None = None,
        username: str | None = None,
        password: str | None = None,
        proxy_type: str = "http",
        ostype: str = "PC",
    ) -> dict[str, Any]:
        numbers = ["122", "124", "126", "128", "130", "132", "134", "136", "138", "140", "142"]
        selected = random.choice(numbers)

        if ostype == "PC":
            json_data = {
                "name": "google",
                "remark": "",
                "syncTabs": False,
                "syncCookies": False,
                "proxyMethod": 2,
                "proxyType": proxy_type,
                "host": ip,
                "port": port,
                "proxyUserName": username,
                "proxyPassword": password,
                "browserFingerPrint": {
                    "coreProduct": "chrome",
                    "coreVersion": selected,
                    "ostype": ostype,
                    "os": "Win32",
                    "osVersion": "",
                    "version": selected,
                    "userAgent": "",
                    "isIpCreateTimeZone": True,
                    "timeZone": "",
                    "timeZoneOffset": 0,
                    "webRTC": "3",
                    "ignoreHttpsErrors": False,
                    "position": "2",
                    "isIpCreatePosition": False,
                    "lat": "",
                    "lng": "",
                    "precisionData": "",
                    "displayLanguages": "",
                    "openWidth": 1280,
                    "openHeight": 960,
                    "resolutionType": "1",
                    "resolution": random.choice(["1920 x 1080", "2560 x 1440"]),
                    "windowSizeLimit": True,
                    "devicePixelRatio": 1,
                    "fontType": "1",
                    "font": self.random_font(),
                    "canvas": "0",
                    "webGL": "0",
                    "webGLMeta": "0",
                    "webGLManufacturer": "",
                    "webGLRender": "",
                    "audioContext": "0",
                    "mediaDevice": "0",
                    "speechVoices": "0",
                    "hardwareConcurrency": random.choice(["4", "6", "8"]),
                    "deviceMemory": random.choice(["4", "8"]),
                    "doNotTrack": "1",
                    "clientRectNoiseEnabled": True,
                    "portScanProtect": "0",
                    "portWhiteList": "",
                    "deviceInfoEnabled": True,
                    "computerName": "",
                    "macAddr": "",
                    "enablePlugins": True,
                    "plugins": self.random_plugins(),
                    "launchArgs": "",
                    "abortImage": True,
                    "abortImageMaxSize": 10,
                },
            }
        elif ostype == "IOS":
            json_data = {
                "name": "google",
                "remark": "",
                "syncTabs": False,
                "syncCookies": False,
                "proxyMethod": 2,
                "proxyType": proxy_type,
                "host": ip,
                "port": port,
                "proxyUserName": username,
                "proxyPassword": password,
                "browserFingerPrint": {
                    "coreProduct": "chrome",
                    "coreVersion": selected,
                    "ostype": ostype,
                    "os": "iPhone",
                    "osVersion": "",
                    "version": selected,
                    "userAgent": "",
                    "isIpCreateTimeZone": True,
                    "timeZone": "",
                    "timeZoneOffset": 0,
                    "webRTC": "3",
                    "ignoreHttpsErrors": False,
                    "position": "1",
                    "isIpCreatePosition": True,
                    "precisionData": "",
                    "displayLanguages": "",
                    "openWidth": 600,
                    "openHeight": 960,
                    "resolutionType": "1",
                    "resolution": random.choice(["390 x 844", "428 x 926", "414 x 896", "375 x 812", "440 x 956"]),
                    "windowSizeLimit": True,
                    "devicePixelRatio": 3,
                    "fontType": "1",
                    "font": self.random_font(),
                    "canvas": "0",
                    "webGL": "0",
                    "webGLMeta": "0",
                    "webGLManufacturer": "",
                    "webGLRender": "",
                    "audioContext": "0",
                    "mediaDevice": "0",
                    "speechVoices": "0",
                    "hardwareConcurrency": random.choice(["4"]),
                    "deviceMemory": random.choice(["4", "2"]),
                    "doNotTrack": "1",
                    "clientRectNoiseEnabled": True,
                    "portScanProtect": "0",
                    "portWhiteList": "",
                    "deviceInfoEnabled": True,
                    "computerName": "",
                    "macAddr": "",
                    "enablePlugins": True,
                    "plugins": self.random_plugins(),
                    "launchArgs": "",
                    "abortImage": True,
                    "abortImageMaxSize": 10,
                },
            }
        elif ostype == "Android":
            json_data = {
                "name": "google",
                "remark": "",
                "syncTabs": False,
                "syncCookies": False,
                "proxyMethod": 2,
                "proxyType": proxy_type,
                "host": ip,
                "port": port,
                "proxyUserName": username,
                "proxyPassword": password,
                "browserFingerPrint": {
                    "coreProduct": "chrome",
                    "coreVersion": selected,
                    "ostype": ostype,
                    "os": "Linux armv81",
                    "osVersion": "",
                    "version": selected,
                    "userAgent": "",
                    "isIpCreateTimeZone": True,
                    "timeZone": "",
                    "timeZoneOffset": 0,
                    "webRTC": "3",
                    "ignoreHttpsErrors": True,
                    "position": "1",
                    "isIpCreatePosition": True,
                    "precisionData": "",
                    "displayLanguages": "",
                    "openWidth": 600,
                    "openHeight": 960,
                    "resolutionType": "1",
                    "resolution": random.choice(["375 x 812", "360 x 780", "411 x 731", "414 x 896", "480 x 854"]),
                    "windowSizeLimit": True,
                    "devicePixelRatio": 3,
                    "fontType": "1",
                    "font": self.random_font(),
                    "canvas": "0",
                    "webGL": "0",
                    "webGLMeta": "0",
                    "webGLManufacturer": "",
                    "webGLRender": "",
                    "audioContext": "0",
                    "mediaDevice": "0",
                    "speechVoices": "0",
                    "hardwareConcurrency": random.choice(["4", "8"]),
                    "deviceMemory": random.choice(["4", "2", "6"]),
                    "doNotTrack": "1",
                    "clientRectNoiseEnabled": True,
                    "portScanProtect": "0",
                    "portWhiteList": "",
                    "deviceInfoEnabled": True,
                    "computerName": "",
                    "macAddr": "",
                    "enablePlugins": True,
                    "plugins": self.random_plugins(),
                    "launchArgs": "",
                    "abortImage": True,
                    "abortImageMaxSize": 10,
                },
            }
        elif ostype == "MAC":
            json_data = {
                "name": "MAC",
                "remark": "",
                "syncTabs": False,
                "syncCookies": False,
                "proxyMethod": 2,
                "proxyType": proxy_type,
                "host": ip,
                "port": port,
                "proxyUserName": username,
                "proxyPassword": password,
                "browserFingerPrint": {
                    "coreProduct": "chrome",
                    "coreVersion": selected,
                    "ostype": "PC",
                    "os": "MacIntel",
                    "osVersion": "",
                    "version": selected,
                    "userAgent": "",
                    "isIpCreateTimeZone": True,
                    "timeZone": "",
                    "timeZoneOffset": 0,
                    "webRTC": "3",
                    "ignoreHttpsErrors": False,
                    "position": "2",
                    "isIpCreatePosition": False,
                    "lat": "",
                    "lng": "",
                    "precisionData": "",
                    "displayLanguages": "",
                    "openWidth": 1280,
                    "openHeight": 960,
                    "resolutionType": "1",
                    "resolution": random.choice(["1920 x 1080", "2560 x 1440"]),
                    "windowSizeLimit": True,
                    "devicePixelRatio": 1,
                    "fontType": "0",
                    "canvas": "0",
                    "webGL": "0",
                    "webGLMeta": "0",
                    "webGLManufacturer": "",
                    "webGLRender": "",
                    "audioContext": "0",
                    "mediaDevice": "0",
                    "speechVoices": "0",
                    "hardwareConcurrency": random.choice(["12", "20"]),
                    "deviceMemory": random.choice(["4", "8"]),
                    "doNotTrack": "1",
                    "clientRectNoiseEnabled": True,
                    "portScanProtect": "0",
                    "portWhiteList": "",
                    "deviceInfoEnabled": True,
                    "computerName": "",
                    "macAddr": "",
                    "enablePlugins": True,
                    "plugins": self.random_plugins(),
                    "launchArgs": "",
                    "abortImage": True,
                    "abortImageMaxSize": 10,
                },
            }
        elif ostype == "MAC-firefox":
            json_data = {
                "name": "MAC",
                "remark": "",
                "syncTabs": False,
                "syncCookies": False,
                "proxyMethod": 2,
                "proxyType": proxy_type,
                "host": ip,
                "port": port,
                "proxyUserName": username,
                "proxyPassword": password,
                "browserFingerPrint": {
                    "coreProduct": "firefox",
                    "coreVersion": selected,
                    "ostype": "PC",
                    "os": "MacIntel",
                    "osVersion": "",
                    "version": selected,
                    "userAgent": "",
                    "isIpCreateTimeZone": True,
                    "timeZone": "",
                    "timeZoneOffset": 0,
                    "webRTC": "3",
                    "ignoreHttpsErrors": False,
                    "position": "1",
                    "isIpCreatePosition": True,
                    "displayLanguages": "",
                    "openWidth": 1280,
                    "openHeight": 960,
                    "resolutionType": "1",
                    "resolution": random.choice(["1920 x 1080", "2560 x 1440"]),
                    "windowSizeLimit": True,
                    "devicePixelRatio": 1,
                    "fontType": "0",
                    "canvas": "0",
                    "webGL": "0",
                    "webGLMeta": "0",
                    "webGLManufacturer": "",
                    "webGLRender": "",
                    "audioContext": "0",
                    "mediaDevice": "0",
                    "speechVoices": "0",
                    "hardwareConcurrency": random.choice(["12", "20"]),
                    "deviceMemory": random.choice(["4", "8"]),
                    "doNotTrack": "1",
                    "clientRectNoiseEnabled": True,
                    "portScanProtect": "0",
                    "portWhiteList": "",
                    "deviceInfoEnabled": True,
                    "computerName": "",
                    "macAddr": "",
                    "enablePlugins": True,
                    "plugins": self.random_plugins(),
                    "launchArgs": "",
                    "abortImage": True,
                    "abortImageMaxSize": 10,
                },
            }
        else:
            raise ValueError(f"Unsupported ostype: {ostype}")
        return json_data

    async def create_browser(
        self,
        ip: str | None = None,
        port: int | None = None,
        username: str | None = None,
        password: str | None = None,
        proxy_type: str = "http",
        ostype: str = "PC",
    ) -> str:
        fp = self.gen_fingerprint(ip, port, username, password, proxy_type, ostype)
        fp["isIpCreateLanguage"] = True
        fp["isIpCreateDisplayLanguage"] = True

        res = await self.post("browser/update", data=fp)
        id = res["data"]["id"]
        # await self.post("browser/fingerprint/random", data={"browserId": id})
        return id

    async def create_and_open(
        self,
        ip: str | None = None,
        port: int | None = None,
        username: str | None = None,
        password: str | None = None,
        proxy_type: str = "http",
        ostype: str = "PC",
    ) -> dict[str, str]:
        err = Exception()
        for _ in range(5):
            id = None
            try:
                id = await self.create_browser(ip, port, username, password, proxy_type, ostype)
                w = 1280 + floor(1280 * random.random())
                h = 720 + floor(720 * random.random())
                res = await self.post(
                    "browser/open",
                    {
                        "id": id,
                        "queue": True,
                        "args": ["--incognito", f"--window-size={w},{h}"],
                    },
                )
                return {
                    "id": id,
                    "url": res["data"]["ws"],
                }
            except Exception as e:
                err = e
                print("\033[31m%s\033[0m" % traceback.format_exc(chain=False), end="")
                if id:
                    await self.post("/browser/delete", {"id": id})
        raise err

    async def delete_all_browsers(self) -> dict[str, Any]:
        res = await self.post("browser/list", {"page": 0, "pageSize": 100})
        ids = [detail["id"] for detail in res["data"]["list"]]
        return await self.post("browser/delete/ids", {"ids": ids})
