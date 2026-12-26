"""Author: 烁云辉霞. Assemble the previously verified hooks without modifying their sources."""
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
target = ROOT / 'hook/wallet-all-in-one/src'
for module in ('account-framework-compat', 'tsm-isolated-install'):
    source = ROOT / 'hook' / module / 'src'
    for path in source.rglob('*.java'):
        text = path.read_text(encoding='utf-8')
        if 'DEBUG-syhx' in text or 'Diagnostics.install' in text:
            raise SystemExit('Temporary diagnostics are not allowed in the combined hook')
        if path.name == 'IsolationEntry.java':
            old = 'new ComponentName("cn.syhx.tsmcompat",'
            if text.count(old) != 1:
                raise SystemExit('Consent redirect source changed; review required')
            text = text.replace(old, 'new ComponentName("cn.syhx.walletcompat",')
            marker = 'XposedBridge.log("[SYHX-TsmIsolation] API 37 package scan hook installed");'
            if text.count(marker) != 1:
                raise SystemExit('Package scan readiness point changed; review required')
            text = text.replace(marker, marker + '\n            cn.syhx.walletcompat.BootstrapState.recordReady(modulePath);')
        output = target / path.relative_to(source)
        output.parent.mkdir(parents=True, exist_ok=True)
        output.write_text(text, encoding='utf-8', newline='\n')
print('PASS: combined hook sources prepared; original hook sources preserved')
