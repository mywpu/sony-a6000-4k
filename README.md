# Sony a6000 4K Research

針對 **Sony a6000（ILCE-6000，CXD90014，韌體 3.21）** 是否能透過逆向工程、`OpenMemories-Tweak` 或 `voxivoid/a6000-qemu` 模擬器研究與解鎖 **4K 錄影 / 進階影像管線功能** 的技術研究與可行性整理。

> ⚠️ **法律與安全聲明**
> - 本專案**不包含任何 Sony 韌體、二進位檔或相機 NAND 傾印（dump）**。
> - 相機 NAND 備份含有序號、裝置名稱與 Wi-Fi 設定等個人資料，請務必保留於本機（已加入 `.gitignore`），**切勿上傳或提交至 GitHub**。
> - 所有對實機的 `/dev/nflasha` 操作**僅限唯讀備份**；切勿對 `/dev/nflasha*` 寫入，避免變磚。

## 核心結論（TL;DR）

| 項目 | 目前結論 | 依據 |
|---|---|---|
| **直接修改 `OpenMemories-Tweak` 開啟 4K** | ❌ 不可行 | [`jni.cpp`](https://github.com/ma1co/OpenMemories-Tweak/blob/master/app/src/main/jni/jni.cpp) 僅有 `rec_limit_4k`（解除既有 4K 機型的 29:59 錄影時限），不包含 4K 編碼或管線功能 |
| **a6000 是否存在隱藏的 4K 設定紀錄** | ❓ 尚未證實 | [OpenMemories-Tweak#371](https://github.com/ma1co/OpenMemories-Tweak/issues/371) 僅為猜測，目前無已知 backup property ID 或實機驗證 |
| **CXD90014 平台是否有 2160p 相關痕跡** | ⚠️ 僅在 HDMI 參考筆記中出現 | [`RE_HDMI.md`](https://github.com/voxivoid/a6000-qemu/blob/main/docs/reference/RE_HDMI.md) 記錄了 `VPH+0x410` format `6 = 2160p` 與 `3840×2160` 30/24/25 時序表，但屬跨機型參考資料且為 HDMI 輸出端，**不代表內錄編碼支援 4K** |
| **能否直接用 `a6000-qemu` 驗證 4K 錄影** | ❌ 目前不行 | [`a6000-qemu`](https://github.com/voxivoid/a6000-qemu) 需要使用者自備 `Update_ILCE6000V321.exe` 與實機 NAND dump 才能啟動，且目前尚未實作 **ISP / live view / 錄影模型** |
| **目前在 a6000 3.21 上已驗證可用的影像改機** | ✅ 已驗證（僅 RAM / 暫存器） | `a6000-qemu` 的 `mods/look/` 已在實機驗證 **Gamma SRAM (`0xF3215300`)**、**3×3 色彩矩陣 (`0xF321550C..0xF321552C`)**、**銳利度 (`0xF3215C10..0xF3215C18`)** 與**選單文字替換**（重開機即恢復原廠） |

## 文件目錄

- [`docs/RESEARCH_A6000_4K.md`](docs/RESEARCH_A6000_4K.md)：完整技術研究與可行性報告（含 `OpenMemories-Tweak`、`a6000-qemu` 架構、ISP 暫存器地圖、HDMI 2160p 時序發現、以及後續研究路線圖）。
- [`docs/QEMU_VERIFICATION.md`](docs/QEMU_VERIFICATION.md)：QEMU 10.1.0 `sony-a6000` 建置與無頭啟動實測紀錄，以及 `cxd90014-vph` / `cxd90014-hdmi` 模型分析。
- [`scripts/setup_env.sh`](scripts/setup_env.sh)：檢查建置環境、複製 `voxivoid/a6000-qemu` 與 `ma1co/fwtool.py`（至 `vendor/`，已忽略）、建置 `qemu-system-arm` 與由唯讀 NAND dump 準備模擬 NAND。
- [`scripts/verify_qemu.sh`](scripts/verify_qemu.sh)：免韌體的無頭 QEMU 煙霧測試腳本，驗證 `sony-a6000` 機型、4× Cortex-A5 CPU、mode-dial、HDMI 與核心 QOM 裝置。
- [`scripts/extract_updater.py`](scripts/extract_updater.py)：從 Sony 官方 `Update_ILCE6000V321.exe` 擷取 `FirmwareData_ILCE6000V321.dat`（驗證 UFU magic、輸出 SHA-256），並可選擇自動呼叫 `fwtool.py` 解包。
- [`tools/readonly_scan.py`](tools/readonly_scan.py)：**純唯讀**分析工具（僅使用 Python 標準函式庫），支援字串掃描、CXD90014 `3840×2160` 時序表特徵搜尋、`Backup.bin` 摘要與差異比對。
- [`tests/test_readonly_scan.py`](tests/test_readonly_scan.py)：以合成測試資料驗證工具功能的單元測試。

## 快速使用

### 1. 檢查環境、建置與驗證 `a6000-qemu`

```bash
./scripts/setup_env.sh --check          # 檢查工具鏈、倉庫與輸入檔案
./scripts/setup_env.sh --install-deps   # 安裝 Ubuntu/WSL2 建置套件（含 gcc-arm-none-eabi）
./scripts/setup_env.sh --clone          # 複製 voxivoid/a6000-qemu 與 ma1co/fwtool.py 至 vendor/
./scripts/setup_env.sh --build-qemu     # 建置 qemu-system-arm
./scripts/verify_qemu.sh                # 無頭驗證 sony-a6000 機型與裝置初始化
```

準備好你自己的唯讀 NAND 備份後（例如 `dumps/nflasha.bin`）：

```bash
./scripts/setup_env.sh --provision dumps/nflasha.bin
```

### 2. 解包官方 3.21 更新檔

將 `Update_ILCE6000V321.exe` 放在 `firmware/` 後：

```bash
python3 scripts/extract_updater.py firmware/Update_ILCE6000V321.exe --fwtool-dir vendor/fwtool.py
```

### 3. 唯讀韌體與 `Backup.bin` 分析

```bash
# 搜尋 4K / 2160p / XAVC / HDMI / Picture Profile 相關字串
python3 tools/readonly_scan.py strings firmware/unpacked/.../av-cam.bin

# 搜尋 CXD90014 3840x2160 / CEA-861 H-total 時序表特徵
python3 tools/readonly_scan.py timing firmware/unpacked/.../av-cam.bin

# 唯讀檢視 Backup.bin 摘要（不輸出序號 / Wi-Fi 等個資）
python3 tools/readonly_scan.py backup-info dumps/Backup.bin

# 比對兩份 Backup.bin 差異區段（預設不印出原始位元組）
python3 tools/readonly_scan.py backup-diff dumps/Backup_A.bin dumps/Backup_B.bin
```

所有子指令皆支援 `--json` 輸出格式。

### 4. 執行單元測試

```bash
python3 -m unittest discover -s tests -v
```

## 主要參考專案

- [ma1co/OpenMemories-Tweak](https://github.com/ma1co/OpenMemories-Tweak)（[Issue #371](https://github.com/ma1co/OpenMemories-Tweak/issues/371)）
- [voxivoid/a6000-qemu](https://github.com/voxivoid/a6000-qemu)（forked from [Oein/a5000-emulator](https://github.com/Oein/a5000-emulator)）
- [ma1co/fwtool.py](https://github.com/ma1co/fwtool.py)
- [ma1co/Sony-PMCA-RE](https://github.com/ma1co/Sony-PMCA-RE)
