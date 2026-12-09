<?php
declare(strict_types=1);
// Render original markup without the upstream administrative bootstrap.
// CLI-only fixture generator; never installed in the runtime.
$upstream = getenv('ALLSKY_UPSTREAM');
if (!is_string($upstream) || !is_dir($upstream.'/html')) {
    throw new RuntimeException('Pinned upstream checkout required');
}
$assetRoot = realpath($upstream.'/html');
$assetManifest = [];
function addAsset(array $paths): string {
    global $assetRoot, $assetManifest;
    $output = '';
    foreach ($paths as $path) {
        if (!is_string($path) || !preg_match('~\A/(?:js|css)/[A-Za-z0-9_./-]+\.(?:js|css)\z~D',$path) ||
            str_contains($path,'..')) throw new RuntimeException('Unexpected upstream asset');
        $resolved = realpath($assetRoot.$path);
        if ($resolved === false || !str_starts_with($resolved,$assetRoot.'/') || !is_file($resolved)) {
            throw new RuntimeException('Missing original asset: '.$path);
        }
        $assetManifest[] = $path;
        $url = htmlspecialchars(ltrim($path,'/'),ENT_QUOTES,'UTF-8');
        $output .= str_ends_with($path,'.css') ? '<link rel="stylesheet" href="'.$url.'">' : '<script src="'.$url.'"></script>';
    }
    return $output;
}
final class StatusMessages {
    public function showMessages(): void {}
}
function getTOD(): string {return in_array('--preview-html',$GLOBALS['argv']??[],true) ? 'preview' : 'night';} // Markup only; not a live day/night assertion.
function doHelpLink(string $ignored): void {}
$settings_array = [];
$pageHeaderTitle = 'Native Overlay Editor';
$pageIcon = 'fa-solid fa-layer-group';
$pageHelp = '';
require $assetRoot.'/includes/overlay.php';
$baseAssets = addAsset([
    '/js/bootstrap/dist/css/bootstrap.min.css',
    '/css/allsky.css',
    '/js/jquery/dist/jquery.min.js',
    '/js/bootstrap/dist/js/bootstrap.min.js'
]);
ob_start();
DisplayOverlay('current/image.jpg');
$markup = ob_get_clean();
foreach (['oeeditor','oe-save','oe-add-text','oe-add-image','oe-editor-stage','oe-show-overlay-manager'] as $id) {
    if (!str_contains($markup,'id="'.$id.'"')) throw new RuntimeException('Missing original editor element: '.$id);
}
if (!in_array('/js/konva/konva.min.js',$assetManifest,true)) throw new RuntimeException('Native Konva dependency missing');
if (count($assetManifest)<30) throw new RuntimeException('Incomplete asset list');
// The pinned upstream html/index.php supplies this mount outside DisplayOverlay().
// Without it the jQuery allskyMM plugin never registers its oe-startup handler.
$managerMount = '<div id="oe-overlay-manager"></div>';
if (in_array('--preview-html',$argv??[],true)) {
    echo '<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>Native Overlay Preview</title>'.$baseAssets.'<script src="ha-overlay-preview.js"></script></head><body><p role="status" id="ha-overlay-preview-status"><a href="dashboard.php">Control Deck</a> · Original editor preview. Choose <a href="overlay_preview.html?preview=day">day template</a> or <a href="overlay_preview.html?preview=night">night template</a>. Legacy font names refer to open Liberation replacements in this build. Save stores literal text and supported positions, sizes, rotation, opacity and colours for existing fields in a private draft. Other changes are NOT saved; active template selection and activation remain separate.</p>'.$markup.$managerMount.'</body></html>';
    exit;
}
if (in_array('--html',$argv??[],true)) {
    echo '<!doctype html><html lang="en"><head><meta charset="utf-8"><title>Native overlay browser fixture</title>'.$baseAssets.'<meta name="ha-overlay-csrf" content="FIXTURE_CSRF_PLACEHOLDER"><script src="ha-overlay-draft.js"></script></head><body><p id="ha-overlay-save-status" role="status" aria-live="polite">Draft only: capture templates are unchanged.</p><section aria-label="Restricted text activation"><p>Saved draft only. Review literal text changes; all other changes are excluded. Capture must be stopped.</p><button type="button" id="ha-overlay-review">Review saved text</button><div id="ha-overlay-review-fields"></div><button type="button" id="ha-overlay-activate" disabled>Activate selected text</button><button type="button" id="ha-overlay-restore" disabled>Restore previous text version</button><p id="ha-overlay-activation-status" role="status" aria-live="polite"></p></section>'.$markup.$managerMount.'</body></html>';
    exit;
}
echo json_encode(['originalMarkupBytes'=>strlen($markup),'assets'=>$assetManifest],JSON_PRETTY_PRINT|JSON_UNESCAPED_SLASHES)."\n";
