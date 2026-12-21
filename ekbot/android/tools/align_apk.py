"""APK hizalayıcı (zipalign karşılığı).

Android 11 ve sonrası, sıkıştırılmamış `resources.arsc` dosyasının
4 bayta hizalı başlamasını şart koşar; aksi halde kurulum
reddedilir. Yerel dosya başlığındaki "extra" alanına dolgu
eklenerek her sıkıştırılmamış girdinin veri başlangıcı hizaya
getirilir.

Girdi verisi olduğu gibi kopyalanır; yalnızca dolgu eklenir.
Kullanım: python3 align_apk.py girdi.apk cikti.apk
"""

from __future__ import annotations

import struct
import sys
import zipfile

LOCAL_HEADER = b"PK\x03\x04"
CENTRAL_HEADER = b"PK\x01\x02"
END_HEADER = b"PK\x05\x06"

STORED_ALIGNMENT = 4
NATIVE_LIBRARY_ALIGNMENT = 4096


def alignment_for(name: str, method: int) -> int:
    if method != zipfile.ZIP_STORED:
        return 1

    if name.endswith(".so"):
        return NATIVE_LIBRARY_ALIGNMENT

    return STORED_ALIGNMENT


def read_entries(path: str) -> list[dict]:
    entries: list[dict] = []

    with zipfile.ZipFile(path) as archive:
        infos = archive.infolist()

    with open(path, "rb") as handle:
        for info in infos:
            if info.flag_bits & 0x08:
                raise SystemExit(
                    "Bu APK veri tanımlayıcısı kullanıyor; "
                    "hizalama desteklenmiyor."
                )

            handle.seek(info.header_offset)
            header = handle.read(30)

            if header[:4] != LOCAL_HEADER:
                raise SystemExit("Bozuk yerel başlık: " + info.filename)

            name_length = struct.unpack("<H", header[26:28])[0]
            extra_length = struct.unpack("<H", header[28:30])[0]

            handle.seek(info.header_offset + 30 + name_length + extra_length)
            data = handle.read(info.compress_size)

            entries.append({
                "info": info,
                "header": header,
                "name": info.filename.encode("utf-8"),
                "data": data,
            })

    return entries


def write_aligned(entries: list[dict], target: str) -> int:
    padded = 0

    with open(target, "wb") as handle:
        offsets: list[int] = []

        for entry in entries:
            info = entry["info"]
            name = entry["name"]

            alignment = alignment_for(info.filename, info.compress_type)

            position = handle.tell()
            data_start = position + 30 + len(name)

            padding = 0

            if alignment > 1 and data_start % alignment:
                padding = alignment - (data_start % alignment)
                padded += 1

            offsets.append(position)

            header = bytearray(entry["header"])
            struct.pack_into("<H", header, 28, padding)

            handle.write(bytes(header))
            handle.write(name)
            handle.write(b"\x00" * padding)
            handle.write(entry["data"])

        directory_start = handle.tell()

        for entry, offset in zip(entries, offsets):
            info = entry["info"]
            name = entry["name"]

            # "version made by" tek alandır: üst bayt sistem,
            # alt bayt sürüm.
            made_by = (info.create_system << 8) | (
                info.create_version & 0xFF
            )

            handle.write(
                CENTRAL_HEADER
                + struct.pack(
                    "<HHHHIIIIHHHHHII",
                    made_by,
                    info.extract_version,
                    info.flag_bits,
                    info.compress_type,
                    dos_time(info),
                    info.CRC,
                    info.compress_size,
                    info.file_size,
                    len(name),
                    0,
                    0,
                    0,
                    info.internal_attr,
                    info.external_attr,
                    offset,
                )
                + name
            )

        directory_end = handle.tell()

        handle.write(
            END_HEADER
            + struct.pack(
                "<HHHHIIH",
                0,
                0,
                len(entries),
                len(entries),
                directory_end - directory_start,
                directory_start,
                0,
            )
        )

    return padded


def dos_time(info: zipfile.ZipInfo) -> int:
    year, month, day, hour, minute, second = info.date_time

    date = ((max(year - 1980, 0)) << 9) | (month << 5) | day
    time = (hour << 11) | (minute << 5) | (second // 2)

    return (date << 16) | time


def main() -> None:
    if len(sys.argv) < 3:
        raise SystemExit("kullanım: align_apk.py girdi.apk cikti.apk")

    entries = read_entries(sys.argv[1])
    padded = write_aligned(entries, sys.argv[2])

    print(f"hizalandı: {len(entries)} girdi, {padded} dolgu")


if __name__ == "__main__":
    main()
