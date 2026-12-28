import struct
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))
sys.path.insert(0, str(ROOT / "scripts"))

import extract_updater
import readonly_scan


class TestReadonlyToolkit(unittest.TestCase):
    def test_scan_strings_ascii_and_utf16(self):
        payload = b"\x00" * 16 + b"hdmi_core_set_colorbar_reso_2160p" + b"\x00" * 16 + "XAVC".encode("utf-16-le")
        res = readonly_scan.scan_strings(payload, ["2160p", "XAVC"], va_base=0x43541000)
        self.assertIn("2160p", res)
        self.assertEqual(res["2160p"][0]["encoding"], "ascii")
        self.assertEqual(res["2160p"][0]["va"], f"0x{0x43541000 + 16 + 28:08x}")
        self.assertIn("XAVC", res)
        self.assertEqual(res["XAVC"][0]["encoding"], "utf-16le")

    def test_scan_timing_tables_u16_and_u32(self):
        blob_u16 = b"\x00" * 8 + struct.pack("<HHHH", 3840, 2160, 4400, 2242) + b"\x00" * 8
        hits_u16 = readonly_scan.scan_timing_tables(blob_u16, va_base=0x43541000)
        self.assertEqual(len(hits_u16), 1)
        self.assertEqual(hits_u16[0]["element_size"], 2)
        self.assertEqual(hits_u16[0]["matched_h_totals"], [4400])

        blob_u32 = b"\x00" * 4 + struct.pack("<IIII", 3840, 2160, 5500, 2242) + b"\x00" * 4
        hits_u32 = readonly_scan.scan_timing_tables(blob_u32, va_base=None)
        self.assertEqual(len(hits_u32), 1)
        self.assertEqual(hits_u32[0]["element_size"], 4)
        self.assertEqual(hits_u32[0]["matched_h_totals"], [5500])

    def test_backup_info_and_diff(self):
        a = b"BIN!" + b"\x00" * 12 + b"\x01\x02\x03" + b"\x00" * 10
        b = b"BIN!" + b"\x00" * 12 + b"\x01\x09\x03" + b"\x00" * 10
        info = readonly_scan.inspect_backup(a)
        self.assertTrue(info["has_bin_marker"])
        self.assertEqual(info["size_bytes"], len(a))

        diff = readonly_scan.diff_backups(a, b, show_bytes=False)
        self.assertEqual(diff["differing_bytes"], 1)
        self.assertEqual(len(diff["ranges"]), 1)
        self.assertNotIn("a_hex", diff["ranges"][0])

        diff_hex = readonly_scan.diff_backups(a, b, show_bytes=True)
        self.assertEqual(diff_hex["ranges"][0]["a_hex"], "02")
        self.assertEqual(diff_hex["ranges"][0]["b_hex"], "09")

    def test_extract_dat_synthetic(self):
        dat_name = "FirmwareData_ILCE6000V321.dat"
        payload = extract_updater.DAT_MAGIC + b"TEST_PAYLOAD_DATA"
        fake_exe = (
            b"HEADER"
            + struct.pack("<I", len(payload))
            + dat_name.encode("utf-16-le")
            + b"PAD"
            + payload
            + b"TAIL"
        )
        with tempfile.TemporaryDirectory() as tmp:
            exe_path = Path(tmp) / "Update.exe"
            out_path = Path(tmp) / dat_name
            exe_path.write_bytes(fake_exe)
            offset, size = extract_updater.extract_dat(exe_path, out_path, dat_name=dat_name)
            self.assertEqual(size, len(payload))
            self.assertEqual(out_path.read_bytes(), payload)
            self.assertGreater(offset, 0)


if __name__ == "__main__":
    unittest.main()
