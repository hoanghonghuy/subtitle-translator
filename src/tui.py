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
# When running python src/tui.py, sys.path[0] is d:\...\src
# We don't need to append anything if we run from root as python src/tui.py?
# Wait, if we run `python src/tui.py`, sys.path[0] is `src/`.
# `app_config` is in `src/`. So `import app_config` should work if we are in `src/`.
# BUT if we are in root, and run `python src/tui.py`, the CWD is root.
# Python adds the script directory to sys.path. So `src/` is in sys.path.
# `app_config.py` is in `src/`. So `import app_config` should work.

# However, some files inside src might import other files assuming they are in root or sibling?
# Let's check other files. `cli.py` imports `app_config`. `src/cli.py` -> `import app_config` (sibling).
# This should be fine.

# The error `ModuleNotFoundError: No module named 'app_config'` suggests `src` is NOT in sys.path correctly
# or some other issue. Let's explicitly ensure `src` is in sys.path.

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
            Label("Select a file:"),
            DirectoryTree("./", id="tree_view"),
            Horizontal(
                Button("Cancel", id="btn_cancel"),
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
        self.title = "Subtitle Translator Toolkit"
        # Load config after mounting to ensure UI is ready for updates
        cfg = app_config.load_config()
        self.config_data = cfg
        
        # Explicitly update labels with the loaded config
        self.update_quick_labels(cfg)
        
        # Show debug status in UI
        try:
            status = self.query_one("#quick_status", Static)
            if not cfg:
                status.update(f"[red]Config empty! Checked: {app_config._config_path()}[/]")
            else:
                status.update(f"[green]Config loaded ({len(cfg)} keys)[/]")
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
        except Exception:
            pass

    def update_quick_labels(self, config: dict = None):
        try:
            # Use passed config or fall back to current state
            cfg = config if config is not None else self.config_data
            
            provider = cfg.get('provider') or "Not set"
            model = cfg.get('model') or "Not set"
            target = cfg.get('target_language') or "Not set"

            if self.query("#lbl_provider"):
                self.query_one("#lbl_provider", Label).update(f"Provider: {provider}")
                self.query_one("#lbl_model", Label).update(f"Model: {model}")
                self.query_one("#lbl_target", Label).update(f"Target Lang: {target}")
        except Exception:
            pass

    def compose(self) -> ComposeResult:
        yield Header()
        
        with TabbedContent(initial="quick_tab"):
            with TabPane("Quick Translate", id="quick_tab"):
                yield Container(
                    Label("Quick One-Click Translation Workflow", classes="section-title"),
                    Horizontal(
                        Input(placeholder="Select .srt file or enter path...", id="quick_file_input", classes="file-input"),
                        Button("Browse", id="btn_browse_quick", variant="primary"),
                        classes="input-row"
                    ),
                    Horizontal(
                        Vertical(
                            Label("Settings Check:", classes="subsection-title"),
                            Label(f"Provider: {self.config_data.get('provider', 'Not set')}", id="lbl_provider"),
                            Label(f"Model: {self.config_data.get('model', 'Not set')}", id="lbl_model"),
                            Label(f"Target Lang: {self.config_data.get('target_language', 'Not set')}", id="lbl_target"),
                            Button("Edit Config", id="btn_goto_config", variant="default", classes="small-btn"),
                            classes="info-panel"
                        ),
                        Vertical(
                            Button("START TRANSLATE", id="btn_quick_start", variant="success", classes="action-btn-large"),
                            Static("", id="quick_status", classes="status-msg"),
                            ProgressBar(total=100, show_eta=True, id="quick_progress", classes="hidden"),
                            classes="action-panel"
                        ),
                        classes="panels-row"
                    ),
                    classes="tab-container"
                )

            with TabPane("Tools", id="tools_tab"):
                yield Container(
                    Label("Manual Tools", classes="section-title"),
                    Grid(
                        Button("Split SRT", id="btn_tool_split"),
                        Button("Merge SRT", id="btn_tool_merge"),
                        Button("Translate Single", id="btn_tool_trans_one"),
                        Button("Batch Translate", id="btn_tool_batch"),
                        classes="tools-grid"
                    ),
                    Static("Select a tool to see options...", id="tool_output_area", classes="tool-output"),
                    classes="tab-container"
                )

            with TabPane("Configuration", id="config_tab"):
                yield Container(
                    Label("App Configuration", classes="section-title"),
                    Label("Provider:"),
                    Select.from_values(["openai-compatible", "gemini"], id="cfg_provider"), # Removed value=... for now as it might cause issues if invalid
                    Label("Base URL:"),
                    Input(placeholder="http://localhost:8317/v1", id="cfg_base_url", value=self.config_data.get('base_url', '')),
                    Label("API Key:"),
                    Input(placeholder="sk-...", password=True, id="cfg_api_key", value=self.config_data.get('api_key', '')),
                    Label("Model:"),
                    Input(placeholder="e.g. qwen2.5-7b-instruct", id="cfg_model", value=self.config_data.get('model', '')),
                    Label("Target Language:"),
                    Input(placeholder="Vietnamese", id="cfg_target_lang", value=self.config_data.get('target_language', '')),
                    Horizontal(
                        Button("Save Config", id="btn_save_config", variant="primary"),
                        Button("Test Connection (Doctor)", id="btn_test_config", variant="warning"),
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

        # Update app_config
        app_config.update_config(
            provider=provider,
            base_url=base_url,
            api_key=api_key,
            model=model,
            target_language=target
        )
        self.config_data = app_config.load_config()
        self.update_quick_labels()
        self.query_one("#config_status_msg", Static).update("Configuration saved!")

    @on(Button.Pressed, "#btn_quick_start")
    async def start_quick_translation(self):
        file_path = self.query_one("#quick_file_input", Input).value
        if not file_path or not os.path.exists(file_path):
            self.query_one("#quick_status", Static).update("[red]File not found![/]")
            return

        self.query_one("#quick_status", Static).update("[yellow]Starting translation workflow...[/]")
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
                self.call_from_thread(self.on_quick_done, True, f"Done! Saved to {cli._default_output_path(file_path)}")
            else:
                self.call_from_thread(self.on_quick_done, False, "Translation failed. Check logs.")
        except Exception as e:
             self.call_from_thread(self.on_quick_done, False, f"Error: {e}")

    def on_quick_done(self, success: bool, msg: str):
        color = "green" if success else "red"
        self.query_one("#quick_status", Static).update(f"[{color}]{msg}[/]")
        self.query_one("#quick_progress", ProgressBar).classes = "hidden" # Hide progress

from textual.screen import Screen, ModalScreen

if __name__ == "__main__":
    app = SubtitleTranslatorApp()
    app.run()
