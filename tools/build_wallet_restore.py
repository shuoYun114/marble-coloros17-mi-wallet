"""Author: 烁云辉霞. Build one immutable Magisk ZIP with a staged TSM payload."""
import hashlib
import json
from pathlib import Path
import shutil
import zipfile

ROOT = Path(__file__).resolve().parents[1]
MODULE = ROOT / 'module/syhx_wallet_restore'
PINNED = {
    'baseline/com.miui.tsmclient/MITSMClient.apk': 'b54d9c4594a9b586fccbda23d88084f59e5f06e61d44946b604087991c8bb7f2',
    'baseline/com.xiaomi.account/MIUIXiaomiAccount.apk': 'aa8e16d710097e7e513433c7ba37191d09e454b5fe26d6a3721d3c906343609e',
    'baseline/com.mipay.wallet/MiPayWallet.apk': '4f5b8ecfb544fc6e1927c3a14692770929ece978c69f4b209a2a0307ff47ca08',
    'module/miui_micloud_sdk_compat/system/system_ext/priv-app/RtMiCloudSDK/RtMiCloudSDK.apk': 'e45a698ec842bdc27bc62041141638d15ad20b599d17c43001fcc16b7d9336fd',
    'module/miui_system_sdk_compat/system/system_ext/app/miuisystem/miuisystem.apk': 'd1097f6834b1184fb9e1a96f7c14e40e59af6fd1a593b28e3349979e2723716e',
    'extracted/product_a/app/MINextpay/MINextpay.apk': 'a32703114cee0fb25cca347539323d030e260fcf22ac4ea8fa972b37c295f124',
}
for path, expected in PINNED.items():
    if hashlib.sha256((ROOT / path).read_bytes()).hexdigest() != expected:
        raise SystemExit(f'Original APK changed; review required: {path}')

def copy(source, destination):
    source, destination = ROOT / source, MODULE / destination
    if not source.is_file():
        raise SystemExit(f'Missing input: {source}')
    destination.parent.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(source, destination)

for old in ('miui_micloud_sdk_compat', 'miui_system_sdk_compat', 'miui_mlipay_vendor_compat'):
    source = ROOT / 'module' / old / 'system'
    for item in source.rglob('*'):
        if item.is_file():
            copy(item.relative_to(ROOT), Path('system') / item.relative_to(source))
source = ROOT / 'module/miui_tsm_host_compat/system/system_ext'
for item in source.rglob('*'):
    if item.is_file():
        copy(item.relative_to(ROOT), Path('payload/tsm-system') / item.relative_to(source))
copy('hook/wallet-all-in-one/wallet-compat.apk', 'payload/wallet-compat.apk')
copy('baseline/com.xiaomi.account/MIUIXiaomiAccount.apk', 'payload/MIUIXiaomiAccount.apk')
copy('baseline/com.mipay.wallet/MiPayWallet.apk', 'payload/MiPayWallet.apk')
copy('extracted/product_a/app/MINextpay/MINextpay.apk', 'payload/MINextpay.apk')

if (MODULE / 'system/system_ext/priv-app/SyhxMiuiTSM/MITSMClient.apk').exists():
    raise SystemExit('TSM must be staged, not mounted before the system hook is active')

for path in MODULE.rglob('*.sh'):
    path.write_text(path.read_text(encoding='utf-8-sig'), encoding='utf-8', newline='\n')

files = sorted(path for path in MODULE.rglob('*') if path.is_file()
               and path.name not in ('SHA256SUMS', 'INSTALL_SHA256SUMS', 'build-info.json', 'status.txt'))
hashes = {path.relative_to(MODULE).as_posix(): hashlib.sha256(path.read_bytes()).hexdigest() for path in files}
properties = dict(line.split('=', 1) for line in (MODULE / 'module.prop').read_text(encoding='utf-8').splitlines() if '=' in line)
version = properties['version']
metadata = {'author': '烁云辉霞', 'version': version, 'hook_sources': {'account': 113, 'tsm': 26},
            'fresh_flash_device_tested': False, 'candidate_device_tested': False,
            'optimizations': ['idempotent_allowlist', 'settings_initialized_once',
                              'independent_adapter_initialization', 'installed_apk_preflight'],
            'files': hashes}
(MODULE / 'build-info.json').write_text(json.dumps(metadata, ensure_ascii=False, indent=2) + '\n', encoding='utf-8', newline='\n')
hashes['build-info.json'] = hashlib.sha256((MODULE / 'build-info.json').read_bytes()).hexdigest()
runtime_hashes = {path: digest for path, digest in hashes.items() if path not in ('README.md', 'customize.sh')}
(MODULE / 'SHA256SUMS').write_text(''.join(f'{digest}  {path}\n' for path, digest in sorted(runtime_hashes.items())), encoding='utf-8', newline='\n')
hashes['SHA256SUMS'] = hashlib.sha256((MODULE / 'SHA256SUMS').read_bytes()).hexdigest()
(MODULE / 'INSTALL_SHA256SUMS').write_text(''.join(f'{digest}  {path}\n' for path, digest in sorted(hashes.items())), encoding='utf-8', newline='\n')
output = ROOT / f'module/syhx_wallet_restore-v{version}.zip'
with zipfile.ZipFile(output, 'w', zipfile.ZIP_DEFLATED, compresslevel=6) as archive:
    for path in sorted(MODULE.rglob('*')):
        if not path.is_file() or path.name == 'status.txt':
            continue
        archive.write(path, path.relative_to(MODULE).as_posix())
digest = hashlib.sha256(output.read_bytes()).hexdigest()
output.with_suffix('.zip.sha256').write_text(f'{digest}  {output.name}\n', encoding='ascii')
print(f'Built: {output.name}; size={output.stat().st_size}; SHA256={digest}')
