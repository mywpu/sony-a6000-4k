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

## 主要參考專案

- [ma1co/OpenMemories-Tweak](https://github.com/ma1co/OpenMemories-Tweak)（[Issue #371](https://github.com/ma1co/OpenMemories-Tweak/issues/371)）
- [voxivoid/a6000-qemu](https://github.com/voxivoid/a6000-qemu)（forked from [Oein/a5000-emulator](https://github.com/Oein/a5000-emulator)）
- [ma1co/fwtool.py](https://github.com/ma1co/fwtool.py)
- [ma1co/Sony-PMCA-RE](https://github.com/ma1co/Sony-PMCA-RE)
