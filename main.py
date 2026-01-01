import sys
import requests
import json
import base64
import subprocess
import asyncio
import re
from datetime import datetime

from textual.app import App, ComposeResult
from textual.containers import Container, Horizontal, Vertical
from textual.widgets import Header, Footer, Button, ListView, ListItem, Label, Input, Log, Static
from textual.screen import ModalScreen
from textual import work, on
from textual.reactive import reactive

# --- CONFIGURAZIONE ---
UA = 'Mozilla/5.0 (QtEmbedded; U; Linux; C) AppleWebKit/533.3 (KHTML, like Gecko) MAG200 stbapp ver: 2 rev: 250 Safari/533.3'

class StalkerBackend:
    def __init__(self, host, mac):
        self.host = host.rstrip('/')
        self.mac = mac
        self.session = requests.Session()
        self.session.headers.update({'User-Agent': UA})
        self.session.cookies.update({'mac': self.mac, 'stb_lang': 'en', 'timezone': 'Europe/Rome'})
        self.endpoint = None
        self.token = None

    def handshake(self):
        endpoints = ["/portal.php", "/stalker_portal/server/load.php", "/server/load.php", "/c/portal.php", "/c/server/load.php", "/c/load.php"]
        for ep in endpoints:
            try:
                url = f"{self.host}{ep}?type=stb&action=handshake&JsHttpRequest=1-xml"
                r = self.session.get(url, timeout=5)
                if r.status_code == 200:
                    data = r.json()
                    if "js" in data and "token" in data["js"]:
                        self.endpoint = f"{self.host}{ep}"
                        self.token = data["js"]["token"]
                        self.session.headers.update({'Authorization': f'Bearer {self.token}'})
                        return True
            except: continue
        return False

    def get_categories(self, mode):
        action = "get_genres" if mode == "itv" else "get_categories"
        try:
            url = f"{self.endpoint}?type={mode}&action={action}&JsHttpRequest=1-xml"
            r = self.session.get(url, timeout=5).json()
            data = r["js"] if r and "js" in r else []
            return [x for x in data if (x.get("title") or x.get("name") or "").lower() not in ["all", "tutto", "*"]]
        except: return []

    def get_all_content_in_category(self, mode, cat_id):
        all_items = []
        page = 1
        param_key = "genre" if mode == "itv" else "category"
        while True:
            try:
                url = f"{self.endpoint}?type={mode}&action=get_ordered_list&{param_key}={cat_id}&p={page}&sortby=number&JsHttpRequest=1-xml"
                r = self.session.get(url, timeout=8).json()
                js = r.get("js", {})
                data = js.get("data", js) if isinstance(js, (dict, list)) else []
                if not data: break
                all_items.extend(data)
                if len(data) < 10: break
                page += 1
                if page > 40: break # Limite pagine
            except: break
        return all_items

    def get_series_seasons(self, series_id):
        try:
            url = f"{self.endpoint}?type=series&action=get_ordered_list&movie_id={series_id}&JsHttpRequest=1-xml"
            r = self.session.get(url, timeout=5).json()
            data = r.get("js", {}).get("data", [])
            return data if isinstance(data, list) else []
        except: return []

    def get_link(self, mode, item, series_info=None):
        try:
            if mode == "series" and series_info:
                payload = {"series_id": int(series_info['series_id']), "season_num": int(series_info['season_num']), "episode_num": int(series_info['episode_num']), "type": "series"}
                json_str = json.dumps(payload, separators=(',', ':'))
                cmd_encoded = base64.b64encode(json_str.encode()).decode()
                url = f"{self.endpoint}?type=vod&action=create_link&cmd={cmd_encoded}&series=1&JsHttpRequest=1-xml"
            else:
                cmd = item.get("cmd", "")
                if not cmd and mode == "itv": cmd = f"http://localhost/ch/{item.get('id')}"
                final_cmd = cmd
                if mode == "itv" and "http" not in str(cmd): final_cmd = f"http://localhost/ch/{item.get('id')}"
                url = f"{self.endpoint}?type={mode}&action=create_link&cmd={final_cmd}&JsHttpRequest=1-xml"

            r = self.session.get(url, timeout=6).json()
            raw_cmd = r.get("js", {}).get("cmd", "")
            match = re.search(r'(http[s]?://[^\s]+|rtmp://[^\s]+|rtsp://[^\s]+)', raw_cmd)
            return match.group(0) if match else (raw_cmd if raw_cmd else None)
        except: return None

# --- UI COMPONENTS ---

class LoginScreen(ModalScreen):
    CSS = """
    LoginScreen { align: center middle; background: rgba(0,0,0,0.8); }
    #login-box { width: 50; border: tall cyan; background: #1a1a1a; padding: 2; }
    Input { margin-bottom: 1; border: tall white; background: #000; }
    Button { width: 100%; margin-top: 1; background: cyan; color: black; text-style: bold; }
    Label { color: #888; margin-bottom: 1; }
    """
    def compose(self):
        yield Vertical(
            Label("STALKER PORTAL LOGIN"),
            Input(placeholder="URL", id="host", value="http://195.66.210.133:80/"),
            Input(placeholder="MAC", id="mac", value="00:1A:79:35:22:ac"),
            Button("CONNECT", id="btn_login"),
            id="login-box"
        )
    def on_button_pressed(self, event):
        self.dismiss((self.query_one("#host").value, self.query_one("#mac").value))

class ContentItem(ListItem):
    def __init__(self, title, data, item_type="content", parent_data=None):
        super().__init__()
        self.title_text = title
        self.data = data
        self.item_type = item_type 
        self.parent_data = parent_data 
    def compose(self):
        yield Label(self.title_text)

class StalkerDashboard(App):
    CSS = """
    Screen { background: #0a0a0c; color: #e0e0e0; }
    #sidebar { width: 22%; dock: left; background: #121216; border-right: solid #222; }
    #nav-bar { height: 3; background: #000; padding: 0 1; }
    .mode-btn { width: 33%; border: none; color: #666; background: transparent; }
    .mode-btn.-active { color: cyan; text-style: bold; border-bottom: solid cyan; }
    #content-area { width: 35%; border-right: solid #222; }
    #search-box { margin: 0 1; border: none; background: #1a1a20; color: white; }
    #details-area { width: 100%; background: #0d0d0f; padding: 1; }
    .section-header { background: #1a1a20; color: cyan; padding: 0 1; text-style: bold; height: 1; margin-bottom: 1; }
    ListView { background: transparent; }
    ListItem { padding: 0 1; color: #aaa; }
    ListItem.-highlight { background: #20202a; color: cyan; text-style: bold; }
    #details-title { text-style: bold; color: white; margin-bottom: 1; border-bottom: solid cyan; }
    #details-body { color: #ccc; width: 50%}
    #play-button { width: 50%; background: #2a2; color: white; text-style: bold; margin-top: 1; display: none; }
    #play-button.visible { display: block; }
    #log-console { height: 1; dock: bottom; background: #000; color: #444; }
    """

    BINDINGS = [
        ("q", "quit", "Exit"),
        ("t", "switch_mode('itv')", "TV"),
        ("v", "switch_mode('vod')", "VOD"),
        ("s", "switch_mode('series')", "Series"),
        ("p", "request_play", "Play"),
        ("/", "focus_search", "Search")
    ]

    current_mode = reactive("itv")
    global_cache = {"itv": [], "vod": [], "series": []}
    nav_stack = []
    
    # ID dell'elemento confermato (selezionato con Invio/Click)
    confirmed_id = reactive(None)

    def on_mount(self):
        self.push_screen(LoginScreen(), self.perform_login)

    def perform_login(self, credentials):
        if not credentials: self.exit(); return
        self.backend = StalkerBackend(*credentials)
        self.start_handshake()

    @work
    async def start_handshake(self):
        if await asyncio.to_thread(self.backend.handshake):
            self.load_categories()
            self.build_cache()

    @work
    async def build_cache(self):
        mode = self.current_mode
        self.global_cache[mode] = []
        cats = await asyncio.to_thread(self.backend.get_categories, mode)
        for c in cats:
            items = await asyncio.to_thread(self.backend.get_all_content_in_category, mode, c['id'])
            self.global_cache[mode].extend(items)

    def compose(self) -> ComposeResult:
        yield Header()
        with Horizontal():
            with Vertical(id="sidebar"):
                with Horizontal(id="nav-bar"):
                    yield Button("LIVE", id="btn-itv", classes="mode-btn -active")
                    yield Button("VOD", id="btn-vod", classes="mode-btn")
                    yield Button("SERIES", id="btn-series", classes="mode-btn")
                yield Label(" CATEGORIES", classes="section-header")
                yield ListView(id="cat-list")
            with Vertical(id="content-area"):
                yield Label(" BROWSE", classes="section-header")
                yield Input(placeholder="🔍 GLOBAL SEARCH...", id="search-box")
                yield ListView(id="content-list")
            with Vertical(id="details-area"):
                yield Label(" INFO", classes="section-header")
                yield Label("Select an item", id="details-title")
                yield Static("", id="details-body")
                yield Button("▶ RIPRODUCI ORA (P)", id="play-button")
        yield Log(id="log-console")
        yield Footer()

    # --- GESTIONE CLICK PULSANTI SUPERIORI ---
    @on(Button.Pressed)
    def handle_buttons(self, event: Button.Pressed):
        if event.button.id == "btn-itv": self.switch_mode("itv")
        elif event.button.id == "btn-vod": self.switch_mode("vod")
        elif event.button.id == "btn-series": self.switch_mode("series")
        elif event.button.id == "play-button": self.action_request_play()

    def switch_mode(self, mode):
        self.current_mode = mode
        self.nav_stack = []
        self.confirmed_id = None # Reset sicurezza
        for m in ["itv", "vod", "series"]:
            btn = self.query_one(f"#btn-{m}")
            btn.set_class(m == mode, "-active")
        self.load_categories()
        self.build_cache()

    @work
    async def load_categories(self):
        cats = await asyncio.to_thread(self.backend.get_categories, self.current_mode)
        lv = self.query_one("#cat-list", ListView)
        lv.clear()
        for c in cats:
            lv.append(ContentItem(c.get("title") or c.get("name"), c, "category"))
        if lv.children: 
            lv.index = 0
            self.load_content(lv.children[0].data.get("id"))

    @work
    async def load_content(self, cat_id):
        lv = self.query_one("#content-list", ListView)
        lv.clear()
        self.confirmed_id = None
        items = await asyncio.to_thread(self.backend.get_all_content_in_category, self.current_mode, cat_id)
        itype = "series" if self.current_mode == "series" else "content"
        for i in items:
            lv.append(ContentItem(i.get("name") or i.get("o_name"), i, itype))
        if items: lv.index = 0

    # --- LOGICA SELEZIONE / RIPRODUZIONE ---
    def on_list_view_highlighted(self, event):
        """Si attiva quando l'utente si sposta (con mouse o frecce). Carica solo i dettagli."""
        if event.control.id == "content-list" and event.item:
            data = event.item.data
            self.selected_data = data
            self.update_details_panel(data)
            # Fondamentale: NON settiamo confirmed_id qui

    def on_list_view_selected(self, event):
        """Si attiva al CLICK o INVIO."""
        item = event.item
        if event.control.id == "cat-list":
            self.load_content(item.data['id'])
            return

        # Navigazione serie/back
        if item.item_type == "back":
            prev = self.nav_stack.pop()
            if prev["type"] == "cat_root": self.load_content(prev["id"])
            elif prev["type"] == "series_root": self.expand_series(prev["data"])
            return
        if item.item_type == "series":
            self.expand_series(item.data)
            return
        if item.item_type == "season":
            self.expand_season(item.data, item.parent_data)
            return

        # LOGICA PLAY (Confirmed ID)
        current_id = item.data.get('id') or item.data.get('name')
        
        if self.confirmed_id == current_id:
            # Secondo click/invio -> Esegui play
            self.action_request_play()
        else:
            # Primo click/invio -> Conferma la selezione per il prossimo colpo
            self.confirmed_id = current_id
            self.update_details_panel(item.data)

    def update_details_panel(self, data):
        self.query_one("#details-title").update(f"[bold]{(data.get('name') or 'N/A').upper()}[/]")
        info = f"Year: {data.get('year','N/A')} | IMDB: {data.get('rating_imdb','N/A')}\n\n{data.get('description','')}"
        self.query_one("#details-body").update(info)
        self.query_one("#play-button").set_class(True, "visible")

    def action_request_play(self):
        if hasattr(self, 'selected_data'):
            curr = self.query_one("#content-list").highlighted_child
            ctx = getattr(curr, 'parent_data', None) if curr else None
            self.play_content(self.selected_data, ctx)

    # --- ALTRE FUNZIONALITÀ ---
    @work
    async def expand_series(self, series_data):
        seasons = await asyncio.to_thread(self.backend.get_series_seasons, series_data['id'])
        lv = self.query_one("#content-list", ListView)
        lv.clear()
        cat_lv = self.query_one("#cat-list")
        if cat_lv.index is not None:
            self.nav_stack.append({"type": "cat_root", "id": cat_lv.children[cat_lv.index].data.get("id")})
        lv.append(ContentItem("🔙 BACK", {}, "back"))
        for s in seasons:
            lv.append(ContentItem(s.get("name") or f"Season {s.get('id')}", s, "season", parent_data=series_data))
        lv.index = 0

    def expand_season(self, season_data, series_data):
        episodes = season_data.get("series", [])
        lv = self.query_one("#content-list", ListView)
        lv.clear()
        self.nav_stack.append({"type": "series_root", "data": series_data})
        lv.append(ContentItem("🔙 BACK TO SEASONS", {}, "back"))
        for ep_num in episodes:
            s_id = str(series_data['id']).split(':')[0]
            seas_num = str(season_data.get('id')).split(':')[-1]
            ctx = {"series_id": s_id, "season_num": seas_num, "episode_num": ep_num}
            lv.append(ContentItem(f"Episode {ep_num}", {"name": f"Ep {ep_num}"}, "episode", parent_data=ctx))
        lv.index = 0

    @work
    async def play_content(self, data, context=None):
        link = await asyncio.to_thread(self.backend.get_link, self.current_mode, data, context)
        if link:
            subprocess.Popen(["mpv", "--fs", "--really-quiet", "--no-terminal", f"--user-agent={UA}", link])

    @on(Input.Changed, "#search-box")
    def global_search(self, event: Input.Changed):
        query = event.value.lower()
        lv = self.query_one("#content-list", ListView)
        lv.clear()
        if len(query) < 2: return
        results = [i for i in self.global_cache[self.current_mode] if query in (i.get("name") or i.get("o_name") or "").lower()]
        itype = "series" if self.current_mode == "series" else "content"
        for i in results[:100]:
            lv.append(ContentItem(i.get("name") or i.get("o_name"), i, itype))

    def action_focus_search(self): self.query_one("#search-box").focus()

if __name__ == "__main__":
    app = StalkerDashboard()
    app.run()
