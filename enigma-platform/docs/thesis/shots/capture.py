"""用无头 Chrome（CDP）截取平台界面，含必要交互，供论文第 5 章使用。

前置：后端 8000、前端 5173 已启动。
用法：python docs/thesis/shots/capture.py
"""

import asyncio
import base64
import json
import os
import subprocess
import time

import requests
import websockets

CHROME = r"C:\Program Files\Google\Chrome\Application\chrome.exe"
HERE = os.path.dirname(os.path.abspath(__file__))
PORT = 9333
BASE = "http://127.0.0.1:5173/#"
CIPHER = "JDQLBVKTQNFVQKHPKUGCITCKPVNRLEQPLMJSUIIBNMKJDPFIHTBTLPRQXPDPBEJDEXFOVH"

CLICK = """(text) => {
  const el = [...document.querySelectorAll('button')].find(b => b.textContent.includes(text));
  if (!el) { return 'miss:' + text; }
  el.click(); return 'ok:' + text;
}"""

KEY = """(ch) => {
  const el = [...document.querySelectorAll('button.key')].find(
    b => b.textContent.trim() === ch);
  if (!el) { return 'miss-key:' + ch; }
  el.click(); return 'ok-key:' + ch;
}"""

SET = """([ph, value]) => {
  const el = [...document.querySelectorAll('input,textarea')].find(
    e => (e.placeholder || '').includes(ph));
  if (!el) { return 'miss:' + ph; }
  el.focus();
  el.value = value;
  el.dispatchEvent(new Event('input', { bubbles: true }));
  el.dispatchEvent(new Event('change', { bubbles: true }));
  el.blur();
  return 'ok:' + ph;
}"""

SCROLL = """(text) => {
  const el = [...document.querySelectorAll('div,h2,h3,span')].find(
    e => e.children.length === 0 && e.textContent.trim().startsWith(text));
  if (!el) { return 'miss:' + text; }
  el.scrollIntoView({ block: 'start' });
  window.scrollBy(0, -70);
  return 'ok:' + text;
}"""


class CDP:
    def __init__(self, ws):
        self.ws = ws
        self.seq = 0

    async def send(self, method, params=None):
        self.seq += 1
        mid = self.seq
        await self.ws.send(json.dumps({"id": mid, "method": method, "params": params or {}}))
        while True:
            msg = json.loads(await self.ws.recv())
            if msg.get("id") == mid:
                if "error" in msg:
                    raise RuntimeError(msg["error"])
                return msg.get("result", {})

    async def js(self, expr, args=None):
        if args is None:
            payload = expr
        else:
            payload = f"({expr})({json.dumps(args, ensure_ascii=False)})"
        res = await self.send(
            "Runtime.evaluate",
            {"expression": payload, "awaitPromise": True, "returnByValue": True},
        )
        return res.get("result", {}).get("value")

    async def shot(self, name):
        res = await self.send("Page.captureScreenshot", {"format": "png"})
        path = os.path.join(HERE, f"{name}.png")
        with open(path, "wb") as fh:
            fh.write(base64.b64decode(res["data"]))
        print("saved", path)


async def open_page(url, width=1440, height=1080):
    proc = subprocess.Popen(
        [
            CHROME,
            "--headless=new",
            "--disable-gpu",
            "--no-sandbox",
            "--hide-scrollbars",
            f"--remote-debugging-port={PORT}",
            f"--window-size={width},{height}",
            "--force-device-scale-factor=1.6",
            "--user-data-dir=" + os.path.join(os.environ.get("TEMP", "."), "enigma-shot-profile"),
            url,
        ],
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )
    for _ in range(40):
        try:
            targets = requests.get(f"http://127.0.0.1:{PORT}/json/list", timeout=1).json()
            pages = [t for t in targets if t.get("type") == "page"]
            if pages:
                break
        except Exception:
            pass
        time.sleep(0.3)
    else:
        proc.kill()
        raise RuntimeError("Chrome 调试端口未就绪")
    ws_url = pages[0]["webSocketDebuggerUrl"]
    ws = await websockets.connect(ws_url, max_size=64 * 1024 * 1024)
    cdp = CDP(ws)
    await cdp.send("Page.enable")
    await cdp.send("Emulation.setDeviceMetricsOverride", {
        "width": width, "height": height, "deviceScaleFactor": 1.6, "mobile": False,
    })
    return proc, ws, cdp


async def wait(cdp, ms):
    await asyncio.sleep(ms / 1000)


async def main():
    # 1. 密码机页：按 H A L L O，看灯板与信号路径
    proc, ws, cdp = await open_page(BASE + "/simulator")
    await wait(cdp, 3500)
    for ch in "HALLO":
        print(await cdp.js(KEY, ch))
        await wait(cdp, 220)
    await cdp.js("window.scrollTo(0, 0)")
    await wait(cdp, 400)
    await cdp.shot("ui-simulator")
    await cdp.js(SCROLL, "信号路径")
    await wait(cdp, 500)
    await cdp.shot("ui-signal")
    await ws.close()
    proc.kill()

    # 2. 拆解实验室
    proc, ws, cdp = await open_page(BASE + "/teardown")
    await wait(cdp, 4000)
    await cdp.shot("ui-teardown")
    await ws.close()
    proc.kill()

    # 3. 破解工作台：侦察结果 + Bombe 结果
    proc, ws, cdp = await open_page(BASE + "/analysis", height=1200)
    await wait(cdp, 3500)
    print(await cdp.js(SET, ["粘贴截获的密文", CIPHER]))
    await wait(cdp, 500)
    print(await cdp.js(CLICK, "开始侦察"))
    await wait(cdp, 1800)
    await cdp.js("window.scrollTo(0, 300)")
    await wait(cdp, 400)
    await cdp.shot("ui-analysis")
    print(await cdp.js(SET, ["ATTACKATDAWN", "ATTACKATDAWN"]))
    print(await cdp.js(SET, ["自动", "35"]))
    await wait(cdp, 400)
    print(await cdp.js(CLICK, "先看菜单"))
    await wait(cdp, 1500)
    print(await cdp.js(CLICK, "启动 Bombe"))
    await wait(cdp, 7000)
    await cdp.js(SCROLL, "Bombe 完整版")
    await cdp.js("window.scrollBy(0, 300)")
    await wait(cdp, 600)
    await cdp.shot("ui-bombe")
    await ws.close()
    proc.kill()

    # 4. 四转子与教学调查
    proc, ws, cdp = await open_page(BASE + "/m4", height=900)
    await wait(cdp, 3000)
    await cdp.js(CLICK, "执行")
    await wait(cdp, 1200)
    await cdp.shot("ui-m4")
    await ws.close()
    proc.kill()

    proc, ws, cdp = await open_page(BASE + "/survey", height=1000)
    await wait(cdp, 3000)
    await cdp.shot("ui-survey")
    await ws.close()
    proc.kill()


if __name__ == "__main__":
    asyncio.run(main())
