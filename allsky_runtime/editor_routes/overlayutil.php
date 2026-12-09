<?php
declare(strict_types=1);
// Only the HA-managed read/draft implementation, never original administrative PHP.
define('HA_OVERLAY_PREVIEW',true);
define('HA_OVERLAY_DRAFT',true);
require __DIR__.'/../overlay_read_api.php';
