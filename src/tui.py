from textual.app import App, ComposeResult
from textual.widgets import Header, Footer, Static, Button, DirectoryTree, Input, Label, TabbedContent, TabPane, ProgressBar, Select
from textual.containers import Container, Horizontal, Vertical, Grid
from textual.binding import Binding
from textual.message import Message
from textual import on, work
from textual.reactive import reactive
from pathlib import Path
import sys
import os
import asyncio

from textual.screen import ModalScreen

# Ensure correct path import - now everything is in src/
current_dir = os.path.dirname(os.path.abspath(__file__))
if current_dir not in sys.path:
    sys.path.insert(0, current_dir)

try:
    import app_config
    import i18n
    import split_srt
    import merge_srt
    import translate_app
    import smart_batch_translator
    import cli
except ImportError:
    # If running as module from root, try relative imports or adjust path
    # But usually we run as script.
    sys.path.append(os.path.join(os.getcwd(), "src"))
    import app_config
    import i18n
    import split_srt
    import merge_srt
    import translate_app
    import smart_batch_translator
    import cli

class FilePickerScreen(ModalScreen[str]):
    """A simple file picker modal."""
    CSS = """
    FilePickerScreen {
        align: center middle;
    }
    #dialog {
        grid-size: 2;
        grid-gutter: 1 2;
        grid-rows: 1fr 3;
        padding: 0 1;
        width: 60;
        height: 11;
        border: thick $background 80%;
        background: $surface;
    }
    """

    def compose(self) -> ComposeResult:
        yield Container(
            Label(i18n.t("file_picker_title")),
            DirectoryTree("./", id="tree_view"),
            Horizontal(
                Button(i18n.t("cancel_button", default="Cancel"), id="btn_cancel"),
                classes="dialog-buttons"
            ),
            id="dialog"
        )

    @on(DirectoryTree.FileSelected)
    def on_file_selected(self, event: DirectoryTree.FileSelected):
        self.dismiss(str(event.path))

    @on(Button.Pressed, "#btn_cancel")
    def on_cancel(self):
        self.dismiss(None)

class SubtitleTranslatorApp(App):
    CSS_PATH = "tui.tcss"
    BINDINGS = [
        ("d", "toggle_dark", "Toggle dark mode"),
        ("q", "quit", "Quit"),
    ]

    # Reactive variables for state
    current_file: reactive[str | None] = reactive(None)
    config_data: reactive[dict] = reactive({})
    
    def on_mount(self) -> None:
        self.title = i18n.t("app_title", default="Subtitle Translator Toolkit")
        # Load config after mounting to ensure UI is ready for updates
        cfg = app_config.load_config()
        self.config_data = cfg
        
        # Store the initial UI language to detect changes
        self._last_ui_lang = cfg.get('language', 'en')
        
        # Explicitly update labels with the loaded config
        self.update_quick_labels(cfg)
        
        # Show debug status in UI
        try:
            status = self.query_one("#quick_status", Static)
            if not cfg:
                status.update(f"[red]{i18n.t('config_empty_msg', path=app_config._config_path())}[/]")
            else:
                status.update(f"[green]{i18n.t('config_loaded_msg', count=len(cfg))}[/]")
        except Exception:
            pass

    def watch_config_data(self, new_config: dict) -> None:
        """Update UI when config data changes."""
        self.update_quick_labels(new_config)
        
        # Update Config Tab inputs if they exist
        try:
            # Check if widgets exist before trying to update
            if self.query("#cfg_base_url"):
                self.query_one("#cfg_base_url", Input).value = new_config.get('base_url', '')
                self.query_one("#cfg_api_key", Input).value = new_config.get('api_key', '')
                self.query_one("#cfg_model", Input).value = new_config.get('model', '')
                self.query_one("#cfg_target_lang", Input).value = new_config.get('target_language', '')
                
                provider = new_config.get('provider')
                if provider:
                    self.query_one("#cfg_provider", Select).value = provider
                
                ui_lang = new_config.get('language')
                if ui_lang:
                    self.query_one("#cfg_ui_lang", Select).value = ui_lang
                    
                # If language changed, update the UI language
                if ui_lang and hasattr(self, '_last_ui_lang') and self._last_ui_lang != ui_lang:
                    self.update_ui_language()
                self._last_ui_lang = ui_lang
        except Exception:
            pass

    def update_quick_labels(self, config: dict = None):
        try:
            # Use passed config or fall back to current state
            cfg = config if config is not None else self.config_data
            
            provider = cfg.get('provider') or i18n.t('not_set')
            model = cfg.get('model') or i18n.t('not_set')
            target = cfg.get('target_language') or i18n.t('not_set')
            ui_lang = cfg.get('language') or "en"

            if self.query("#lbl_provider"):
                self.query_one("#lbl_provider", Label).update(f"{provider}")
                self.query_one("#lbl_model", Label).update(f"{model}")
                self.query_one("#lbl_target", Label).update(f"{target}")
                self.query_one("#lbl_ui_lang", Label).update(f"{ui_lang}")
                
            # Update the setting labels too to reflect the current language
            if self.query("#provider_label"):
                self.query_one("#provider_label", Label).update(i18n.t("provider_label"))
            if self.query("#model_label"):
                self.query_one("#model_label", Label).update(i18n.t("model_label"))
            if self.query("#target_lang_label"):
                self.query_one("#target_lang_label", Label).update(i18n.t("target_lang_label"))
            if self.query("#ui_lang_label"):
                self.query_one("#ui_lang_label", Label).update(i18n.t("ui_lang_label"))
        except Exception:
            pass

    def update_ui_language(self):
        """Update UI elements with the current language translations."""
        try:
            # Update Quick Translate tab content
            if self.query("#quick_workflow_title"):
                self.query_one("#quick_workflow_title", Label).update(i18n.t("quick_workflow_title"))
            if self.query("#quick_file_input"):
                self.query_one("#quick_file_input", Input).placeholder = i18n.t("select_srt_placeholder")
            if self.query("#btn_browse_quick"):
                self.query_one("#btn_browse_quick", Button).label = i18n.t("browse_button")
            if self.query("#settings_check_title"):
                self.query_one("#settings_check_title", Label).update(i18n.t("settings_check_title"))
            if self.query("#lbl_quick_provider_key"):
                self.query_one("#lbl_quick_provider_key", Label).update(i18n.t("provider_label"))
            if self.query("#lbl_quick_model_key"):
                self.query_one("#lbl_quick_model_key", Label).update(i18n.t("model_label"))
            if self.query("#lbl_quick_target_key"):
                self.query_one("#lbl_quick_target_key", Label).update(i18n.t("target_lang_label"))
            if self.query("#lbl_quick_lang_key"):
                self.query_one("#lbl_quick_lang_key", Label).update(i18n.t("ui_lang_label"))
            if self.query("#btn_goto_config"):
                self.query_one("#btn_goto_config", Button).label = i18n.t("edit_config_button")
            if self.query("#btn_quick_start"):
                self.query_one("#btn_quick_start", Button).label = i18n.t("start_translate_button")
            
            # Update Tools tab content
            if self.query("#manual_tools_title"):
                self.query_one("#manual_tools_title", Label).update(i18n.t("manual_tools_title"))
            if self.query("#btn_tool_split"):
                self.query_one("#btn_tool_split", Button).label = i18n.t("split_srt_button")
            if self.query("#btn_tool_merge"):
                self.query_one("#btn_tool_merge", Button).label = i18n.t("merge_srt_button")
            if self.query("#btn_tool_trans_one"):
                self.query_one("#btn_tool_trans_one", Button).label = i18n.t("translate_single_button")
            if self.query("#btn_tool_batch"):
                self.query_one("#btn_tool_batch", Button).label = i18n.t("batch_translate_button")
            if self.query("#tool_output_area"):
                self.query_one("#tool_output_area", Static).update(i18n.t("select_tool_message"))
            
            # Update Configuration tab content
            if self.query("#app_config_title"):
                self.query_one("#app_config_title", Label).update(i18n.t("app_config_title"))
            if self.query("#cfg_lbl_provider"):
                self.query_one("#cfg_lbl_provider", Label).update(i18n.t("provider_label"))
            if self.query("#cfg_lbl_base_url"):
                self.query_one("#cfg_lbl_base_url", Label).update(i18n.t("base_url_label"))
            if self.query("#cfg_lbl_api_key"):
                self.query_one("#cfg_lbl_api_key", Label).update(i18n.t("api_key_label"))
            if self.query("#cfg_lbl_model"):
                self.query_one("#cfg_lbl_model", Label).update(i18n.t("model_label"))
            if self.query("#cfg_lbl_target"):
                self.query_one("#cfg_lbl_target", Label).update(i18n.t("target_lang_label"))
            if self.query("#cfg_lbl_ui_lang"):
                self.query_one("#cfg_lbl_ui_lang", Label).update(i18n.t("ui_lang_label"))
            if self.query("#cfg_target_lang"):
                self.query_one("#cfg_target_lang", Input).placeholder = i18n.t("target_lang_placeholder")
            if self.query("#btn_save_config"):
                self.query_one("#btn_save_config", Button).label = i18n.t("save_config_button")
            if self.query("#btn_test_config"):
                self.query_one("#btn_test_config", Button).label = i18n.t("test_connection_button")
            
            # Update any status messages that might have been in previous language
            if hasattr(self, 'config_data'):
                self.update_quick_labels(self.config_data)
                
            # Request a full refresh of the UI to make sure all changes are visible
            self.refresh()
                
        except Exception as e:
            # If there's an issue updating the UI, log it but don't crash
            pass

    def compose(self) -> ComposeResult:
        yield Header()
        
        with TabbedContent(initial="quick_tab"):
            with TabPane(i18n.t("quick_translate_tab"), id="quick_tab"):
                yield Container(
                    Label(i18n.t("quick_workflow_title"), classes="section-title"),
                    Horizontal(
                        Input(placeholder=i18n.t("select_srt_placeholder"), id="quick_file_input", classes="file-input"),
                        Button(i18n.t("browse_button"), id="btn_browse_quick", variant="primary"),
                        classes="input-row"
                    ),
                    Horizontal(
                        Vertical(
                            Label(i18n.t("settings_check_title"), classes="subsection-title"),
                            Grid(
                                Label(i18n.t("provider_label"), classes="key-label", id="lbl_quick_provider_key"), Label(f"{self.config_data.get('provider', i18n.t('not_set'))}", id="lbl_provider", classes="value-label"),
                                Label(i18n.t("model_label"), classes="key-label", id="lbl_quick_model_key"), Label(f"{self.config_data.get('model', i18n.t('not_set'))}", id="lbl_model", classes="value-label"),
                                Label(i18n.t("target_lang_label"), classes="key-label", id="lbl_quick_target_key"), Label(f"{self.config_data.get('target_language', i18n.t('not_set'))}", id="lbl_target", classes="value-label"),
                                Label(i18n.t("ui_lang_label"), classes="key-label", id="lbl_quick_lang_key"), Label(f"{self.config_data.get('language', 'en')}", id="lbl_ui_lang", classes="value-label"),
                                classes="settings-grid"
                            ),
                            Button(i18n.t("edit_config_button"), id="btn_goto_config", variant="default", classes="small-btn"),
                            classes="info-panel"
                        ),
                        Vertical(
                            Button(i18n.t("start_translate_button"), id="btn_quick_start", variant="success", classes="action-btn-large"),
                            Static("", id="quick_status", classes="status-msg"),
                            ProgressBar(total=100, show_eta=True, id="quick_progress", classes="hidden"),
                            classes="action-panel"
                        ),
                        classes="panels-row"
                    ),
                    classes="tab-container"
                )

            with TabPane(i18n.t("tools_tab"), id="tools_tab"):
                yield Container(
                    Label(i18n.t("manual_tools_title"), classes="section-title"),
                    Grid(
                        Button(i18n.t("split_srt_button"), id="btn_tool_split"),
                        Button(i18n.t("merge_srt_button"), id="btn_tool_merge"),
                        Button(i18n.t("translate_single_button"), id="btn_tool_trans_one"),
                        Button(i18n.t("batch_translate_button"), id="btn_tool_batch"),
                        classes="tools-grid"
                    ),
                    Static(i18n.t("select_tool_message"), id="tool_output_area", classes="tool-output"),
                    classes="tab-container"
                )

            with TabPane(i18n.t("configuration_tab"), id="config_tab"):
                yield Container(
                    Label(i18n.t("app_config_title"), classes="section-title", id="app_config_title"),
                    Label(i18n.t("provider_label"), id="cfg_lbl_provider"),
                    Select.from_values(["openai-compatible", "gemini"], id="cfg_provider"), # Removed value=... for now as it might cause issues if invalid
                    Label(i18n.t("base_url_label"), id="cfg_lbl_base_url"),
                    Input(placeholder="http://localhost:8317/v1", id="cfg_base_url", value=self.config_data.get('base_url', '')),
                    Label(i18n.t("api_key_label"), id="cfg_lbl_api_key"),
                    Input(placeholder="sk-...", password=True, id="cfg_api_key", value=self.config_data.get('api_key', '')),
                    Label(i18n.t("model_label"), id="cfg_lbl_model"),
                    Input(placeholder="e.g. qwen2.5-7b-instruct", id="cfg_model", value=self.config_data.get('model', '')),
                    Label(i18n.t("target_lang_label"), id="cfg_lbl_target"),
                    Input(placeholder=i18n.t("target_lang_placeholder"), id="cfg_target_lang", value=self.config_data.get('target_language', '')),
                    Label(i18n.t("ui_lang_label"), id="cfg_lbl_ui_lang"),
                    Select.from_values(["en", "vi"], id="cfg_ui_lang"),
                    Horizontal(
                        Button(i18n.t("save_config_button"), id="btn_save_config", variant="primary"),
                        Button(i18n.t("test_connection_button"), id="btn_test_config", variant="warning"),
                        classes="config-actions"
                    ),
                    Static("", id="config_status_msg"),
                    classes="tab-container scrollable"
                )

        yield Footer()

    # --- Actions & Event Handlers ---

    @on(Button.Pressed, "#btn_browse_quick")
    def action_browse_file(self):
        self.push_screen(FilePickerScreen(), self.set_quick_file)

    def set_quick_file(self, path: str | None):
        if path:
            self.query_one("#quick_file_input", Input).value = str(path)
            self.current_file = str(path)

    @on(Button.Pressed, "#btn_goto_config")
    def go_to_config(self):
        self.query_one(TabbedContent).active = "config_tab"

    @on(Button.Pressed, "#btn_save_config")
    def save_configuration(self):
        # Handle Select widget value safely
        provider_select = self.query_one("#cfg_provider", Select)
        provider = provider_select.value if provider_select.value != Select.BLANK else None
        
        base_url = self.query_one("#cfg_base_url", Input).value
        api_key = self.query_one("#cfg_api_key", Input).value
        model = self.query_one("#cfg_model", Input).value
        target = self.query_one("#cfg_target_lang", Input).value
        
        ui_lang_select = self.query_one("#cfg_ui_lang", Select)
        ui_lang = ui_lang_select.value if ui_lang_select.value != Select.BLANK else None

        # Update app_config
        app_config.update_config(
            provider=provider,
            base_url=base_url,
            api_key=api_key,
            model=model,
            target_language=target,
            language=ui_lang
        )
        # Reload config and update UI
        self.config_data = app_config.load_config()
        
        # Check if UI language changed and update UI accordingly
        if ui_lang and self._last_ui_lang != ui_lang:
            self._last_ui_lang = ui_lang
            self.update_ui_language()
            # Show a message to the user that they need to restart the app for full language change
            self.query_one("#config_status_msg", Static).update(f"[green]{i18n.t('config_saved')}[/]\n[i]{i18n.t('restart_app_for_lang')}[/]")
        else:
            # Still update quick labels if language didn't change
            self.update_quick_labels()
            self.query_one("#config_status_msg", Static).update(i18n.t("config_saved"))

    @on(Button.Pressed, "#btn_test_config")
    def test_configuration(self):
        self.query_one("#config_status_msg", Static).update(f"[yellow]{i18n.t('doctor_checking')}[/]")
        self.run_doctor_check()

    @work(exclusive=True, thread=True)
    def run_doctor_check(self):
        # Reuse logic from cli._cmd_doctor but adapted for simple boolean check
        # For simplicity, let's check basic connectivity to the base_url
        try:
            cfg = app_config.load_config()
            provider = cfg.get("provider")
            
            if provider == "openai-compatible":
                base_url = cfg.get("base_url")
                api_key = cfg.get("api_key")
                
                if not base_url:
                    self.call_from_thread(self.on_doctor_result, False, i18n.t('missing_base_url'))
                    return

                import urllib.request
                import json
                
                # Try models endpoint
                url = base_url.rstrip("/") + "/models"
                req = urllib.request.Request(url, method="GET")
                if api_key:
                    req.add_header("Authorization", f"Bearer {api_key}")
                
                try:
                    with urllib.request.urlopen(req, timeout=5) as resp:
                        if resp.status == 200:
                            data = json.loads(resp.read().decode("utf-8"))
                            count = len(data.get("data", []))
                            self.call_from_thread(self.on_doctor_result, True, i18n.t('models_found', count=count))
                            return
                except Exception as e:
                     self.call_from_thread(self.on_doctor_result, False, f"{i18n.t('connection_failed')}: {e}")
                     return
            else:
                 self.call_from_thread(self.on_doctor_result, True, i18n.t('provider_gemini_selected'))

        except Exception as e:
            self.call_from_thread(self.on_doctor_result, False, f"{i18n.t('error_label')}: {e}")

    def on_doctor_result(self, success: bool, msg: str):
        color = "green" if success else "red"
        # Use the message from i18n if it matches known messages
        if i18n.t('doctor_ok') in msg or "OK!" in msg:  # Keep "OK!" for backward compatibility with English messages
            # Extract model count if present
            import re
            match = re.search(r"(\d+) models", msg)
            if match:
                count = match.group(1)
                msg = f"{i18n.t('doctor_ok')}! {i18n.t('doctor_models_title')}: {count}"
            else:
                msg = i18n.t('doctor_ok')
        elif i18n.t('connection_failed') in msg or "Connection Failed" in msg:  # Keep for backward compatibility
            # Extract error details
            if ":" in msg:
                error = msg.split(":", 1)[1].strip()
                msg = f"{i18n.t('doctor_fail')}: {error}"
            else:
                msg = f"{i18n.t('doctor_fail')}: {msg}"
        elif i18n.t('provider_gemini_selected') in msg or "Provider Gemini selected" in msg:  # Keep for backward compatibility
            msg = f"{i18n.t('provider')}: Gemini {i18n.t('doctor_ok')}"
        else:
            # If msg contains translated content, keep it as is
            pass
            
        self.query_one("#config_status_msg", Static).update(f"[{color}]{msg}[/]")

    @on(Button.Pressed, "#btn_quick_start")
    async def start_quick_translation(self):
        file_path = self.query_one("#quick_file_input", Input).value
        if not file_path or not os.path.exists(file_path):
            self.query_one("#quick_status", Static).update(f"[red]{i18n.t('split_file_not_found', path=file_path)}[/]")
            return

        self.query_one("#quick_status", Static).update(f"[yellow]{i18n.t('starting_translation_workflow')}[/]")
        self.query_one("#quick_progress", ProgressBar).classes = "" # Show progress
        
        # We need to run the blocking translation logic in a worker
        self.run_quick_worker(file_path)

    @work(exclusive=True, thread=True)
    def run_quick_worker(self, file_path: str):
        # This wrapper calls the logic from cli._quick_translate but adapted for TUI callbacks
        # Since _quick_translate prints to stdout, we'd ideally capture that or refactor logic.
        # For this prototype, we will call the core logic steps manually or refactor `cli.py` to expose a generator/callback.
        
        try:
            # We might need to redirect stdout/stderr to a widget
            exit_code = cli._quick_translate(
                selected_path=file_path,
                lines_per_chunk=2000,
                keep_temp=True # Resume support
            )
            
            if exit_code == 0:
                output_path = cli._default_output_path(file_path)
                self.call_from_thread(self.on_quick_done, True, i18n.t('done_output', path=output_path))
            else:
                self.call_from_thread(self.on_quick_done, False, i18n.t('chunk_failed', name=file_path))
        except Exception as e:
             self.call_from_thread(self.on_quick_done, False, f"{i18n.t('doctor_fail')}: {e}")

    def on_quick_done(self, success: bool, msg: str):
        color = "green" if success else "red"
        # If the message contains standard phrases, translate them
        # Note: We check for English phrases for backward compatibility or direct CLI output
        if "Done! Saved to" in msg:
            # Extract the file path
            if "Saved to" in msg:
                path = msg.split("Saved to", 1)[1].strip()
                msg = i18n.t('done_output', path=path)
        elif "Translation failed" in msg:
            msg = i18n.t('chunk_failed', name="")
            
        self.query_one("#quick_status", Static).update(f"[{color}]{msg}[/]")
        self.query_one("#quick_progress", ProgressBar).classes = "hidden" # Hide progress

from textual.screen import Screen, ModalScreen

if __name__ == "__main__":
    app = SubtitleTranslatorApp()
    app.run()
