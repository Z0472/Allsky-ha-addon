<?php
// Read-only catalog of native Allsky archive paths. No HTTP entry point.
final class ArchiveCatalog {
    private const KINDS = [
        'frames'=>['','image'], 'thumbnails'=>['thumbnails','image'],
        'keogram'=>['keogram','image'], 'startrails'=>['startrails','image'],
        'meteors'=>['meteors','image'], 'keogramthumbnail'=>['keogramthumbnail','image'],
        'startrailsthumbnail'=>['startrailsthumbnail','image'], 'meteorsthumbnails'=>['meteorsthumbnails','image'],
        'timelapse'=>['','video'], 'keolapse'=>['keolapse','video'],
    ];
    private const THUMBS = ['frames'=>'thumbnails','keogram'=>'keogramthumbnail',
        'startrails'=>'startrailsthumbnail','meteors'=>'meteorsthumbnails'];
    public function __construct(private readonly string $root) {
        if (realpath($root)!==$root || !is_dir($root)) throw new InvalidArgumentException('Archive root must be a real canonical directory');
    }
    public static function validDay(mixed $day): bool {
        return is_string($day) && preg_match('/^2[0-9]{7}$/D',$day)===1
            && checkdate((int)substr($day,4,2),(int)substr($day,6,2),(int)substr($day,0,4));
    }
    public static function validName(mixed $name,mixed $kind): bool {
        if (!is_string($kind) || !isset(self::KINDS[$kind]) || !is_string($name) || strlen($name)>240) return false;
        $extension=self::KINDS[$kind][1]==='video'?'mp4|webm|ogg|ogv':'jpg|jpeg|png';
        $stem=in_array($kind,['frames','thumbnails'],true)
            ? '[A-Za-z0-9_][A-Za-z0-9_.-]*-[A-Za-z0-9_.-]*[0-9]{14}' : '[A-Za-z0-9_][A-Za-z0-9_.-]*';
        return preg_match('/^'.$stem.'[.]('.$extension.')$/iD',$name)===1;
    }
    private function directory(mixed $day,mixed $kind): ?string {
        if (!self::validDay($day) || !is_string($kind) || !isset(self::KINDS[$kind])) return null;
        $sub=self::KINDS[$kind][0];
        $path=$this->root.'/'.$day.($sub!==''?'/'.$sub:'');
        clearstatcache(true,$path);
        return realpath($path)===$path && is_dir($path)?$path:null;
    }
    public function resolve(mixed $day,mixed $kind,mixed $name): ?string {
        if (!self::validName($name,$kind)) return null;
        $dir=$this->directory($day,$kind);
        if ($dir===null) return null;
        $path=$dir.'/'.$name;
        clearstatcache(true,$path);
        return realpath($path)===$path && is_file($path) && !is_link($path)?$path:null;
    }
    public function days(): array {
        $days=[];
        foreach (new FilesystemIterator($this->root,FilesystemIterator::SKIP_DOTS) as $entry) {
            $name=$entry->getFilename();
            if ($this->directory($name,'frames')!==null) $days[]=$name;
        }
        rsort($days,SORT_STRING);
        return $days;
    }
    public function items(mixed $day,mixed $kind): array {
        $dir=$this->directory($day,$kind);
        if ($dir===null) return [];
        $items=[];
        foreach (new FilesystemIterator($dir,FilesystemIterator::SKIP_DOTS) as $entry) {
            $name=$entry->getFilename();
            if ($this->resolve($day,$kind,$name)!==null) $items[]=$name;
        }
        rsort($items,SORT_STRING);
        return $items;
    }
    public function thumbnail(mixed $day,mixed $kind,mixed $name): ?string {
        if (!is_string($kind) || !isset(self::THUMBS[$kind]) || $this->resolve($day,$kind,$name)===null) return null;
        return $this->resolve($day,self::THUMBS[$kind],$name);
    }
}
