"""Translate native Allsky service actions to the app-local camera supervisor."""
import json
from pathlib import Path
import sys
import time
import uuid


def service_tick(run_dir, authorized, stop, start, publish, camera=None):
    run_dir = Path(run_dir)
    request = run_dir / 'native-service-request.json'
    claimed = run_dir / 'native-service-active.json'
    try:
        request.replace(claimed)
    except FileNotFoundError:
        return
    result = {'ok': False}
    try:
        if claimed.is_symlink() or claimed.stat().st_size > 512:
            raise ValueError('Invalid service request')
        data = json.loads(claimed.read_text())
        if not isinstance(data, dict) or not isinstance(data.get('id'), str) or len(data['id']) != 32:
            raise ValueError('Invalid request ID')
        result['id'] = data['id']
        if data.get('action') == 'camera':
            if set(data) != {'action', 'id', 'camera'} or camera is None:
                raise ValueError('Unsupported camera request')
            result['message'] = camera(data['camera'])
            result['ok'] = True
            return
        if set(data) != {'action', 'id'} or data['action'] not in ('restart', 'stop'):
            raise ValueError('Unsupported service action')
        if data['action'] == 'restart' and not authorized:
            raise ValueError('Capture has not been enabled in the wizard or app options')
        stop()
        publish(capture=False, periodic=False, capture_state='stopped')
        if data['action'] == 'restart':
            start()
            if not json.loads((run_dir / 'status.json').read_text()).get('capture'):
                raise RuntimeError('Capture did not start; check camera status')
        result['ok'] = True
    except Exception as exc:
        result['message'] = str(exc)
    finally:
        claimed.unlink(missing_ok=True)
        tmp = run_dir / 'native-service-result.tmp'
        tmp.write_text(json.dumps(result))
        tmp.replace(run_dir / 'native-service-result.json')


def send_request(data, timeout=120):
    run_dir = Path('/run/ha-allsky')
    # Serialize native settings lifecycle requests; no shell or host services.
    import fcntl
    with (run_dir / 'native-service.lock').open('a') as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        request_id = uuid.uuid4().hex
        tmp = run_dir / 'native-service-request.tmp'
        request = run_dir / 'native-service-request.json'
        tmp.write_text(json.dumps(dict(data, id=request_id)))
        tmp.replace(request)
        deadline = time.monotonic() + timeout
        while time.monotonic() < deadline:
            try:
                result = json.loads((run_dir / 'native-service-result.json').read_text())
                if result.get('id') == request_id:
                    if not result.get('ok'):
                        raise RuntimeError(result.get('message', 'Service action failed'))
                    return result.get('message', '')
            except FileNotFoundError:
                pass
            time.sleep(.1)
        # Cancel a request that was still queued when the caller timed out.
        # A claimed request belongs to the worker and cannot be cancelled here.
        request.unlink(missing_ok=True)
        raise TimeoutError('Camera supervisor did not acknowledge the request')


def main():
    if sys.argv[1:] not in (['restart'], ['stop']):
        raise ValueError('Expected restart or stop')
    send_request({'action': sys.argv[1]})


if __name__ == '__main__':
    try:
        main()
    except Exception as exc:
        print(str(exc), file=sys.stderr)
        sys.exit(1)
