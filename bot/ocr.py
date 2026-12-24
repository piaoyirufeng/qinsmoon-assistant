# -*- coding: utf-8 -*-
"""Windows OCR helper for design-name labels."""
from __future__ import print_function

import os
import shutil
import subprocess

_PS = r"""
[Console]::OutputEncoding = [System.Text.Encoding]::UTF8
Add-Type -AssemblyName System.Runtime.WindowsRuntime
[Windows.Storage.StorageFile,Windows.Storage,ContentType=WindowsRuntime] | Out-Null
[Windows.Graphics.Imaging.BitmapDecoder,Windows.Graphics,ContentType=WindowsRuntime] | Out-Null
[Windows.Media.Ocr.OcrEngine,Windows.Foundation,ContentType=WindowsRuntime] | Out-Null
[Windows.Storage.Streams.IRandomAccessStream,Windows.Storage.Streams,ContentType=WindowsRuntime] | Out-Null
$asTaskGeneric=([System.WindowsRuntimeSystemExtensions].GetMethods() | Where-Object { $_.Name -eq 'AsTask' -and $_.GetParameters().Count -eq 1 -and $_.GetParameters()[0].ParameterType.Name -eq 'IAsyncOperation`1' })[0]
function Await($op,$type){ $m=$asTaskGeneric.MakeGenericMethod($type); $t=$m.Invoke($null,@($op)); $t.Wait(-1)|Out-Null; $t.Result }
$file=Await ([Windows.Storage.StorageFile]::GetFileFromPathAsync($env:DSH_OCR_IMG)) ([Windows.Storage.StorageFile])
$stream=Await ($file.OpenAsync([Windows.Storage.FileAccessMode]::Read)) ([Windows.Storage.Streams.IRandomAccessStream])
$decoder=Await ([Windows.Graphics.Imaging.BitmapDecoder]::CreateAsync($stream)) ([Windows.Graphics.Imaging.BitmapDecoder])
$bitmap=Await ($decoder.GetSoftwareBitmapAsync()) ([Windows.Graphics.Imaging.SoftwareBitmap])
$engine=[Windows.Media.Ocr.OcrEngine]::TryCreateFromUserProfileLanguages()
$result=Await ($engine.RecognizeAsync($bitmap)) ([Windows.Media.Ocr.OcrResult])
$result.Text
"""


_PS_WORDS = r"""
[Console]::OutputEncoding = [System.Text.Encoding]::UTF8
Add-Type -AssemblyName System.Runtime.WindowsRuntime
[Windows.Storage.StorageFile,Windows.Storage,ContentType=WindowsRuntime] | Out-Null
[Windows.Graphics.Imaging.BitmapDecoder,Windows.Graphics,ContentType=WindowsRuntime] | Out-Null
[Windows.Media.Ocr.OcrEngine,Windows.Foundation,ContentType=WindowsRuntime] | Out-Null
[Windows.Storage.Streams.IRandomAccessStream,Windows.Storage.Streams,ContentType=WindowsRuntime] | Out-Null
$asTaskGeneric=([System.WindowsRuntimeSystemExtensions].GetMethods() | Where-Object { $_.Name -eq 'AsTask' -and $_.GetParameters().Count -eq 1 -and $_.GetParameters()[0].ParameterType.Name -eq 'IAsyncOperation`1' })[0]
function Await($op,$type){ $m=$asTaskGeneric.MakeGenericMethod($type); $t=$m.Invoke($null,@($op)); $t.Wait(-1)|Out-Null; $t.Result }
$file=Await ([Windows.Storage.StorageFile]::GetFileFromPathAsync($env:DSH_OCR_IMG)) ([Windows.Storage.StorageFile])
$stream=Await ($file.OpenAsync([Windows.Storage.FileAccessMode]::Read)) ([Windows.Storage.Streams.IRandomAccessStream])
$decoder=Await ([Windows.Graphics.Imaging.BitmapDecoder]::CreateAsync($stream)) ([Windows.Graphics.Imaging.BitmapDecoder])
$bitmap=Await ($decoder.GetSoftwareBitmapAsync()) ([Windows.Graphics.Imaging.SoftwareBitmap])
$engine=[Windows.Media.Ocr.OcrEngine]::TryCreateFromUserProfileLanguages()
$result=Await ($engine.RecognizeAsync($bitmap)) ([Windows.Media.Ocr.OcrResult])
$items=@()
foreach($line in $result.Lines){
  foreach($w in $line.Words){
    $r=$w.BoundingRect
    $items += [pscustomobject]@{text=$w.Text;x=[int]$r.X;y=[int]$r.Y;w=[int]$r.Width;h=[int]$r.Height}
  }
}
ConvertTo-Json -InputObject @($items) -Compress
"""


def available():
    return os.name == "nt" and (shutil.which("powershell.exe") or shutil.which("powershell"))


def ocr_words(image_path):
    """Return [{'text','x','y','w','h'}] from Windows OCR."""
    ps = shutil.which("powershell.exe") or shutil.which("powershell")
    if os.name != "nt" or not ps:
        return []
    env = dict(os.environ)
    env["DSH_OCR_IMG"] = os.path.abspath(str(image_path))
    try:
        cp = subprocess.run(
            [ps, "-NoProfile", "-ExecutionPolicy", "Bypass", "-Command", _PS_WORDS],
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            env=env,
            timeout=15,
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
        )
        raw = cp.stdout.decode("utf-8-sig", "replace").strip()
        if not raw:
            return []
        import json
        data = json.loads(raw)
        if isinstance(data, dict):
            data = [data]
        return [d for d in data if isinstance(d, dict) and d.get("text")]
    except Exception:
        return []


def ocr_words_enhanced(image_path, scale=2):
    """Upscale/contrast-normalize a crop before Windows OCR.

    The original coordinates are restored by dividing by the scale.
    """
    import tempfile
    from pathlib import Path
    from PIL import Image, ImageEnhance
    try:
        with Image.open(str(image_path)) as im:
            src = im.convert("RGB")
        enlarged = src.resize((src.width * scale, src.height * scale), Image.LANCZOS)
        enlarged = ImageEnhance.Contrast(enlarged).enhance(1.35)
        tmp = Path(tempfile.gettempdir()) / "qsm_ocr_enhanced.png"
        enlarged.save(str(tmp))
        words = ocr_words(str(tmp))
        for w in words:
            w["x"] = int(int(w.get("x", 0)) / scale)
            w["y"] = int(int(w.get("y", 0)) / scale)
            w["w"] = int(int(w.get("w", 0)) / scale)
            w["h"] = int(int(w.get("h", 0)) / scale)
        return words
    except Exception:
        return ocr_words(image_path)


def ocr_text(image_path):
    """Return OCR text, or empty string when unavailable/failed."""
    ps = shutil.which("powershell.exe") or shutil.which("powershell")
    if os.name != "nt" or not ps:
        return ""
    env = dict(os.environ)
    env["DSH_OCR_IMG"] = os.path.abspath(str(image_path))
    try:
        cp = subprocess.run(
            [ps, "-NoProfile", "-ExecutionPolicy", "Bypass", "-Command", _PS],
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            env=env,
            timeout=12,
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
        )
        if cp.returncode != 0:
            return ""
        return cp.stdout.decode("utf-8", "replace").strip()
    except Exception:
        return ""


def compact(text):
    return "".join(str(text or "").split())


def ocr_consensus(image_paths, min_votes=2):
    """Return a stable OCR text from several screenshots.

    The most frequent compact text wins; a single frame is accepted only
    when there is just one frame.  Used for animated/stylized dialogs.
    """
    runs = []
    for path in image_paths:
        words = ocr_words_enhanced(path) or ocr_words(path)
        runs.append((compact("".join(str(w.get("text", "")) for w in words)), words))
    if not runs:
        return "", []
    counts = {}
    for text, _ in runs:
        counts[text] = counts.get(text, 0) + 1
    text = max(counts, key=counts.get)
    if len(runs) > 1 and counts[text] < min_votes:
        return text, max(runs, key=lambda r: len(r[0]))[1]
    for run_text, words in runs:
        if run_text == text:
            return text, words
    return "", []
