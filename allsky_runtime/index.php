<?php
$opts=json_decode((string)@file_get_contents("/run/ha-allsky/options.json"),true)?:[];
if (!isset($_GET["diagnostics"]) && ($opts["guided_setup"]??false)===true && !($opts["camera_setup"]??false) && !($opts["capture_enabled"]??false) && !is_file("/data/ha-allsky-runtime/config/settings.json")) { header("Location: ./setup.php"); exit; }
?>
<!doctype html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1"><title>Allsky for HA</title>
<style>body{font-family:system-ui;margin:2rem;color:#ddd;background:#15191e}a{color:#7ac8ff}pre{white-space:pre-wrap;background:#232932;padding:1rem}h1{font-size:1.6rem}</style></head>
<body><h1>Allsky for HA 1.0.0</h1><p>Use Camera setup to select or switch cameras. A USB ZWO and a Raspberry Pi HQ can stay connected. One camera captures at a time.</p><p><a href="./setup.php">Camera setup</a></p><p><a href="./native/index.php"><strong>Original Allsky WebUI</strong></a></p><p><a href="./dashboard.php"><strong>Open Allsky Control Deck</strong></a> · <a href="./live.php">Original Allsky live view</a> · <a href="./native_settings.php">Original Allsky settings (selected fields editable)</a></p><p><a href="./overlay_preview.html">Original graphic overlay editor (text and layout drafts)</a> · <a href="./overlay_selection.html">Native overlay template selection</a></p><p><a href="./archive.php"><strong>Native image and night archive</strong></a></p><pre id="result">Loading diagnostics...</pre>
<script>
async function refresh(){try{const r=await fetch('./health.php',{cache:'no-store'});document.getElementById('result').textContent=JSON.stringify(await r.json(),null,2)}catch(e){document.getElementById('result').textContent='Health endpoint unavailable'}}
refresh();setInterval(refresh,5000);
</script></body></html>
