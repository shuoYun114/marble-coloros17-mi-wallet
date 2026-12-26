"""Author: 烁云辉霞. Checks the currently selected native card page without changing a card."""
import subprocess
import sys
import xml.etree.ElementTree as ET

sys.stdout.reconfigure(encoding='utf-8')
remote = '/data/local/tmp/syhx-date-check.xml'
try:
    subprocess.run(['adb', 'shell', 'uiautomator', 'dump', remote], capture_output=True, check=True, timeout=30)
    result = subprocess.run(['adb', 'shell', 'cat', remote], capture_output=True, check=True, timeout=10)
    root = ET.fromstring(result.stdout)
finally:
    subprocess.run(['adb', 'shell', 'rm', '-f', remote], capture_output=True, timeout=10)
nodes = [node for node in root.iter('node') if node.get('package') == 'com.miui.tsmclient']
texts = [node.get('text', '') for node in nodes]
if not nodes:
    print('BLOCKED: smart-card UI is not visible; unlock and select the student card')
    raise SystemExit(2)
if any('卡片日期错误' in text for text in texts):
    print('FAIL: original smart-card UI displays 卡片日期错误')
    raise SystemExit(1)
if not any(text in ('交通卡', '更多操作') for text in texts):
    print('BLOCKED: select the student transit-card detail page before checking')
    raise SystemExit(2)
dates = [text for text in texts if text == '2029-09-30']
if not dates:
    print('INCONCLUSIVE: no date-error dialog, but expected 2029-09-30 is not visible; open student-card details')
    raise SystemExit(2)
print('PASS: no date-error dialog and native card details show 2029-09-30; verify fresh SE reading separately')
