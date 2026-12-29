import glob
import json
import os
import random

from kivy.app import App
import os as _os_f
from kivy.lang import Builder as _Bld
_fp = _os_f.path.join(_os_f.path.dirname(_os_f.path.abspath(__file__)), 'game_font.ttf')
if _os_f.path.exists(_fp):
    _Bld.load_string("<Label>:\n    font_name: 'game_font.ttf'\n<Button>:\n    font_name: 'game_font.ttf'\n<TextInput>:\n    font_name: 'game_font.ttf'")

from kivy.clock import Clock
from kivy.core.audio import SoundLoader
import threading
try:
    from jnius import autoclass
    _AndroidMP = autoclass('android.media.MediaPlayer')
except Exception:
    _AndroidMP = None
from kivy.core.window import Window
from kivy.metrics import dp
from kivy.uix.boxlayout import BoxLayout
from kivy.uix.button import Button
from kivy.uix.label import Label
from kivy.uix.popup import Popup
from kivy.uix.scrollview import ScrollView

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
SAVE_PATH = os.path.join(BASE_DIR, "savegame.json")
MUSIC_DIR = os.path.join(BASE_DIR, "music")

Window.clearcolor = (0.09, 0.10, 0.13, 1)


def get_stat(player, name):
    for k, v in player["stats"].items():
        if k.lower() == name.lower():
            return v
    return 0


def clamp_hp(player):
    max_hp = player.get("max_hp", 100)
    if player["hp"] > max_hp:
        player["hp"] = max_hp


class DinnerQuestApp(App):
    def build(self):
        self.title = "Операция «Идеальный ужин»"
        self.config_data, self.scenes, self.random_events = self.load_all_data()

        self.playlist = []
        self.track_idx = 0
        self.sound = None
        self.special_playing = False

        self.player = None
        self.current_scene_id = None
        self.feedback_lines = []

        self.root_box = BoxLayout(orientation="vertical", padding=dp(8), spacing=dp(6))

        top_bar = BoxLayout(size_hint_y=None, height=dp(42), spacing=dp(4))
        self.btn_music = Button(text="Трек >>", font_size="13sp", background_color=(0.25, 0.35, 0.55, 1))
        self.btn_music.bind(on_release=self.next_track)

        btn_inv = Button(text="Вещи", font_size="13sp", background_color=(0.45, 0.35, 0.20, 1))
        btn_inv.bind(on_release=self.open_inventory_popup)

        btn_craft = Button(text="Крафт", font_size="13sp", background_color=(0.20, 0.45, 0.45, 1))
        btn_craft.bind(on_release=self.open_craft_popup)

        btn_save = Button(text="Сохр.", font_size="13sp", background_color=(0.25, 0.45, 0.25, 1))
        btn_save.bind(on_release=self.save_game)

        top_bar.add_widget(self.btn_music)
        top_bar.add_widget(btn_inv)
        top_bar.add_widget(btn_craft)
        top_bar.add_widget(btn_save)
        self.root_box.add_widget(top_bar)

        self.stats_label = Label(
            text="",
            size_hint_y=None,
            height=dp(68),
            font_size="13sp",
            halign="left",
            valign="middle",
            markup=True,
        )
        self.stats_label.bind(
            width=lambda inst, val: setattr(inst, "text_size", (max(10, val - dp(4)), None)),
            texture_size=lambda inst, val: setattr(inst, "height", max(dp(54), val[1] + dp(8))),
        )
        self.root_box.add_widget(self.stats_label)

        self.loc_label = Label(
            text="",
            size_hint_y=None,
            height=dp(28),
            font_size="15sp",
            bold=True,
            color=(0.45, 0.78, 1.0, 1),
            halign="left",
            valign="middle",
        )
        self.loc_label.bind(size=lambda inst, val: setattr(inst, "text_size", val))
        self.root_box.add_widget(self.loc_label)

        self.scroll = ScrollView(size_hint=(1, 1))
        self.story_label = Label(
            text="",
            size_hint_y=None,
            font_size="16sp",
            halign="left",
            valign="top",
            markup=True,
            line_height=1.25,
        )
        self.story_label.bind(
            width=lambda inst, val: setattr(inst, "text_size", (val - dp(10), None)),
            texture_size=lambda inst, val: setattr(inst, "height", val[1] + dp(12)),
        )
        self.scroll.add_widget(self.story_label)
        self.root_box.add_widget(self.scroll)

        self.choices_scroll = ScrollView(size_hint_y=None, height=dp(245))
        self.choices_box = BoxLayout(orientation="vertical", size_hint_y=None, spacing=dp(6))
        self.choices_box.bind(minimum_height=self.choices_box.setter("height"))
        self.choices_scroll.add_widget(self.choices_box)
        self.root_box.add_widget(self.choices_scroll)

        self.start_new_game()
        if os.path.exists(SAVE_PATH):
            Clock.schedule_once(lambda dt: self.ask_load_save(), 0.2)

        self.init_music()
        return self.root_box

    def load_all_data(self):
        json_cfg = os.path.join(BASE_DIR, "config.json")
        txt_cfg = os.path.join(BASE_DIR, "config.txt")
        cfg_file = json_cfg if os.path.exists(json_cfg) else txt_cfg
        with open(cfg_file, "r", encoding="utf-8") as f:
            config = json.load(f)

        all_scenes = {}
        random_events = []
        for fp in sorted(glob.glob(os.path.join(BASE_DIR, "part_*.*"))):
            with open(fp, "r", encoding="utf-8") as f:
                data = json.load(f)
                all_scenes.update(data.get("scenes", {}))
                random_events.extend(data.get("random_events", []))
        return config, all_scenes, random_events

    def init_music(self):
        if os.path.isdir(MUSIC_DIR):
            files = sorted(
                f for f in os.listdir(MUSIC_DIR)
                if f.lower().startswith("bg_") and f.lower().endswith((".mp3", ".wav", ".ogg"))
            )
            self.playlist = [os.path.join(MUSIC_DIR, f) for f in files]
        if self.playlist:
            self.play_track(0)

    def _play_file(self, path, label_text):
        if not os.path.exists(path):
            return
        if hasattr(self, "btn_music"):
            self.btn_music.text = label_text
        if getattr(self, "mp", None):
            try:
                if self.mp.isPlaying(): self.mp.stop()
                self.mp.release()
            except Exception: pass
            self.mp = None
        if self.sound:
            try: self.sound.stop(); self.sound.unload()
            except Exception: pass
            self.sound = None
        if _AndroidMP is not None:
            try:
                mp = _AndroidMP()
                mp.setDataSource(path)
                mp.setLooping(True)
                mp.setVolume(0.65, 0.65)
                mp.prepare()
                mp.start()
                self.mp = mp
                return
            except Exception:
                self.mp = None
        def _bg():
            snd = SoundLoader.load(path)
            def _run(_dt):
                self.sound = snd
                if self.sound:
                    self.sound.loop = True
                    self.sound.volume = 0.65
                    self.sound.play()
            Clock.schedule_once(_run, 0)
        threading.Thread(target=_bg, daemon=True).start()

    def play_track(self, index):
        if not self.playlist:
            return
        self.special_playing = False
        self.track_idx = index % len(self.playlist)
        self._play_file(
            self.playlist[self.track_idx],
            f"Трек {self.track_idx + 1}/{len(self.playlist)} >>",
        )

    def play_special_track(self, filename, title):
        path = os.path.join(MUSIC_DIR, filename)
        if os.path.exists(path):
            self.special_playing = True
            self._play_file(path, title)

    def next_track(self, *args):
        if self.playlist:
            self.play_track(self.track_idx + 1)
        else:
            self.show_info("Музыка", "Папка music/ пуста или не найдена.")

    def start_new_game(self, *args):
        p = self.config_data["player"].copy()
        p["max_hp"] = p.get("max_hp", p["hp"])
        p["stats"] = self.config_data["player"]["stats"].copy()
        p["inventory"] = list(self.config_data["player"]["inventory"])
        p["flags"] = []
        p["rep"] = p.get("reputation", 0)
        self.player = p
        self.current_scene_id = self.config_data["start_scene"]
        self.feedback_lines = []
        if self.special_playing and self.playlist:
            self.play_track(0)
        self.refresh_ui()

    def ask_load_save(self):
        box = BoxLayout(orientation="vertical", padding=dp(10), spacing=dp(10))
        box.add_widget(Label(text="Найдено сохранение. Загрузить?"))
        btns = BoxLayout(size_hint_y=None, height=dp(44), spacing=dp(8))
        popup = Popup(title="Сохранение", content=box, size_hint=(0.85, 0.35))

        b_yes = Button(text="Загрузить", background_color=(0.2, 0.6, 0.3, 1))
        b_no = Button(text="Новая игра", background_color=(0.5, 0.3, 0.3, 1))

        def do_load(_):
            popup.dismiss()
            with open(SAVE_PATH, "r", encoding="utf-8") as f:
                data = json.load(f)
            self.player = data["player"]
            self.player.setdefault("max_hp", 100)
            self.current_scene_id = data["current_scene"]
            self.feedback_lines = ["[color=66ff66]Сохранение загружено![/color]"]
            self.refresh_ui()

        b_yes.bind(on_release=do_load)
        b_no.bind(on_release=lambda _: popup.dismiss())
        btns.add_widget(b_yes)
        btns.add_widget(b_no)
        box.add_widget(btns)
        popup.open()

    def save_game(self, *args):
        with open(SAVE_PATH, "w", encoding="utf-8") as f:
            json.dump(
                {"player": self.player, "current_scene": self.current_scene_id},
                f,
                ensure_ascii=False,
                indent=2,
            )
        self.show_info("Сохранение", "Игра успешно сохранена!")

    def render_scene_text(self, scene):
        if "text_parts" in scene:
            text = ""
            for part in scene["text_parts"]:
                if "if_flag" in part:
                    if part["if_flag"] in self.player["flags"]:
                        text += part.get("text", "")
                    else:
                        text += part.get("else_text", "")
                else:
                    text += part.get("text", "")
            return text
        text = scene.get("text", "")
        for v in scene.get("variants", []):
            if "if_flag" in v and v["if_flag"] in self.player["flags"]:
                return v["text"]
            elif "if_flag" not in v:
                return v["text"]
        return text

    def refresh_ui(self):
        p = self.player
        hours = max(0, p["time_left"]) // 60
        mins = max(0, p["time_left"]) % 60
        hp_col = "55ff55" if p["hp"] > 50 else ("ffdd44" if p["hp"] > 25 else "ff5555")
        stats_str = " | ".join(f"{k}: {v}" for k, v in p["stats"].items())

        self.stats_label.text = (
            f"[b][color={hp_col}]{p['hp_name']}: {p['hp']}/{p['max_hp']}[/color][/b]  •  "
            f"{p['money_name']}: {p['money']}  •  Реп: {p['rep']}  •  [b]Время: {hours}ч {mins:02d}м[/b]\n"
            f"[color=88ddff]{stats_str}[/color]"
        )

        self.choices_box.clear_widgets()

        if p["hp"] <= 0:
            self.loc_label.text = "ПРОВАЛ ОПЕРАЦИИ"
            log = "\n".join(self.feedback_lines)
            self.story_label.text = (
                f"{log}\n\n[b][color=ff5555]{p['hp_name']} упали до нуля! Вы не выдержали напряжения и сорвались.[/color][/b]"
            )
            self.play_special_track("lose.mp3", "Финал: Провал >>")
            self.add_restart_button()
            return

        if p["time_left"] <= 0 and self.current_scene_id != self.config_data.get("timeout_scene"):
            t_scene = self.config_data.get("timeout_scene")
            if t_scene and t_scene in self.scenes:
                self.current_scene_id = t_scene
            else:
                self.loc_label.text = "ВРЕМЯ ВЫШЛО"
                self.story_label.text = "[b][color=ff5555]Часы пробили час икс! Гости уже на пороге.[/color][/b]"
                self.play_special_track("lose.mp3", "Финал: Время >>")
                self.add_restart_button()
                return

        scene = self.scenes.get(self.current_scene_id)
        if not scene:
            self.loc_label.text = "ОШИБКА"
            self.story_label.text = f"Сцена '{self.current_scene_id}' не найдена!"
            self.add_restart_button()
            return

        self.loc_label.text = f"ЛОКАЦИЯ: {scene.get('location', '').upper()}"
        body = self.render_scene_text(scene)
        if self.feedback_lines:
            body = "\n".join(self.feedback_lines) + "\n\n" + body
        self.story_label.text = body
        self.scroll.scroll_y = 1.0

        if scene.get("is_ending"):
            bad_endings = {"ending_timeout", "bad", "fail", "ending_vovka"}
            is_bad = scene.get("ending_type") == "bad" or self.current_scene_id in bad_endings
            col = "ff5555" if is_bad else "55ff55"
            title = scene.get("ending_title") or ("ВРЕМЯ ВЫШЛО" if is_bad else "ИТОГ ОПЕРАЦИИ")
            self.story_label.text += f"\n\n[b][color={col}]ФИНАЛ: {title}[/color][/b]"
            if is_bad:
                self.play_special_track("lose.mp3", "Финал: Провал >>")
            else:
                self.play_special_track("win.mp3", "Финал: Lujon >>")
            self.add_restart_button()
            return

        locked_hints = []
        for ch in scene.get("choices", []):
            if "need_flag" in ch and ch["need_flag"] not in p["flags"]:
                continue
            if "no_flag" in ch and ch["no_flag"] in p["flags"]:
                continue
            if "need_rep" in ch and p["rep"] < ch["need_rep"]:
                continue
            if "need_item" in ch and ch["need_item"] not in p["inventory"]:
                locked_hints.append(f"• {ch['text']} (нужно: {ch['need_item']})")
                continue
            if "need_money" in ch and p["money"] < ch["need_money"]:
                locked_hints.append(f"• {ch['text']} (нужно {ch['need_money']} руб.)")
                continue

            hint = ""
            if "stat_check" in ch and "проверка:" not in ch["text"].lower():
                s_name, s_val = ch["stat_check"]
                hint = f" [{s_name} {s_val}]"
            elif "need_item" in ch:
                hint = f" [{ch['need_item']}]"
            elif "need_money" in ch:
                hint = f" [-{ch['need_money']} руб.]"

            btn = Button(
                text=f"{ch['text']}{hint}",
                size_hint_y=None,
                height=dp(48),
                font_size="14sp",
                halign="left",
                valign="middle",
                background_color=(0.18, 0.24, 0.34, 1),
            )
            btn.bind(size=lambda inst, val: setattr(inst, "text_size", (val[0] - dp(16), None)))
            btn.bind(on_release=lambda _, choice=ch: self.make_choice(choice))
            self.choices_box.add_widget(btn)

        if locked_hints:
            self.story_label.text += "\n\n[color=888888]Недоступно сейчас:\n" + "\n".join(locked_hints) + "[/color]"

    def add_restart_button(self):
        btn = Button(
            text="Начать операцию заново",
            size_hint_y=None,
            height=dp(50),
            font_size="15sp",
            background_color=(0.25, 0.55, 0.30, 1),
        )
        btn.bind(on_release=self.start_new_game)
        self.choices_box.add_widget(btn)

    def apply_rewards(self, chosen):
        p = self.player
        if "reply" in chosen:
            self.feedback_lines.append(f"[color=ee99ff]> {chosen['reply']}[/color]")

        hp_diff = chosen.get("hp_change", 0)
        if hp_diff != 0:
            p["hp"] += hp_diff
            clamp_hp(p)
            col = "55ff55" if hp_diff > 0 else "ff5555"
            self.feedback_lines.append(f"[color={col}][{hp_diff:+d}] Нервы[/color]")

        m_diff = chosen.get("money_change", 0)
        if m_diff != 0:
            p["money"] += m_diff
            col = "55ff55" if m_diff > 0 else "ffdd44"
            self.feedback_lines.append(f"[color={col}][{m_diff:+d}] {p['money_name']}[/color]")

        r_diff = chosen.get("rep_change", 0)
        if r_diff != 0:
            p["rep"] += r_diff
            col = "55ff55" if r_diff > 0 else "ff5555"
            self.feedback_lines.append(f"[color={col}][{r_diff:+d}] Репутация[/color]")

        if "give_item" in chosen:
            p["inventory"].append(chosen["give_item"])
            self.feedback_lines.append(f"[color=55ff55][+] Получено: {chosen['give_item']}[/color]")

        if "remove_item" in chosen and chosen["remove_item"] in p["inventory"]:
            p["inventory"].remove(chosen["remove_item"])
            self.feedback_lines.append(f"[color=ffdd44][-] Использовано: {chosen['remove_item']}[/color]")

        if "set_flag" in chosen and chosen["set_flag"] not in p["flags"]:
            p["flags"].append(chosen["set_flag"])

        if "stat_up" in chosen:
            st, val = chosen["stat_up"]
            for k in p["stats"]:
                if k.lower() == st.lower():
                    p["stats"][k] += val
                    break
            self.feedback_lines.append(f"[color=66eeff][НАВЫК] {st} +{val}![/color]")

    def make_choice(self, chosen):
        p = self.player
        self.feedback_lines = []
        p["time_left"] -= chosen.get("time_cost", 5)

        if "stat_check" in chosen:
            s_name, s_req = chosen["stat_check"]
            p_val = get_stat(p, s_name)
            use_dice = chosen.get("dice_roll", False)
            dice = random.randint(1, 4) if use_dice else 0
            total = p_val + dice

            if use_dice:
                self.feedback_lines.append(
                    f"[color=66eeff][КУБИК] {s_name} ({p_val}) + Бросок ({dice}) = {total} против {s_req}[/color]"
                )
            else:
                self.feedback_lines.append(
                    f"[color=66eeff][ПРОВЕРКА] {s_name} ({p_val}) против {s_req}[/color]"
                )

            if total >= s_req:
                self.feedback_lines.append("[b][color=55ff55][УСПЕХ] Проверка пройдена![/color][/b]")
                self.apply_rewards(chosen)
                nxt = chosen["next"]
            else:
                self.feedback_lines.append("[b][color=ff5555][ПРОВАЛ] Не хватило мастерства![/color][/b]")
                if "fail_reply" in chosen:
                    self.feedback_lines.append(f"[color=ee99ff]> {chosen['fail_reply']}[/color]")
                if "fail_hp_change" in chosen:
                    f_hp = chosen["fail_hp_change"]
                    p["hp"] += f_hp
                    clamp_hp(p)
                    col = "55ff55" if f_hp > 0 else "ff5555"
                    self.feedback_lines.append(f"[color={col}][{f_hp:+d}] Нервы[/color]")
                nxt = chosen.get("fail_next", chosen["next"])
        else:
            self.apply_rewards(chosen)
            nxt = chosen["next"]

        if chosen.get("trigger_random") and self.random_events and random.random() < 0.35:
            ev = random.choice(self.random_events)
            self.feedback_lines.append(f"[b][color=ffdd44][СОБЫТИЕ] {ev['text']}[/color][/b]")
            p["hp"] += ev.get("hp_change", 0)
            clamp_hp(p)
            p["money"] += ev.get("money_change", 0)
            p["time_left"] -= ev.get("time_cost", 0)

        self.current_scene_id = nxt
        self.refresh_ui()

    def make_wrapped_button(self, text, bg_color=None, min_h=46):
        kw = {"text": text, "size_hint_y": None, "height": dp(min_h), "font_size": "14sp"}
        if bg_color is not None:
            kw["background_color"] = bg_color
        btn = Button(**kw)
        btn.halign = "center"
        btn.valign = "middle"
        btn.padding = (dp(8), dp(8))
        btn.bind(
            width=lambda inst, w: setattr(inst, "text_size", (max(10, w - dp(16)), None)),
            texture_size=lambda inst, ts: setattr(inst, "height", max(dp(min_h), ts[1] + dp(16))),
        )
        return btn

    def open_inventory_popup(self, *args):
        p = self.player
        item_actions = self.config_data.get("item_actions", {})
        box = BoxLayout(orientation="vertical", padding=dp(10), spacing=dp(8))
        popup = Popup(title="Вещи и смартфон", content=box, size_hint=(0.92, 0.78))

        scroll = ScrollView()
        lst = BoxLayout(orientation="vertical", size_hint_y=None, spacing=dp(6))
        lst.bind(minimum_height=lst.setter("height"))

        if not p["inventory"]:
            lst.add_widget(Label(text="Рюкзак пуст.", size_hint_y=None, height=dp(40)))
        else:
            for item in list(p["inventory"]):
                act = item_actions.get(item)
                label_txt = f"{item} [Применить]" if act else item
                btn = self.make_wrapped_button(label_txt)

                def use_item(_, it=item, action=act):
                    popup.dismiss()
                    if not action:
                        self.show_info(it, f"Обычный предмет: «{it}». Пригодится в нужной сцене.")
                        return
                    msg = action["text"]
                    if "hp_change" in action:
                        p["hp"] += action["hp_change"]
                        clamp_hp(p)
                        msg += f"\n\nНервы: {action['hp_change']:+d}"
                    if "stat_up" in action:
                        st, val = action["stat_up"]
                        for k in p["stats"]:
                            if k.lower() == st.lower():
                                p["stats"][k] += val
                        msg += f"\n\nНавык {st} +{val}"
                    if action.get("consume") and it in p["inventory"]:
                        p["inventory"].remove(it)
                    self.refresh_ui()
                    self.show_info(it, msg)

                btn.bind(on_release=use_item)
                lst.add_widget(btn)

        if "смартфон" in p["inventory"]:
            for prod in ["валерьянка", "соус терияки"]:
                b_ord = self.make_wrapped_button(
                    f"Заказать: {prod} (300 руб., 10 мин.)",
                    bg_color=(0.2, 0.45, 0.6, 1),
                )

                def order_prod(_, pr=prod):
                    popup.dismiss()
                    if p["money"] < 300:
                        self.show_info("Доставка", "Недостаточно денег (нужно 300 руб.).")
                        return
                    p["money"] -= 300
                    p["time_left"] -= 10
                    p["inventory"].append(pr)
                    self.refresh_ui()
                    if p["time_left"] > 0:
                        self.show_info("Доставка", f"Курьер привёз: {pr} (-300 руб., -10 мин.)!")

                b_ord.bind(on_release=order_prod)
                lst.add_widget(b_ord)

        scroll.add_widget(lst)
        box.add_widget(scroll)

        btn_close = Button(text="Закрыть", size_hint_y=None, height=dp(44))
        btn_close.bind(on_release=lambda _: popup.dismiss())
        box.add_widget(btn_close)
        popup.open()

    def open_craft_popup(self, *args):
        p = self.player
        recipes = self.config_data.get("crafting", [])
        box = BoxLayout(orientation="vertical", padding=dp(10), spacing=dp(8))
        popup = Popup(title="Верстак и крафт", content=box, size_hint=(0.92, 0.78))

        scroll = ScrollView()
        lst = BoxLayout(orientation="vertical", size_hint_y=None, spacing=dp(6))
        lst.bind(minimum_height=lst.setter("height"))

        for rec in recipes:
            can_craft = rec["item_1"] in p["inventory"] and rec["item_2"] in p["inventory"]
            txt = f"{rec['item_1']} + {rec['item_2']} -> {rec['result']}"
            btn = self.make_wrapped_button(
                txt if can_craft else f"[Нет деталей] {txt}",
                bg_color=(0.2, 0.55, 0.3, 1) if can_craft else (0.25, 0.25, 0.25, 1),
                min_h=50,
            )
            if can_craft:
                def do_craft(_, r=rec):
                    popup.dismiss()
                    p["inventory"].remove(r["item_1"])
                    p["inventory"].remove(r["item_2"])
                    p["inventory"].append(r["result"])
                    if "hp_change" in r:
                        p["hp"] += r["hp_change"]
                        clamp_hp(p)
                    self.refresh_ui()
                    self.show_info(f"Создано: {r['result']}", r.get("message", "Готово!"))

                btn.bind(on_release=do_craft)
            lst.add_widget(btn)

        scroll.add_widget(lst)
        box.add_widget(scroll)

        btn_close = Button(text="Закрыть", size_hint_y=None, height=dp(44))
        btn_close.bind(on_release=lambda _: popup.dismiss())
        box.add_widget(btn_close)
        popup.open()

    def show_info(self, title, text):
        box = BoxLayout(orientation="vertical", padding=dp(10), spacing=dp(10))
        lbl = Label(text=text, halign="center", valign="middle")
        lbl.bind(size=lambda inst, val: setattr(inst, "text_size", (val[0] - dp(10), None)))
        box.add_widget(lbl)
        btn = Button(text="ОК", size_hint_y=None, height=dp(42))
        popup = Popup(title=title, content=box, size_hint=(0.85, 0.45))
        btn.bind(on_release=lambda _: popup.dismiss())
        box.add_widget(btn)
        popup.open()


if __name__ == "__main__":
    DinnerQuestApp().run()
