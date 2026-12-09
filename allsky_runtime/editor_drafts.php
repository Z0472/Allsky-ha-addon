<?php
declare(strict_types=1);
// Private editor persistence; no active template, settings or process mutation.
require_once '/opt/ha-web/NativeOverlayDrafts.php';

function editorToken(): string {
    $token=trim((string)@file_get_contents('/run/ha-allsky/settings-token'));
    if (!preg_match('/\A[0-9a-f]{64}\z/D',$token)) throw new RuntimeException('Token unavailable');
    return $token;
}
function editorDraftStore(string $state): NativeOverlayDrafts {
    $dir=$state.'/overlay-drafts';
    if (is_link($dir)||!is_dir($dir)||(fileperms($dir)&0777)!==0700)
        throw new RuntimeException('Unsafe draft directory');
    return new NativeOverlayDrafts($dir);
}
function editorSourceBase(object $source): string {
    return 'source:'.hash('sha256',json_encode($source,JSON_THROW_ON_ERROR));
}
// Native text-field geometry/style keys from pinned oe-text.js and oe-field.js.
// Unknown keys remain projected out; upstream schema additions require review.
function editorVisualValue(string $key,mixed $value): mixed {
    $bounds=['x'=>[-16384,16384],'y'=>[-16384,16384],'tlx'=>[-16384,16384],
        'tly'=>[-16384,16384],'rotate'=>[-360,360],'fontsize'=>[1,512],
        'opacity'=>[0,1],'strokewidth'=>[0,32]];
    if (isset($bounds[$key])) {
        if ((!is_int($value)&&!is_float($value))||!is_finite((float)$value)||
            $value<$bounds[$key][0]||$value>$bounds[$key][1])
            throw new InvalidArgumentException('Invalid native geometry/style');
        if (in_array($key,['fontsize','strokewidth'],true)&&(float)(int)$value!==(float)$value)
            throw new InvalidArgumentException('Integer style value required');
        return $value;
    }
    if (in_array($key,['fill','stroke'],true)) {
        if (!is_string($value)||!preg_match('/\A(?:#[a-fA-F0-9]{6}|#[a-fA-F0-9]{3}|white|black|red|green|blue|yellow)\z/D',$value))
            throw new InvalidArgumentException('Unsupported colour');
        return $value;
    }
    throw new InvalidArgumentException('Unknown visual property');
}

// Restrict stored draft to existing native text fields and audited geometry/style.
// Preserve source shape and asset references; never accept arbitrary URLs/HTML.
function editorSafeDraft(object $source,string $raw): string {
    $incoming=json_decode($raw,false,64,JSON_THROW_ON_ERROR);
    if (!is_object($incoming)||!is_array($incoming->fields??null)||!is_object($incoming->settings??null))
        throw new InvalidArgumentException('Invalid native draft');
    $copy=json_decode(json_encode($source,JSON_THROW_ON_ERROR),false,64,JSON_THROW_ON_ERROR);
    $labels=[];
    $incomingFields=[];
    foreach ($incoming->fields as $field) {
        if (!is_object($field)||!is_string($field->id??null)) throw new InvalidArgumentException('Invalid field');
        if (array_key_exists($field->id,$labels)) throw new InvalidArgumentException('Duplicate field');
        $labels[$field->id]=$field->label??null;
        $incomingFields[$field->id]=$field;
    }
    foreach ($copy->fields as $field) {
        if (!array_key_exists($field->id,$labels)) continue;
        $label=$labels[$field->id];
        if ($label!==$field->label) {
            if (!is_string($label)||!preg_match('/\A[A-Za-z0-9][A-Za-z0-9 .,:!_+\-]{0,79}\z/D',$label))
                throw new InvalidArgumentException('Only literal labels supported');
            $field->label=$label;
        }
        foreach (['x','y','tlx','tly','rotate','fontsize','opacity','strokewidth','fill','stroke'] as $key) {
            $candidate=$incomingFields[$field->id];
            if (!property_exists($candidate,$key)) continue;
            $value=$candidate->$key;
            if (property_exists($field,$key)&&$field->$key===$value) continue;
            $field->$key=editorVisualValue($key,$value);
        }
    }
    return json_encode($copy,JSON_THROW_ON_ERROR|JSON_UNESCAPED_SLASHES);
}
