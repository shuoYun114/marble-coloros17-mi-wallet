"""Author: 烁云辉霞. Read only explicitly selected Android packages and redact long numbers."""
import re
import subprocess
import sys
import xml.etree.ElementTree as ET

sys.stdout.reconfigure(encoding="utf-8")
allowed = set(sys.argv[1:])
path = "/data/local/tmp/syhx-ui.xml"
subprocess.run(["adb", "shell", "uiautomator", "dump", path], capture_output=True, timeout=30)
result = subprocess.run(["adb", "shell", "cat", path], capture_output=True,
                        text=True, encoding="utf-8", errors="replace", timeout=10)
subprocess.run(["adb", "shell", "rm", "-f", path], capture_output=True, timeout=10)
try:
    root = ET.fromstring(result.stdout)
except ET.ParseError:
    raise SystemExit("UI tree unavailable")
packages = sorted({node.get("package", "") for node in root.iter("node")})
print("UI packages:", packages)
for node in root.iter("node"):
    if node.get("package") not in allowed or node.get("password") == "true":
        continue
    text = node.get("text") or node.get("content-desc")
    if text:
        text = re.sub(r"(?<!\d)\d{6,}(?!\d)", "<NUMBER_REDACTED>", text)
        text = re.sub(r"[\w.+-]+@[\w.-]+\.[A-Za-z]{2,}", "<EMAIL_REDACTED>", text)
        print(text, node.get("resource-id"), node.get("bounds"),
              "clickable=" + node.get("clickable", ""), "checked=" + node.get("checked", ""))
