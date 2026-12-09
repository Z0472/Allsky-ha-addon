<?php
declare(strict_types=1);
if (($_GET['request']??null)!=='VariableList') {
    http_response_code(501); exit;
}
define('HA_OVERLAY_PREVIEW',true);
require __DIR__.'/../overlay_read_api.php';
