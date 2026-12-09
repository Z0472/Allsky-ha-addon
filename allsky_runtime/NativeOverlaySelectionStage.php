<?php
declare(strict_types=1);
// Restricted restart-stage producer. The caller must enforce private ingress
// authorization and CSRF. No active settings/template writes or process control.
final class NativeOverlaySelectionStage {
    private const CORE='overlay-ZWO.json';
    private const USER='overlay-ha-ZWO.json';
    private const SLOTS=['daytimeoverlay','nighttimeoverlay'];
    private const LIMIT=2097152;
    private const PENDING='overlay-selection-pending.json';

    public function __construct(private string $state, private string $trusted) {}

    private static function present(string $path): bool {
        clearstatcache(true,$path);
        return @lstat($path)!==false;
    }

    private static function directory(string $path): void {
        clearstatcache(true,$path);
        if (is_link($path)||!is_dir($path)) throw new RuntimeException('Unsafe selection directory');
    }

    private static function regular(array|false $info,int $links): bool {
        return is_array($info)&&($info['mode']&0170000)===0100000&&$info['nlink']===$links;
    }

    private static function same(array $a,array $b): bool {
        return $a['dev']===$b['dev']&&$a['ino']===$b['ino'];
    }

    // Private parent directories are a prerequisite; verify pathname and opened
    // descriptor identity, reject aliases and bound reads. No arbitrary paths.
    private static function read(string $path,int $links=1,bool $private=false): array {
        clearstatcache(true,$path);
        $before=@lstat($path);
        if (!self::regular($before,$links)||$before['size']>self::LIMIT||
            ($private&&($before['mode']&0777)!==0600)) throw new RuntimeException('Unsafe selection file');
        $stream=@fopen($path,'rb');
        if ($stream===false) throw new RuntimeException('Selection file unavailable');
        try {
            $info=fstat($stream);
            if (!self::regular($info,$links)||!self::same($before,$info)||
                ($private&&($info['mode']&0777)!==0600)) throw new RuntimeException('Selection file changed');
            $bytes=stream_get_contents($stream,self::LIMIT+1);
            if (!is_string($bytes)||strlen($bytes)>self::LIMIT||strlen($bytes)!==$info['size'])
                throw new RuntimeException('Invalid selection file');
            return [$bytes,$info];
        } finally { fclose($stream); }
    }

    private function locked(callable $fn): array {
        self::directory($this->state);
        self::directory($this->state.'/config');
        $path=$this->state.'/settings-edit.lock';
        $before=self::present($path)?lstat($path):null;
        if ($before!==null&&!self::regular($before,1)) throw new RuntimeException('Unsafe settings lock');
        $mask=umask(0077);
        try { $lock=@fopen($path,'c+b'); } finally { umask($mask); }
        if ($lock===false) throw new RuntimeException('Settings lock unavailable');
        try {
            clearstatcache(true,$path);
            $info=fstat($lock);
            $named=@lstat($path);
            if (!self::regular($info,1)||!self::regular($named,1)||!self::same($info,$named)||
                ($before!==null&&!self::same($before,$info))) throw new RuntimeException('Unsafe settings lock');
            if (!flock($lock,LOCK_EX|LOCK_NB)) throw new RuntimeException('Settings editor busy');
            foreach (['settings-pending.json','settings-transaction.json','config/.ha-settings-link',self::PENDING,
                      'overlay-selection-receipt.json','overlay-selection-transaction.json',
                      'config/.ha-overlay-selection-link'] as $name) {
                if (self::present($this->state.'/'.$name)) throw new RuntimeException('Settings transaction pending');
            }
            return $fn();
        } finally { fclose($lock); }
    }

    private function reviewLocked(bool $allowMissing=false): array {
        $config=$this->state.'/config';
        $overlay=$config.'/overlay';
        foreach ([$overlay,$overlay.'/config',$overlay.'/myTemplates'] as $dir) self::directory($dir);
        if (self::present($overlay.'/config/'.self::USER)||self::present($overlay.'/myTemplates/'.self::CORE))
            throw new RuntimeException('Ambiguous native template name');
        [$core]=self::read($overlay.'/config/'.self::CORE);
        [$trusted]=self::read($this->trusted);
        if ($core!==$trusted) throw new RuntimeException('Core differs from pinned default');
        $userPath=$overlay.'/myTemplates/'.self::USER;
        $missing=!self::present($userPath);
        if ($missing&&!$allowMissing) throw new RuntimeException('User template missing');
        if (!$missing) {
            [$user]=self::read($userPath,1,true);
            if ($user!==$core) throw new RuntimeException('Only unchanged pinned generic template supported');
        }
        [$raw,$generic]=self::read($config.'/settings.json',2);
        $settings=json_decode($raw,true,64,JSON_THROW_ON_ERROR);
        $model=$settings['cameramodel']??null;
        if (!is_array($settings)||($settings['cameratype']??null)!=='ZWO'||
            !in_array($settings['cameranumber']??null,[0,'0'],true)||!is_string($model)||
            !preg_match('/\A[A-Za-z0-9][A-Za-z0-9 ._+-]{0,62}\z/D',$model))
            throw new RuntimeException('Unsupported camera identity');
        [$specific,$info]=self::read($config.'/settings_ZWO_'.str_replace(' ','_',$model).'.json',2);
        if ($specific!==$raw||!self::same($generic,$info)) throw new RuntimeException('Native settings hardlink mismatch');
        $slots=[];
        if ($missing) {
            // Never make a missing but selected template take effect live.
            foreach (self::SLOTS as $slot) if (($settings[$slot]??null)===self::USER)
                throw new RuntimeException('Missing template already selected');
            if (!in_array(self::CORE,[$settings['daytimeoverlay']??null,$settings['nighttimeoverlay']??null],true))
                throw new RuntimeException('No supported generic source selected');
        }
        foreach (self::SLOTS as $slot) {
            $value=$settings[$slot]??null;
            // Do not leak arbitrary native setting strings or infer migration.
            $slots[$slot]=$missing?null:($value===self::CORE?self::USER:($value===self::USER?self::CORE:null));
        }
        return ['base'=>hash('sha256',$raw),'template'=>hash('sha256',$core),'targets'=>$slots,'canProvision'=>$missing];
    }

    public function review(): array {
        return $this->locked(fn()=>$this->reviewLocked(true));
    }

    // Create only an inactive user copy. No settings selection or replacement.
    public function provision(array $request): array {
        $keys=array_keys($request);
        sort($keys);
        if ($keys!==['action','base','template']||$request['action']!=='provision'||
            !is_string($request['base'])||!is_string($request['template'])||
            !preg_match('/\\A[0-9a-f]{64}\\z/D',$request['base'])||
            !preg_match('/\\A[0-9a-f]{64}\\z/D',$request['template']))
            throw new InvalidArgumentException('Invalid provisioning request');
        return $this->locked(function() use ($request): array {
            $review=$this->reviewLocked(true);
            if (!hash_equals($review['base'],$request['base'])||
                !hash_equals($review['template'],$request['template']))
                throw new RuntimeException('Provisioning review changed');
            if (!$review['canProvision']) throw new RuntimeException('User template already exists');
            $overlay=$this->state.'/config/overlay';
            [$raw]=self::read($overlay.'/config/'.self::CORE);
            [$trusted]=self::read($this->trusted);
            if ($raw!==$trusted||!hash_equals($request['template'],hash('sha256',$raw)))
                throw new RuntimeException('Source changed');
            $dir=$overlay.'/myTemplates';
            $this->publishExclusive($dir,$dir.'/'.self::USER,$raw);
            return ['status'=>'provisioned','name'=>self::USER,'template'=>hash('sha256',$raw)];
        });
    }

    private function publish(string $payload): void {
        $this->publishExclusive($this->state,$this->state.'/'.self::PENDING,$payload);
    }

    private function publishExclusive(string $directory,string $path,string $payload): void {
        $tmp=tempnam($directory,'.ha-overlay-stage-');
        if ($tmp===false) throw new RuntimeException('Cannot create pending request');
        try {
            if (dirname($tmp)!==$directory||!chmod($tmp,0600)) throw new RuntimeException('Unsafe stage location');
            $out=fopen($tmp,'wb');
            if ($out===false) throw new RuntimeException('Cannot open stage');
            try {
                if (fwrite($out,$payload)!==strlen($payload)||!fflush($out)||!fsync($out))
                    throw new RuntimeException('Cannot sync stage');
            } finally { fclose($out); }
            // Exclusive publication; never overwrite another writer's request.
            if (!@link($tmp,$path)) throw new RuntimeException('Request already staged or unavailable');
        } finally {
            if (!@unlink($tmp)) throw new RuntimeException('Cannot remove stage temporary file');
        }
        $dir=@fopen($directory,'r');
        if ($dir===false) throw new RuntimeException('Cannot open stage directory');
        try {
            if (!fsync($dir)) throw new RuntimeException('Cannot sync stage directory');
        } finally { fclose($dir); }
    }

    public function stage(array $request): array {
        $keys=array_keys($request);
        sort($keys);
        if ($keys!==['base','slots','target','template']||
            !is_string($request['base'])||!is_string($request['template'])||
            !preg_match('/\A[0-9a-f]{64}\z/D',$request['base'])||
            !preg_match('/\A[0-9a-f]{64}\z/D',$request['template'])||
            !is_array($request['slots'])||!array_is_list($request['slots'])||
            count($request['slots'])<1||count($request['slots'])>2||
            !in_array($request['target'],[self::CORE,self::USER],true))
            throw new InvalidArgumentException('Invalid selection request');
        $seen=[];
        foreach ($request['slots'] as $slot) {
            if (!in_array($slot,self::SLOTS,true)||in_array($slot,$seen,true))
                throw new InvalidArgumentException('Invalid selection slot');
            $seen[]=$slot;
        }
        return $this->locked(function() use ($request): array {
            $review=$this->reviewLocked();
            if (!hash_equals($review['base'],$request['base'])||
                !hash_equals($review['template'],$request['template']))
                throw new RuntimeException('Selection changed since review');
            foreach ($request['slots'] as $slot) {
                if ($review['targets'][$slot]!==$request['target'])
                    throw new RuntimeException('Unsupported selection transition');
            }
            $payload=json_encode(['base'=>$request['base'],'template'=>$request['template'],
                'slots'=>$request['slots'],'target'=>$request['target']],JSON_THROW_ON_ERROR);
            $this->publish($payload);
            return ['status'=>'staged','request'=>hash('sha256',$payload)];
        });
    }
}
