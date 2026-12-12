<?php
// Compatibility only: the actual entry point, HTML, handlers, and algorithms
// are upstream Allsky. The only trust boundary is the Supervisor peer + user.
// The upstream System and network handlers administer a standalone Pi. In HA's
// native shell, use its original status rows without invoking those handlers.
const HA_NATIVE_NETWORK_PAGES = ['LAN_info', 'WLAN_info', 'wifi', 'dhcp_conf'];
function ha_native_host_page(string $page): bool {
    if ($page !== 'system' && $page !== 'auth_conf' && !in_array($page, HA_NATIVE_NETWORK_PAGES, true)) {
        return false;
    }
    global $pageHeaderTitle, $pageIcon, $pageHelp, $settings_array;
    $escape = static fn($value) => htmlspecialchars((string)$value, ENT_QUOTES | ENT_SUBSTITUTE, 'UTF-8');
    echo "<div class='panel panel-allsky' id='ha-native-host-panel'><div class='panel-heading clearfix'><span><i class='"
        . $escape($pageIcon) . "'></i> " . $escape(strip_tags($pageHeaderTitle)) . "</span>";
    if (!empty($pageHelp)) doHelpLink($pageHelp);
    echo "</div><div class='panel-body'>";

    if ($page === 'system') {
        require_once 'includes/system.php';
        $service = json_decode((string)@file_get_contents('/run/ha-allsky/status.json'), true);
        renderSystemInfoRow('Allsky version', $escape(ALLSKY_VERSION));
        renderSystemInfoRow('Capture state', $escape($service['capture_state'] ?? 'Unavailable'));
        if (($service['capture'] ?? false) === true) {
            renderSystemInfoRow('Allsky uptime', $escape(getAllskyUptimeText()));
        }
        renderSystemInfoRow('Configured camera', $escape($settings_array['cameramodel'] ?? 'Unavailable'));
        $free = @disk_free_space(ALLSKY_IMAGES);
        $total = @disk_total_space(ALLSKY_IMAGES);
        renderSystemInfoRow('Archive filesystem', $free !== false && $total > 0
            ? $escape(formatSize($free) . ' free of ' . formatSize($total)) : 'Unavailable');
        echo "<p>Home Assistant OS manages power and system administration on this Raspberry Pi.</p>"
            . "<p><button type='button' class='btn btn-default' disabled>Reboot Pi</button> "
            . "<button type='button' class='btn btn-default' disabled>Shut down Pi</button></p>"
            . "<a href='/config/system' target='_top'>Open Home Assistant system settings</a>";
    } elseif ($page === 'auth_conf') {
        echo "<p>Home Assistant manages the account used to open this app. "
            . "Open your Home Assistant profile to manage your sign-in settings.</p>"
            . "<a href='/profile' target='_top'>Open Home Assistant profile</a>";
    } else {
        echo "<p>Home Assistant OS manages Ethernet, Wi-Fi and IP settings for this Raspberry Pi. "
            . "Open Settings &rarr; System &rarr; Network in Home Assistant.</p>";
        if ($page === 'dhcp_conf') {
            echo "<p>To change DHCP server leases or reservations, use the router or server providing DHCP on your network.</p>";
        }
        echo "<a href='/config/network' target='_top'>Home Assistant network settings</a>";
    }
    echo "</div></div>";
    return true;
}

// Old system messages contain standalone-root links and external="true".
// Resolve them for this request, without persisting an Ingress session path.
function ha_native_page_links(string $html, string $prefix, array $pages, array $websiteLinks = []): string {
    $attribute = '~\s+([^\s=<>/"\x27]+)(?:\s*=\s*(?:"([^"]*)"|\x27([^\x27]*)\x27|([^\s"\x27=<>`]+)))?~';
    return preg_replace_callback('~<a\b(?:"[^"]*"|\x27[^\x27]*\x27|[^"\x27>])*>~i',
        static function(array $anchor) use($prefix, $pages, $attribute, $websiteLinks): string {
            $tag = $anchor[0];
            preg_match_all($attribute, $tag, $attributes, PREG_SET_ORDER | PREG_UNMATCHED_AS_NULL);
            $hrefs = [];
            foreach ($attributes as $attr) {
                if (strtolower($attr[1]) === 'href') $hrefs[] = $attr[2] ?? $attr[3] ?? $attr[4] ?? '';
            }
            if (count($hrefs) !== 1) return $tag;
            $url = parse_url(html_entity_decode($hrefs[0], ENT_QUOTES | ENT_HTML5, 'UTF-8'));
            if (!is_array($url) || isset($url['scheme']) || isset($url['host'])) return $tag;
            $path = $url['path'] ?? '';
            if (isset($websiteLinks[$path])) {
                $destination = $prefix.'/native/allsky/'.$websiteLinks[$path]
                    . (isset($url['query']) ? '?'.$url['query'] : '');
            } else {
                if (!in_array($path, ['/', '/index.php', $prefix.'/native/index.php'], true) ||
                    !isset($url['query'])) return $tag;
                parse_str($url['query'], $query);
                if (!is_string($query['page'] ?? null) || !in_array($query['page'], $pages, true)) return $tag;
                // The native bad-frame warning includes a standalone report flag.
                // Its HA helper already requests HTML. Keep the route allowlist strict.
                $route = $url['query'] === 'page=helper&helper=bad_images&html=true'
                    ? 'page=helper&helper=bad_images' : $url['query'];
                $destination = $prefix.'/native/index.php?'.$route;
            }
            $href = htmlspecialchars($destination
                . (isset($url['fragment']) ? '#'.$url['fragment'] : ''), ENT_QUOTES | ENT_SUBSTITUTE, 'UTF-8');
            return preg_replace_callback($attribute, static function(array $attr) use($href): string {
                return match (strtolower($attr[1])) {
                    'href' => ' href="'.$href.'"',
                    // Upstream JavaScript resets target=_blank on external=true anchors.
                    'external', 'target' => '',
                    default => $attr[0],
                };
            }, $tag) ?? $tag;
        }, $html) ?? $html;
}

// Adapt only the rendered Camera Type row on the HA settings page.
// Keep native settings files, form submission, CSRF and POST checks intact.
function ha_camera_setup_link(string $body): string {
    return preg_replace_callback(
        '~(<select\b[^>]*\bname=\x27cameratype\x27[^>]*>)(.*?)'
        . '(</select>\s*</span>\s*</td>\s*<td\b[^>]*>\s*<span class=\x27setting-description-text\x27>)'
        . '.*?(</span></td>)~s',
        static function(array $m): string {
            if (!preg_match("~<option value='(RPi|ZWO)' selected>~", $m[2], $selected)) return $m[0];
            $hq = $selected[1] === 'RPi';
            $options = $hq ? preg_replace("~<option value='Refresh'>[^<]*</option>~", '', $m[2]) : $m[2];
            $hint = 'To switch between USB ZWO and Raspberry Pi HQ, open '
                . '<a href="../camera_switch.php">Camera setup</a>.';
            if (!$hq) $hint .= ' Refresh only checks connected ZWO cameras.';
            return $m[1].$options.$m[3].$hint.$m[4];
        }, $body, 1) ?? $body;
}

function ha_native_reject(int $code): never {
    http_response_code($code);
    header('Cache-Control: no-store');
    header('Content-Type: application/json');
    echo json_encode(['error'=>true, 'message'=>'HA Ingress rejected the request (HTTP '.$code.').']);
    exit;
}

// The caller has already validated the native settings form, including CSRF
// and the rule that camera changes must be submitted on their own.
function ha_native_camera_change(bool $refresh, string $model, string $number, bool $restart): bool {
    global $status;
    $argv = ['/usr/bin/python3', '/opt/ha-web/native_camera.py'];
    if ($restart) $argv[] = '--restart';
    if ($refresh) {
        $argv[] = 'refresh';
    } else {
        $argv[] = 'select';
        $argv[] = $model;
        if ($number !== '') $argv[] = $number;
    }
    $process = proc_open($argv, [
        0 => ['file', '/dev/null', 'r'],
        1 => ['pipe', 'w'],
        2 => ['redirect', 1],
    ], $pipes);
    if (!is_resource($process)) {
        $status->addMessage('Could not contact the camera worker.', 'danger');
        return false;
    }
    $output = trim(stream_get_contents($pipes[1]));
    fclose($pipes[1]);
    $ok = proc_close($process) === 0;
    if ($output === '') $output = $ok ? 'Camera settings updated.' : 'Camera request failed.';
    $status->addMessage(htmlspecialchars($output, ENT_QUOTES | ENT_SUBSTITUTE, 'UTF-8'), $ok ? 'success' : 'danger');
    return $ok;
}

if (($_SERVER['REMOTE_ADDR'] ?? '') !== '172.30.32.2') ha_native_reject(403);
$prefix = $_SERVER['HTTP_X_INGRESS_PATH'] ?? '';
$user = $_SERVER['HTTP_X_REMOTE_USER_ID'] ?? '';
$groups = explode(',', $_SERVER['HTTP_X_REMOTE_USER_GROUPS'] ?? '');
if (!preg_match('~^/api/hassio_ingress/[A-Za-z0-9_-]{1,256}/?$~D', $prefix) ||
    !preg_match('~^[A-Za-z0-9_-]{1,128}$~D', $user) ||
    !in_array('system-admin', $groups, true)) ha_native_reject(403);
$prefix = rtrim($prefix, '/');
$root = '/opt/upstream/html';
$entry = realpath($_SERVER['SCRIPT_FILENAME'] ?? '');
$method = $_SERVER['REQUEST_METHOD'] ?? '';
$pages = ['live_view','list_days','list_images','list_videos','list_keolapses',
          'list_keograms','list_startrails','list_meteors','configuration','editor','overlay','module','charts','support','helper'];
$pages = array_merge($pages, HA_NATIVE_NETWORK_PAGES, ['system', 'auth_conf']);
$reportHelpers = ['check_allsky','bad_images'];
$formHelpers = ['startrails_settings','stretch_settings','timelapse_settings','constellation_overlay'];
$helpers = array_merge($reportHelpers, $formHelpers);
$reads = [
    'supportutils.php' => ['SupportFilesList'],
    'helperutils.php' => ['HelperRun','HelperCommand','ImagePickerList'],
    'uiutil.php' => ['EditorFiles','EditorFile','DirectoryBrowserList','AllskyStatus','DayNightStatus','CPULoad','CPUTemp','MemoryUsed','ThrottleStatus','Uptime','ListFileTypeContent'],
    'overlayutil.php' => ['AppConfig','AutoExposure','Config','Configs','Data','FontNames','Fonts','Formats',
        'ImageDetails','Images','LoadOverlay','OverlayData','OverlayList','Overlays','Status','ImageName',
        'Suggest','ValidateFilename','MaskProjects','MaskProject','MaskBackground'],
    'moduleutil.php' => ['AllskyVariables','AllskyKameraStatus','ModuleBaseData','Modules','ModulesSettings',
        'SuggestedModules','SunData','TemplateList','VariableList'],
    'chartutil.php' => ['AvailableGraphs','AvailableVariables','SaveCharts','LoadCustomChart'],
];
// The native handlers retain their own verb allowlists and CSRF validation.
// Do not expose host management, arbitrary command tools, module installers,
// or legacy mutating GET routes through the container UI.
$writes = [
    'supportutils.php' => ['DownloadLog','ChangeGithubId','DeleteLog'],
    'helperutils.php' => ['HelperCommand','HelperCommandRun'],
    'uiutil.php' => ['EditorFile','Multiple','AllskyControl'],
    'overlayutil.php' => ['AppConfig','Config','Data','NewOverlay','SaveSettings'],
    'moduleutil.php' => ['Modules','ModulesSettings','CheckModuleDependencies','TestModule'],
    'chartutil.php' => ['GraphData','ModuleGraphData','VariableSeriesData','SaveCharts','SaveCustomChart','DeleteCustomChart','LoadCustomChart'],
];
$websiteRoot = '/data/ha-allsky-runtime/website';
$websiteSource = $root.'/allsky/';
$websiteEntry = is_string($entry) && str_starts_with($entry, $websiteSource)
    ? substr($entry, strlen($websiteSource)) : null;
$websitePages = ['index.php', 'viewSettings.php', 'getForecast.php',
    'keograms/index.php', 'keolapses/index.php', 'meteors/index.php',
    'startrails/index.php', 'videos/index.php'];
$websiteWorkingDirectory = null;
if ($websiteEntry !== null) {
    // Execute only shipped Website entry points. Uploaded PHP, includes and the
    // Remote Website command-file handler are not HTTP entry points in HA.
    if (!in_array($websiteEntry, $websitePages, true)) ha_native_reject(404);
    if ($method !== 'GET') ha_native_reject(405);
    $websiteDirectory = dirname($websiteEntry);
    $websiteWorkingDirectory = $websiteRoot
        . ($websiteDirectory === '.' ? '' : '/'.$websiteDirectory);
    if (realpath($websiteWorkingDirectory) !== $websiteWorkingDirectory)
        ha_native_reject(409);
} elseif ($entry === $root.'/index.php') {
    $page = $_GET['page'] ?? $_POST['page'] ?? 'live_view';
    if (!in_array($method,['GET','POST'],true) || !is_string($page) || !in_array($page,$pages,true))
        ha_native_reject(404);
    if ($page==='helper') {
        $helper = $_GET['helper'] ?? $_POST['helper'] ?? null;
        if (!in_array($helper, $helpers, true)) ha_native_reject(404);
    }
    if ($method==='POST') {
        if ((int)($_SERVER['CONTENT_LENGTH']??0)>1048576) ha_native_reject(413);
        if (array_key_exists('clear', $_POST)) {
            // The original system-message form is available on every native page.
            // Accept only this exact action, never a mixed settings/action POST.
            $clearFields = $page==='helper' ? ['page','clear','filetime','csrf_token','helper'] : ['page','clear','filetime','csrf_token'];
            if (array_diff(array_keys($_POST), $clearFields) ||
                ($page==='helper' && ($_POST['helper']??null)!==$helper) ||
                ($_POST['page']??null)!==$page || $_POST['clear']!=='true') ha_native_reject(405);
            $filetime=$_POST['filetime']??null;
            if (!is_string($filetime) || !preg_match('~^[1-9][0-9]{0,11}$~D',$filetime)) ha_native_reject(400);
            if (!is_string($_POST['csrf_token']??null) || $_POST['csrf_token']==='') ha_native_reject(403);
        } else {
            if ($page!=='configuration' || !isset($_POST['save_settings']) || isset($_POST['reset_settings'])) ha_native_reject(405);
            // A fresh profile is incomplete until its durable installer journal
            // is removed. Native settings writes must not race that transaction.
            $firstCameraJournal = '/data/ha-allsky-runtime/first-camera-transaction.json';
            if (!is_file('/data/ha-allsky-runtime/config/settings.json') ||
                file_exists($firstCameraJournal) || is_link($firstCameraJournal)) ha_native_reject(409);
            $activeCamera = json_decode((string)@file_get_contents('/data/ha-allsky-runtime/config/settings.json'), true);
            $allowedCameraTypes = (($activeCamera['cameratype'] ?? '') === 'RPi') ? ['RPi'] : ['ZWO', 'Refresh'];
            // Cross-backend replacement and RPi refresh need separate acceptance.
            if (isset($_POST['cameratype']) && !in_array($_POST['cameratype'], $allowedCameraTypes, true)) ha_native_reject(409);
            if (isset($_POST['extraargs']) && $_POST['extraargs'] !== '') ha_native_reject(409);
            if (($activeCamera['cameratype'] ?? '') === 'RPi') {
                // convertJSON --capture-only emits one raw name=value per line.
                // Preserve native free text elsewhere without permitting another
                // capture argument, or breaking RPi's quoted filename/tuning path.
                $captureOptions = json_decode((string)@file_get_contents('/data/ha-allsky-runtime/config/options.json'), true);
                if (!is_array($captureOptions) || !$captureOptions) ha_native_reject(409);
                $hasCaptureSettings = false;
                foreach ($captureOptions as $captureOption) {
                    if (!is_array($captureOption)) ha_native_reject(409);
                    if (($captureOption['usage'] ?? '') !== 'capture') continue;
                    $captureKey = $captureOption['name'] ?? '';
                    if (!is_string($captureKey) || !preg_match('~^[a-z][a-z0-9_]*$~D', $captureKey)) ha_native_reject(409);
                    $hasCaptureSettings = true;
                    if (!array_key_exists($captureKey, $_POST)) continue;
                    $captureValue = $_POST[$captureKey];
                    if (!is_string($captureValue)) ha_native_reject(409);
                    if (preg_match('/[\\r\\n\\x00]/', $captureValue) ||
                        (in_array($captureKey, ['filename', 'daytuningfile', 'nighttuningfile'], true) &&
                         preg_match('/[\\x00-\\x1f\\x7f\\x27]/', $captureValue))) ha_native_reject(409);
                }
                if (!$hasCaptureSettings) ha_native_reject(409);
            }
            if (isset($_POST['cameramodel']) && (!is_string($_POST['cameramodel']) ||
                !preg_match('~^[A-Za-z0-9][A-Za-z0-9 ._+-]{0,62}$~D', $_POST['cameramodel']))) ha_native_reject(400);
            if (isset($_POST['cameranumber']) && (!is_string($_POST['cameranumber']) ||
                !preg_match('~^[0-9]$~D', $_POST['cameranumber']))) ha_native_reject(400);
            // A second settings save must not overwrite the model/profile that
            // the first request is updating. Hold until this PHP request ends.
            $haSettingsLock = fopen('/run/ha-allsky/native-settings.lock', 'c');
            if (!$haSettingsLock || !flock($haSettingsLock, LOCK_EX | LOCK_NB)) ha_native_reject(409);
        }
    }
    foreach ($_GET as $key=>$value) {
        if ($key==='page' || ($page==='helper' && $key==='helper')) continue;
        if ($key==='_ts' && is_string($value) && ctype_digit($value)) continue;
        if ($key!=='day' || !is_string($value) || !preg_match('~^(?:20[0-9]{6}|All)$~D',$value)) ha_native_reject(404);
    }
} elseif ($entry === $root.'/includes/video_player.php') {
    if ($method !== 'GET') ha_native_reject(405);
} else {
    $name = basename((string)$entry);
    if ($entry !== $root.'/includes/'.$name || !isset($reads[$name])) ha_native_reject(404);
    $op = $_GET['request'] ?? '';
    if (!is_string($op)) ha_native_reject(400);
    if ($name==='helperutils.php' && $op!=='ImagePickerList') {
        $helper = $_GET['helper'] ?? null;
        if (!in_array($helper, $helpers, true) ||
            (isset($_POST['helper']) && $_POST['helper']!==$helper)) ha_native_reject(404);
        if ($op==='HelperCommandRun') {
            if ($helper!=='startrails_settings' || ($_POST['command_button_index']??null)!=='0') ha_native_reject(405);
        } elseif ($method !== (in_array($helper,$reportHelpers,true) ? 'GET' : 'POST')) ha_native_reject(405);
    }
    if ($method==='GET') {
        if (!in_array($op,$reads[$name],true)) ha_native_reject(404);
        if ($name==='moduleutil.php' && $op==='Modules' &&
            !in_array($_GET['event']??'', ['day','night','daynight','nightday','periodic'], true)) ha_native_reject(400);
    } elseif ($method==='POST') {
        if (!in_array($op,$writes[$name]??[],true)) ha_native_reject(405);
        if ((int)($_SERVER['CONTENT_LENGTH']??0)>1048576) ha_native_reject(413);
        if ($name==='uiutil.php' && $op==='Multiple') {
            $batch=json_decode((string)file_get_contents('php://input'),true);
            if (!is_array($batch) || count($batch)>16) ha_native_reject(400);
            foreach ($batch as $item) {
                if (!is_array($item) || !in_array($item['data']??'', ['AllskyStatus','DayNightStatus','CPULoad','CPUTemp','MemoryUsed','ThrottleStatus','Uptime'],true)) ha_native_reject(400);
            }
        }
        // Keep upstream's flow writer, with only container path boundaries and
        // mutual exclusion of the old HA-options-managed Publish Data instance.
        if ($name==='moduleutil.php' && in_array($op,['Modules','TestModule'],true)) {
            $testing=$op==='TestModule';
            if ($testing) {
                if (!in_array($_POST['dayNight']??'', ['day','night'],true) ||
                    !is_string($_POST['module']??null) ||
                    !preg_match('~^[A-Za-z0-9_]+$~D',$_POST['module'])) ha_native_reject(400);
            } elseif (!in_array($_POST['config']??'', ['day','night','daynight','nightday','periodic'], true)) ha_native_reject(400);
            $opts=json_decode((string)@file_get_contents('/run/ha-allsky/options.json'),true)?:[];
            if (($opts['mqtt_enabled']??false)===true) {
                http_response_code(409);
                header('Content-Type: application/json');
                echo json_encode(['message'=>'Disable legacy HA-managed MQTT options and restart before editing native module flows.']);
                exit;
            }
            $raw=$_POST[$testing?'flow':'configData']??null;
            $flow=is_string($raw)?json_decode($raw):null;
            if (!is_object($flow)) ha_native_reject(400);
            if ($testing && (count(get_object_vars($flow))!==1 ||
                !property_exists($flow,$_POST['module']))) ha_native_reject(400);
            foreach ($flow as $key=>$module) {
                if (!preg_match('~^[A-Za-z0-9_]+$~D',(string)$key) ||
                    !is_object($module) || ($module->module??null)!=='allsky_'.$key.'.py' ||
                    ($module->metadata->module??null)!=='allsky_'.$key ||
                    !in_array($module->type??null,['system','user'],true)) ha_native_reject(400);
                $filename=$module->module;
                $installed=false;
                foreach (['/opt/upstream/scripts/modules','/opt/allsky/modules','/data/ha-allsky-runtime/config/myFiles/modules'] as $directory) {
                    $candidate=$directory.'/'.$filename;
                    if (is_file($candidate) && !is_link($candidate)) { $installed=true; break; }
                }
                if (!$installed) ha_native_reject(400);
            }
            if ($testing) {
                // Upstream uses one test_flow.json; serialize tests across HA sessions.
                $ha_test_lock=fopen('/run/ha-allsky/native-module-test.lock','c');
                if ($ha_test_lock===false || !flock($ha_test_lock,LOCK_EX|LOCK_NB)) ha_native_reject(409);
                register_shutdown_function(static function() use($ha_test_lock): void {
                    @unlink('/data/ha-allsky-runtime/config/modules/test_flow.json');
                    @unlink('/data/ha-allsky-runtime/config/modules/test_flow-debug.json');
                    flock($ha_test_lock,LOCK_UN);
                    fclose($ha_test_lock);
                });
            }
        } elseif ($name==='moduleutil.php' && $op==='CheckModuleDependencies') {
            if (!in_array($_POST['flow']??'', ['day','night','daynight','nightday','periodic'], true)) ha_native_reject(400);
            $check=$_POST['check']??[];
            if (!is_array($check)) ha_native_reject(400);
            foreach ($check as $filename) {
                if (!is_string($filename)||!preg_match('~^allsky_[A-Za-z0-9_]+[.]py$~D',$filename)) ha_native_reject(400);
            }
        }
    } else ha_native_reject(405);
}
define('HA_ALLSKY_NATIVE_INGRESS', true);
$_SERVER['DOCUMENT_ROOT']=$root;
$_SERVER['PHP_SELF']=$prefix.'/native'.substr($entry,strlen($root));
chdir($websiteWorkingDirectory ?? dirname($entry));
session_name('AllskyNative');
ini_set('session.use_strict_mode','1');
ini_set('session.use_only_cookies','1');
session_set_cookie_params(['lifetime'=>0,'path'=>$prefix.'/native/','secure'=>
    (($_SERVER['HTTP_X_FORWARDED_PROTO']??'')==='https'),'httponly'=>true,'samesite'=>'Lax']);
session_start();
if (($_SESSION['ha_user']??null)!==$user || ($_SESSION['ha_path']??null)!==$prefix) {
    session_regenerate_id(true);
    $_SESSION=['ha_user'=>$user,'ha_path'=>$prefix];
}
$_SESSION['auth']=true;
$_SESSION['user']=$user;
// Upstream useLogin() generates the token and UTILBASE validates it as normal.
header('Cache-Control: no-store');
$websiteLinks = [
    'allsky/index.php' => 'index.php',
    '/allsky/index.php' => 'index.php',
    $prefix.'/native/allsky/index.php' => 'index.php',
];
if ($websiteEntry !== null && $websiteEntry !== 'getForecast.php') {
    foreach (['/', 'index.php', './index.php', '../index.php', '/allsky/',
              $prefix.'/native/allsky/'] as $url) $websiteLinks[$url] = 'index.php';
    foreach (['keograms','keolapses','meteors','startrails','videos'] as $gallery) {
        foreach ([$gallery, $gallery.'/', $gallery.'/index.php',
                  '/'.$gallery.'/', '/allsky/'.$gallery.'/',
                  $prefix.'/native/allsky/'.$gallery.'/'] as $url)
            $websiteLinks[$url] = $gallery.'/index.php';
    }
    // The Website keeps its original relative assets and JavaScript. Only
    // standalone URL roots are projected into this request's Ingress namespace.
    $websiteBase = $prefix.'/native/allsky/'
        . ($websiteDirectory === '.' ? '' : $websiteDirectory.'/');
    $websiteBaseAdded = false;
    ob_start(static function(string $body) use($prefix, $websiteLinks, $websiteBase, &$websiteBaseAdded): string {
        if (!$websiteBaseAdded && preg_match('~<head\b[^>]*>~i', $body)) {
            $body = preg_replace('~<head\b[^>]*>~i',
                '$0<base href="'.htmlspecialchars($websiteBase, ENT_QUOTES).'">', $body, 1);
            $websiteBaseAdded = true;
        }
        $body = ha_native_page_links($body, $prefix, [], $websiteLinks);
        return preg_replace_callback('~(["\x27\x60])/current/~',
            static fn($match) => $match[1].$prefix.'/native/current/', $body) ?? $body;
    }, $websiteDirectory === '.' ? 0 : 1);
} elseif ($entry===$root.'/index.php' || $entry===$root.'/includes/video_player.php' || ($entry===$root.'/includes/uiutil.php' && ($_GET['request']??'')==='ListFileTypeContent')) {
    // Prefix only known web URL roots in rendered markup/inline JavaScript.
    // The pinned native PHP source and all vendor JavaScript are unchanged.
    $cameraSettingsPage = $entry === $root.'/index.php' && ($page ?? '') === 'configuration';
    ob_start(static function(string $body) use($prefix, $pages, $websiteLinks, $cameraSettingsPage): string {
        $base=$prefix.'/native/';
        if ($cameraSettingsPage) $body = ha_camera_setup_link($body);
        $body=preg_replace('~<head\b[^>]*>~i', '$0<base href="'.htmlspecialchars($base,ENT_QUOTES).'">', $body,1);
        $body=ha_native_page_links($body, $prefix, $pages, $websiteLinks);
        $body=preg_replace_callback(
            '~(["\x27\x60])/(native/|(?:(?:js|css|allsky|images|current|overlay|overlayTemplates|docs|documentation|includes|weblogs)/)|(?:index[.]php|favicon[.-]|logo-alt[.]png|apple-touch-icon[.]png|site[.]webmanifest))~',
            static fn($m)=>$m[1].(str_starts_with($m[2],'native/')?$prefix.'/':$base).$m[2],
            $body);
        return $body;
    });
}
