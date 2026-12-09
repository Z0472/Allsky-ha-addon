<?php
declare(strict_types=1);
// Native editor read-side contract. No writes, process execution or global settings exposure.
final class NativeOverlayReader {
    private const LIMIT = 2097152;
    private const NAME = '/\Aoverlay[A-Za-z0-9 _.+\-]{0,180}\.json\z/D';
    public function __construct(private string $root) {}
    private function read(string $path): ?object {
        if (is_link($path) || !is_file($path)) return null;
        $fp = @fopen($path, 'rb');
        if (!$fp) return null;
        try {
            $st = fstat($fp);
            if (!$st || ($st['mode'] & 0170000) !== 0100000 || $st['size'] > self::LIMIT) return null;
            $raw = stream_get_contents($fp, self::LIMIT + 1);
            if ($raw === false || strlen($raw) > self::LIMIT) return null;
            $data = json_decode($raw);
            return is_object($data) ? $data : null;
        } finally { fclose($fp); }
    }
    private function directory(string $kind): string {
        if (!in_array($kind, ['core','user'], true)) throw new InvalidArgumentException('Invalid template type');
        $dir = $this->root.'/'.($kind === 'core' ? 'config' : 'myTemplates');
        if (is_link($dir)) throw new RuntimeException('Unexpected overlay directory');
        return $dir;
    }
    public function load(string $name, ?string $kind = null): ?object {
        if (!preg_match(self::NAME, $name)) throw new InvalidArgumentException('Invalid template filename');
        foreach ($kind === null ? ['core','user'] : [$kind] as $k) {
            $data = $this->read($this->directory($k).'/'.$name);
            if ($data && isset($data->fields, $data->settings) && is_array($data->fields) && is_object($data->settings)) {
                return $data; // Preserve original JSON structure, including unknown fields.
            }
        }
        return null;
    }
    public function catalog(): array {
        $result = ['coreoverlays'=>(object)[], 'useroverlays'=>(object)[]];
        foreach (['core','user'] as $kind) {
            $dir = $this->directory($kind);
            if (!is_dir($dir)) continue;
            $entries = scandir($dir);
            if ($entries === false) continue;
            foreach ($entries as $name) {
                if (!preg_match(self::NAME, $name)) continue;
                $data = $this->load($name, $kind);
                if ($data !== null) $result[$kind.'overlays']->{$name} = $data;
            }
        }
        return $result;
    }
    public function overlays(array $settings, array $camera, string $tod): array {
        $out = $this->catalog();
        $day = $settings['daytimeoverlay'] ?? null;
        $night = $settings['nighttimeoverlay'] ?? null;
        $out['config'] = ['daytime'=>$day,'nighttime'=>$night];
        $out['brands'] = ['RPi','ZWO','Arducam'];
        $out['brand'] = $settings['cameratype'] ?? null;
        $out['model'] = $settings['cameramodel'] ?? null;
        $out['sensorWidth'] = $camera['sensorWidth'] ?? null;
        $out['sensorHeight'] = $camera['sensorHeight'] ?? null;
        $out['current'] = $tod === 'day' ? $day : ($tod === 'night' ? $night : null);
        // Never mirror the upstream whole settings blob.
        $out['settings'] = array_intersect_key($settings, array_flip(['daytimeoverlay','nighttimeoverlay','cameratype','cameramodel','fieldhelpdelay']));
        return $out;
    }
    public function configs(string $name, array $settings): ?array {
        $config = $this->load($name);
        if ($config === null) return null;
        $data = $this->read($this->directory('core').'/fields.json');
        $app = $this->read($this->directory('core').'/oe-config.json');
        if (!$data || !isset($data->data) || !is_array($data->data) || !$app) return null;
        return ['config'=>$config,'data'=>$data,'appconfig'=>$app,
                'overlaydata'=>['data'=>[]], // Live module variables are not wired yet.
                'settings'=>['fieldhelpdelay'=>$settings['fieldhelpdelay'] ?? 500]];
    }
}
