#!/usr/bin/env python3
"""Build the French localization of DM-IMU-Upper 1.0.0.2.

The vendor application is a .NET 6 WPF single-file bundle.  This builder:

* translates the static BAML labels;
* makes the principal Grid rows/columns responsive;
* rebuilds the .NET #US heap for the strings emitted by the application code;
* relocates the complete metadata block so the French messages are not
  constrained to the byte length of their Chinese originals;
* grows the embedded assembly and updates the .NET bundle manifest.

The input executable is only read.  A new executable is always produced.
The user-visible Windows version metadata is normalized to the vendor release
number 1.0.0.2 (the original Windows resource still reported 1.0.0.0).
"""

from __future__ import annotations

import argparse
import math
import shutil
import struct
from pathlib import Path

import dnfile
import pefile
from dncil.cil.body.reader import read_method_body_from_bytes

from baml_patch import replace_baml_string, replace_equal_size
from dotnet_bundle_extract import BUNDLE_MARKER, Reader, parse_bundle


SOFTWARE_VERSION = "1.0.0.2"
OUTPUT_EXE_NAME = f"DM_Upper_FR_v{SOFTWARE_VERSION}.exe"


STATIC_TRANSLATIONS = {
    # Main window.
    "固件发行时间": "Date FW",
    "固件BL.VER": "FW BL.VER",
    "固件AP.VER": "FW AP.VER",
    "串口助手": "Terminal",
    "IMU助手": "Assistant",
    "IMU分析": "Analyse",
    "解析协议": "Protocole",
    "刷新串口": "Actualiser",
    "发行时间": "Date FW",
    "读取版本": "Version",
    "选择固件": "Choisir",
    "升级固件": "MAJ FW",
    "串口号": "Port COM",
    "波特率": "Débit",
    "数据位": "Données",
    "停止位": "Arrêt",
    "校验位": "Parité",
    "关于": "Infos",

    # IMU assistant.
    "数据输出间隔(ms)": "Intervalle données",
    "目标温度设置": "Réglage temp.",
    "陀螺零偏校准": "Calib. gyro",
    "加计六面校准": "Calib. accel.",
    "磁计椭球校准": "Calib. magn.",
    "加速度输出": "Sortie accél.",
    "角速度输出": "Vitesse angl.",
    "欧拉角输出": "Angles Euler",
    "四元数输出": "Quaternion",
    "加速度X轴": "Accél. axe X",
    "加速度Y轴": "Accél. axe Y",
    "加速度Z轴": "Accél. axe Z",
    "角速度X轴": "Gyro axe X",
    "角速度Y轴": "Gyro axe Y",
    "角速度Z轴": "Gyro axe Z",
    "加计平稳": "Accel stable",
    "陀螺平稳": "Gyro stable",
    "当前温度": "Température",
    "输出间隔": "Intervalle",
    "CAN设置": "Cfg CAN",
    "目标温度": "Cible",
    "清空数据": "Effacer",
    "导出数据": "Exporter",
    "加载模型": "Charger",
    "设置模式": "Mode config",
    "保存参数": "Sauver param",
    "更多设置": "Options...",
    "这里没有东西不用看了": "Aucun réglage ici.",
    "USB输出": "USB",
    "485输出": "RS485",
    "CAN输出": "CAN",
    "VOFA输出": "VOFA",
    "温控": "Thermo",
    "重启": "Reset",
    "设置": "OK",
    "后": "AR",
    "下": "Bas",
    "前": "AV",
    "左": "G",
    "右": "D",
    "上": "Ht",

    # Serial terminal.
    "清空接收区": "Vider RX",
    "显示发送": "Afficher TX",
    "显示接收": "Afficher RX",
    "开关Hex显示": "Affichage Hex",
    "Hex显示": "Hex actif",
    "开关时间戳": "Horodatage",
    "时间戳": "Horodat.",
    "编码设置": "Encodage",
    "连续发送": "Auto",
    "发送历史": "Historique",
    "载入文件": "Fichier",
    "快捷指令": "Raccourci",
    "保存指令": "Sauver cmd",
    "读取指令": "Charger cmd",
    "清除全部": "Effacer",
    "发送": "Envoi",
    "追加": "Ajout",
    "清空": "Vider",
    "间隔": "Délai",
    "备注": "Note",
    "接收": "Reçu",

    # Analysis page (disabled by the vendor application at present).
    "零偏测试": "Test biais",
    "总计时时长(s)": "Durée totale(s)",
    "当前计时": "Temps actuel",
    "原始Yaw": "Yaw init",
    "原始Pitch": "Pitch init",
    "原始Roll": "Roll init",
    "当前Yaw": "Yaw act.",
    "当前Pitch": "Pitch act.",
    "当前Roll": "Roll act.",
    "计时": "Chrono",

    # Static English text in the vendor UI.
    "Designed by Damiao-Tech": "Conçu par Damiao-Tech",
}


DYNAMIC_TRANSLATIONS = {
    "请打开串口": "Veuillez ouvrir le port série",
    "请进入设置模式": "Veuillez passer en mode configuration",
    "发送加速度计六面校准指令": "Commande d’étalonnage 6 faces de l’accéléromètre envoyée",
    "发送陀螺仪静态校准指令": "Commande d’étalonnage statique du gyroscope envoyée",
    "发送设置目标温度指令": "Commande de température cible envoyée",
    "加速度输出控制: ": "Sortie de l’accéléromètre : ",
    "角速度输出控制:": "Sortie de la vitesse angulaire : ",
    "欧拉角输出控制:": "Sortie des angles d’Euler : ",
    "温控状态:": "Régulation thermique : ",
    "四元数输出控制:": "Sortie du quaternion : ",
    "切换到 485 输出": "Sortie RS485 sélectionnée",
    "切换到 CAN 输出": "Sortie CAN sélectionnée",
    "切换到 USB 输出": "Sortie USB sélectionnée",
    "切换到 VOFA 输出": "Sortie VOFA sélectionnée",
    "加速度图表刷新": "Graphique de l’accélération actualisé",
    "角速度图表刷新": "Graphique du gyroscope actualisé",
    "欧拉角图表刷新": "Graphique des angles d’Euler actualisé",
    "保存参数": "Paramètres enregistrés",
    "无追加": "Aucun ajout",
    "发送内容为空": "Aucune donnée à envoyer",
    "串口设备断开": "Périphérique série déconnecté",
    "串口设备已连接": "Périphérique série connecté",
    "请开启串口": "Veuillez ouvrir le port série",
    "快捷指令1": "Commande rapide 1",
    "快捷指令2": "Commande rapide 2",
    "快捷指令3": "Commande rapide 3",
    "快捷指令4": "Commande rapide 4",
    "快捷指令5": "Commande rapide 5",
    "快捷指令6": "Commande rapide 6",
    "快捷指令7": "Commande rapide 7",
    "请输入正确发送间隔": "Saisissez un intervalle d’envoi valide",
    "串口拒绝访问": "Accès au port série refusé",
    "串口号不存在": "Port série introuvable",
    "该串口号波特率超出范围": "Débit hors plage pour ce port série",
    "文本文件 (*.txt)|*.txt": "Fichiers texte (*.txt)|*.txt",
    "读取Hex文件时发生错误": "Erreur de lecture du fichier hexadécimal",
    "串口号为空": "Aucun port série sélectionné",
    "关闭": "Fermer",
    "成功开启串口": "Port série ouvert",
    "启动": "Ouvrir",
    "关闭串口": "Fermer le port",
    "选择固件": "Sélectionner le firmware",
    "二进制文件 (*.bin)|*.bin": "Fichiers binaires (*.bin)|*.bin",
    "选择完成 长度: ": "Fichier sélectionné — taille : ",
    "修改CAN ID 为 ": "Identifiant CAN défini à ",
    "修改MST ID 为 ": "Identifiant MST défini à ",
    "修改目标温度为 ": "Température cible définie à ",
    "修改输出间隔为 ": "Intervalle de sortie défini à ",
    "成功载入文本文件": "Fichier texte chargé",
    "刷新串口号": "Liste des ports actualisée",
    "选中固件为空": "Aucun firmware sélectionné",
    "检测到版本信息帧": "Trame d’information de version détectée",
    "固件未加版本信息": "Le firmware ne contient aucune information de version",
    "等待升级应答超时": "Délai dépassé en attente de la réponse de mise à jour",
    "接收到下位机升级应答": "Réponse de mise à jour reçue de l’IMU",
    "等待版本校验信息应答超时": "Délai dépassé en attente de la validation de version",
    "接收到下位机确认版本信息应答": "Confirmation de la version reçue de l’IMU",
    "等待信息确认应答超时": "Délai dépassé en attente de la confirmation des informations",
    "接收到下位机确认固件信息包应答": "Confirmation du paquet d’informations du firmware reçue",
    "开始发送第 ": "Envoi du paquet ",
    " 个包": "",
    "等待第 ": "Attente de la confirmation du paquet ",
    " 个包确认应答超时": " : délai dépassé",
    "正在重发第 ": "Nouvel envoi du paquet ",
    "接收到第 ": "Paquet ",
    " 个包确认回应": " confirmé",
    "等待固件校验应答超时": "Délai dépassé en attente de la validation du firmware",
    "固件校验通过 无丢包": "Firmware validé, aucun paquet perdu",
    "固件升级完成 请重启IMU": "Mise à jour terminée. Veuillez redémarrer l’IMU",
}


# Equal-length values accepted by GridLengthConverter after trimming.  Only
# the four unique root definitions are changed: the fixed side panels remain
# fixed while the graph/terminal work area receives the spare window space.
LAYOUT_REPLACEMENTS = {
    "1150": "1*  ",  # MainWindow content column
    "850": "1* ",    # Serial terminal work column
    "600": "1* ",    # IMU graphs column
    "520": "1* ",    # Serial terminal receive row
}


# FrameworkElement Width/Height values in SerialTool.  ``NaN`` is the WPF
# automatic-size value for these Double properties and is the same byte length
# as the three-digit values it replaces.  The surrounding record bytes keep
# the replacements restricted to BAML numeric-property records.
SERIAL_LAYOUT_REPLACEMENTS = {
    b"\x03830\xa4\xfe": b"\x03NaN\xa4\xfe",  # RX width
    b"\x03500\xa4\xfe": b"\x03NaN\xa4\xfe",  # RX height
    b"\x03650\x00\xff": b"\x031* \x00\xff",  # TX work column
    b"\x03640\xa4\xfe": b"\x03NaN\xa4\xfe",  # TX width
    b"\x03135\xa4\xfe": b"\x03NaN\xa4\xfe",  # TX height
}


def align(value: int, boundary: int) -> int:
    return (value + boundary - 1) // boundary * boundary


def replace_baml_string_in_range(
    data: bytes,
    old: str,
    new: str,
    start: int = 0,
    end: int | None = None,
    occurrence: int = 1,
) -> bytes:
    """Replace one selected inline BAML string and update its record sizes."""
    old_bytes = old.encode("utf-8")
    new_bytes = new.encode("utf-8")
    end = len(data) if end is None else end
    positions = []
    cursor = start
    while True:
        pos = data.find(old_bytes, cursor, end)
        if pos < 0:
            break
        if pos >= 5 and data[pos - 5] == 0x24 and data[pos - 1] == len(old_bytes):
            positions.append(pos)
        cursor = pos + 1
    if occurrence < 1 or occurrence > len(positions):
        raise ValueError(
            f"BAML occurrence {occurrence} of {old!r} not available; "
            f"found {len(positions)}"
        )

    pos = positions[occurrence - 1]
    size_pos = pos - 4
    length_pos = pos - 1
    delta = len(new_bytes) - len(old_bytes)
    record_size = data[size_pos] + delta
    if not (0 <= record_size < 128 and len(new_bytes) < 128):
        raise ValueError("BAML patch expects one-byte sizes")
    return (
        data[:size_pos]
        + bytes([record_size])
        + data[size_pos + 1 : length_pos]
        + bytes([len(new_bytes)])
        + new_bytes
        + data[pos + len(old_bytes) :]
    )


def replace_baml_labels_equal_size(
    data: bytes, old: str, new: str, expected: int
) -> tuple[bytes, int]:
    """Translate selected BAML labels without touching same-named code symbols."""
    old_bytes = old.encode("utf-8")
    new_bytes = new.encode("utf-8")
    if len(new_bytes) > len(old_bytes):
        raise ValueError(f"BAML label {new!r} is longer than {old!r}")
    replacement = new_bytes + b" " * (len(old_bytes) - len(new_bytes))
    positions = []
    cursor = 0
    while True:
        pos = data.find(old_bytes, cursor)
        if pos < 0:
            break
        if pos >= 5 and data[pos - 5] == 0x24 and data[pos - 1] == len(old_bytes):
            positions.append(pos)
        cursor = pos + 1
    if len(positions) != expected:
        raise ValueError(
            f"Expected {expected} BAML labels {old!r}, found {len(positions)}"
        )
    work = bytearray(data)
    for pos in positions:
        work[pos : pos + len(old_bytes)] = replacement
    return bytes(work), len(positions)


def stretch_serial_send_box(data: bytes) -> bytes:
    """Change the TX TextBox alignments while keeping resource size constant."""
    original_size = len(data)
    # The name also occurs in metadata member names; the BAML instance is the
    # last occurrence in this assembly.
    anchor = data.rfind(b"send_textbox")
    if anchor < 0:
        raise ValueError("SerialTool send_textbox anchor not found")

    # Automatic width/height are not enough. Stretch is also required because
    # the vendor explicitly aligned the empty TextBox to the left/top.
    data = replace_baml_string_in_range(
        data, "Left", "Stretch", anchor, anchor + 512
    )
    data = replace_baml_string_in_range(
        data, "Top", "Stretch", anchor, anchor + 512
    )

    # The two changes add seven bytes.  Remove the seven padding spaces from
    # the visible Vider RX label so the complete managed resource keeps its
    # original byte length and all resource offsets remain valid.
    data = replace_baml_string_in_range(
        data, "Vider RX       ", "Vider RX", occurrence=2
    )
    if len(data) != original_size:
        raise ValueError("Compensated BAML alignment patch changed resource size")
    return data


def read_compressed_uint(data: bytes, offset: int) -> tuple[int, int]:
    first = data[offset]
    if first < 0x80:
        return first, 1
    if first < 0xC0:
        return ((first & 0x3F) << 8) | data[offset + 1], 2
    return (
        ((first & 0x1F) << 24)
        | (data[offset + 1] << 16)
        | (data[offset + 2] << 8)
        | data[offset + 3],
        4,
    )


def write_compressed_uint(value: int) -> bytes:
    if value < 0x80:
        return bytes([value])
    if value < 0x4000:
        return bytes([0x80 | (value >> 8), value & 0xFF])
    if value < 0x20000000:
        return bytes(
            [
                0xC0 | (value >> 24),
                (value >> 16) & 0xFF,
                (value >> 8) & 0xFF,
                value & 0xFF,
            ]
        )
    raise ValueError("Compressed integer is too large")


def user_string_entries(heap: bytes) -> list[tuple[int, bytes, str]]:
    entries = []
    offset = 1
    while offset < len(heap):
        if heap[offset] == 0:
            offset += 1
            continue
        entry_offset = offset
        length, prefix_size = read_compressed_uint(heap, offset)
        offset += prefix_size
        payload = heap[offset : offset + length]
        if len(payload) != length or not payload:
            raise ValueError("Malformed #US heap")
        offset += length
        text = payload[:-1].decode("utf-16le")
        entries.append((entry_offset, payload, text))
    return entries


def build_user_string_heap(old_heap: bytes) -> tuple[bytes, dict[int, int]]:
    new_heap = bytearray(b"\0")
    old_to_new: dict[int, int] = {}
    payload_offsets: dict[bytes, int] = {}
    seen_translations = set()

    for old_offset, payload, text in user_string_entries(old_heap):
        translated = DYNAMIC_TRANSLATIONS.get(text, text)
        if text in DYNAMIC_TRANSLATIONS:
            seen_translations.add(text)
        # Chinese source strings already carry the special-character flag 1.
        # Preserve it; it is also correct for the accented French text.
        new_payload = translated.encode("utf-16le") + payload[-1:]
        if new_payload in payload_offsets:
            new_offset = payload_offsets[new_payload]
        else:
            new_offset = len(new_heap)
            payload_offsets[new_payload] = new_offset
            new_heap += write_compressed_uint(len(new_payload))
            new_heap += new_payload
        old_to_new[old_offset] = new_offset

    missing = set(DYNAMIC_TRANSLATIONS) - seen_translations
    if missing:
        raise ValueError(f"Dynamic source strings not found: {sorted(missing)!r}")

    while len(new_heap) % 4:
        new_heap.append(0)
    return bytes(new_heap), old_to_new


def stream_header_offset(metadata: bytes, name: bytes) -> int:
    pos = metadata.find(name + b"\0")
    if pos < 8:
        raise ValueError(f"Metadata stream {name!r} not found")
    return pos - 8


def rebuild_metadata(
    assembly: bytes, pe: dnfile.dnPE
) -> tuple[bytes, dict[int, int]]:
    metadata_rva = pe.net.struct.MetaDataRva
    metadata_size = pe.net.struct.MetaDataSize
    metadata_offset = pe.get_offset_from_rva(metadata_rva)
    metadata = bytearray(assembly[metadata_offset : metadata_offset + metadata_size])

    headers = {
        name: stream_header_offset(metadata, name)
        for name in (b"#US", b"#GUID", b"#Blob")
    }
    us_offset, us_size = struct.unpack_from("<II", metadata, headers[b"#US"])
    guid_offset, _ = struct.unpack_from("<II", metadata, headers[b"#GUID"])
    blob_offset, _ = struct.unpack_from("<II", metadata, headers[b"#Blob"])
    if us_offset + us_size != guid_offset:
        raise ValueError("Unexpected metadata stream order")

    new_heap, old_to_new = build_user_string_heap(
        bytes(metadata[us_offset : us_offset + us_size])
    )
    delta = len(new_heap) - us_size
    rebuilt = (
        metadata[:us_offset]
        + new_heap
        + metadata[guid_offset:]
    )
    struct.pack_into("<II", rebuilt, headers[b"#US"], us_offset, len(new_heap))
    struct.pack_into(
        "<I", rebuilt, headers[b"#GUID"], guid_offset + delta
    )
    struct.pack_into(
        "<I", rebuilt, headers[b"#Blob"], blob_offset + delta
    )
    return bytes(rebuilt), old_to_new


def patch_ldstr_tokens(
    assembly: bytearray, pe: dnfile.dnPE, old_to_new: dict[int, int]
) -> int:
    patched = 0
    referenced = set()
    for row in pe.net.mdtables.MethodDef.rows:
        if not row.Rva:
            continue
        method_offset = pe.get_offset_from_rva(row.Rva)
        try:
            body = read_method_body_from_bytes(bytes(assembly[method_offset:]))
        except Exception as exc:
            raise ValueError(f"Cannot parse IL method {row.Name}: {exc}") from exc
        for instruction in body.instructions:
            if not instruction.is_ldstr():
                continue
            old_token = instruction.operand.value
            old_offset = old_token & 0x00FFFFFF
            if old_offset not in old_to_new:
                raise ValueError(f"Unknown #US offset 0x{old_offset:x}")
            operand_offset = method_offset + instruction.offset + 1
            struct.pack_into(
                "<I", assembly, operand_offset, 0x70000000 | old_to_new[old_offset]
            )
            referenced.add(old_offset)
            patched += 1
    if referenced != set(old_to_new):
        raise ValueError("Not every #US entry is referenced by parsed IL")
    return patched


def patch_u32(data: bytearray, offset: int, value: int) -> None:
    struct.pack_into("<I", data, offset, value)


def patch_visible_version_metadata(assembly: bytes) -> bytes:
    """Set every user-visible Windows version value to 1.0.0.2.

    The vendor About page already says 1.0.0.2, but the generated Windows
    version resource says 1.0.0.0 and carries a source-control suffix in
    ProductVersion.  Fixed-size replacements keep all resource offsets stable.
    """
    data = bytearray(assembly)
    version_pe = pefile.PE(data=bytes(data), fast_load=False)
    if len(version_pe.VS_FIXEDFILEINFO) != 1:
        raise ValueError("Expected one VS_FIXEDFILEINFO resource")
    fixed = version_pe.VS_FIXEDFILEINFO[0]
    fixed_offset = fixed.get_file_offset()
    resource_section = next(
        (
            section
            for section in version_pe.sections
            if section.PointerToRawData
            <= fixed_offset
            < section.PointerToRawData + section.SizeOfRawData
        ),
        None,
    )
    if resource_section is None:
        raise ValueError("Version resource section not found")
    resource_start = resource_section.PointerToRawData
    resource_end = resource_start + resource_section.SizeOfRawData

    old_file_version = "1.0.0.0".encode("utf-16le")
    new_file_version = SOFTWARE_VERSION.encode("utf-16le")
    resource = bytes(data[resource_start:resource_end])
    occurrences = resource.count(old_file_version)
    if occurrences != 2:
        raise ValueError(
            f"Expected two visible 1.0.0.0 strings, found {occurrences}"
        )
    resource = resource.replace(old_file_version, new_file_version)

    old_product_version_text = (
        "1.0.0+07a768b464be00780791449f6477247189a8b144"
    )
    old_product_version = old_product_version_text.encode("utf-16le")
    if resource.count(old_product_version) != 1:
        raise ValueError("Original ProductVersion string not found exactly once")
    # Keep the resource value at its original byte length. Trailing spaces are
    # not visible in the Windows property sheet and avoid moving later fields.
    new_product_version_text = SOFTWARE_VERSION.ljust(
        len(old_product_version_text)
    )
    resource = resource.replace(
        old_product_version,
        new_product_version_text.encode("utf-16le"),
    )
    data[resource_start:resource_end] = resource
    major, minor, build, revision = (1, 0, 0, 2)
    version_ms = (major << 16) | minor
    version_ls = (build << 16) | revision
    struct.pack_into(
        "<IIII",
        data,
        fixed_offset + 8,
        version_ms,
        version_ls,
        version_ms,
        version_ls,
    )
    return bytes(data)


def relocate_metadata(assembly: bytes) -> tuple[bytes, dict[str, int]]:
    original_dn = dnfile.dnPE(data=assembly)
    new_metadata, old_to_new = rebuild_metadata(assembly, original_dn)

    work = bytearray(assembly)
    ldstr_count = patch_ldstr_tokens(work, original_dn, old_to_new)

    original_pe = pefile.PE(data=bytes(work), fast_load=False)
    text, rsrc, reloc = original_pe.sections[:3]
    file_alignment = original_pe.OPTIONAL_HEADER.FileAlignment
    section_alignment = original_pe.OPTIONAL_HEADER.SectionAlignment
    text_end = text.PointerToRawData + text.SizeOfRawData
    if text_end != rsrc.PointerToRawData:
        raise ValueError("Unexpected PE section layout")

    inserted_size = align(len(new_metadata), file_alignment)
    new_text_raw_size = text.SizeOfRawData + inserted_size
    new_metadata_rva = text.VirtualAddress + text.SizeOfRawData
    new_text_virtual_size = (
        new_metadata_rva + len(new_metadata) - text.VirtualAddress
    )
    new_rsrc_va = align(
        text.VirtualAddress + new_text_virtual_size, section_alignment
    )
    rva_delta = new_rsrc_va - rsrc.VirtualAddress
    new_reloc_va = reloc.VirtualAddress + rva_delta
    new_size_of_image = align(
        new_reloc_va + reloc.Misc_VirtualSize, section_alignment
    )

    enlarged = bytearray()
    enlarged += work[:text_end]
    enlarged += new_metadata
    enlarged += b"\0" * (inserted_size - len(new_metadata))
    enlarged += work[text_end:]

    # Section table and optional header live before the insertion point.
    patch_u32(
        enlarged,
        text.get_field_absolute_offset("Misc_VirtualSize"),
        new_text_virtual_size,
    )
    patch_u32(
        enlarged,
        text.get_field_absolute_offset("SizeOfRawData"),
        new_text_raw_size,
    )
    patch_u32(
        enlarged,
        rsrc.get_field_absolute_offset("VirtualAddress"),
        new_rsrc_va,
    )
    patch_u32(
        enlarged,
        rsrc.get_field_absolute_offset("PointerToRawData"),
        rsrc.PointerToRawData + inserted_size,
    )
    patch_u32(
        enlarged,
        reloc.get_field_absolute_offset("VirtualAddress"),
        new_reloc_va,
    )
    patch_u32(
        enlarged,
        reloc.get_field_absolute_offset("PointerToRawData"),
        reloc.PointerToRawData + inserted_size,
    )
    patch_u32(
        enlarged,
        original_pe.OPTIONAL_HEADER.get_field_absolute_offset("SizeOfCode"),
        original_pe.OPTIONAL_HEADER.SizeOfCode + inserted_size,
    )
    patch_u32(
        enlarged,
        original_pe.OPTIONAL_HEADER.get_field_absolute_offset("SizeOfImage"),
        new_size_of_image,
    )

    resource_directory = original_pe.OPTIONAL_HEADER.DATA_DIRECTORY[2]
    reloc_directory = original_pe.OPTIONAL_HEADER.DATA_DIRECTORY[5]
    patch_u32(
        enlarged,
        resource_directory.get_field_absolute_offset("VirtualAddress"),
        resource_directory.VirtualAddress + rva_delta,
    )
    patch_u32(
        enlarged,
        reloc_directory.get_field_absolute_offset("VirtualAddress"),
        reloc_directory.VirtualAddress + rva_delta,
    )

    # IMAGE_RESOURCE_DATA_ENTRY.OffsetToData values are absolute RVAs.
    def patch_resource_tree(directory) -> int:
        count = 0
        for entry in directory.entries:
            if hasattr(entry, "directory"):
                count += patch_resource_tree(entry.directory)
            elif hasattr(entry, "data"):
                old_field = entry.data.struct.get_field_absolute_offset("OffsetToData")
                patch_u32(
                    enlarged,
                    old_field + inserted_size,
                    entry.data.struct.OffsetToData + rva_delta,
                )
                count += 1
        return count

    resource_data_count = patch_resource_tree(original_pe.DIRECTORY_ENTRY_RESOURCE)

    # The CLR header remains at the same file/RVA position.
    patch_u32(
        enlarged,
        original_dn.net.struct.get_field_absolute_offset("MetaDataRva"),
        new_metadata_rva,
    )
    patch_u32(
        enlarged,
        original_dn.net.struct.get_field_absolute_offset("MetaDataSize"),
        len(new_metadata),
    )

    # A checksum is not required for this desktop executable, but keeping it
    # coherent makes independent PE validation less surprising.
    checksum_offset = original_pe.OPTIONAL_HEADER.get_field_absolute_offset("CheckSum")
    patch_u32(enlarged, checksum_offset, 0)
    checked_pe = pefile.PE(data=bytes(enlarged), fast_load=True)
    patch_u32(enlarged, checksum_offset, checked_pe.generate_checksum())

    return bytes(enlarged), {
        "old_metadata_size": original_dn.net.struct.MetaDataSize,
        "new_metadata_size": len(new_metadata),
        "ldstr_tokens": ldstr_count,
        "resource_entries": resource_data_count,
        "assembly_growth": len(enlarged) - len(assembly),
    }


def patch_bundle(bundle: bytes, new_assembly: bytes) -> bytes:
    major, _, _, entries = parse_bundle(bundle)
    if major < 6:
        raise ValueError("Expected .NET bundle format 6 or newer")
    app_index = next(
        index for index, entry in enumerate(entries)
        if entry.relative_path == "DM_Upper.dll"
    )
    app = entries[app_index]
    if app.compressed_size:
        raise ValueError("DM_Upper.dll is unexpectedly compressed")

    marker = bundle.find(BUNDLE_MARKER)
    old_manifest = struct.unpack_from("<Q", bundle, marker - 8)[0]
    delta = len(new_assembly) - app.size
    result = bytearray(
        bundle[: app.offset]
        + new_assembly
        + bundle[app.offset + app.size :]
    )
    new_manifest = old_manifest + delta
    struct.pack_into("<Q", result, marker - 8, new_manifest)

    reader = Reader(result, new_manifest)
    manifest_major, _, file_count = reader.unpack("<IIi")
    reader.read_string()
    if manifest_major >= 2:
        extra_offset = reader.offset
        deps_offset, deps_size, runtime_offset, runtime_size, flags = struct.unpack_from(
            "<qqqqQ", result, extra_offset
        )
        struct.pack_into(
            "<qqqqQ",
            result,
            extra_offset,
            deps_offset + delta,
            deps_size,
            runtime_offset + delta,
            runtime_size,
            flags,
        )
        reader.offset += struct.calcsize("<qqqqQ")

    for index in range(file_count):
        entry_offset = reader.offset
        stored_offset = reader.unpack("<q")
        stored_size = reader.unpack("<q")
        stored_compressed = reader.unpack("<q") if manifest_major >= 6 else 0
        reader.unpack("<B")
        reader.read_string()
        if index == app_index:
            struct.pack_into("<q", result, entry_offset + 8, len(new_assembly))
        else:
            struct.pack_into("<q", result, entry_offset, stored_offset + delta)
        # Neither the other sizes nor the compressed sizes change.
        _ = stored_size, stored_compressed

    return bytes(result)


def build(source_dir: Path, output_dir: Path) -> Path:
    source_exe = source_dir / "DM_Upper.exe"
    if not source_exe.is_file():
        raise FileNotFoundError(source_exe)
    output_dir.mkdir(parents=True, exist_ok=True)

    bundle = source_exe.read_bytes()
    _, _, _, entries = parse_bundle(bundle)
    app = next(entry for entry in entries if entry.relative_path == "DM_Upper.dll")
    assembly = bundle[app.offset : app.offset + app.size]

    # Resize title/mode patch retains the assembly size at this stage.
    assembly = replace_baml_string(assembly, "DM-Upper", "DM-UpperFR")
    assembly = replace_baml_string(assembly, "CanMinimize", "CanResize")
    assembly = patch_visible_version_metadata(assembly)

    applied = 0
    for old, new in sorted(
        STATIC_TRANSLATIONS.items(),
        key=lambda item: len(item[0].encode("utf-8")),
        reverse=True,
    ):
        assembly, count = replace_equal_size(assembly, old, new)
        applied += count

    # AutoScale also appears inside method and command-property names. Only the
    # three visible button labels may be translated; the code symbols must stay
    # byte-for-byte identical to preserve WPF command binding.
    assembly, count = replace_baml_labels_equal_size(
        assembly, "AutoScale", "Échelle", expected=3
    )
    applied += count

    assembly = stretch_serial_send_box(assembly)

    for old, new in LAYOUT_REPLACEMENTS.items():
        count = assembly.count(old.encode("ascii"))
        if count != 1:
            raise ValueError(f"Expected one layout value {old!r}, found {count}")
        assembly = assembly.replace(old.encode("ascii"), new.encode("ascii"))

    for old, new in SERIAL_LAYOUT_REPLACEMENTS.items():
        count = assembly.count(old)
        if count != 1:
            raise ValueError(
                f"Expected one SerialTool layout record {old!r}, found {count}"
            )
        assembly = assembly.replace(old, new)

    enlarged_assembly, stats = relocate_metadata(assembly)
    output_bundle = patch_bundle(bundle, enlarged_assembly)
    # The single-file apphost has its own Windows version resource in addition
    # to the embedded managed assembly. Keep both user-visible layers aligned.
    output_bundle = patch_visible_version_metadata(output_bundle)

    output_exe = output_dir / OUTPUT_EXE_NAME
    output_exe.write_bytes(output_bundle)
    for name in ("glfw3.dll", "libHarfBuzzSharp.dll", "libSkiaSharp.dll"):
        shutil.copy2(source_dir / name, output_dir / name)

    print(f"Created {output_exe} ({len(output_bundle)} bytes)")
    print(f"Static replacements: {applied}")
    print(
        "Layout replacements: "
        f"{len(LAYOUT_REPLACEMENTS) + len(SERIAL_LAYOUT_REPLACEMENTS)}"
    )
    for key, value in stats.items():
        print(f"{key}: {value}")
    return output_exe


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("source_dir", type=Path)
    parser.add_argument("output_dir", type=Path)
    args = parser.parse_args()
    build(args.source_dir, args.output_dir)


if __name__ == "__main__":
    main()
