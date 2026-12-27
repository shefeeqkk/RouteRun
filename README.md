<p align="center">
  <img src="routerun_logo.png" alt="RouteRun Logo" width="110" />
</p>

<h1 align="center">RouteRun</h1>

<p align="center">
  <strong>Fast SSH command automation across network devices &amp; jump hosts</strong>
</p>

<p align="center">
  <img alt="Version" src="https://img.shields.io/badge/version-v2.1-1E88E5" />
  <img alt="Powered by Netmiko" src="https://img.shields.io/badge/powered%20by-Netmiko-0EA5E9" />
  <img alt="Python" src="https://img.shields.io/badge/python-3.10%2B-3776AB" />
  <img alt="License" src="https://img.shields.io/badge/license-MIT-green" />
</p>

---

## Overview

**RouteRun** is a lightweight desktop GUI utility built with Python, CustomTkinter, and Netmiko for executing SSH commands across multiple network devices—either **directly** or through a **jump (bastion) server**.

## Features

- **177 Multi-Vendor Device Types** — Searchable picker supporting all Netmiko drivers (`cisco_ios`, `cisco_xe`, `cisco_xr`, `cisco_nxos`, `nokia_sros`, `nokia_srl`, `juniper_junos`, `arista_eos`, `huawei`, `hp_comware`, `fortinet`, `paloalto_panos`, `linux`, `tejas`, and more) plus **`autodetect`**.
- **Vendor-Aware Config Push & Paging** — Uses `send_config_set()` in Direct SSH Config Push mode, supports optional **Enable Secret** & custom **SSH Port**, and automatically disables pagination per vendor on both Direct and Jump hops.
- **Data Collection & Config Push Modes** — Export command outputs to timestamped UTF-8 CSV files or push live configuration commands with full session logs.
- **Modern Light / Dark UI** — Crisp card-based layout with a built-in Light/Dark theme toggle.
- **Live Progress & Execution Log** — Real-time progress bar, device counter, and collapsible timestamped log console.
- **Safe Stop & Cleanup** — Responsive stop button, thread-safe UI updates, and automatic CSV/SSH connection cleanup.
- **Quality-of-Life Controls** — Password show/hide toggles, live device/command counts, Clear buttons, Tejas pagination disable option, and a one-click **Open Output Folder** button.

## Installation

### Run from source

```bash
git clone https://github.com/shefeeqkk/RouteRun.git
cd RouteRun
python -m pip install -r requirements.txt
python RouteRun.py
```

> **Windows tip:** If multiple Python versions are installed, launch with Python 3.12 explicitly:
> ```powershell
> py -3.12 RouteRun.py
> ```

## Usage

1. Enter your **SSH Username** and **SSH Password**.
2. Choose **Execution Mode**:
   - **Data Collection Mode** — saves results to `output/output_YYYYMMDD_HHMMSS.csv`.
   - **Config Push Mode** — executes commands and records session logs in `output/`.
3. Choose **Connection Type**:
   - **Direct SSH** — connects directly to each target IP.
   - **Via Jump Server** — reveals Jump Server host, username, and password fields.
4. Paste target **Device IPs** and **Commands** (one per line).
5. *(Optional)* Enable **Disable Pagination (Tejas devices only)** if needed.
6. Click **Run Automation** and monitor progress in the live log and progress bar.

## Building the Windows EXE

```powershell
py -3.12 -m PyInstaller --noconfirm --clean RouteRun.spec
```

The standalone executable will be generated at `dist\RouteRun.exe` with the RouteRun logo and icon bundled.

## Security Note

Session logs and CSV exports inside `output/` may contain sensitive network topology or configuration data and are excluded from Git via `.gitignore`.

## License

Licensed under the [MIT License](LICENSE). Developed by **Shefeeq K K** — **Powered by [Netmiko](https://github.com/ktbyers/netmiko)**.
