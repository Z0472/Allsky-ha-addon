"""Opt-in, exact-path read-only facade for a single trusted LAN reverse proxy."""
import ipaddress
import json
from pathlib import Path
import re
import socket
import stat
import os
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.request import build_opener, ProxyHandler, HTTPRedirectHandler
from urllib.error import URLError
from urllib.parse import urlsplit

ROOT = Path("/opt/ha-web/public")
IMAGES = Path("/opt/runtime/allsky/tmp/current_images")
OPTIONS = Path("/run/ha-allsky/options.json")
FRAME_RE = re.compile(r"current/[A-Za-z0-9_-][A-Za-z0-9_.-]*[.](jpg|jpeg|png)\Z")
MAX_FRAME = 16*1024*1024
MAX_META = 128*1024

class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):
        return None

OPENER = build_opener(ProxyHandler({}), NoRedirect())

def proxy_ip(value):
    # Explicit RFC1918 IPv4, not a CIDR, wildcard, loopback or Docker gateway.
    ip=ipaddress.IPv4Address(value)
    if not any(ip in ipaddress.IPv4Network(n) for n in ("10.0.0.0/8","172.16.0.0/12","192.168.0.0/16")):
        raise ValueError("Presentation proxy must be a private IPv4 address")
    if ip in ipaddress.IPv4Network("172.30.32.0/24"):
        raise ValueError("Supervisor bridge cannot be the presentation proxy")
    return str(ip)

def internal_json(name):
    if name not in ("telemetry.php","health.php","sky.php"):
        raise ValueError("Invalid internal endpoint")
    with OPENER.open("http://127.0.0.1:8099/"+name,timeout=3) as r:
        raw=r.read(MAX_META+1)
    if len(raw)>MAX_META:
        raise ValueError("Oversized metadata")
    obj=json.loads(raw)
    if not isinstance(obj,dict):
        raise ValueError("Invalid metadata")
    return obj

def select(obj, keys):
    if not isinstance(obj,dict): return {}
    return {k:obj.get(k) for k in keys}

def telemetry():
    data=internal_json("telemetry.php")
    frame=select(data.get("frame"),("url","mtime","bytes"))
    if not isinstance(frame.get("url"),str) or not FRAME_RE.fullmatch(frame["url"]):
        frame=None
    return {
        "server_time":data.get("server_time"),
        "camera":select(data.get("camera"),("model","type","width","height","pixel_um","bit_depth","color")),
        "capture":data.get("capture") is True,
        "capture_state":data.get("capture_state"),
        "periodic":data.get("periodic") is True,
        "frame":frame,
        "last_log_sample":select(data.get("last_log_sample"),("mode","exposure_s","mean","gain","logged_at"))
    }

def sky_telemetry():
    # The private endpoint is not forwarded verbatim. Only typed native module
    # values and bounded timestamps are eligible for the public representation.
    data=internal_json("sky.php")
    def integer(value):
        return type(value) is int and 0<=value<=9007199254740991
    now=data.get("server_time")
    if not integer(now):
        raise ValueError("Invalid native sky timestamp")

    def sample(name, keys):
        item=data.get(name)
        invalid={"state":"invalid","mtime":None,"values":None}
        if not isinstance(item,dict):
            return invalid
        state=item.get("state")
        stamp=item.get("mtime")
        if state=="unavailable":
            return {"state":"unavailable","mtime":None,"values":None}
        if state=="invalid":
            return {"state":"invalid","mtime":stamp if integer(stamp) else None,"values":None}
        values=item.get("values")
        if state not in ("recent","stale") or not integer(stamp) or not isinstance(values,dict):
            return invalid
        clean={}
        for key,kind in keys:
            v=values.get(key)
            if kind=="count" and integer(v):
                clean[key]=v
            elif kind=="flag" and type(v) is int and v in (0,1):
                clean[key]=v
            elif kind=="sky" and v in ("Clear","Not Clear"):
                clean[key]=v
            else:
                return invalid
        if name=="clearsky" and clean["AS_CLEARSKYSTATEFLAG"]!=int(clean["AS_CLEARSKYSTATE"]=="Clear"):
            return invalid
        # Never turn a source-declared stale sample into a recent one.
        state="recent" if state=="recent" and 0<=now-stamp<=600 else "stale"
        return {"state":state,"mtime":stamp,"values":clean if state=="recent" else None}

    return {"server_time":now,
            "starcount":sample("starcount",(("AS_STARCOUNT","count"),)),
            "clearsky":sample("clearsky",(("AS_CLEARSKYSTATE","sky"),("AS_CLEARSKYSTATEFLAG","flag"),("AS_CLEARSKYSTATESTARS","count")))}

def current_frame(path):
    frame=telemetry().get("frame")
    if not frame or path!=frame["url"]:
        raise FileNotFoundError("Not the current configured frame")
    name=path.split("/",1)[1]
    fd=os.open(IMAGES/name,os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
    with os.fdopen(fd,"rb") as stream:
        info=os.fstat(stream.fileno())
        if not stat.S_ISREG(info.st_mode) or not 0<info.st_size<=MAX_FRAME:
            raise ValueError("Invalid frame")
        raw=stream.read(MAX_FRAME+1)
    if len(raw)>MAX_FRAME: raise ValueError("Frame too large")
    if name.endswith((".jpg",".jpeg")) and raw.startswith(b"\xff\xd8") and raw.endswith(b"\xff\xd9"):
        return "image/jpeg",raw
    if name.endswith(".png") and raw.startswith(b"\x89PNG\r\n\x1a\n"):
        return "image/png",raw
    raise ValueError("Invalid image format")

def page(sky_enabled=False):
    text=(ROOT/"dashboard.php").read_text()
    # Do not expose links to any private routes or execute PHP on this port.
    # Strip exactly one private conditional setup block before fail-closed PHP check.
    if text.count("<!-- INTERNAL CAMERA SETUP BEGIN -->")!=1 or text.count("<!-- INTERNAL CAMERA SETUP END -->")!=1:
        raise ValueError("Unexpected private setup panel")
    text,setup_count=re.subn(r"<!-- INTERNAL CAMERA SETUP BEGIN -->.*?<!-- INTERNAL CAMERA SETUP END -->","",text,flags=re.S)
    if setup_count!=1:
        raise ValueError("Unexpected private setup panel")
    text,n=re.subn(r"<nav>.*?</nav>","<span>Public read-only presentation</span>",text,flags=re.S)
    if sky_enabled:
        text,sky_count=re.subn(r'<a href="\./modules\.php">Configure modules</a>',"",text)
        if text.count("<!-- INTERNAL SKY BEGIN -->")!=1 or text.count("<!-- INTERNAL SKY END -->")!=1:
            raise ValueError("Unexpected sky panel")
    else:
        text,sky_count=re.subn(r"<!-- INTERNAL SKY BEGIN -->.*?<!-- INTERNAL SKY END -->","",text,flags=re.S)
    if n!=1 or sky_count!=1 or "<?" in text:
        raise ValueError("Unexpected dashboard template")
    return text.encode()

class Handler(BaseHTTPRequestHandler):
    protocol_version="HTTP/1.0"
    server_version="HA-Allsky-Presentation"
    sys_version=""
    def setup(self):
        self.request.settimeout(8)
        super().setup()
    def log_message(self,*args):
        pass
    def send(self,status,ctype,body):
        self.send_response(status)
        self.send_header("Content-Type",ctype)
        self.send_header("Content-Length",str(len(body)))
        self.send_header("Cache-Control","no-store")
        self.send_header("X-Content-Type-Options","nosniff")
        self.send_header("Referrer-Policy","no-referrer")
        self.send_header("Content-Security-Policy","default-src 'none'; script-src 'self'; style-src 'self' 'unsafe-inline'; img-src 'self'; connect-src 'self'; base-uri 'none'; form-action 'none'; frame-ancestors 'none'")
        self.end_headers()
        if self.command!="HEAD": self.wfile.write(body)
    def denied(self):
        return self.client_address[0]!=self.server.proxy
    def do_GET(self):
        if self.denied():
            self.send(403,"text/plain",b"Forbidden");return
        if len(self.path)>2048 or not self.path.startswith("/") or self.path.startswith("//"):
            self.send(404,"text/plain",b"Not found");return
        try:
            path=urlsplit(self.path).path
            if path in ("/","/dashboard.php"):
                ctype,body="text/html; charset=utf-8",page(self.server.sky_enabled)
            elif path in ("/dashboard.js","/dashboard.css"):
                ctype="application/javascript" if path.endswith(".js") else "text/css"
                body=(ROOT/path[1:]).read_bytes()
            elif path=="/telemetry.php":
                ctype,body="application/json",json.dumps(telemetry(),allow_nan=False).encode()
            elif path=="/sky.php" and self.server.sky_enabled:
                ctype,body="application/json",json.dumps(sky_telemetry(),allow_nan=False).encode()
            elif path=="/health.php":
                ctype,body="application/json",json.dumps(select(internal_json("health.php"),("upstream","architecture")),allow_nan=False).encode()
            elif FRAME_RE.fullmatch(path[1:]):
                ctype,body=current_frame(path[1:])
            else:
                self.send(404,"text/plain",b"Not found");return
        except FileNotFoundError:
            self.send(404,"text/plain",b"No current frame");return
        except (ValueError,OSError,URLError):
            self.send(503,"text/plain",b"Presentation temporarily unavailable");return
        self.send(200,ctype,body)
    do_HEAD=do_GET
    def reject_method(self):
        self.send(403 if self.denied() else 405,"text/plain",b"Method not allowed")
    do_POST=do_PUT=do_PATCH=do_DELETE=do_OPTIONS=do_TRACE=do_CONNECT=reject_method

class Server(ThreadingHTTPServer):
    daemon_threads=True
    sky_enabled=False
    request_queue_size=8
    slots=threading.BoundedSemaphore(4)
    def process_request(self,request,address):
        if not self.slots.acquire(blocking=False):
            self.shutdown_request(request);return
        try: super().process_request(request,address)
        except BaseException:
            self.slots.release();raise
    def process_request_thread(self,request,address):
        try: super().process_request_thread(request,address)
        finally: self.slots.release()

def main():
    opts=json.loads(OPTIONS.read_text())
    if opts.get("presentation_enabled") is not True: return
    try: proxy=proxy_ip(opts.get("presentation_proxy_ip",""))
    except (ValueError,TypeError):
        print("Presentation disabled: invalid trusted proxy IPv4",flush=True);return
    if os.geteuid()==0 or os.getegid()==0 or 0 in os.getgroups():
        raise RuntimeError("Presentation must run without root or USB group")
    server=Server(("0.0.0.0",8100),Handler)
    server.proxy=proxy
    server.sky_enabled=opts.get("presentation_sky_enabled") is True
    print("Read-only presentation listening on 8100; trusted proxy "+proxy,flush=True)
    with server: server.serve_forever()

if __name__=="__main__":
    main()
