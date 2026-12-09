<?php
declare(strict_types=1);
// Staged user-template drafts only. Never overwrite core or active templates.
// A future activation transaction must validate renderer-specific values.
final class NativeOverlayDrafts {
    private const LIMIT = 2097152;
    public function __construct(private string $root) {
        if (!is_dir($root) || is_link($root)) throw new RuntimeException('Invalid draft directory');
    }
    private function path(string $name): string {
        if (!preg_match('/\Aoverlay[A-Za-z0-9 _.+\-]{0,180}\.json\z/D',$name)) {
            throw new InvalidArgumentException('Invalid draft filename');
        }
        return $this->root.'/'.$name;
    }
    private function existing(string $path): ?string {
        clearstatcache(true,$path);
        if (is_link($path)) throw new RuntimeException('Symbolic link rejected');
        if (!file_exists($path)) return null;
        if (!is_file($path)) throw new RuntimeException('Invalid draft file');
        $fp=fopen($path,'rb');
        if (!$fp) throw new RuntimeException('Cannot open draft');
        try {
            $st=fstat($fp);
            if (!$st||($st['mode']&0170000)!==0100000||$st['nlink']!==1||$st['size']>self::LIMIT) throw new RuntimeException('Unsafe draft file');
            $raw=stream_get_contents($fp,self::LIMIT+1);
            if ($raw===false||strlen($raw)>self::LIMIT) throw new RuntimeException('Cannot read draft');
            return $raw;
        } finally {fclose($fp);}
    }
    public function get(string $name): ?array {
        $raw=$this->existing($this->path($name));
        return $raw===null ? null : ['base'=>hash('sha256',$raw),'config'=>json_decode($raw,false,64,JSON_THROW_ON_ERROR)];
    }
    public function save(string $name, ?string $base, string $raw): string {
        $path=$this->path($name);
        if (strlen($raw)>self::LIMIT) throw new InvalidArgumentException('Draft too large');
        $config=json_decode($raw,false,64,JSON_THROW_ON_ERROR);
        if (!is_object($config) || !isset($config->fields,$config->settings)
            || !is_array($config->fields) || !is_object($config->settings) || count($config->fields)>500) {
            throw new InvalidArgumentException('Invalid native overlay structure');
        }
        foreach ($config->fields as $field) {
            if (!is_object($field)) throw new InvalidArgumentException('Invalid overlay field');
        }
        $lockPath=$this->root.'/.draft.lock';
        clearstatcache(true,$lockPath);
        if (is_link($lockPath)) throw new RuntimeException('Invalid lock');
        $lock=fopen($lockPath,'c');
        if (!$lock) throw new RuntimeException('Draft lock unavailable');
        $st=fstat($lock);
        if (!$st||($st['mode']&0170000)!==0100000||$st['nlink']!==1) {
            fclose($lock);
            throw new RuntimeException('Unsafe draft lock');
        }
        $tmp=null;
        try {
            if (!flock($lock,LOCK_EX)) throw new RuntimeException('Draft lock unavailable');
            $old=$this->existing($path);
            $current=$old===null?null:hash('sha256',$old);
            if ($current!==$base) throw new RuntimeException('Draft changed since loading');
            $tmp=tempnam($this->root,'.draft-');
            if ($tmp===false) throw new RuntimeException('Cannot stage draft');
            if (!chmod($tmp,0600)) throw new RuntimeException('Cannot protect draft');
            $fp=fopen($tmp,'wb');
            if (!$fp) throw new RuntimeException('Cannot open staged draft');
            try {
                if (fwrite($fp,$raw)!==strlen($raw)||!fflush($fp)||!fsync($fp)) throw new RuntimeException('Cannot sync draft');
            } finally {fclose($fp);}
            if (!rename($tmp,$path)) throw new RuntimeException('Cannot commit draft');
            $tmp=null;
            $directory=fopen($this->root,'r');
            if (!$directory) throw new RuntimeException('Cannot open draft directory');
            try {
                if (!fsync($directory)) throw new RuntimeException('Cannot sync draft directory');
            } finally {fclose($directory);}
            return hash('sha256',$raw);
        } finally {
            if (is_string($tmp) && is_file($tmp)) unlink($tmp);
            flock($lock,LOCK_UN);
            fclose($lock);
        }
    }
}
