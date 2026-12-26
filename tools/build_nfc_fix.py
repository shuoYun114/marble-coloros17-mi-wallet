"""从固定的 marble ColorOS 17 SN100 样本构建可复现的 NFC 修复模块。"""
import hashlib
import json
from pathlib import Path
import struct
import zipfile
import zlib

ROOT = Path(__file__).resolve().parents[1]
BASE = ROOT / 'baseline/sn100-nfc'
MODULE = ROOT / 'module/marble_coloros17_nfc_fix'
CONF = 'libnfc-mtp-SN100.conf'
TARGET = 'system/vendor/etc/' + CONF
CONF_SHA256 = '844b02f11e162225f10004d68b63a53ac950e53427e147694e005f23f000fd92'
CRC_SHA256 = '09f6905c7081d60fb248b6f321c1dbc9674d6faf6050f4cd388995533cd3d9c2'
CHANGES = {
    'DEFAULT_AID_ROUTE': ('0x02', '0x01'),
    'DEFAULT_ISODEP_ROUTE': ('0x02', '0x01'),
    'DEFAULT_MIFARE_CLT_ROUTE': ('0x02', '0x01'),
    'DEFAULT_FELICA_CLT_ROUTE': ('0x02', '0x01'),
    'DEFAULT_SYS_CODE_ROUTE': ('0x02', '0x00'),
    'DEFAULT_OFFHOST_ROUTE': ('0x02', '0x01'),
    'NXP_RESTART_RF_FOR_NFCEE_RECOVERY': ('0', '1'),
}


def sha256(data):
    return hashlib.sha256(data).hexdigest()


def crc_bytes(data):
    return struct.pack('<I', zlib.crc32(data) & 0xFFFFFFFF)


def patch_config(original):
    # 按完整字节行比对，保留注释、空白与文件末尾的换行。
    lines = original.splitlines(keepends=True)
    for key, (old, new) in CHANGES.items():
        expected = f'{key}={old}\n'.encode('ascii')
        count = lines.count(expected)
        if count != 1:
            raise ValueError(f'{key} 原始行应恰好匹配 1 次，实际 {count} 次')
        lines[lines.index(expected)] = f'{key}={new}\n'.encode('ascii')
    return b''.join(lines)


def load_config():
    original = (BASE / CONF).read_bytes()
    crc = (BASE / (CONF + '_crc')).read_bytes()
    if sha256(original) != CONF_SHA256:
        raise ValueError('原配置 SHA-256 不匹配')
    if crc != crc_bytes(original) or sha256(crc) != CRC_SHA256:
        raise ValueError('原始 CRC32 或其 SHA-256 不匹配')
    return patch_config(original)


def manifest(files):
    return ''.join(f'{sha256(files[name])}  {name}\n' for name in sorted(files)).encode()


def build():
    patched = load_config()
    # 只收录本模块的发布文件，忽略运行状态和工作区临时文件。
    files = {TARGET: patched, TARGET + '_crc': crc_bytes(patched)}
    for name in ('module.prop', 'README.md', 'customize.sh', 'common.sh', 'service.sh',
                 'verify.sh', 'action.sh', 'uninstall.sh'):
        files[name] = (MODULE / name).read_text(encoding='utf-8-sig').encode('utf-8')
    props = dict(line.split('=', 1) for line in files['module.prop'].decode().splitlines())
    info = {
        'id': props['id'], 'version': props['version'], 'author': props['author'],
        'baseline_sha256': {CONF: CONF_SHA256, CONF + '_crc': CRC_SHA256},
        'crc32_le': files[TARGET + '_crc'].hex(),
        'files': {name: sha256(data) for name, data in files.items()},
    }
    files['build-info.json'] = (json.dumps(info, ensure_ascii=False, indent=2, sort_keys=True) + '\n').encode()
    # 安装器可能删除说明与安装脚本，运行时只校验保留的文件。
    files['SHA256SUMS'] = manifest({name: data for name, data in files.items()
                                    if name not in ('README.md', 'customize.sh')})
    files['INSTALL_SHA256SUMS'] = manifest(files)
    output = MODULE.with_name(f"{MODULE.name}-v{props['version']}.zip")
    # 固定顺序、时间和权限。直接存储避免不同压缩库产生不同字节。
    with zipfile.ZipFile(output, 'w') as archive:
        for name, data in sorted(files.items()):
            path = MODULE / name
            path.parent.mkdir(parents=True, exist_ok=True)
            if not path.exists() or path.read_bytes() != data:
                path.write_bytes(data)
            mode = 0o755 if name.endswith('.sh') else 0o644
            path.chmod(mode)
            entry = zipfile.ZipInfo(name, (1980, 1, 1, 0, 0, 0))
            entry.create_system = 3
            entry.external_attr = (0o100000 | mode) << 16
            archive.writestr(entry, data)
    digest = sha256(output.read_bytes())
    output.with_suffix('.zip.sha256').write_bytes(f'{digest}  {output.name}\n'.encode('ascii'))
    print(f'已生成 {output.relative_to(ROOT)}，大小 {output.stat().st_size} 字节')
    print(f'配置精确替换 {len(CHANGES)} 行，CRC32 小端字节 {crc_bytes(patched).hex()}')
    print(f'SHA-256 = {digest}')


if __name__ == '__main__':
    try:
        build()
    except (OSError, ValueError) as error:
        raise SystemExit(f'构建终止，{error}') from error
