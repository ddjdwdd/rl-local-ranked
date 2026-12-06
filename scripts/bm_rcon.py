"""Send BakkesMod console commands over rcon. Usage: bm_rcon.py "cmd1" "cmd2" ... (reads port/password from cfg)"""
import asyncio, sys, re, os, websockets
cfg = open(os.path.expandvars(r"%APPDATA%\bakkesmod\bakkesmod\cfg\config.cfg"), encoding="utf-8", errors="ignore").read()
pw = (re.search(r'rcon_password\s+"?([^"\n]+)"?', cfg) or [None, "password"])[1]
port = (re.search(r'rcon_port\s+"?(\d+)"?', cfg) or [None, "9002"])[1]
async def main():
    async with websockets.connect(f"ws://127.0.0.1:{port}") as ws:
        await ws.send("rcon_password " + pw); print("auth:", await asyncio.wait_for(ws.recv(), 3), flush=True)
        for c in sys.argv[1:]:
            await ws.send(c); print(">", c, flush=True)
            try:
                while True: print("  ", await asyncio.wait_for(ws.recv(), 1.5), flush=True)
            except asyncio.TimeoutError: pass
asyncio.run(main())
