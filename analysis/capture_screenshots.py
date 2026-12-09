"""Capture crisp 1920x1080 screenshots of http://localhost:5173/ via headless Chrome CDP."""

from __future__ import annotations

import asyncio
import base64
import json
import subprocess
import tempfile
import time
from pathlib import Path

import httpx
import websockets

CHROME_PATH = "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"
OUT_DIR = Path("screenshots")
CDP_PORT = 9229


async def cdp_call(ws, msg_id: int, method: str, params: dict | None = None) -> dict:
    payload = {"id": msg_id, "method": method, "params": params or {}}
    await ws.send(json.dumps(payload))
    while True:
        raw = await ws.recv()
        data = json.loads(raw)
        if data.get("id") == msg_id:
            return data


async def run_capture() -> None:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as user_dir:
        proc = subprocess.Popen(
            [
                CHROME_PATH,
                "--headless=new",
                "--disable-gpu",
                "--no-sandbox",
                f"--remote-debugging-port={CDP_PORT}",
                f"--user-data-dir={user_dir}",
                "--window-size=1920,1080",
                "about:blank",
            ],
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
        try:
            ws_url = None
            for _ in range(30):
                try:
                    r = httpx.get(f"http://127.0.0.1:{CDP_PORT}/json/list", timeout=1.0)
                    pages = r.json()
                    if pages:
                        ws_url = pages[0]["webSocketDebuggerUrl"]
                        break
                except Exception:
                    await asyncio.sleep(0.2)
            if not ws_url:
                raise RuntimeError("Headless Chrome CDP did not start")

            async with websockets.connect(ws_url, max_size=50 * 1024 * 1024) as ws:
                seq = 0

                async def call(method: str, params: dict | None = None) -> dict:
                    nonlocal seq
                    seq += 1
                    return await cdp_call(ws, seq, method, params)

                async def eval_js(expr: str):
                    res = await call(
                        "Runtime.evaluate",
                        {"expression": expr, "awaitPromise": True, "returnByValue": True},
                    )
                    return res.get("result", {}).get("result", {}).get("value")

                async def snap(filename: str) -> None:
                    res = await call(
                        "Page.captureScreenshot",
                        {"format": "png", "fromSurface": True},
                    )
                    b64 = res["result"]["data"]
                    (OUT_DIR / filename).write_bytes(base64.b64decode(b64))

                await call("Emulation.setDeviceMetricsOverride", {
                    "width": 1920, "height": 1080, "deviceScaleFactor": 2, "mobile": False
                })
                await call("Page.enable")
                await call("Page.navigate", {"url": "http://localhost:5173/"})
                await asyncio.sleep(2.0)

                # Switch to Replay mode
                await eval_js("""
                    (() => {
                      const btns = [...document.querySelectorAll('button')];
                      const r = btns.find(b => b.textContent.trim() === 'Replay');
                      if (r) r.click();
                    })()
                """)
                await asyncio.sleep(1.5)

                # Select demo_story_mas_101 replay
                await eval_js("""
                    (() => {
                      const sel = document.querySelector('header select');
                      if (!sel) return;
                      const opt = [...sel.options].find(o => o.value.includes('demo_story'));
                      if (opt) {
                        const setter = Object.getOwnPropertyDescriptor(HTMLSelectElement.prototype, 'value').set;
                        setter.call(sel, opt.value);
                        sel.dispatchEvent(new Event('change', { bubbles: true }));
                      }
                    })()
                """)
                await asyncio.sleep(1.5)

                # Scrub to step 195 (busy port map with berthed ships & active cranes)
                await eval_js("""
                    (() => {
                      const sliders = [...document.querySelectorAll('input[type="range"]')];
                      const sl = sliders[1] || sliders[sliders.length - 1];
                      if (!sl) return;
                      const setter = Object.getOwnPropertyDescriptor(HTMLInputElement.prototype, 'value').set;
                      setter.call(sl, '195');
                      sl.dispatchEvent(new Event('input', { bubbles: true }));
                      sl.dispatchEvent(new Event('change', { bubbles: true }));
                    })()
                """)
                await asyncio.sleep(1.0)
                await snap("shot_port_map.png")

                # Scrub to step 72 and click Step to catch CFP/Propose message flight dots mid-air
                await eval_js("""
                    (() => {
                      const sliders = [...document.querySelectorAll('input[type="range"]')];
                      const sl = sliders[1] || sliders[sliders.length - 1];
                      if (!sl) return;
                      const setter = Object.getOwnPropertyDescriptor(HTMLInputElement.prototype, 'value').set;
                      setter.call(sl, '70');
                      sl.dispatchEvent(new Event('input', { bubbles: true }));
                      sl.dispatchEvent(new Event('change', { bubbles: true }));
                    })()
                """)
                await asyncio.sleep(0.5)
                await eval_js("""
                    (() => {
                      const b = [...document.querySelectorAll('button')].find(x => x.textContent.includes('Step'));
                      if (b) b.click();
                    })()
                """)
                await asyncio.sleep(0.20)
                await snap("shot_message_flights.png")

                # Click ship-003 SVG directly on the map to open Ship Agent Inspector with utility scores
                await eval_js("""
                    (() => {
                      const texts = [...document.querySelectorAll('svg text')];
                      const shipTxt = texts.find(t => t.textContent && t.textContent.trim() === 'ship-003');
                      if (shipTxt && shipTxt.closest('g.cursor-pointer')) {
                        shipTxt.closest('g.cursor-pointer').dispatchEvent(new MouseEvent('click', { bubbles: true }));
                      }
                    })()
                """)
                await asyncio.sleep(0.8)
                await snap("shot_agent_inspector.png")

                # Close Agent Inspector & clear focus
                await eval_js("""
                    (() => {
                      document.dispatchEvent(new KeyboardEvent('keydown', { key: 'Escape' }));
                      const closeBtns = [...document.querySelectorAll('button')].filter(b => b.querySelector('svg.lucide-x'));
                      closeBtns.forEach(b => b.click());
                    })()
                """)
                await asyncio.sleep(0.4)

                # Scrub to step 235 (active storm in demo_story)
                await eval_js("""
                    (() => {
                      const sliders = [...document.querySelectorAll('input[type="range"]')];
                      const sl = sliders[sliders.length - 1];
                      if (!sl) return;
                      const setter = Object.getOwnPropertyDescriptor(HTMLInputElement.prototype, 'value').set;
                      setter.call(sl, '235');
                      sl.dispatchEvent(new Event('input', { bubbles: true }));
                      sl.dispatchEvent(new Event('change', { bubbles: true }));
                    })()
                """)
                await asyncio.sleep(1.0)
                await snap("shot_storm.png")

                # Open Interaction Graph tab
                await eval_js("""
                    (() => {
                      const b = [...document.querySelectorAll('button')].find(x => x.textContent.includes('Interaction Graph'));
                      if (b) b.click();
                    })()
                """)
                await asyncio.sleep(1.0)
                await snap("shot_interaction_graph.png")

                # Open MAS vs FCFS tab and scrub split replay to step 660 (crane failure)
                await eval_js("""
                    (() => {
                      const b = [...document.querySelectorAll('button')].find(x => x.textContent.includes('MAS vs FCFS'));
                      if (b) b.click();
                    })()
                """)
                await asyncio.sleep(1.5)
                await eval_js("""
                    (() => {
                      const sliders = [...document.querySelectorAll('main input[type="range"]')];
                      const sl = sliders[sliders.length - 1];
                      if (!sl) return;
                      const setter = Object.getOwnPropertyDescriptor(HTMLInputElement.prototype, 'value').set;
                      setter.call(sl, '660');
                      sl.dispatchEvent(new Event('input', { bubbles: true }));
                      sl.dispatchEvent(new Event('change', { bubbles: true }));
                    })()
                """)
                await asyncio.sleep(1.0)
                await snap("shot_split_replay_e2.png")

        finally:
            proc.terminate()
            proc.wait(timeout=5)
    print("Captured screenshots:", sorted(p.name for p in OUT_DIR.glob("*.png")))


if __name__ == "__main__":
    asyncio.run(run_capture())
