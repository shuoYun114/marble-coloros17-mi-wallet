"""Author: 烁云辉霞. Read-only, redacted NFC reader reproduction capture."""
import argparse
import datetime
import json
import pathlib
import re
import subprocess
import sys
import time

sys.stdout.reconfigure(encoding="utf-8")


def redact(text):
    text = re.sub(r"(?i)((?:token|secret|password|authorization|cookie|imei|imsi|iccid|cardid|cardno|cardnumber|uidbytes|tagid)\s*[:=]\s*)\S+", r"\1<REDACTED>", text)
    text = re.sub(r"[\w.+-]+@[\w.-]+\.[A-Za-z]{2,}", "<EMAIL_REDACTED>", text)
    text = re.sub(r"(?<![\w])(?:(?:[0-9a-fA-F]{2}:){3,}|(?:[0-9a-fA-F]{2} ){3,})[0-9a-fA-F]{2}(?![\w])", "<BYTES_REDACTED>", text)
    text = re.sub(r"(?i)\b(?:0x)?[0-9a-f]{8,}\b", "<ID_REDACTED>", text)
    text = re.sub(r"(?<!\d)\d{6,}(?!\d)", "<NUMBER_REDACTED>", text)
    return text


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--serial")
    parser.add_argument("--since")
    parser.add_argument("--watch", type=int, default=0)
    parser.add_argument("--check", type=pathlib.Path)
    args = parser.parse_args()

    if args.check:
        events = [json.loads(line).get("event", "") for line in args.check.read_text(encoding="utf-8").splitlines()]
        app_seen = any("onTagDisconnect" in line and "cn.com.bmac.nfc" in line for line in events)
        errors = [line for line in events if "NfcRwRecorder" in line and "onRwError" in line
                  and re.search(r"tagNotPresent|errorReconnect", line)]
        if app_seen and errors:
            print("RED: Beijing transit app tag connection/reconnection failed; events=" + str(len(errors)))
            for line in errors[:12]:
                print(line)
            return 1
        print("INCONCLUSIVE: no verified app-associated connection failure; absence of errors is not a pass")
        return 2
    if not args.serial:
        parser.error("--serial is required for capture")

    if args.watch:
        folder = pathlib.Path(__file__).resolve().parents[1] / "analysis" / "external-reader"
        folder.mkdir(parents=True, exist_ok=True)
        path = folder / (datetime.datetime.now().strftime("watch-%Y%m%d-%H%M%S") + ".jsonl")
        seen = set()
        deadline = time.monotonic() + min(args.watch, 180)
        with path.open("w", encoding="utf-8") as stream:
            stream.write(json.dumps({"author": "烁云辉霞"}, ensure_ascii=False) + "\n")
            while time.monotonic() < deadline:
                logs = subprocess.run(["adb", "-s", args.serial, "logcat", "-d", "-v", "threadtime", "-t", "1000"],
                                      capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=15).stdout
                for line in logs.splitlines():
                    match = re.match(r"\S+\s+\S+\s+\d+\s+\d+\s+([VDIWEF])\s+([^:]+):\s*(.*)", line)
                    if not match:
                        continue
                    level, tag, message = match.groups()
                    if not re.search(r"(?i)nfc|bmac|^NxpNci|tagdispatcher|nativetag", tag):
                        continue
                    if tag.strip() in {"NxpNciR", "NxpNciX"}:
                        continue
                    if re.search(r"(?i)apdu|transceive|\b[rt]x\s*[:=>]|payload|card\s*(?:number|no\b|id\b)|tag\s*id|\baid\b|balance|余额|卡号|证件", message):
                        continue
                    safe = redact(line)
                    if safe not in seen:
                        seen.add(safe)
                        stream.write(json.dumps({"event": safe}, ensure_ascii=False) + "\n")
                        stream.flush()
                        if re.search(r"onRwError|onTagDisconnect|Tag lost|reSelect: exit|dispatchTag|onRemoteEndpointDiscovered", safe):
                            print(safe, flush=True)
                time.sleep(0.8)
        print(str(path), flush=True)
        return

    def adb(*command, allow_missing=False):
        result = subprocess.run(["adb", "-s", args.serial, *command], capture_output=True,
                                text=True, encoding="utf-8", errors="replace", timeout=25)
        if result.returncode and not (allow_missing and result.returncode == 1):
            raise RuntimeError(redact(result.stderr.strip()))
        return result.stdout

    result = {"author": "烁云辉霞", "captured_at": datetime.datetime.now().isoformat(timespec="seconds")}
    activity = adb("shell", "dumpsys", "activity", "activities")
    result["foreground"] = [redact(line.strip()) for line in activity.splitlines()
                            if "topResumedActivity=" in line or "mResumedActivity=" in line]
    dump = adb("shell", "dumpsys", "nfc")
    state_fields = re.compile(r"^\s*(?:mState=|mScreenState=|mIsReaderOptionEnabled=|mReaderModeParams|mDiscoveryParameters|mCurrentDiscoveryParameters|mPollingPaused=|mPowerSavingState=|mIsSecureNfcEnabled=|mIsRecovering=|mIsNfcPollingEnabled=|mReaderModeDeathRecipient)")
    result["nfc_state"] = [redact(line.strip()) for line in dump.splitlines() if state_fields.search(line)]
    time_args = ["-T", args.since] if args.since else ["-t", "1500"]
    logs = adb("logcat", "-d", "-v", "threadtime", *time_args,
               "NfcService:I", "NfcDispatcher:I", "NativeNfcTag:I", "NativeNfcManager:I",
               "NfcNci:W", "libnfc_nci:W", "NfcAdaptation:W", "NxpNci:I", "*:S")
    # Drop card contents rather than retain a partially redacted protocol trace.
    sensitive = re.compile(r"(?i)apdu|transceive|\b[rt]x\s*[:=>]|payload|card\s*(?:number|no\b|id\b)|tag\s*id|\baid\b|balance|余额|卡号|证件")
    result["nfc_events"] = [redact(line) for line in logs.splitlines()
                            if line.strip() and not sensitive.search(line)][-240:]
    pid = adb("shell", "pidof", "cn.com.bmac.nfc", allow_missing=True).strip()
    if pid and pid.split()[0].isdigit():
        app_logs = adb("logcat", "-d", "-v", "threadtime", *time_args,
                       "--pid=" + pid.split()[0], "*:W")
        result["app_warnings"] = [redact(line) for line in app_logs.splitlines()
                                  if not sensitive.search(line)][-100:]
    else:
        result["app_warnings"] = []
    folder = pathlib.Path(__file__).resolve().parents[1] / "analysis" / "external-reader"
    folder.mkdir(parents=True, exist_ok=True)
    path = folder / (datetime.datetime.now().strftime("capture-%Y%m%d-%H%M%S") + ".json")
    path.write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
    print(str(path))
    print(json.dumps(result, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    raise SystemExit(main())
