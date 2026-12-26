"""Author: 烁云辉霞. Package current sources and immutable recovery payload for ROM developers."""
import hashlib
import json
from pathlib import Path
import shutil
import zipfile

ROOT = Path(__file__).resolve().parents[1]
MODULE = ROOT / 'module/syhx_wallet_restore'
PROPS = dict(line.split('=', 1) for line in (MODULE / 'module.prop').read_text(encoding='utf-8').splitlines() if '=' in line)
VERSION = PROPS['version']
TARGET = ROOT / f'delivery/syhx_wallet_rom_integration-kit-v{VERSION}'
TEMPLATE = ROOT / 'delivery/syhx_wallet_rom_integration-kit-v1.0.2'
if VERSION == '1.0.2':
    raise SystemExit('The original 1.0.2 delivery is preserved; choose a new version')
TARGET.mkdir(parents=True, exist_ok=True)


def copy(source, relative):
    path = TARGET / relative
    path.parent.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(source, path)


for path in (ROOT / 'hook/wallet-all-in-one/src/cn/syhx').rglob('*.java'):
    copy(path, Path('source') / path.relative_to(ROOT / 'hook/wallet-all-in-one/src/cn/syhx'))
for path in (ROOT / 'hook/common/src').rglob('*.java'):
    copy(path, Path('source/common') / path.name)
for source, relative in {
    'hook/wallet-all-in-one/wallet-compat.apk': 'wallet-compat.apk',
    'hook/wallet-all-in-one/AndroidManifest.xml': 'AndroidManifest.xml',
    'hook/wallet-all-in-one/res/values/arrays.xml': 'arrays.xml',
    'hook/wallet-all-in-one/assets/xposed_init': 'xposed_init',
    'hook/wallet-all-in-one/build/framework-compat.dex': 'miui-framework-compat.dex',
    'analysis/optimization-v1.0.3/NFC双向验收.md': 'NFC双向验收.md',
    'tools/capture_external_reader.py': 'diagnostics/capture_external_reader.py',
    'delivery/CHANGELOG.md': 'CHANGELOG.md',
}.items():
    copy(ROOT / source, relative)

matrix = (TARGET / 'NFC双向验收.md').read_text(encoding='utf-8')
start = matrix.index('适用候选：')
end = matrix.index('\n\n| 场景', start)
matrix = matrix[:start] + ('适用版本：恢复模块 1.0.5 / 合并 Hook 1.0.3。先区分手机充当公交卡与手机读取外部卡，二者分别验收。'
    '恢复模块已在现有手机完成迁移、两次启动与核心预检，机主确认亮屏/熄屏双击正常；旧独立方案此前实测通过实体闸机。'
    '下表用于开发者内置 ROM 后重新验收，不能凭当前手机的 Magisk 迁移结果直接标记通过。') + matrix[end:]
matrix = matrix.replace('1.0.3 状态', 'ROM 内置方案状态').replace('1.0.3 不声称', '1.0.5 不声称')
(TARGET / 'NFC双向验收.md').write_text(matrix, encoding='utf-8', newline='\n')

payloads = {
    'payload/MIUIXiaomiAccount.apk': 'MIUIXiaomiAccount.apk',
    'payload/MiPayWallet.apk': 'MiPayWallet.apk',
    'payload/MINextpay.apk': 'MINextpay.apk',
    'payload/tsm-system/priv-app/SyhxMiuiTSM/MITSMClient.apk': 'MITSMClient.apk',
    'payload/tsm-system/etc/permissions/privapp-permissions-syhx-tsm.xml': 'privapp-permissions-syhx-tsm.xml',
    'system/system_ext/priv-app/RtMiCloudSDK/RtMiCloudSDK.apk': 'RtMiCloudSDK.apk',
    'system/system_ext/app/miuisystem/miuisystem.apk': 'miuisystem.apk',
    'system/vendor/bin/mlipayd@1.1': 'mlipayd@1.1',
    'system/vendor/lib64/libmlipay@1.1.so': 'libmlipay@1.1.so',
}
for relative, name in payloads.items():
    copy(MODULE / relative, Path('payload') / name)
recovery = ROOT / f'module/syhx_wallet_restore-v{VERSION}.zip'
for path in (recovery, recovery.with_suffix('.zip.sha256')):
    copy(path, path.name)
copy(TEMPLATE / 'framework-compat.json', 'framework-compat.json')
framework_info = json.loads((TARGET / 'framework-compat.json').read_text(encoding='utf-8'))
if hashlib.sha256((TARGET / 'miui-framework-compat.dex').read_bytes()).hexdigest() != framework_info['patched_dex_sha256']:
    raise SystemExit('Framework metadata does not match rebuilt DEX')

readme = (TEMPLATE / 'README_ROM集成.md').read_text(encoding='utf-8').replace('1.0.2', VERSION)
readme = readme.replace('清空数据后的完整刷机重装和实际闸机交易仍须在开发者/机主的对应环境实测。',
                        '现有独立方案已由用户确认能通过实体闸机；1.0.5 恢复模块已在现有手机完成迁移、两次启动、核心预检和亮屏/熄屏双击验收。新版本现场闸机与外部读卡复测、全新安装和 ROM 内置方案刷机验收仍待完成。')
readme = readme.replace('**Manifest 不要保留 `android.uid.nfc` shared UID**；系统扫描 Hook 也只对此固定 APK 做保护',
                        '**保持原版 APK 字节与签名**；由包扫描 Hook 仅对固定摘要 APK 的解析对象清除 `android.uid.nfc`，不要直接修改 APK Manifest')
readme += '''

## 本版的变化和验收边界

- 智能卡的类路径、设备标识、路由、声明页和系统双击初始化分别处理异常，一项失败不跳过后续初始化。保留各适配器原有条件与卡片处理逻辑。
- 恢复包仅在首次成功恢复时应用 NFC 路由和双击默认值，之后保留用户选择；失败重试不覆盖原备份，已符合目标的值不重复写入。首次使用此版、未有 settings-initialized 标记时仍应用一次恢复，旧备份不能证明此前恢复完成。
- eSE 配置内容与属主/权限已正确时保留原文件。预检补查实际安装的原版 APK、TSM/NFC 不同 UID、旧模块/Hook 和 vendor 服务；主动关闭双击给 WARN，路由不满足手机公交卡条件给 FAIL。
- SHA256SUMS.txt 覆盖恢复包和源码等交付文件；私钥不在包内。NFC双向验收.md 分开记录手机刷闸机与读取外部卡；diagnostics/ 为可选电脑端只读采集工具。
- 北京一卡通外部读卡曾有连接失败后自行恢复的现象，根因尚未确定。本版恢复模块已完成现有手机迁移和核心验收，但不声称已修复该偶发问题。完整变更与验证范围见 CHANGELOG.md。
- 恢复模块 1.0.4 修正 oplus-services.jar 固定摘要的一字符笔误，保留三个宿主文件的精确校验。Hook APK 版本仍为 1.0.3。
- 恢复模块 1.0.5 将校验清单固定为 LF，并区分安装前全量校验与 Magisk 清理后的运行时校验；Hook APK 沿用 1.0.3。
'''
(TARGET / 'README_ROM集成.md').write_text(readme, encoding='utf-8', newline='\n')
digest = hashlib.sha256(recovery.read_bytes()).hexdigest()
message = f'''作者：烁云辉霞

请把附件中的小米钱包恢复方案 {VERSION} 接入 marble / ColorOS 17 / API 37 现有系统 Hook。
作用域、固定原版 APK、独立 UID 与 eSE 权限的要求见 README_ROM集成.md，保持原版 APK 字节和签名。
相比 1.0.2，本版隔离各适配器初始化异常，减少恢复时重复写入，保留恢复完成后的用户设置，并增强只读预检。
变更记录见 CHANGELOG.md。请按 NFC双向验收.md 分别验证手机刷闸机和读取外部卡。

独立 Magisk 恢复模块仍保留：{recovery.name}
恢复包 SHA-256：{digest}
旧独立方案已经实测过闸机；当前 1.0.5 恢复模块已完成手机迁移、两次启动、核心预检，机主确认亮屏和熄屏双击均正常。
新版本安装后的现场闸机、外部读卡复测、全新安装及 ROM 内置刷机验收仍待完成，不能直接复用旧方案结论。
北京一卡通外部读卡偶发问题曾自行恢复，根因未知，本版不承诺修复该问题。
'''
(TARGET / '发给开发者.txt').write_text(message, encoding='utf-8', newline='\n')
files = sorted(path for path in TARGET.rglob('*') if path.is_file() and path.name != 'SHA256SUMS.txt')
if any(path.suffix.lower() in {'.p12', '.jks', '.keystore'} for path in files):
    raise SystemExit('Signing keys must not be delivered')
(TARGET / 'SHA256SUMS.txt').write_text(''.join(
    f'{hashlib.sha256(path.read_bytes()).hexdigest()}  {path.relative_to(TARGET).as_posix()}\n' for path in files), encoding='utf-8', newline='\n')
output = TARGET.parent / (TARGET.name + '.zip')
with zipfile.ZipFile(output, 'w', zipfile.ZIP_DEFLATED, compresslevel=6) as archive:
    for path in sorted(TARGET.rglob('*')):
        if path.is_file():
            archive.write(path, path.relative_to(TARGET).as_posix())
digest = hashlib.sha256(output.read_bytes()).hexdigest()
output.with_suffix('.zip.sha256').write_text(f'{digest}  {output.name}\n', encoding='ascii')
print(f'Built {output.name}; size={output.stat().st_size}; SHA256={digest}')
