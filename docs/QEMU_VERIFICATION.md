# QEMU `sony-a6000` 建置與無頭驗證紀錄

> **驗證日期**：2026-12-28
> **環境**：Ubuntu 24.04（4 vCPU / 15 GiB RAM），透過 `./scripts/setup_env.sh --install-deps --clone --build-qemu` 建置。

---

## 1. 建置結果

- 上游倉庫：`voxivoid/a6000-qemu` + `ma1co/fwtool.py`（安裝 `pycryptodomex`、`pyyaml`）
- QEMU 版本：`QEMU emulator version 10.1.0 (v10.1.0-dirty)`
- 目標執行檔：`vendor/a6000-qemu/qemu/build/qemu-system-arm`（2058/2058 targets 編譯並連結成功）
- 註冊機型：`sony-a6000 — Sony ILCE-6000 (CXD90014, Cortex-A5 MPCore)`

---

## 2. 無頭（Headless）執行驗證

執行 `./scripts/verify_qemu.sh`（使用 64-byte ARM 空迴圈假 kernel 與 `-S` 暫停模式，不需 Sony 韌體即可驗證機型與裝置樹初始化）：

- **CPU 配置**：4 × `cortex-a5`（`CPU #0` ~ `CPU #3`）
- **模式轉盤屬性**：`-M mode-dial=10` 正確載入為 `Movie (position 10)`，`qom-get /machine mode-dial` 回傳 `"10"`
- **HDMI 屬性**：`-M hdmi=on` 正確啟用，`qom-get /machine hdmi` 回傳 `true`
- **已掛載之核心 QOM 裝置**：
  - `hdmi-tx`（`cxd90014-hdmi`）
  - `cec`（`cxd90014-cec`）
  - `usbhdc`（`cxd90014-usbhdc`）
  - `ar6003`（`ar6003-sdio`）
  - `fbview`（`a6k-fbview`）

---

## 3. 與 4K / HDMI 相關的 QEMU 模型發現

檢視 `vendor/a6000-qemu/qemu-overlay/hw/display/cxd90014_vph.c` 與 `cxd90014_hdmi.c`：

1. **VPH HDMI 輸出解析度支援 12-bit 寬高**：
   `vph_hdmi_update()` 直接從 `VPH+0x454` 讀取 12-bit 寬度與高度（`W = R(0x454) & 0xfff`，`H = (R(0x454) >> 16) & 0xfff`，最大 4095×4095），並從 `VPH+0x410[18:16]` 判斷交錯掃描格式。這代表**模擬器的顯示輸出端本身可容納 `3840×2160` 畫面**。
2. **自訂 EDID 測試能力**：
   `cxd90014-hdmi` 預設回報一組通用 `1920x1080p60` EDID（`hdmi_default_edid()`），但支援透過 `-M hdmi-edid=FILE` 提供自訂的 128/256-byte EDID 檔案。日後具備實機 NAND 與 3.21 韌體時，可餵入支援 4K 的 EDID 並開啟 `-trace 'cxd90014_hdmi_*'`，直接觀察原廠 `hdmi.ko` / `av-cam.bin` 在連線 4K 螢幕時的協商行為與 AVI InfoFrame VIC 值。

---

## 4. 尚未完成的最後一步（需使用者提供實機資料）

因法律與隱私規範，本專案與模擬器不包含：
1. Sony 官方 `Update_ILCE6000V321.exe`
2. 實體 A6000 傾印出的唯讀 NAND 備份 `nflasha.bin`（含 `Backup.bin`）

待備妥這兩份檔案後，依序執行：

```bash
python3 scripts/extract_updater.py firmware/Update_ILCE6000V321.exe --fwtool-dir vendor/fwtool.py
./scripts/setup_env.sh --provision dumps/nflasha.bin
```

即可在本機（或此 VM 環境）啟動完整的 Sony a6000 3.21 系統，並以 `tools/readonly_scan.py` 對解包後的 `av-cam.bin` 與 `Backup.bin` 執行唯讀掃描。
