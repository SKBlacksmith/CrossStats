# Items reference

Every item you can put in `config.toml`, what it shows, and an example of the
row it renders. This is the plain-language companion to the token naming: you
should never need to decode a name — find the thing you want here and copy the
token.

The authoritative, always-current list of tokens (and the forms each metric
supports) is `pirostats list-items`. This file adds the descriptions and examples.

**How to read the examples.** Values are illustrative, not live. A row is
`glyph label: value`. Sparklines/bars are shown here with unicode blocks
(`▁▂▃▅▇█`, `⣀⣤⣶⣿`) standing in for the real Nerd Font drawing.

A token is **bare** unless the metric offers more than one rendering; only then
does it take a `:suffix`. See [TOKEN_GRAMMAR.md](TOKEN_GRAMMAR.md) for the rule.

---

## CPU & memory

`cpu_usage` and `mem_usage` are the only items with a recorded history, so they
are the only ones with a visual menu. The seven suffixed forms below exist for
both — `mem_usage:bar`, `mem_usage:spark`, … mirror `cpu_usage` exactly.

| Token | In config | What it shows | Example row |
| --- | --- | --- | --- |
| `cpu_usage` | yes | CPU utilization, as a percentage. | `CPU usage:  11%` |
| `cpu_usage:bar` | yes | Full bar filling the row, colored by threshold. | `███████░░░` |
| `cpu_usage:spark` | yes | Block sparkline of the recent history. | `▁▂▃▅▇▇▅▃▂▁` |
| `cpu_usage:braille` | yes | Braille sparkline, denser (2 samples per char). | `⣀⣤⣶⣷⣶⣤⣀` |
| `cpu_usage:spark_value` | yes | History spark next to the number. | `CPU usage: ▂▃▅▇ 11%` |
| `cpu_usage:braille_value` | yes | History braille next to the number. | `CPU usage: ⣤⣶⣷ 11%` |
| `cpu_usage:bar_spark` | yes | "Now" bar plus the history spark. | `CPU usage: ███░ ▂▃▅▇` |
| `cpu_usage:bar_braille` | yes | "Now" bar plus the history braille. | `CPU usage: ███░ ⣤⣶⣷` |
| `mem_usage` | yes | RAM utilization, %. Same seven variants as `cpu_usage`; the used/total GB ride in the middle like `disk_usage`. | `Mem usage: 6G / 15G  35%` |
| `cpu_core_max` | yes | The busiest core — `cpu_usage` averages all threads, so one pinned core reads as ~8% on a 12-thread machine while the package heats up. Carries the same braille history strip as `cpu_usage`; the row names the core and is colored per core, not per average. | `Peak core: ⣀⣤⣶⣿ cpu3  100%` |
| `swap_usage` | yes | Swap utilization, % — with the used/total GB column, like `mem_usage` (zram counts as swap). Shown only when swap exists. | `Swap usage:  1.2G / 8G  15%` |
| `cpu_temp` | yes | CPU package temperature. | `CPU temp:  43°C` |
| `cpu_freq` | yes | CPU clock; the turbo state rides along in front. | `CPU freq: Turbo  3.2 GHz` |
| `cpu_turbo` | yes | Turbo/boost state on its own, on/off. | `CPU turbo:  on` |

## Drives

| Token | In config | What it shows | Example row |
| --- | --- | --- | --- |
| `disk_usage` | yes | Filesystem usage, one row per mounted disk. The used/total GB ride in the middle. | `Root: 30G / 98G  32%` |
| `hd_temp` | yes | Disk temperature (SMART), one row per drive. | `Disk Nvme:  31°C` |
| `hd_temp:pair` | yes | The same, two drives per row to save space. | `Nvme: 31°C   Sda: 34°C` |
| `disk_smart:pair` | yes | SMART health verdict per drive, two per row. | `Nvme: OK   Sda: OK` |
| `disk_io` | yes | Read/write throughput of the main disk. | `Read: 0   Write: 4M` |

## GPU

Every vendor's rows are gated on that hardware being present, so listing all
three families costs nothing on a machine that has one of them. AMD reads plain
`amdgpu` sysfs (no library, no fork) and exposes no decoder counter, so it has no
`dec_usage` twin; its fan is RPM, where NVIDIA's is a duty percent.

| Token | In config | What it shows | Example row |
| --- | --- | --- | --- |
| `gpu_nvidia_usage` | yes | NVIDIA GPU utilization, %. | `Gpu usage:  35%` |
| `gpu_nvidia_mem_usage` | yes | NVIDIA VRAM utilization, %. | `Gpu mem usage:  48%` |
| `gpu_nvidia_dec_usage` | yes | NVIDIA video-decoder utilization, %. | `Gpu decoder usage:  0%` |
| `gpu_nvidia_temp` | yes | NVIDIA GPU temperature. | `Gpu temp:  52°C` |
| `gpu_nvidia_fan_speed` | yes | NVIDIA fan, %; `off` when idle at 0. | `Gpu fan speed:  off` |
| `gpu_amd_usage` | yes | AMD GPU utilization, %. | `Radeon usage:  9%` |
| `gpu_amd_mem_usage` | yes | AMD VRAM occupancy (used/total), %. | `Radeon vram usage:  11%` |
| `gpu_amd_temp` | yes | AMD GPU temperature (the `edge` sensor). | `Radeon temp:  48°C` |
| `gpu_amd_fan_speed` | yes | AMD fan in RPM; `off` when idle at 0. | `Radeon fan speed:  off` |
| `gpu_amd_freq` | yes | AMD GPU clock frequency (`sclk`). | `Radeon freq:  144 MHz` |
| `gpu_intel_usage` | yes | Intel iGPU utilization, %. | `Igpu usage:  0%` |
| `gpu_intel_freq` | yes | Intel iGPU clock frequency. | `Igpu freq:  300 MHz` |
| `gpu_intel_dec_usage` | yes | Intel iGPU video-decoder utilization, %. | `Igpu decoder:  0%` |
| `screen_brightness` | yes | Backlight level, %. | `Brightness:  70%` |

## Thermal & fans

`cpu_temp`, `hd_temp` (above) are temperatures too; grouped here in most themes.

| Token | In config | What it shows | Example row |
| --- | --- | --- | --- |
| `fan_speed` | yes | Fan speed in RPM, one row per fan; `off` when stopped. | `Fan1:  off` |
| `fan_speed:pair` | yes | The same, two fans per row. | `Fan1: 2400   Fan2: off` |

## Batteries

| Token | In config | What it shows | Example row |
| --- | --- | --- | --- |
| `battery_sys` | yes | System battery charge, %. The charge/discharge rate (or charge-limit) rides in the middle. | `Battery 0: -8W  71%` |
| `battery_mouse` | yes | Wireless mouse battery, %. | `Logitech Mouse:  55%` |
| `battery_kbd` | yes | Wireless keyboard battery, %. | `Keyboard:  80%` |

## Network

| Token | In config | What it shows | Example row |
| --- | --- | --- | --- |
| `net_speed` | yes | Up/down throughput. By default the interface carrying the default route; with `[network].interfaces` set in the config, one Up/Down pair per configured interface, shown while the interface exists (even with the link down). | `Upload: 2K   Dload: 0` |
| `wifi_signal` | yes | Wi-Fi signal strength, %. | `Signal:  72%` |
| `wifi_ant` | yes | Signal of every antenna on one row, dBm, each colored on its own. | `Antennas:  -61 / -53 dBm` |
| `wifi_ant1` / `wifi_ant2` | yes | Signal of one antenna, dBm. `wifi_ant2` appears only on a radio with a second antenna. | `-61` |
| `wifi_tx` / `wifi_rx` | yes | Link rate per direction, with its MCS (modulation index) and NSS (spatial streams) in the middle. `Wifi TX: MCS 5 NSS 2  1153 Mbit/s` |
| `net_device` | yes | Active network interface name. | `Network: wlan0` |
| `net_ip` | yes | Local IP address. | `IP: 192.168.1.5` |
| `net_device_ip` | yes | Interface and IP together on one row. | `Network: wlan0 - 192.168.1.5` |
| `wan_ip` | yes | External IP, from a JSON file written by an external updater (`pirostats wan-update` on a timer). | `WAN IP: 203.0.113.7` |
| `wan_geo` | yes | Location of the external IP. | `Geo: Moscow, Russia` |
| `wifi_ssid` | yes | Connected Wi-Fi network name. | `Wifi: MyWifi` |
| `wifi_ssid_signal` | yes | SSID and signal together on one row. | `Wifi: MyWifi - 72%` |

## System

| Token | In config | What it shows | Example row |
| --- | --- | --- | --- |
| `uptime` | yes | Time since boot. | `Uptime: 3d 4h` |
| `load_avg` | yes | Load average (1/5/15 min). | `Load avg: 0.82 0.61 0.55` |
| `top_process` | yes | The heaviest CPU process and its share. | `firefox  12%` |
| `system_updates` | yes | Count of pending package updates. | `System updates:  14` |
| `server_check` | yes | Reachability of a configured host. | `Server check:  OK` |

---

## Separators

Between items you can drop a spacer instead of a metric:

- `separator_small` — a thin gap.
- `separator_big` — a wide gap.

They are layout, not data, so they carry no value.
