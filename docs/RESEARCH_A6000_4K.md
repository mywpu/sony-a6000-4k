# Sony a6000（ILCE-6000）4K 可行性與逆向研究報告

> **整理日期**：2026-12-28
> **主要資料來源**：
> - [`ma1co/OpenMemories-Tweak`](https://github.com/ma1co/OpenMemories-Tweak)（[Issue #371](https://github.com/ma1co/OpenMemories-Tweak/issues/371)）
> - [`voxivoid/a6000-qemu`](https://github.com/voxivoid/a6000-qemu)（ILCE-6000 3.21 / CXD90014 全系統模擬器與逆向文件）

---

## 1. 為什麼 `OpenMemories-Tweak` 無法「直接修」出 4K

在 [ma1co/OpenMemories-Tweak#371](https://github.com/ma1co/OpenMemories-Tweak/issues/371) 中，提案者 `donmega187` 推測 Sony a6000 的 4K 支援可能藏在被移除的 1500 筆設定紀錄（deleted records）裡。

實際檢視 `ma1co/OpenMemories-Tweak` 的 [`app/src/main/jni/jni.cpp`](https://github.com/ma1co/OpenMemories-Tweak/blob/master/app/src/main/jni/jni.cpp)：

```cpp
static static_map_entry tweak_map[] = {
    // Keys have to be sorted alphabetically!
    {"language", &tweak_language()},
    {"pal_ntsc_selector", &tweak_pal_ntsc_selector()},
    {"protection", &tweak_protection()},
    {"rec_limit", &tweak_rec_limit()},
    {"rec_limit_4k", &tweak_rec_limit_4k()},
};
```

- `OpenMemories-Tweak` 的本質是修改相機既有的 `Backup.bin` 設定開關。
- `rec_limit_4k` 的用途僅限於解除**原本就支援 4K 錄影機型**的 29 分 59 秒錄影時間限制，並不能替韌體或硬體新增不存在的 4K 編碼管線。
- Issue #371 本身沒有任何 backup property ID、反組譯證據或實機測試紀錄；回覆者 `trader-crows` 也指出考量到 a6000 較弱的硬體效能，即使存在類似模式，效率與果凍效應（rolling shutter）也會極為嚴重。

---

## 2. `voxivoid/a6000-qemu` 模擬器現況與限制

[`voxivoid/a6000-qemu`](https://github.com/voxivoid/a6000-qemu) 是基於 QEMU v10.1.0（TCG）的 **ILCE-6000 韌體 3.21 / CXD90014 全系統模擬器**（fork 自 `Oein/a5000-emulator`）。

### 2.1 目前已完成與未完成項目（摘自 `docs/A6000_ROADMAP.md`）

| 模組 | 狀態 | 說明 |
|---|---|---|
| QEMU 10.1 建置與雙階段開機 | ✅ | stage-1 loader → 從模擬 NAND 讀取原廠 3.21 kernel / initrd |
| 原廠 3.21 kernel、Android init、`stella` WindowServer、相機 UI | ✅ | 可開機至首次設定與拍攝畫面 |
| 按鍵與模式轉盤 | ✅ | 依據 `Backup.bin` 內的 `input.ko` key table 對應（控制轉盤與眼感應器尚未完成） |
| 網頁機身 UI（`tools/camui.py`） | ✅ | 支援即時 LCD 顯示與鍵盤操作 |
| USB（PMCA `info`）、NFC、Wi-Fi Direct（AR6003 模型）、HDMI 1080p、SD 卡 | ✅ | 繼承自平台模型並在 3.21 驗證 |
| 鏡頭、實拍、電源循環、PMCA 安裝 | ⏳ | 裝置模型存在，但尚未在 A6000 上完整重測 |
| **EVF 輸出 + 眼感應器、Live View（無 ISP 模型）、Android/PMCA app runtime** | ⬜ | **尚未實作** |

### 2.2 啟動所需的外部輸入（不包含於倉庫內）

模擬器本身不含 Sony 韌體與機器檔案，使用者必須自備：

1. **Sony 官方更新檔 `Update_ILCE6000V321.exe`**（韌體 3.21；新下載格式需自行擷取 `FirmwareData_ILCE6000V321.dat` 後以 `fwtool.py` 解包）。
2. **使用者自己擁有的 A6000 完整 NAND 備份 `nflasha.bin`**（約 483 MiB，內含 `Backup.bin`、bootloader、出廠校正資料與更新核心）。

### 2.3 3.21 關鍵記憶體配置（已驗證）

- `DDR`：`mem=256M@0x80000000@0 mem=576M@0x9C000000@2`（`secgrp` 位於 `0x90000000–0x9BFFFFFF`）
- `av-cam.bin`：載入於 **PA `0x83541000`**（**VA `0x43541000`** = PA − `0x40000000`，Thumb-2，PIC）
- `vmlinux.bin`：PA `0x80038000`（Linux `3.0.27_nl-rt106`）
- `initrd.img`：PA `0x80628000`
- `kemco.txt`：PA `0x80033000`
- `handoff page`：PA `0x80021000`
- `klog.addr`：PA `0x834E0000`

> **關鍵限制**：由於 QEMU 目前沒有 ISP / live view / 影片編碼模型，模擬器適合用於安全地分析 `av-cam.bin`、選單結構、`Backup.bin` 與暫存器寫入邏輯；**但真正的 4K 感測器讀出與影片編碼仍無法只在模擬器中驗證**。

---

## 3. CXD90014 平台上的 2160p（4K）線索

在 `voxivoid/a6000-qemu` 的 [`docs/reference/RE_HDMI.md`](https://github.com/voxivoid/a6000-qemu/blob/main/docs/reference/RE_HDMI.md)（源自 `Oein/a5000-emulator` 的 CXD90014 平台分析筆記）中，出現了幾處與 **3840×2160 / 2160p** 相關的記錄：

- **VPH 模式暫存器 `VPH+0x410`**：`[18:16]` format 欄位定義包含：
  - `0` = 480i/576i、`1` = 480p/576p、`2` = 1440×1080i、`3` = 1080i、`4` = 720p、`5` = 1080p、**`6` = 2160p**
- **HDMI 色條產生器 `hdmicolo` (`0xF292C000`)**：包含函式 `hdmi_core_set_colorbar_reso_2160p`
- **時序表**：`0x438FD5EC / D814 / DA3C` 對應 `6/2, 6/5, 6/3`（**3840×2160**，2160p **30 / 24 / 25**，H total = `4400 / 5500 / 5280`，註記為 `unused on a5000 [?]`）

> ⚠️ **重要判讀**：上述紀錄屬於 **HDMI TX / VPH 顯示輸出端**的平台參考資料（且尚未在 a6000 3.21 上重新驗證位址與實測結果）。即使 HDMI 控制器或時序表留有 2160p 定義，也**不等於** a6000 的：
> 1. 影像感測器讀出模式支援 4K30/24（無過度發熱或頻寬瓶頸）
> 2. ISP 前後端開發管線支援 4K 吞吐量
> 3. 硬體影片編碼器（H.264/XAVC S）支援 4K 編碼與寫入 SD 卡

---

## 4. 感測器與 ISP 管線分析

### 4.1 影像資料流（`docs/reference/RE_SENSOR_ISP.md`）

平台參考文件描述的管線結構如下：

```text
Sensor (write-only P2S @ 0xF3C00300, IRQ 38)
  ──SubLVDS──▶ SubLVDS PHY (0xF292B000)
  ──▶ SIF (sync-code rx, 0xF3122000/0xF3123000)
  ──▶ CamCore front-end unit 0 (0xF3000000) / unit 1 (0xF3100000), Pig IRQ 36/37
  ──▶ AIF write ch 3–5 / 9–11 ──▶ DRAM / on-chip SRAM
  ──▶ Develop/YC (0xF3020000), OPD/stats (0xF3030000, IRQ 67–72), resize/filter
  ──▶ YC buffer ──▶ VDF / VPH (display/HDMI) & video encoder
```

- 感測器控制（P2S）為**單向寫入（write-only）**，無 sensor ID 讀回。
- 感測器參考文件針對 `a5000` 的 `IMX156` 韌體 1.10 分析；a6000 的具體感測器型號、暫存器表與驅動模式（drive modes）需在其自身 3.21 `av-cam.bin` 中確認。

### 4.2 A6000 3.21 已實機驗證的 ISP 區塊（`0xF3200000` 偏移）

`voxivoid/a6000-qemu` 的 [`docs/A6000_ISP_REGISTER_MAP.md`](https://github.com/voxivoid/a6000-qemu/blob/main/docs/A6000_ISP_REGISTER_MAP.md) 與 [`docs/A6000_LOOK_MOD_ISP.md`](https://github.com/voxivoid/a6000-qemu/blob/main/docs/A6000_LOOK_MOD_ISP.md) 已透過 `/dev/mem` + `mmap` 在實機（FW 3.21）驗證以下區塊可讀寫且即時生效：

| 偏移（相對 `0xF3200000`） | 大小 / 格式 | 狀態 | 說明 |
|---|---|---|---|
| `+0x15300` | `0x180`（96 × u32，0..1023） | **[V] 已驗證** | **Gamma 表**（live view、靜態與錄影共用），寫入函式 `0x43b67414` |
| `+0x15500..+0x1552c` | 12 words（3×3 s16 Q10） | **[V] 已驗證** | **色彩矩陣**（row sum = 1024），寫入函式 `0x43b675e0` |
| `+0x156ac/b0/bc/c0` | 暫存器 | **[V] 已驗證** | 飽和度增益（setter `0x43b69312`） |
| `+0x15c10..+0x15c18` | 3 × u16 | **[V] 已驗證** | 銳利度（edge enhancement）增益，setter `0x43b68c88` |
| `+0x15d00..+0x15d44` | 18 regs | **[S] 靜態分析** | 3D-LUT 控制暫存器（`+0x15d40` 寫入致能） |
| `+0x16200..+0x16dff` | 12 × `0x100` | **[?]** | 候選 2D / hue LUT |
| `+0x17000..+0x17800` | 8 banks（1620 bytes） | **[S] 靜態分析** | 3D LUT banks（5×9×9 YCbCr deltas） |

#### 已驗證的函式凍結補丁（僅 RAM，重開機恢復）

| 功能 | PA（VA − `0x40000000`） | 原廠 bytes | 凍結補丁（`bx lr`） |
|---|---|---|---|
| Gamma writer | `0x83b67414` | `00 f5 a8 30` | `70 47 a8 30` |
| Matrix setter | `0x83b675e0` | `70 b5 0c 46` | `70 47 0c 46` |

> **關於 Picture Profile（PP）**：`docs/A6000_PICTURE_PROFILE_ISP_PLAN.md` 已明確確認 **a6000 的 `av-cam.bin` 完全沒有內建 Sony PP / S-Log / Knee 引擎**（與 a6300 不同，a6300 有 `EC_Gamma.cpp` / `job_EC_CalcCaptureGamma`），但因為底層 Gamma SRAM 與色彩矩陣相同，可透過外部工具寫入自訂曲線（例如 S-Log2 / S-Log3 / LogC3）。

### 4.3 選單與 UI 逆向（`docs/A6000_MENU_INSERT.md`）

- `share/app/string_english.uxc` 是跨機型共用的字串表，因此**已經包含完整的 PP 字串**（`Picture Profile`、`PP1..PP7`、`S-Log2`、`Cine1..4` 等）——但這**不代表功能存在**。
- `viewUnified2.so` 中的 Creative Style 選擇表（`.data` `0x4bc938`，19 items）已在模擬器與實機透過 `/proc/<im.elf pid>/mem` 成功將文字從 `Sepia` 改為 `PP1`（僅 RAM，重開機恢復）。

---

## 5. 可行性總評

| 目標 | 可行性 | 理由 |
|---|---|---|
| **單靠 `OpenMemories-Tweak` 開啟 4K 內錄** | 極低（目前不可行） | 無已知設定旗標，且無證據顯示 a6000 韌體內含可啟用的 4K 內錄管線 |
| **驗證 HDMI 是否存在 2160p 輸出模式** | 低～中（值得逆向確認） | `RE_HDMI.md` 顯示共用平台有 2160p 時序表，可在 a6000 3.21 `av-cam.bin` 搜尋並比對，但仍需實機確認硬體時脈與輸出能力 |
| **實作 a6000 內部 4K 影片編碼（XAVC S / H.264）** | 極低 | 缺乏 4K 編碼硬體/韌體實證；就算強行改寫感測器與編碼參數，也受限於 BIONZ X 早期世代頻寬、散熱與緩衝區大小 |
| **延伸 `a6000-qemu` 的自訂影像管線（S-Log / 自訂色彩矩陣 / 選單）** | **高（已部分實機驗證）** | `mods/look/` 已證明 Gamma SRAM、3×3 矩陣、銳利度與 RAM 選單文字替換在 FW 3.21 上運作正常 |

---

## 6. 建議的後續研究路線圖

若之後備妥 `Update_ILCE6000V321.exe`（僅需官方更新檔即可進行靜態逆向）與/或個人實機的 `nflasha.bin`，建議依序執行：

1. **靜態掃描 3.21 `av-cam.bin` 中的錄影模式與解析度表**
   - 搜尋與 `3840`、`2160`、`1920`、`1080`、`XAVC`、`AVCHD`、`Movie`、`VPH`、`hdmi_core_set_colorbar_reso_2160p` 對應的 PIC 參照與函式。
   - 確認 `RE_HDMI.md` 中的 2160p 時序表在 a6000 3.21 中是否存在、是否被任何執行路徑引用。
2. **唯讀比對 `Backup.bin` 設定表**
   - 針對 OpenMemories-Tweak Issue #371 提到的「被移除設定紀錄」，以唯讀工具檢查所有與錄影格式/碼率/HDMI 輸出相關的已知與未知欄位（**不盲目寫入未知欄位**）。
3. **延伸 `mods/look/`（務實且高價值的替代路線）**
   - 確認 `0x1550c` 色彩矩陣與 `0x15300` Gamma 的先後順序。
   - 逆向 `0x17000..0x17800` 3D LUT banks 寫入路徑，達成接近 a6300 Picture Profile 的色調/色域控制。
   - 若要進行實機測試，建議先評估 1080p 畫質最佳化（Gamma / Matrix / 銳利度控制）與錄影時限解除，而非直接追求未經證實的 4K 內錄。

---

## 參考來源

- [ma1co/OpenMemories-Tweak#371](https://github.com/ma1co/OpenMemories-Tweak/issues/371)
- [ma1co/OpenMemories-Tweak `jni.cpp`](https://github.com/ma1co/OpenMemories-Tweak/blob/master/app/src/main/jni/jni.cpp)
- [voxivoid/a6000-qemu `README.md`](https://github.com/voxivoid/a6000-qemu/blob/main/README.md)
- [voxivoid/a6000-qemu `data/README.md`](https://github.com/voxivoid/a6000-qemu/blob/main/data/README.md)
- [voxivoid/a6000-qemu `docs/A6000_ROADMAP.md`](https://github.com/voxivoid/a6000-qemu/blob/main/docs/A6000_ROADMAP.md)
- [voxivoid/a6000-qemu `docs/A6000_ISP_REGISTER_MAP.md`](https://github.com/voxivoid/a6000-qemu/blob/main/docs/A6000_ISP_REGISTER_MAP.md)
- [voxivoid/a6000-qemu `docs/A6000_LOOK_MOD_ISP.md`](https://github.com/voxivoid/a6000-qemu/blob/main/docs/A6000_LOOK_MOD_ISP.md)
- [voxivoid/a6000-qemu `docs/A6000_PICTURE_PROFILE_ISP_PLAN.md`](https://github.com/voxivoid/a6000-qemu/blob/main/docs/A6000_PICTURE_PROFILE_ISP_PLAN.md)
- [voxivoid/a6000-qemu `docs/A6000_MENU_INSERT.md`](https://github.com/voxivoid/a6000-qemu/blob/main/docs/A6000_MENU_INSERT.md)
- [voxivoid/a6000-qemu `docs/reference/RE_HDMI.md`](https://github.com/voxivoid/a6000-qemu/blob/main/docs/reference/RE_HDMI.md)
- [voxivoid/a6000-qemu `docs/reference/RE_SENSOR_ISP.md`](https://github.com/voxivoid/a6000-qemu/blob/main/docs/reference/RE_SENSOR_ISP.md)
