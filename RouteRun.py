import customtkinter as ctk
from netmiko import ConnectHandler
from netmiko.ssh_autodetect import SSHDetect
from netmiko.ssh_dispatcher import CLASS_MAPPER_BASE
from PIL import Image
import csv
import os
import re
import sys
from datetime import datetime
import threading

# ---------------- APP METADATA ----------------
APP_NAME = "RouteRun"
APP_VERSION = "v2.1"
APP_SUBTITLE = "Fast SSH command automation across network devices & jump hosts"

DEVICES_PLACEHOLDER = "Enter device IPs (one per line)"
COMMANDS_PLACEHOLDER = "Enter commands (one per line)"

# ---------------- DEVICE TYPES & VENDOR HELPERS ----------------
POPULAR_DEVICE_TYPES = [
    "autodetect",
    "linux",
    "tejas",
    "cisco_ios",
    "cisco_xe",
    "cisco_xr",
    "cisco_nxos",
    "nokia_sros",
    "nokia_srl",
    "nokia_isam",
    "juniper_junos",
    "arista_eos",
    "huawei",
    "hp_comware",
    "fortinet",
    "paloalto_panos",
    "mikrotik_routeros",
]

_netmiko_drivers = sorted(CLASS_MAPPER_BASE.keys())
ALL_DEVICE_TYPES = POPULAR_DEVICE_TYPES + [
    d for d in _netmiko_drivers if d not in POPULAR_DEVICE_TYPES
]

FRIENDLY_DEVICE_NAMES = {
    "autodetect": "Auto Detect",
    "linux": "Linux",
    "tejas": "Tejas",
    "cisco_ios": "Cisco IOS",
    "cisco_xe": "Cisco IOS-XE",
    "cisco_xr": "Cisco IOS-XR",
    "cisco_nxos": "Cisco NX-OS",
    "cisco_asa": "Cisco ASA",
    "cisco_ftd": "Cisco FTD",
    "cisco_wlc": "Cisco WLC",
    "nokia_sros": "Nokia SR OS",
    "nokia_srl": "Nokia SR Linux",
    "nokia_isam": "Nokia ISAM",
    "alcatel_sros": "Alcatel SR OS",
    "juniper_junos": "Juniper JunOS",
    "arista_eos": "Arista EOS",
    "huawei": "Huawei VRP",
    "hp_comware": "HP Comware",
    "hp_procurve": "HP ProCurve",
    "fortinet": "Fortinet FortiOS",
    "paloalto_panos": "Palo Alto PAN-OS",
    "mikrotik_routeros": "MikroTik RouterOS",
    "dell_os10": "Dell OS10",
    "extreme_exos": "Extreme EXOS",
    "f5_ltm": "F5 BIG-IP LTM",
    "aruba_aoscx": "Aruba AOS-CX",
}


def format_device_type(dt):
    if dt in FRIENDLY_DEVICE_NAMES:
        return f"{FRIENDLY_DEVICE_NAMES[dt]} ({dt})"
    pretty = dt.replace("_", " ").title()
    return f"{pretty} ({dt})"


def get_paging_commands(device_type):
    dt = (device_type or "").lower()
    if dt == "tejas":
        return ["config terminal", "set cli pagination off", "exit"]
    if dt.startswith("cisco_") or dt.startswith("arista_") or dt.startswith("aruba_") or dt.startswith("dell_os") or dt in ("brocade_fastiron", "ruckus_fastiron"):
        return ["terminal length 0"]
    if dt in ("nokia_sros", "alcatel_sros"):
        return ["environment no more"]
    if dt == "nokia_srl":
        return ["environment cli-engine type basic"]
    if dt.startswith("juniper"):
        return ["set cli screen-length 0"]
    if dt.startswith("huawei") or dt in ("hp_comware", "h3c"):
        return ["screen-length 0 temporary"]
    if dt == "hp_procurve":
        return ["no page"]
    if dt == "paloalto_panos":
        return ["set cli pager off"]
    if dt == "fortinet":
        return ["config system console", "set output standard", "end"]
    if dt == "extreme_exos":
        return ["disable clipaging"]
    if dt == "nokia_isam":
        return ["environment inhibit-alarms", "environment print no-more"]
    return []

# ---------------- COLOR PALETTE (LIGHT, DARK) ----------------
BG_COLOR = ("#F1F5F9", "#0B1120")
CARD_BG = ("#FFFFFF", "#131C2E")
SUBTLE_BG = ("#E8F1FC", "#1A2740")
ACCENT_BLUE = ("#1E88E5", "#3B82F6")
ACCENT_HOVER = ("#1565C0", "#2563EB")
TEXT_COLOR = ("#0F172A", "#F1F5F9")
TEXT_MUTED = ("#64748B", "#94A3B8")
BORDER_COLOR = ("#D6E2F0", "#263550")
ENTRY_BG = ("#FFFFFF", "#0F172A")
LOG_BG = ("#F8FAFC", "#090E1A")
BADGE_BG = ("#DBEAFE", "#1E3A5F")
BADGE_TEXT = ("#1D4ED8", "#93C5FD")
BTN_GHOST_BG = ("#E2E8F0", "#1E293B")
BTN_GHOST_HOVER = ("#CBD5E1", "#334155")
DANGER_BG = ("#DC2626", "#EF4444")
DANGER_HOVER = ("#B91C1C", "#DC2626")
DANGER_DISABLED_BG = ("#FEE2E2", "#3B1D22")
DANGER_DISABLED_TEXT = ("#DC2626", "#F87171")
SUCCESS_COLOR = ("#16A34A", "#4ADE80")
WARNING_COLOR = ("#D97706", "#FBBF24")
ERROR_COLOR = ("#DC2626", "#F87171")

# Initial theme
ctk.set_appearance_mode("light")
ctk.set_default_color_theme("blue")


# ---------------- PATH HELPERS ----------------
def resource_path(filename):
    """Return absolute path to a bundled resource (works for script & PyInstaller EXE)."""
    if getattr(sys, "frozen", False) and hasattr(sys, "_MEIPASS"):
        base_dir = sys._MEIPASS
    else:
        base_dir = os.path.dirname(os.path.abspath(__file__))
    return os.path.join(base_dir, filename)


def get_app_dir():
    """Return directory where the script or EXE lives (for output/ folder)."""
    if getattr(sys, "frozen", False):
        return os.path.dirname(sys.executable)
    return os.path.dirname(os.path.abspath(__file__))


def get_output_dir():
    output_dir = os.path.join(get_app_dir(), "output")
    os.makedirs(output_dir, exist_ok=True)
    return output_dir


def sanitize_filename(name):
    return re.sub(r'[<>:"/\\|?*]+', "_", name)


# ---------------- PLACEHOLDER & TEXTBOX HELPERS ----------------
def add_placeholder(textbox, placeholder, on_change=None):
    textbox.insert("1.0", placeholder)
    textbox.configure(text_color=TEXT_MUTED)

    def focus_in(event):
        if textbox.get("1.0", "end").strip() == placeholder:
            textbox.delete("1.0", "end")
            textbox.configure(text_color=TEXT_COLOR)
        if on_change:
            on_change()

    def focus_out(event):
        if textbox.get("1.0", "end").strip() == "":
            textbox.insert("1.0", placeholder)
            textbox.configure(text_color=TEXT_MUTED)
        if on_change:
            on_change()

    textbox.bind("<FocusIn>", focus_in)
    textbox.bind("<FocusOut>", focus_out)
    if on_change:
        textbox.bind("<KeyRelease>", lambda e: on_change())


def get_clean_lines(textbox, placeholder):
    text = textbox.get("1.0", "end").strip()
    if not text or text == placeholder:
        return []
    return [line.strip() for line in text.split("\n") if line.strip()]


def clear_textbox(textbox, placeholder, on_change=None):
    textbox.delete("1.0", "end")
    textbox.insert("1.0", placeholder)
    textbox.configure(text_color=TEXT_MUTED)
    if on_change:
        on_change()


# ---------------- EXECUTION STATE ----------------
current_connection = None
connection_lock = threading.Lock()
stop_requested = False


def run_on_ui(func):
    app.after(0, func)


def set_status(text, color=None):
    def _update():
        if color is not None:
            status_label.configure(text=text, text_color=color)
        else:
            status_label.configure(text=text)
    run_on_ui(_update)


def set_progress(value, counter_text=None):
    def _update():
        progress_bar.set(max(0.0, min(1.0, value)))
        if counter_text is not None:
            counter_label.configure(text=counter_text)
    run_on_ui(_update)


def append_log(message):
    timestamp = datetime.now().strftime("%H:%M:%S")
    line = f"[{timestamp}] {message}\n"

    def _update():
        log_textbox.configure(state="normal")
        log_textbox.insert("end", line)
        log_textbox.see("end")
        log_textbox.configure(state="disabled")

    run_on_ui(_update)


def clear_log():
    log_textbox.configure(state="normal")
    log_textbox.delete("1.0", "end")
    log_textbox.configure(state="disabled")


def set_running_state(running):
    def _update():
        if running:
            btn_run.configure(state="disabled")
            btn_kill.configure(
                state="normal",
                fg_color=DANGER_BG,
                hover_color=DANGER_HOVER,
                text_color="#FFFFFF",
            )
        else:
            btn_run.configure(state="normal")
            btn_kill.configure(
                state="disabled",
                fg_color=DANGER_DISABLED_BG,
                text_color=DANGER_DISABLED_TEXT,
            )
    run_on_ui(_update)


def open_output_folder():
    output_dir = get_output_dir()
    try:
        os.startfile(output_dir)
    except Exception as e:
        show_error_dialog(f"Could not open output folder:\n{e}")


# ---------------- MAIN EXECUTION FUNCTION ----------------
def run_commands(
    username,
    password,
    commands,
    devices,
    mode,
    jump_mode,
    jump_host,
    jump_user,
    jump_pass,
    disable_pag,
    device_type,
    ssh_port,
    enable_secret,
):
    global current_connection, stop_requested
    failed_devices = []
    file = None
    writer = None
    filename = None
    net_connect = None

    total_devices = len(devices)
    completed_devices = 0
    output_dir = get_output_dir()

    set_status("Starting execution...", WARNING_COLOR)
    set_progress(0.0, f"0 / {total_devices} devices")
    append_log(
        f"Started {mode.upper()} run ({jump_mode.upper()}, type={device_type}, port={ssh_port}) "
        f"on {total_devices} device(s), {len(commands)} command(s)."
    )

    try:
        # CSV only for data mode
        if mode == "data":
            filename = os.path.join(output_dir, f"output_{datetime.now().strftime('%Y%m%d_%H%M%S')}.csv")
            file = open(filename, "w", newline="", encoding="utf-8")
            writer = csv.writer(file)
            writer.writerow(["Device", "Command", "Output", "Timestamp"])
            append_log(f"CSV output: {os.path.basename(filename)}")

        # If jump mode ON -> connect once
        if jump_mode == "jump":
            jump_device = {
                "device_type": "linux",
                "host": jump_host,
                "username": jump_user,
                "password": jump_pass,
                "session_log": os.path.join(
                    output_dir,
                    f"session_log_{sanitize_filename(jump_host)}_{datetime.now().strftime('%Y%m%d_%H%M%S')}.txt",
                ),
                "timeout": 30,
                "banner_timeout": 30,
                "auth_timeout": 30,
                "fast_cli": False,
            }

            append_log(f"[JUMP] Connecting to jump server {jump_host}...")
            set_status(f"Connecting to jump server {jump_host}...", WARNING_COLOR)
            net_connect = ConnectHandler(**jump_device)
            with connection_lock:
                current_connection = net_connect
            append_log(f"[JUMP] Connected to {jump_host}.")

        ssh_error_patterns = (
            "ssh: connect to",
            "no route to",
            "connection refused",
            "timed out",
            "host key verification failed",
            "could not resolve hostname",
            "connection closed",
            "permission denied",
            "authentication failed",
        )

        for idx, host in enumerate(devices, start=1):
            if stop_requested:
                raise Exception("Execution terminated by user.")
            set_status(f"Processing {host} ({idx}/{total_devices})...", ACCENT_BLUE)
            set_progress(completed_devices / total_devices, f"{completed_devices} / {total_devices} devices")

            connection = None
            hop_connected = False
            try:
                # DIRECT SSH
                if jump_mode == "direct":
                    effective_vendor = device_type
                    netmiko_type = "linux" if device_type == "tejas" else device_type

                    if device_type == "autodetect":
                        append_log(f"[DIRECT] Auto-detecting device type for {host}...")
                        set_status(f"Detecting OS on {host}...", WARNING_COLOR)
                        detect_params = {
                            "device_type": "autodetect",
                            "host": host,
                            "username": username,
                            "password": password,
                            "port": ssh_port,
                            "timeout": 30,
                            "banner_timeout": 30,
                            "auth_timeout": 30,
                        }
                        if enable_secret:
                            detect_params["secret"] = enable_secret
                        guesser = SSHDetect(**detect_params)
                        best_match = guesser.autodetect()
                        if best_match:
                            netmiko_type = best_match
                            effective_vendor = best_match
                            append_log(f"[DIRECT] Detected {host} as '{best_match}'.")
                        else:
                            netmiko_type = "linux"
                            effective_vendor = "linux"
                            append_log(f"[DIRECT] Could not detect {host}; falling back to 'linux'.")

                    device = {
                        "device_type": netmiko_type,
                        "host": host,
                        "username": username,
                        "password": password,
                        "port": ssh_port,
                        "session_log": os.path.join(
                            output_dir,
                            f"session_log_{sanitize_filename(host)}_{datetime.now().strftime('%Y%m%d_%H%M%S')}.txt",
                        ),
                        "timeout": 30,
                        "banner_timeout": 30,
                        "auth_timeout": 30,
                        "fast_cli": False,
                    }
                    if enable_secret:
                        device["secret"] = enable_secret

                    append_log(f"[DIRECT] Connecting to {host} ({netmiko_type})...")
                    connection = ConnectHandler(**device)
                    with connection_lock:
                        current_connection = connection
                    append_log(f"[DIRECT] Connected to {host}.")

                    is_shell_like = effective_vendor in ("linux", "tejas")

                    if enable_secret and not is_shell_like:
                        try:
                            connection.enable()
                            append_log(f"[DIRECT] Entered enable mode on {host}.")
                        except Exception as en_err:
                            append_log(f"[DIRECT] Enable mode note on {host}: {get_brief_error(en_err)}")

                    if disable_pag:
                        paging_cmds = get_paging_commands(effective_vendor)
                        if paging_cmds:
                            append_log(f"[DIRECT] Disabling pagination on {host} ({effective_vendor})")
                            for p_cmd in paging_cmds:
                                connection.send_command_timing(p_cmd)

                    if mode == "config" and not is_shell_like:
                        set_status(f"{host}: pushing {len(commands)} config command(s)...", ACCENT_BLUE)
                        append_log(f"[DIRECT] {host} -> send_config_set ({len(commands)} command(s))")
                        connection.send_config_set(commands)
                    else:
                        for cmd_idx, cmd in enumerate(commands, start=1):
                            if stop_requested:
                                raise Exception("Execution terminated by user.")
                            set_status(f"{host}: running command {cmd_idx}/{len(commands)}", ACCENT_BLUE)
                            append_log(f"[DIRECT] {host} -> {cmd}")
                            if is_shell_like:
                                output = connection.send_command_timing(cmd)
                            else:
                                output = connection.send_command(cmd)

                            clean_output = "\n".join(
                                l.strip() for l in output.splitlines() if l.strip()
                            )

                            if mode == "data":
                                writer.writerow([
                                    host, cmd, clean_output,
                                    datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
                                ])

                # JUMP SERVER SSH
                else:
                    ssh_cmd = f"ssh -p {ssh_port} {username}@{host}" if ssh_port != 22 else f"ssh {username}@{host}"
                    append_log(f"[JUMP] Hopping to {host}...")
                    set_status(f"Connecting to {host} via {jump_host}...", ACCENT_BLUE)
                    connect_output = net_connect.send_command_timing(ssh_cmd)

                    if "yes/no" in connect_output.lower():
                        connect_output = net_connect.send_command_timing("yes")

                    if any(err in connect_output.lower() for err in ssh_error_patterns):
                        raise Exception(connect_output.strip())

                    if "password" in connect_output.lower():
                        connect_output = net_connect.send_command_timing(password)
                        if any(err in connect_output.lower() for err in ("permission denied", "authentication failed", "connection closed")):
                            raise Exception("Permission denied (password incorrect)")

                    hop_connected = True
                    append_log(f"[JUMP] Connected to {host}.")

                    if enable_secret and device_type not in ("linux", "tejas"):
                        en_out = net_connect.send_command_timing("enable")
                        if "password" in en_out.lower():
                            net_connect.send_command_timing(enable_secret)
                            append_log(f"[JUMP] Sent enable secret on {host}.")

                    if disable_pag:
                        paging_cmds = get_paging_commands(device_type)
                        if paging_cmds:
                            append_log(f"[JUMP] Disabling pagination on {host} ({device_type})")
                            for p_cmd in paging_cmds:
                                net_connect.send_command_timing(p_cmd)
                        elif device_type == "autodetect":
                            append_log(f"[JUMP] Tip: select a specific vendor for automatic pagination disable on jump hops.")

                    for cmd_idx, cmd in enumerate(commands, start=1):
                        if stop_requested:
                            raise Exception("Execution terminated by user.")
                        set_status(f"{host}: running command {cmd_idx}/{len(commands)}", ACCENT_BLUE)
                        append_log(f"[JUMP] {host} -> {cmd}")
                        cmd_output = net_connect.send_command_timing(cmd)

                        clean_output = "\n".join(
                            l.strip() for l in cmd_output.splitlines() if l.strip()
                        )

                        if mode == "data":
                            writer.writerow([
                                host, cmd, clean_output,
                                datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
                            ])

                append_log(f"[OK] Completed {host}.")

            except Exception as e:
                if stop_requested:
                    raise Exception("Execution terminated by user.")
                brief = get_brief_error(e)
                append_log(f"[ERROR] {host}: {brief}")
                failed_devices.append(f"• {host}: {brief}")
                set_status(f"Error on {host}", ERROR_COLOR)
                if mode == "data" and writer is not None:
                    for cmd in commands:
                        writer.writerow([
                            host, cmd, f"ERROR: {e}",
                            datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
                        ])
            finally:
                if jump_mode == "direct" and connection is not None:
                    try:
                        connection.disconnect()
                    except Exception:
                        pass
                    with connection_lock:
                        if current_connection is connection:
                            current_connection = None
                elif jump_mode == "jump" and hop_connected and net_connect is not None and not stop_requested:
                    try:
                        net_connect.send_command_timing("exit")
                    except Exception:
                        pass
                completed_devices += 1
                set_progress(
                    completed_devices / total_devices,
                    f"{completed_devices} / {total_devices} devices",
                )

        if file is not None:
            file.close()
            file = None

        if failed_devices:
            set_status(f"Completed with warnings ({len(failed_devices)} failed)", WARNING_COLOR)
            append_log(f"Finished with {len(failed_devices)} failed device(s).")
            err_msg = "Completed with issues. The following devices failed:\n\n" + "\n".join(failed_devices)
            if mode == "data":
                err_msg += f"\n\nCSV file saved at:\n{filename}"
            run_on_ui(lambda msg=err_msg: show_message_dialog("Completed with Warnings", msg, is_warning=True))
        else:
            set_status(f"Completed successfully ({total_devices}/{total_devices})", SUCCESS_COLOR)
            append_log("All devices completed successfully.")
            if mode == "data":
                msg = f"CSV file saved at:\n{filename}"
            else:
                msg = "Config push completed successfully."
            run_on_ui(lambda m=msg: show_message_dialog("Success", m, is_warning=False))

    except Exception as e:
        if stop_requested or "Execution terminated by user" in str(e):
            set_status("Execution terminated by user", ERROR_COLOR)
            append_log("Execution terminated by user.")
        else:
            err_text = str(e)
            set_status(f"Error: {get_brief_error(err_text)}", ERROR_COLOR)
            append_log(f"[FATAL] {err_text}")
            run_on_ui(lambda m=err_text: show_error_dialog(m))
    finally:
        if net_connect is not None:
            try:
                net_connect.disconnect()
            except Exception:
                pass
        with connection_lock:
            current_connection = None
        if file is not None:
            try:
                file.close()
            except Exception:
                pass
        set_running_state(False)


def start_thread():
    global stop_requested
    if str(btn_run.cget("state")) == "disabled":
        return

    username = entry_username.get().strip()
    password = entry_password.get().strip()
    enable_secret = entry_secret.get().strip()
    port_raw = entry_port.get().strip() or "22"
    commands = get_clean_lines(textbox_commands, COMMANDS_PLACEHOLDER)
    devices = get_clean_lines(textbox_devices, DEVICES_PLACEHOLDER)

    if not username or not password or not commands or not devices:
        show_error_dialog("Please fill in SSH credentials, target device IPs, and commands.")
        return

    try:
        ssh_port = int(port_raw)
        if not (1 <= ssh_port <= 65535):
            raise ValueError()
    except ValueError:
        show_error_dialog("SSH Port must be a valid number between 1 and 65535.")
        return

    mode = mode_var.get()
    jump_mode = jump_var.get()
    device_type = device_type_var.get()
    jump_host = ""
    jump_user = ""
    jump_pass = ""

    if jump_mode == "jump":
        jump_host = entry_jump_host.get().strip()
        jump_user = entry_jump_user.get().strip()
        jump_pass = entry_jump_pass.get().strip()

        if not jump_host or not jump_user or not jump_pass:
            show_error_dialog("Please enter Jump Server host, username, and password.")
            return

    stop_requested = False
    btn_run.configure(state="disabled")
    btn_kill.configure(
        state="normal",
        fg_color=DANGER_BG,
        hover_color=DANGER_HOVER,
        text_color="#FFFFFF",
    )

    # Auto-expand live log so progress is immediately visible
    if not log_expanded_var.get():
        toggle_log()

    disable_pag = disable_pag_var.get()
    thread = threading.Thread(
        target=run_commands,
        args=(
            username,
            password,
            commands,
            devices,
            mode,
            jump_mode,
            jump_host,
            jump_user,
            jump_pass,
            disable_pag,
            device_type,
            ssh_port,
            enable_secret,
        ),
        daemon=True,
    )
    thread.start()


def kill_execution():
    global stop_requested, current_connection
    stop_requested = True
    status_label.configure(text="Terminating execution...", text_color=WARNING_COLOR)
    append_log("Stop requested by user...")
    with connection_lock:
        conn = current_connection
        current_connection = None
    if conn is not None:
        threading.Thread(target=lambda c=conn: _safe_disconnect(c), daemon=True).start()


def _safe_disconnect(conn):
    try:
        conn.disconnect()
    except Exception:
        pass


# ---------------- ERROR / DIALOG HELPERS ----------------
def get_brief_error(err):
    err_lower = str(err).lower()
    if "no route to host" in err_lower:
        return "No route to host"
    elif "connection refused" in err_lower:
        return "Connection refused"
    elif "tcp connection to device failed" in err_lower or "timed out" in err_lower or "timeout" in err_lower:
        return "TCP connection failed"
    elif "authentication failed" in err_lower or "permission denied" in err_lower:
        return "Authentication/SSH credentials failed"
    elif "pattern not detected" in err_lower:
        return "Pattern match timeout"
    elif "host key verification failed" in err_lower:
        return "Host key verification failed"
    elif "could not resolve hostname" in err_lower:
        return "Hostname resolution failed"
    else:
        lines = str(err).splitlines()
        clean = lines[0].strip() if lines else "Unknown error"
        if len(clean) > 50:
            return clean[:47] + "..."
        return clean


def show_message_dialog(title, message, is_warning=False):
    msg_win = ctk.CTkToplevel(app)
    msg_win.title(f"{APP_NAME} — {title}")
    msg_win.geometry("500x330")
    msg_win.resizable(False, False)
    msg_win.grab_set()
    msg_win.configure(fg_color=BG_COLOR)

    title_color = WARNING_COLOR if is_warning else SUCCESS_COLOR
    ctk.CTkLabel(
        msg_win,
        text=title,
        font=("Segoe UI", 17, "bold"),
        text_color=title_color,
    ).pack(pady=(18, 6))

    tb = ctk.CTkTextbox(
        msg_win,
        width=452,
        height=185,
        fg_color=CARD_BG,
        border_color=BORDER_COLOR,
        border_width=1,
        corner_radius=10,
        text_color=TEXT_COLOR,
        font=("Segoe UI", 12),
    )
    tb.pack(padx=20, pady=6)
    tb.insert("1.0", message)
    tb.configure(state="disabled")

    btn_frame = ctk.CTkFrame(msg_win, fg_color="transparent")
    btn_frame.pack(pady=14)

    def copy_message():
        app.clipboard_clear()
        app.clipboard_append(message)
        btn_copy.configure(text="Copied!", fg_color=SUCCESS_COLOR)
        app.after(
            1500,
            lambda: btn_copy.winfo_exists() and btn_copy.configure(text="Copy Message", fg_color=ACCENT_BLUE),
        )

    btn_copy = ctk.CTkButton(
        btn_frame,
        text="Copy Message",
        width=130,
        height=34,
        fg_color=ACCENT_BLUE,
        hover_color=ACCENT_HOVER,
        text_color="#FFFFFF",
        corner_radius=8,
        command=copy_message,
    )
    btn_copy.pack(side="left", padx=(0, 10))

    ctk.CTkButton(
        btn_frame,
        text="Close",
        width=100,
        height=34,
        fg_color=BTN_GHOST_BG,
        hover_color=BTN_GHOST_HOVER,
        text_color=TEXT_COLOR,
        corner_radius=8,
        command=msg_win.destroy,
    ).pack(side="left")


def show_error_dialog(error_msg):
    err_win = ctk.CTkToplevel(app)
    err_win.title(f"{APP_NAME} — Error")
    err_win.geometry("460x265")
    err_win.resizable(False, False)
    err_win.grab_set()
    err_win.configure(fg_color=BG_COLOR)

    ctk.CTkLabel(
        err_win,
        text="An Error Occurred",
        font=("Segoe UI", 16, "bold"),
        text_color=ERROR_COLOR,
    ).pack(pady=(16, 6))

    tb = ctk.CTkTextbox(
        err_win,
        width=412,
        height=130,
        fg_color=CARD_BG,
        border_color=BORDER_COLOR,
        border_width=1,
        corner_radius=10,
        text_color=TEXT_COLOR,
        font=("Consolas", 11),
    )
    tb.pack(padx=20, pady=6)
    tb.insert("1.0", error_msg)
    tb.configure(state="disabled")

    btn_frame = ctk.CTkFrame(err_win, fg_color="transparent")
    btn_frame.pack(pady=14)

    def copy_error():
        app.clipboard_clear()
        app.clipboard_append(error_msg)
        btn_copy.configure(text="Copied!", fg_color=SUCCESS_COLOR)
        app.after(
            1500,
            lambda: btn_copy.winfo_exists() and btn_copy.configure(text="Copy Error", fg_color=ACCENT_BLUE),
        )

    btn_copy = ctk.CTkButton(
        btn_frame,
        text="Copy Error",
        width=120,
        height=34,
        fg_color=ACCENT_BLUE,
        hover_color=ACCENT_HOVER,
        text_color="#FFFFFF",
        corner_radius=8,
        command=copy_error,
    )
    btn_copy.pack(side="left", padx=(0, 10))

    ctk.CTkButton(
        btn_frame,
        text="Close",
        width=100,
        height=34,
        fg_color=BTN_GHOST_BG,
        hover_color=BTN_GHOST_HOVER,
        text_color=TEXT_COLOR,
        corner_radius=8,
        command=err_win.destroy,
    ).pack(side="left")


def show_about():
    about_win = ctk.CTkToplevel(app)
    about_win.title(f"About {APP_NAME}")
    about_win.geometry("540x560")
    about_win.resizable(False, False)
    about_win.grab_set()
    about_win.configure(fg_color=BG_COLOR)

    scroll = ctk.CTkScrollableFrame(about_win, fg_color="transparent")
    scroll.pack(expand=True, fill="both", padx=16, pady=(16, 8))

    brand_row = ctk.CTkFrame(scroll, fg_color="transparent")
    brand_row.pack(fill="x", pady=(0, 8))
    if logo_image_about is not None:
        ctk.CTkLabel(brand_row, text="", image=logo_image_about).pack(side="left", padx=(0, 10))
    brand_text = ctk.CTkFrame(brand_row, fg_color="transparent")
    brand_text.pack(side="left", fill="x")

    title_line = ctk.CTkFrame(brand_text, fg_color="transparent")
    title_line.pack(anchor="w")
    ctk.CTkLabel(
        title_line,
        text=APP_NAME,
        font=("Segoe UI", 20, "bold"),
        text_color=TEXT_COLOR,
    ).pack(side="left")
    ctk.CTkLabel(
        title_line,
        text=APP_VERSION,
        font=("Segoe UI", 10, "bold"),
        text_color=BADGE_TEXT,
        fg_color=BADGE_BG,
        corner_radius=6,
        padx=7,
        pady=1,
    ).pack(side="left", padx=(8, 0))

    ctk.CTkLabel(
        brand_text,
        text=APP_SUBTITLE,
        font=("Segoe UI", 11),
        text_color=TEXT_MUTED,
    ).pack(anchor="w")

    about_text = (
        "RouteRun is a lightweight desktop utility for executing SSH commands "
        "across multiple network devices. It supports both direct SSH connections "
        "and hops through a jump (bastion) server, with timestamped CSV exports "
        "and full session logs."
    )
    ctk.CTkLabel(
        scroll,
        text=about_text,
        wraplength=475,
        justify="left",
        font=("Segoe UI", 12),
        text_color=TEXT_COLOR,
    ).pack(anchor="w", pady=(4, 14))

    ctk.CTkLabel(
        scroll,
        text="What's New in v2.0",
        font=("Segoe UI", 14, "bold"),
        text_color=ACCENT_BLUE,
    ).pack(anchor="w", pady=(0, 6))

    whats_new_frame = ctk.CTkFrame(
        scroll,
        fg_color=CARD_BG,
        border_color=BORDER_COLOR,
        border_width=1,
        corner_radius=10,
    )
    whats_new_frame.pack(fill="x", pady=(0, 12))
    ctk.CTkLabel(
        whats_new_frame,
        text=(
            "• New RouteRun logo, window icon, and modern card-based UI\n"
            "• Built-in Light / Dark theme toggle\n"
            "• Live progress bar, device counter, and collapsible execution log\n"
            "• Password Show/Hide toggles, line counts, and Clear buttons\n"
            "• One-click Open Output Folder button\n"
            "• Thread-safe UI updates and automatic CSV / SSH cleanup"
        ),
        wraplength=455,
        justify="left",
        font=("Segoe UI", 11),
        text_color=TEXT_MUTED,
    ).pack(anchor="w", padx=12, pady=10)

    ctk.CTkLabel(
        scroll,
        text="Quick Guide",
        font=("Segoe UI", 14, "bold"),
        text_color=ACCENT_BLUE,
    ).pack(anchor="w", pady=(0, 6))

    cases = [
        (
            "1. Data Collection Mode (Direct SSH)",
            "• Select 'Data Collection Mode' and 'Direct SSH'.\n"
            "• Enter SSH credentials, target device IPs, and read-only commands.\n"
            "• Click Run Automation. Output saves as a timestamped CSV in output/.",
        ),
        (
            "2. Data Collection Mode (Via Jump Server)",
            "• Select 'Data Collection Mode' and 'Via Jump Server'.\n"
            "• Fill in Jump Server details plus target device credentials.\n"
            "• RouteRun connects to the jump host once, then hops to each device.",
        ),
        (
            "3. Config Push Mode (Direct / Jump Server)",
            "• Select 'Config Push Mode' and your connection type.\n"
            "• Enter configuration commands (one per line).\n"
            "• Session logs are saved in the output/ folder.",
        ),
        (
            "4. Disable Pagination (Multi-Vendor)",
            "• Automatically sends the right paging command for the selected vendor "
            "(Cisco, Nokia, Juniper, Arista, Huawei, HP, Fortinet, Palo Alto, Tejas, etc.) "
            "on both Direct SSH and Jump Server hops.\n"
            "• Note: For Tejas devices, write access is required to disable pagination.",
        ),
    ]

    for title, body in cases:
        case_frame = ctk.CTkFrame(
            scroll,
            fg_color=CARD_BG,
            border_color=BORDER_COLOR,
            border_width=1,
            corner_radius=10,
        )
        case_frame.pack(fill="x", pady=(0, 8))
        ctk.CTkLabel(
            case_frame,
            text=title,
            font=("Segoe UI", 12, "bold"),
            text_color=TEXT_COLOR,
        ).pack(anchor="w", padx=12, pady=(9, 2))
        ctk.CTkLabel(
            case_frame,
            text=body,
            wraplength=455,
            justify="left",
            font=("Segoe UI", 11),
            text_color=TEXT_MUTED,
        ).pack(anchor="w", padx=12, pady=(0, 9))

    ctk.CTkLabel(
        scroll,
        text="Developed by Shefeeq K K  •  Powered by Netmiko  •  MIT License",
        font=("Segoe UI", 11, "bold"),
        text_color=ACCENT_BLUE,
    ).pack(pady=(8, 4))

    ctk.CTkButton(
        about_win,
        text="Close",
        width=110,
        height=34,
        fg_color=ACCENT_BLUE,
        hover_color=ACCENT_HOVER,
        text_color="#FFFFFF",
        corner_radius=8,
        command=about_win.destroy,
    ).pack(pady=(4, 14))


# ---------------- MAIN WINDOW ----------------
app = ctk.CTk()
app.title(f"{APP_NAME} {APP_VERSION}")
app.geometry("1020x720")
app.minsize(720, 560)
app.configure(fg_color=BG_COLOR)

# Set window icon (title bar & taskbar)
icon_path = resource_path("app_icon.ico")
if os.path.exists(icon_path):
    try:
        app.iconbitmap(icon_path)
    except Exception:
        pass

# Load brand logo image
logo_image_header = None
logo_image_about = None
logo_path = resource_path("routerun_logo.png")
if os.path.exists(logo_path):
    try:
        _pil_logo = Image.open(logo_path).convert("RGBA")
        logo_image_header = ctk.CTkImage(light_image=_pil_logo, dark_image=_pil_logo, size=(42, 42))
        logo_image_about = ctk.CTkImage(light_image=_pil_logo, dark_image=_pil_logo, size=(38, 38))
    except Exception:
        pass

# State variables
mode_var = ctk.StringVar(value="data")
jump_var = ctk.StringVar(value="direct")
device_type_var = ctk.StringVar(value="autodetect")
disable_pag_var = ctk.BooleanVar(value=False)
log_expanded_var = ctk.BooleanVar(value=False)


def open_device_type_picker():
    picker = ctk.CTkToplevel(app)
    picker.title(f"Select Device Type ({len(ALL_DEVICE_TYPES)} supported)")
    picker.geometry("420x460")
    picker.resizable(False, False)
    picker.grab_set()
    picker.configure(fg_color=BG_COLOR)

    ctk.CTkLabel(
        picker,
        text="Select Router / Device Type",
        font=("Segoe UI", 15, "bold"),
        text_color=TEXT_COLOR,
    ).pack(anchor="w", padx=16, pady=(14, 6))

    search_entry = ctk.CTkEntry(
        picker,
        placeholder_text="Search (e.g. cisco, nokia, juniper, linux)...",
        height=36,
        fg_color=ENTRY_BG,
        border_color=BORDER_COLOR,
        text_color=TEXT_COLOR,
        placeholder_text_color=TEXT_MUTED,
        corner_radius=8,
    )
    search_entry.pack(fill="x", padx=16, pady=(0, 8))

    count_lbl = ctk.CTkLabel(
        picker,
        text=f"Showing {len(ALL_DEVICE_TYPES)} device types",
        font=("Segoe UI", 10),
        text_color=TEXT_MUTED,
    )
    count_lbl.pack(anchor="w", padx=18, pady=(0, 4))

    list_frame = ctk.CTkScrollableFrame(
        picker,
        fg_color=CARD_BG,
        border_color=BORDER_COLOR,
        border_width=1,
        corner_radius=10,
    )
    list_frame.pack(expand=True, fill="both", padx=16, pady=(0, 14))

    current_matches = []

    def select_type(dt):
        device_type_var.set(dt)
        btn_device_type.configure(text=f"{format_device_type(dt)}  ▾")
        picker.destroy()

    def render_list(event=None):
        nonlocal current_matches
        query = search_entry.get().strip().lower()
        for widget in list_frame.winfo_children():
            widget.destroy()

        if query:
            matches = [
                d for d in ALL_DEVICE_TYPES
                if query in d.lower() or query in format_device_type(d).lower()
            ]
        else:
            matches = list(ALL_DEVICE_TYPES)

        current_matches = matches
        count_lbl.configure(
            text=f"Showing {len(matches)} matching device type{'s' if len(matches) != 1 else ''}"
            + (" (top 80 shown — type to narrow)" if len(matches) > 80 and not query else "")
        )

        selected = device_type_var.get()
        display_items = matches[:80] if not query else matches
        if not display_items:
            ctk.CTkLabel(
                list_frame,
                text="No matching device types found.",
                font=("Segoe UI", 12),
                text_color=TEXT_MUTED,
            ).pack(pady=24)
            return

        for dt in display_items:
            is_selected = dt == selected
            btn = ctk.CTkButton(
                list_frame,
                text=format_device_type(dt),
                anchor="w",
                height=32,
                font=("Segoe UI", 12, "bold" if is_selected else "normal"),
                fg_color=SUBTLE_BG if is_selected else "transparent",
                hover_color=SUBTLE_BG,
                text_color=ACCENT_BLUE if is_selected else TEXT_COLOR,
                corner_radius=6,
                command=lambda v=dt: select_type(v),
            )
            btn.pack(fill="x", padx=4, pady=1)

    search_entry.bind("<KeyRelease>", render_list)
    search_entry.bind("<Return>", lambda e: current_matches and select_type(current_matches[0]))
    picker.bind("<Escape>", lambda e: picker.destroy())

    render_list()
    picker.after(80, lambda: search_entry.winfo_exists() and search_entry.focus_set())


# ---------------- CALLBACKS ----------------
def toggle_theme():
    if ctk.get_appearance_mode() == "Light":
        ctk.set_appearance_mode("dark")
        btn_theme.configure(text="Light")
    else:
        ctk.set_appearance_mode("light")
        btn_theme.configure(text="Dark")


def toggle_password(entry, btn):
    if entry.cget("show") == "*":
        entry.configure(show="")
        btn.configure(text="Hide")
    else:
        entry.configure(show="*")
        btn.configure(text="Show")


def update_line_counts():
    d_count = len(get_clean_lines(textbox_devices, DEVICES_PLACEHOLDER))
    c_count = len(get_clean_lines(textbox_commands, COMMANDS_PLACEHOLDER))
    lbl_devices_count.configure(text=f"{d_count} {'device' if d_count == 1 else 'devices'}")
    lbl_commands_count.configure(text=f"{c_count} {'command' if c_count == 1 else 'commands'}")


def change_mode(value):
    if value == "Config Push Mode":
        mode_var.set("config")
    else:
        mode_var.set("data")


def change_jump(value):
    if value == "Via Jump Server":
        jump_var.set("jump")
        jump_container.pack(after=config_frame, pady=(0, 8), padx=20, fill="x")
        jump_frame.pack(fill="x")
    else:
        jump_var.set("direct")
        jump_frame.pack_forget()
        jump_container.pack_forget()


def toggle_log():
    if log_expanded_var.get():
        log_expanded_var.set(False)
        log_body.pack_forget()
        btn_toggle_log.configure(text="Live Execution Log  ▸")
    else:
        log_expanded_var.set(True)
        log_body.pack(fill="x", padx=12, pady=(0, 10))
        btn_toggle_log.configure(text="Live Execution Log  ▾")


# ---------------- SCROLLABLE CONTAINER ----------------
scroll_container = ctk.CTkScrollableFrame(app, fg_color="transparent")
scroll_container.pack(expand=True, fill="both", padx=0, pady=0)

# ---------------- HEADER ----------------
header_frame = ctk.CTkFrame(scroll_container, fg_color="transparent")
header_frame.pack(fill="x", padx=20, pady=(14, 10))

brand_left = ctk.CTkFrame(header_frame, fg_color="transparent")
brand_left.pack(side="left", fill="x", expand=True)

if logo_image_header is not None:
    ctk.CTkLabel(brand_left, text="", image=logo_image_header).pack(side="left", padx=(0, 12))

brand_titles = ctk.CTkFrame(brand_left, fg_color="transparent")
brand_titles.pack(side="left")

title_line = ctk.CTkFrame(brand_titles, fg_color="transparent")
title_line.pack(anchor="w")

ctk.CTkLabel(
    title_line,
    text=APP_NAME,
    text_color=TEXT_COLOR,
    font=("Segoe UI", 22, "bold"),
).pack(side="left")

ctk.CTkLabel(
    title_line,
    text=APP_VERSION,
    font=("Segoe UI", 10, "bold"),
    text_color=BADGE_TEXT,
    fg_color=BADGE_BG,
    corner_radius=6,
    padx=8,
    pady=2,
).pack(side="left", padx=(10, 0), pady=(2, 0))

ctk.CTkLabel(
    brand_titles,
    text=APP_SUBTITLE,
    text_color=TEXT_MUTED,
    font=("Segoe UI", 12),
).pack(anchor="w")

header_actions = ctk.CTkFrame(header_frame, fg_color="transparent")
header_actions.pack(side="right", anchor="center")

btn_theme = ctk.CTkButton(
    header_actions,
    text="Dark",
    width=68,
    height=30,
    font=("Segoe UI", 11, "bold"),
    fg_color=BTN_GHOST_BG,
    hover_color=BTN_GHOST_HOVER,
    text_color=TEXT_COLOR,
    border_color=BORDER_COLOR,
    border_width=1,
    corner_radius=8,
    command=toggle_theme,
)
btn_theme.pack(side="left", padx=(0, 8))

btn_about = ctk.CTkButton(
    header_actions,
    text="About",
    width=68,
    height=30,
    font=("Segoe UI", 11, "bold"),
    fg_color=SUBTLE_BG,
    hover_color=BADGE_BG,
    text_color=ACCENT_BLUE,
    border_color=BORDER_COLOR,
    border_width=1,
    corner_radius=8,
    command=show_about,
)
btn_about.pack(side="left")

# ---------------- MAIN CONFIGURATION CARD ----------------
config_frame = ctk.CTkFrame(
    scroll_container,
    fg_color=CARD_BG,
    border_color=BORDER_COLOR,
    border_width=1,
    corner_radius=12,
)
config_frame.pack(pady=(0, 8), padx=20, fill="x")

config_frame.grid_columnconfigure(0, weight=2)
config_frame.grid_columnconfigure(1, weight=2)
config_frame.grid_columnconfigure(2, weight=2)
config_frame.grid_columnconfigure(3, weight=1)

# Row 0-1: Username | Password | Enable Secret | SSH Port
ctk.CTkLabel(
    config_frame,
    text="SSH Username",
    text_color=TEXT_COLOR,
    font=("Segoe UI", 11, "bold"),
).grid(row=0, column=0, padx=(16, 8), pady=(12, 3), sticky="w")
entry_username = ctk.CTkEntry(
    config_frame,
    placeholder_text="Enter username",
    height=36,
    fg_color=ENTRY_BG,
    border_color=BORDER_COLOR,
    text_color=TEXT_COLOR,
    placeholder_text_color=TEXT_MUTED,
    corner_radius=8,
)
entry_username.grid(row=1, column=0, padx=(16, 8), pady=(0, 10), sticky="ew")

# SSH Password with Show/Hide toggle
ctk.CTkLabel(
    config_frame,
    text="SSH Password",
    text_color=TEXT_COLOR,
    font=("Segoe UI", 11, "bold"),
).grid(row=0, column=1, padx=8, pady=(12, 3), sticky="w")
pass_row = ctk.CTkFrame(config_frame, fg_color="transparent")
pass_row.grid(row=1, column=1, padx=8, pady=(0, 10), sticky="ew")
pass_row.grid_columnconfigure(0, weight=1)

entry_password = ctk.CTkEntry(
    pass_row,
    show="*",
    placeholder_text="Enter password",
    height=36,
    fg_color=ENTRY_BG,
    border_color=BORDER_COLOR,
    text_color=TEXT_COLOR,
    placeholder_text_color=TEXT_MUTED,
    corner_radius=8,
)
entry_password.grid(row=0, column=0, sticky="ew")

btn_toggle_pass = ctk.CTkButton(
    pass_row,
    text="Show",
    width=48,
    height=36,
    font=("Segoe UI", 10),
    fg_color=BTN_GHOST_BG,
    hover_color=BTN_GHOST_HOVER,
    text_color=TEXT_COLOR,
    corner_radius=8,
    command=lambda: toggle_password(entry_password, btn_toggle_pass),
)
btn_toggle_pass.grid(row=0, column=1, padx=(5, 0))

# Enable Secret (optional)
ctk.CTkLabel(
    config_frame,
    text="Enable Secret (optional)",
    text_color=TEXT_COLOR,
    font=("Segoe UI", 11, "bold"),
).grid(row=0, column=2, padx=8, pady=(12, 3), sticky="w")
secret_row = ctk.CTkFrame(config_frame, fg_color="transparent")
secret_row.grid(row=1, column=2, padx=8, pady=(0, 10), sticky="ew")
secret_row.grid_columnconfigure(0, weight=1)

entry_secret = ctk.CTkEntry(
    secret_row,
    show="*",
    placeholder_text="Cisco / Arista etc.",
    height=36,
    fg_color=ENTRY_BG,
    border_color=BORDER_COLOR,
    text_color=TEXT_COLOR,
    placeholder_text_color=TEXT_MUTED,
    corner_radius=8,
)
entry_secret.grid(row=0, column=0, sticky="ew")

btn_toggle_secret = ctk.CTkButton(
    secret_row,
    text="Show",
    width=48,
    height=36,
    font=("Segoe UI", 10),
    fg_color=BTN_GHOST_BG,
    hover_color=BTN_GHOST_HOVER,
    text_color=TEXT_COLOR,
    corner_radius=8,
    command=lambda: toggle_password(entry_secret, btn_toggle_secret),
)
btn_toggle_secret.grid(row=0, column=1, padx=(5, 0))

# SSH Port
ctk.CTkLabel(
    config_frame,
    text="SSH Port",
    text_color=TEXT_COLOR,
    font=("Segoe UI", 11, "bold"),
).grid(row=0, column=3, padx=(8, 16), pady=(12, 3), sticky="w")
entry_port = ctk.CTkEntry(
    config_frame,
    placeholder_text="22",
    height=36,
    fg_color=ENTRY_BG,
    border_color=BORDER_COLOR,
    text_color=TEXT_COLOR,
    placeholder_text_color=TEXT_MUTED,
    corner_radius=8,
)
entry_port.grid(row=1, column=3, padx=(8, 16), pady=(0, 10), sticky="ew")
entry_port.insert(0, "22")

# Row 2-3: Device Type (searchable picker) | Execution Mode | Connection Type
ctk.CTkLabel(
    config_frame,
    text="Router / Device Type",
    text_color=TEXT_COLOR,
    font=("Segoe UI", 11, "bold"),
).grid(row=2, column=0, columnspan=2, padx=(16, 8), pady=(2, 3), sticky="w")
btn_device_type = ctk.CTkButton(
    config_frame,
    text=f"{format_device_type(device_type_var.get())}  ▾",
    command=open_device_type_picker,
    anchor="w",
    height=36,
    fg_color=ENTRY_BG,
    hover_color=SUBTLE_BG,
    border_color=BORDER_COLOR,
    border_width=1,
    text_color=TEXT_COLOR,
    font=("Segoe UI", 12),
    corner_radius=8,
)
btn_device_type.grid(row=3, column=0, columnspan=2, padx=(16, 8), pady=(0, 14), sticky="ew")

# Execution Mode
ctk.CTkLabel(
    config_frame,
    text="Execution Mode",
    text_color=TEXT_COLOR,
    font=("Segoe UI", 11, "bold"),
).grid(row=2, column=2, padx=8, pady=(2, 3), sticky="w")
mode_dropdown = ctk.CTkOptionMenu(
    config_frame,
    values=["Data Collection Mode", "Config Push Mode"],
    command=change_mode,
    height=36,
    fg_color=ACCENT_BLUE,
    button_color=ACCENT_BLUE,
    button_hover_color=ACCENT_HOVER,
    dropdown_fg_color=CARD_BG,
    dropdown_hover_color=SUBTLE_BG,
    dropdown_text_color=TEXT_COLOR,
    text_color="#FFFFFF",
    corner_radius=8,
)
mode_dropdown.grid(row=3, column=2, padx=8, pady=(0, 14), sticky="ew")
mode_dropdown.set("Data Collection Mode")

# Connection Type
ctk.CTkLabel(
    config_frame,
    text="Connection Type",
    text_color=TEXT_COLOR,
    font=("Segoe UI", 11, "bold"),
).grid(row=2, column=3, padx=(8, 16), pady=(2, 3), sticky="w")
jump_dropdown = ctk.CTkOptionMenu(
    config_frame,
    values=["Direct SSH", "Via Jump Server"],
    command=change_jump,
    height=36,
    fg_color=ACCENT_BLUE,
    button_color=ACCENT_BLUE,
    button_hover_color=ACCENT_HOVER,
    dropdown_fg_color=CARD_BG,
    dropdown_hover_color=SUBTLE_BG,
    dropdown_text_color=TEXT_COLOR,
    text_color="#FFFFFF",
    corner_radius=8,
)
jump_dropdown.grid(row=3, column=3, padx=(8, 16), pady=(0, 14), sticky="ew")
jump_dropdown.set("Direct SSH")

# ---------------- JUMP SERVER CARD (COLLAPSIBLE) ----------------
jump_container = ctk.CTkFrame(scroll_container, fg_color="transparent")
jump_frame = ctk.CTkFrame(
    jump_container,
    fg_color=CARD_BG,
    border_color=BORDER_COLOR,
    border_width=1,
    corner_radius=12,
)
jump_frame.grid_columnconfigure(0, weight=1)
jump_frame.grid_columnconfigure(1, weight=1)
jump_frame.grid_columnconfigure(2, weight=1)

ctk.CTkLabel(
    jump_frame,
    text="Jump Server IP / Host",
    text_color=TEXT_COLOR,
    font=("Segoe UI", 11, "bold"),
).grid(row=0, column=0, padx=16, pady=(12, 3), sticky="w")
entry_jump_host = ctk.CTkEntry(
    jump_frame,
    placeholder_text="e.g. 192.168.1.100",
    height=36,
    fg_color=ENTRY_BG,
    border_color=BORDER_COLOR,
    text_color=TEXT_COLOR,
    placeholder_text_color=TEXT_MUTED,
    corner_radius=8,
)
entry_jump_host.grid(row=1, column=0, padx=16, pady=(0, 12), sticky="ew")

ctk.CTkLabel(
    jump_frame,
    text="Jump Username",
    text_color=TEXT_COLOR,
    font=("Segoe UI", 11, "bold"),
).grid(row=0, column=1, padx=16, pady=(12, 3), sticky="w")
entry_jump_user = ctk.CTkEntry(
    jump_frame,
    placeholder_text="Jump username",
    height=36,
    fg_color=ENTRY_BG,
    border_color=BORDER_COLOR,
    text_color=TEXT_COLOR,
    placeholder_text_color=TEXT_MUTED,
    corner_radius=8,
)
entry_jump_user.grid(row=1, column=1, padx=16, pady=(0, 12), sticky="ew")

ctk.CTkLabel(
    jump_frame,
    text="Jump Password",
    text_color=TEXT_COLOR,
    font=("Segoe UI", 11, "bold"),
).grid(row=0, column=2, padx=16, pady=(12, 3), sticky="w")
jump_pass_row = ctk.CTkFrame(jump_frame, fg_color="transparent")
jump_pass_row.grid(row=1, column=2, padx=16, pady=(0, 12), sticky="ew")
jump_pass_row.grid_columnconfigure(0, weight=1)

entry_jump_pass = ctk.CTkEntry(
    jump_pass_row,
    show="*",
    placeholder_text="Jump password",
    height=36,
    fg_color=ENTRY_BG,
    border_color=BORDER_COLOR,
    text_color=TEXT_COLOR,
    placeholder_text_color=TEXT_MUTED,
    corner_radius=8,
)
entry_jump_pass.grid(row=0, column=0, sticky="ew")

btn_toggle_jump_pass = ctk.CTkButton(
    jump_pass_row,
    text="Show",
    width=54,
    height=36,
    font=("Segoe UI", 11),
    fg_color=BTN_GHOST_BG,
    hover_color=BTN_GHOST_HOVER,
    text_color=TEXT_COLOR,
    corner_radius=8,
    command=lambda: toggle_password(entry_jump_pass, btn_toggle_jump_pass),
)
btn_toggle_jump_pass.grid(row=0, column=1, padx=(6, 0))

# ---------------- TARGETS & COMMANDS CARDS ----------------
middle = ctk.CTkFrame(scroll_container, fg_color="transparent")
middle.pack(expand=True, fill="both", padx=20, pady=(0, 8))

# Left: Target Devices
devices_frame = ctk.CTkFrame(
    middle,
    fg_color=CARD_BG,
    border_color=BORDER_COLOR,
    border_width=1,
    corner_radius=12,
)
devices_frame.pack(side="left", expand=True, fill="both", padx=(0, 8))

devices_header = ctk.CTkFrame(devices_frame, fg_color="transparent")
devices_header.pack(fill="x", padx=16, pady=(10, 4))

ctk.CTkLabel(
    devices_header,
    text="Target Device IPs",
    text_color=TEXT_COLOR,
    font=("Segoe UI", 12, "bold"),
).pack(side="left")

btn_clear_devices = ctk.CTkButton(
    devices_header,
    text="Clear",
    width=48,
    height=22,
    font=("Segoe UI", 10),
    fg_color=BTN_GHOST_BG,
    hover_color=BTN_GHOST_HOVER,
    text_color=TEXT_COLOR,
    corner_radius=6,
    command=lambda: clear_textbox(textbox_devices, DEVICES_PLACEHOLDER, update_line_counts),
)
btn_clear_devices.pack(side="right")

lbl_devices_count = ctk.CTkLabel(
    devices_header,
    text="0 devices",
    text_color=TEXT_MUTED,
    font=("Segoe UI", 10),
)
lbl_devices_count.pack(side="right", padx=(0, 8))

textbox_devices = ctk.CTkTextbox(
    devices_frame,
    fg_color=ENTRY_BG,
    border_color=BORDER_COLOR,
    border_width=1,
    text_color=TEXT_COLOR,
    font=("Consolas", 12),
    corner_radius=8,
    height=205,
)
textbox_devices.pack(expand=True, fill="both", padx=16, pady=(0, 12))

# Right: Commands
commands_frame = ctk.CTkFrame(
    middle,
    fg_color=CARD_BG,
    border_color=BORDER_COLOR,
    border_width=1,
    corner_radius=12,
)
commands_frame.pack(side="right", expand=True, fill="both", padx=(8, 0))

commands_header = ctk.CTkFrame(commands_frame, fg_color="transparent")
commands_header.pack(fill="x", padx=16, pady=(10, 4))

ctk.CTkLabel(
    commands_header,
    text="Commands to Run",
    text_color=TEXT_COLOR,
    font=("Segoe UI", 12, "bold"),
).pack(side="left")

btn_clear_commands = ctk.CTkButton(
    commands_header,
    text="Clear",
    width=48,
    height=22,
    font=("Segoe UI", 10),
    fg_color=BTN_GHOST_BG,
    hover_color=BTN_GHOST_HOVER,
    text_color=TEXT_COLOR,
    corner_radius=6,
    command=lambda: clear_textbox(textbox_commands, COMMANDS_PLACEHOLDER, update_line_counts),
)
btn_clear_commands.pack(side="right")

lbl_commands_count = ctk.CTkLabel(
    commands_header,
    text="0 commands",
    text_color=TEXT_MUTED,
    font=("Segoe UI", 10),
)
lbl_commands_count.pack(side="right", padx=(0, 8))

textbox_commands = ctk.CTkTextbox(
    commands_frame,
    fg_color=ENTRY_BG,
    border_color=BORDER_COLOR,
    border_width=1,
    text_color=TEXT_COLOR,
    font=("Consolas", 12),
    corner_radius=8,
    height=175,
)
textbox_commands.pack(expand=True, fill="both", padx=16, pady=(0, 6))

chk_disable_pag = ctk.CTkCheckBox(
    commands_frame,
    text="Disable Pagination (auto-selected per vendor)",
    variable=disable_pag_var,
    font=("Segoe UI", 11),
    text_color=TEXT_MUTED,
    border_color=BORDER_COLOR,
    hover_color=ACCENT_HOVER,
    fg_color=ACCENT_BLUE,
    checkbox_width=16,
    checkbox_height=16,
    border_width=2,
)
chk_disable_pag.pack(anchor="w", padx=16, pady=(0, 10))

# Placeholders + live counters
add_placeholder(textbox_devices, DEVICES_PLACEHOLDER, on_change=update_line_counts)
add_placeholder(textbox_commands, COMMANDS_PLACEHOLDER, on_change=update_line_counts)

# ---------------- ACTION BAR ----------------
action_frame = ctk.CTkFrame(scroll_container, fg_color="transparent")
action_frame.pack(fill="x", padx=20, pady=(2, 8))

button_row = ctk.CTkFrame(action_frame, fg_color="transparent")
button_row.pack(pady=(2, 8))

btn_run = ctk.CTkButton(
    button_row,
    text="Run Automation",
    command=start_thread,
    fg_color=ACCENT_BLUE,
    hover_color=ACCENT_HOVER,
    text_color="#FFFFFF",
    font=("Segoe UI", 13, "bold"),
    width=210,
    height=40,
    corner_radius=10,
)
btn_run.pack(side="left", padx=(0, 10))

btn_kill = ctk.CTkButton(
    button_row,
    text="STOP",
    command=kill_execution,
    fg_color=DANGER_DISABLED_BG,
    hover_color=DANGER_HOVER,
    text_color=DANGER_DISABLED_TEXT,
    font=("Segoe UI", 13, "bold"),
    width=110,
    height=40,
    corner_radius=10,
    state="disabled",
)
btn_kill.pack(side="left", padx=(0, 10))

btn_open_output = ctk.CTkButton(
    button_row,
    text="Open Output Folder",
    command=open_output_folder,
    fg_color=BTN_GHOST_BG,
    hover_color=BTN_GHOST_HOVER,
    text_color=TEXT_COLOR,
    border_color=BORDER_COLOR,
    border_width=1,
    font=("Segoe UI", 12, "bold"),
    width=160,
    height=40,
    corner_radius=10,
)
btn_open_output.pack(side="left")

# ---------------- STATUS & PROGRESS CARD ----------------
status_card = ctk.CTkFrame(
    action_frame,
    fg_color=SUBTLE_BG,
    border_color=BORDER_COLOR,
    border_width=1,
    corner_radius=10,
)
status_card.pack(fill="x", pady=(0, 8))

status_top = ctk.CTkFrame(status_card, fg_color="transparent")
status_top.pack(fill="x", padx=14, pady=(8, 4))

status_label = ctk.CTkLabel(
    status_top,
    text="Status: Idle",
    text_color=TEXT_MUTED,
    font=("Segoe UI", 12, "bold"),
)
status_label.pack(side="left")

counter_label = ctk.CTkLabel(
    status_top,
    text="0 / 0 devices",
    text_color=TEXT_MUTED,
    font=("Segoe UI", 11),
)
counter_label.pack(side="right")

progress_bar = ctk.CTkProgressBar(
    status_card,
    height=8,
    corner_radius=4,
    progress_color=ACCENT_BLUE,
    fg_color=BORDER_COLOR,
)
progress_bar.pack(fill="x", padx=14, pady=(0, 10))
progress_bar.set(0.0)

# ---------------- COLLAPSIBLE LIVE EXECUTION LOG ----------------
log_card = ctk.CTkFrame(
    scroll_container,
    fg_color=CARD_BG,
    border_color=BORDER_COLOR,
    border_width=1,
    corner_radius=12,
)
log_card.pack(fill="x", padx=20, pady=(0, 16))

log_header = ctk.CTkFrame(log_card, fg_color="transparent")
log_header.pack(fill="x", padx=10, pady=6)

btn_toggle_log = ctk.CTkButton(
    log_header,
    text="Live Execution Log  ▸",
    command=toggle_log,
    fg_color="transparent",
    hover_color=SUBTLE_BG,
    text_color=TEXT_COLOR,
    font=("Segoe UI", 11, "bold"),
    anchor="w",
    width=180,
    height=26,
    corner_radius=6,
)
btn_toggle_log.pack(side="left")

btn_clear_log = ctk.CTkButton(
    log_header,
    text="Clear Log",
    command=clear_log,
    fg_color=BTN_GHOST_BG,
    hover_color=BTN_GHOST_HOVER,
    text_color=TEXT_COLOR,
    font=("Segoe UI", 10),
    width=72,
    height=24,
    corner_radius=6,
)
btn_clear_log.pack(side="right")

log_body = ctk.CTkFrame(log_card, fg_color="transparent")
log_textbox = ctk.CTkTextbox(
    log_body,
    fg_color=LOG_BG,
    border_color=BORDER_COLOR,
    border_width=1,
    text_color=TEXT_COLOR,
    font=("Consolas", 11),
    corner_radius=8,
    height=150,
    state="disabled",
)
log_textbox.pack(fill="x")

ctk.CTkLabel(
    scroll_container,
    text=f"Powered by Netmiko  •  {APP_NAME} {APP_VERSION}",
    text_color=TEXT_MUTED,
    font=("Segoe UI", 10),
).pack(pady=(0, 12))

app.mainloop()
