"""Per-invocation tools. No host directory, provider key or persistent browser profile."""

import asyncio
import base64
import json
import mimetypes
import re
import secrets
import shutil
from pathlib import Path
from urllib.parse import quote, unquote

from .history import check_name, write


def mime(name):
    return mimetypes.guess_type(name)[0] or "application/octet-stream"


def policy(root):
    return (
        "sandbox allow-scripts; default-src 'none'; base-uri 'none'; "
        "object-src 'none'; form-action 'none'; frame-src 'none'; worker-src 'none'; "
        "frame-ancestors 'none'; "
        f"script-src 'unsafe-inline' {root}; style-src 'unsafe-inline' {root}; "
        f"img-src {root} data: blob:; font-src {root} data:; media-src {root} blob:; "
        f"connect-src {root}"
    )


def public_files(files):
    return {
        k: v
        for k, v in files.items()
        if k != "MEMORY.md" and not k.startswith("memory/")
    }


async def inspect_page(*args, **kwargs):
    from playwright.async_api import Error as BrowserError

    try:
        return await _inspect_page(*args, **kwargs)
    except BrowserError as exc:
        raise RuntimeError("请检查浏览器环境或页面操作。") from exc


async def _inspect_page(
    files,
    file_path="index.html",
    actions="scroll:8,scroll:8,scroll:-8",
    width=1280,
    height=800,
    screenshot=False,
):
    """Run bounded UI actions on a fresh copy of a local HTML file."""
    from playwright.async_api import async_playwright

    file_path = check_name(file_path)
    if file_path not in files or not file_path.lower().endswith((".htm", ".html")):
        raise ValueError("请选择隔离文件中的 HTML")
    if not (320 <= width <= 1920 and 240 <= height <= 1440):
        raise ValueError("视口尺寸超出范围")
    steps = [v.strip() for v in actions.split(",") if v.strip()]
    if len(steps) > 12:
        raise ValueError("每次最多 12 步")
    root = "https://timeslip.invalid/"
    blobs = {n: v.encode() for n, v in public_files(files).items()}

    async def intercept(route):
        req = route.request
        if not req.url.startswith(root) or req.method != "GET":
            return await route.abort()
        name = unquote(req.url[len(root) :].partition("?")[0].partition("#")[0])
        if name not in blobs:
            return await route.abort()
        content_type = mime(name)
        await route.fulfill(
            body=blobs[name],
            content_type=content_type,
            headers={
                "Content-Security-Policy": policy(root),
                "Access-Control-Allow-Origin": "*",
                "Cache-Control": "no-store",
            },
        )

    async def deny_socket(ws):
        await ws.close()

    async with asyncio.timeout(32), async_playwright() as pw:
        shells = sorted(
            (Path.home() / "Library/Caches/ms-playwright").glob(
                "chromium_headless_shell-*/*/chrome-headless-shell"
            ),
            reverse=True,
        )
        options = (
            {"executable_path": str(shells[0])}
            if shells
            else {}
            if Path(pw.chromium.executable_path).is_file()
            else {"channel": "chrome"}
        )
        browser = await pw.chromium.launch(
            headless=True,
            chromium_sandbox=True,
            args=[
                "--disable-background-networking",
                "--disable-extensions",
                "--host-resolver-rules=MAP * ~NOTFOUND",
                "--force-webrtc-ip-handling-policy=disable_non_proxied_udp",
            ],
            **options,
        )
        try:
            ctx = await browser.new_context(
                viewport={"width": width, "height": height},
                accept_downloads=False,
                service_workers="block",
            )
            await ctx.route("**/*", intercept)
            await ctx.route_web_socket("**/*", deny_socket)
            page = await ctx.new_page()
            page.set_default_timeout(4500)
            errors = []
            page.on(
                "pageerror",
                lambda e: errors.append(str(e)[:180]) if len(errors) < 5 else None,
            )
            await page.goto(root + quote(file_path, safe="/"), wait_until="load")
            await page.mouse.move(width // 2, height // 2)
            samples = []
            for step in ["open", *steps]:
                action, _, arg = step.partition(":")
                if action == "scroll" and abs(int(arg)) <= 4000:
                    await page.mouse.wheel(0, int(arg))
                elif action == "click":
                    x, y = map(int, arg.split("/"))
                    if not (0 <= x < width and 0 <= y < height):
                        raise ValueError("点击位置超出画面")
                    await page.mouse.click(x, y)
                elif action == "key" and arg in (
                    "Tab",
                    "Enter",
                    "Space",
                    "Home",
                    "End",
                    "ArrowDown",
                    "ArrowUp",
                    "PageUp",
                    "PageDown",
                    "Escape",
                ):
                    await page.keyboard.press(arg)
                elif step != "open":
                    raise ValueError(
                        "仅支持 scroll:8、click:100/200、key:PageDown 等操作"
                    )
                # Give native scrolling, transitions and page observers time to settle.
                await asyncio.sleep(0.64)
                if not page.url.startswith(root):
                    raise ValueError("仅允许本地草稿")
                geom = await page.evaluate("""() => {
                    const a = document.scrollingElement;
                    const s = Array.from(document.querySelectorAll('*')).slice(0,3000)
                        .filter(e=> e!==a && e.clientHeight>0 && e.scrollHeight>e.clientHeight+1 &&
                             /auto|scroll/.test(getComputedStyle(e).overflowY)).slice(0,4);
                    return {y:Math.round(window.scrollY),max:a.scrollHeight-innerHeight,
                         containers:s.map(e=>[e.id||e.tagName,Math.round(e.scrollTop),e.scrollHeight-e.clientHeight]),
                         visible:Array.from(document.querySelectorAll('h1,h2,h3')).filter(e=>{
                          const b=e.getBoundingClientRect();return b.bottom>0&&b.top<innerHeight
                         }).slice(0,4).map(e=>e.innerText?.slice(0,75))}
                }""")
                samples.append(dict(step=step, **geom))
            if screenshot:
                return base64.b64encode(
                    await page.screenshot(type="jpeg", quality=82)
                ).decode()
            return {
                "viewport": [width, height],
                "samples": samples,
                "errors": errors,
                "images": await page.evaluate(
                    "() => Array.from(document.images).slice(0,16).map(img=>[img.naturalWidth,img.naturalHeight])"
                ),
                "text": (await page.locator("body").inner_text())[:1600],
            }
        finally:
            await browser.close()


# Run the untrusted command inside a disposable, offline container. No host
# paths, Docker socket or inherited environment are passed to the container.
# One line per input asset limits peak memory. Return only the changed bytes.
_CONTAINER = r"""
import base64,hashlib,json,os,pathlib,stat,subprocess,sys
source=sys.stdin.buffer
inp=json.loads(source.readline())
base=pathlib.Path('/work')
previous={}
for _ in range(inp['count']):
    name,encoded=json.loads(source.readline())
    p=base/name
    p.parent.mkdir(parents=True,exist_ok=True)
    content=base64.b64decode(encoded,validate=True)
    p.write_bytes(content)
    previous[name]=hashlib.sha256(content).digest()
    del encoded,content
with open('/tmp/run.log','w+b') as f:
    r=subprocess.run(['/bin/sh','-c',inp['command']],stdin=subprocess.DEVNULL,stdout=f,
        stderr=subprocess.STDOUT,timeout=12)
    f.seek(0)
    log=f.read(18000).decode('utf8','replace')
sys.stdout.write('{"files":{')
n=size=seen=0
comma=''
if r.returncode==0:
    def walk(folder,depth):
        global n,size,seen,comma
        if depth>10: raise ValueError('too deep')
        for p in folder.iterdir():
            seen+=1
            if seen>4096: raise ValueError('too many entries')
            st=p.lstat()
            if stat.S_ISDIR(st.st_mode):
                if p.name not in ('__pycache__','node_modules','.pytest_cache','.mypy_cache','.ruff_cache'):
                    walk(p,depth+1)
                continue
            n+=1
            size+=st.st_size
            if (not stat.S_ISREG(st.st_mode) or st.st_nlink!=1 or st.st_size>1048576
                    or n>128 or size>4194304): raise ValueError('unsafe or oversized output')
            name=p.relative_to(base).as_posix()
            with os.fdopen(os.open(p,os.O_RDONLY|os.O_NOFOLLOW|os.O_NONBLOCK),'rb') as f:
                if not os.path.samestat(st,os.fstat(f.fileno())): raise ValueError('changed')
                content=f.read(st.st_size+1)
                if len(content)!=st.st_size: raise ValueError('changed')
            if previous.pop(name,None)!=hashlib.sha256(content).digest():
                sys.stdout.write(comma+json.dumps(name)+':"')
                sys.stdout.write(base64.b64encode(content).decode('ascii'))
                sys.stdout.write('"')
                comma=','
    walk(base,1)
sys.stdout.write('},"deleted":'+json.dumps(sorted(previous) if r.returncode==0 else [])+
    ',"output":'+json.dumps(log)+',"exit":'+str(r.returncode)+'}')
"""

_NODE = r"""
const fs=require('node:fs'), crypto=require('node:crypto'), cp=require('node:child_process');
const digest=b=>crypto.createHash('sha256').update(b).digest('hex');
const lines=require('node:readline').createInterface({input:process.stdin,crlfDelay:Infinity});
(async()=>{
    let meta;
    const previous=new Map();
    for await(const line of lines){
        if(!meta){meta=JSON.parse(line); continue;}
        const [name,data]=JSON.parse(line), b=Buffer.from(data,'base64');
        fs.mkdirSync(require('node:path').dirname(name),{recursive:true});
        fs.writeFileSync(name,b);
        previous.set(name,digest(b));
    }
    if(previous.size!==meta.count)throw Error('incomplete input');
    const fd=fs.openSync('/tmp/run.log','w+');
    const ret=cp.spawnSync('/bin/sh',['-c',meta.command],{
        timeout:12000,killSignal:'SIGKILL',stdio:['ignore',fd,fd]});
    const log=Buffer.alloc(18000), length=fs.readSync(fd,log,0,log.length,0);
    if(ret.error||ret.status===null)throw Error('command failed');
    let n=0,size=0,seen=0;
    const files=Object.create(null);
    function walk(prefix,depth){
        if(depth>10)throw Error('too deep');
        for(const part of fs.readdirSync(prefix||'.')){
            if(++seen>4096) throw Error('too many entries');
            const name=prefix+part, st=fs.lstatSync(name);
            if(st.isDirectory()){
                if(!['node_modules','__pycache__'].includes(part))walk(name+'/',depth+1);
                continue;
            }
            if(!st.isFile()||st.nlink!==1||st.size>16777216||++n>256||
                    (size+=st.size)>33554432)throw Error('unsafe or oversized output');
            const b=fs.readFileSync(name,{flag:fs.constants.O_RDONLY|fs.constants.O_NOFOLLOW|fs.constants.O_NONBLOCK});
            if(digest(b)!==previous.get(name))files[name]=b.toString('base64');
            previous.delete(name);
        }
    }
    if(!ret.status)walk('',1);
    process.stdout.write(JSON.stringify({files,deleted:ret.status?[]:[...previous.keys()],
        output:log.subarray(0,length).toString(),exit:ret.status}));
})().catch(()=>process.exit(1));
"""


def docker_cli():
    return shutil.which(
        "docker",
        path="/opt/homebrew/bin:/usr/local/bin:/usr/bin:/bin:/Applications/Docker.app/Contents/Resources/bin",
    )


async def _runtime(resources, base, command):
    if not re.search(
        r"(?<![\w.-])(?:node|npm|npx|yarn|pnpm|corepack)(?=$|[\s;&|])", command
    ):
        return "python:3.13-alpine", "python", ["-I", "-B", "-c", _CONTAINER]
    # No network lookup, build, host toolchain or arbitrary user-supplied image.
    listing = await resources.async_process(
        [
            *base,
            "image",
            "ls",
            "node",
            "--format",
            "{{.Repository}}:{{.Tag}}",
        ],
        stdin=-3,
        stdout=-1,
        stderr=-3,
    )
    try:
        raw, _ = await asyncio.wait_for(listing.communicate(), 4)
    finally:
        if listing.returncode is None:
            listing.kill()
            await listing.wait()
    for tag in raw.decode().splitlines():
        if re.fullmatch(
            r"node:(?:2[0-9](?:\.\d+){0,2}|lts|current|latest|alpine|slim)(?:-(?:alpine[\d.]*|slim|bookworm|bullseye|trixie)(?:-slim)?)?",
            tag,
        ):
            return tag, "node", ["-e", _NODE]
    raise ValueError("本机缺少 Node 20+ Docker 镜像。未联网拉取，未改动项目。")


async def _bounded(pipe, limit):
    data = bytearray()
    while part := await pipe.read(65536):
        data.extend(part)
        if len(data) > limit:
            raise ValueError("沙箱输出超限")
    return data


def merge(files, original, response, runtime):
    if (
        not isinstance(response, dict)
        or set(response) != {"exit", "output", "files", "deleted"}
        or type(response["exit"]) is not int
        or not isinstance(response["output"], str)
        or len(response["output"]) > 18000
    ):
        raise ValueError("工具返回格式异常。")
    changes = response.pop("files")
    removed = response["deleted"]
    if (
        not isinstance(changes, dict)
        or len(changes) > 128
        or not isinstance(removed, list)
        or len(removed) > len(original)
        or any(
            not isinstance(n, str) or n not in original or n in changes for n in removed
        )
        or public_files(changes) != changes
    ):
        raise ValueError("只允许更改本次沙箱输入里的文本文件。")
    response["runtime"] = runtime
    if response["exit"]:
        response["deleted"] = []
        return response
    if public_files(files) != original:
        raise ValueError("文件版本已改变。")
    draft = {k: v for k, v in files.items() if k not in removed and k not in changes}
    for name, b64 in changes.items():
        if not isinstance(b64, str) or len(b64) > 1400000:
            raise ValueError("只支持 1 MiB 以内的文本。")
        write(draft, name, base64.b64decode(b64, validate=True).decode("utf-8"))
    files.clear()
    files.update(draft)
    response["changed"] = sorted(changes)
    return response


def docker_socket():
    home = Path.home()
    for p in (
        home / ".docker/run/docker.sock",
        Path("/var/run/docker.sock"),
        home / ".colima/default/docker.sock",
    ):
        if p.is_socket():
            return p
    return None


async def isolated_shell(resources, files, command):
    if not command.strip() or len(command) > 12000:
        raise ValueError("命令太长或为空。")
    cli = docker_cli()
    sock = docker_socket()
    if not cli or not sock:
        raise ValueError("未检测到正在运行的本机 Docker，不会在宿主上执行。")
    original = public_files(files)
    for path in original:
        check_name(path)
    name = "timeslip-" + secrets.token_hex(12)
    base = [cli, "--host", "unix://" + str(sock)]
    image, runtime, script = await _runtime(resources, base, command)
    args = [
        *base,
        "run",
        "--name",
        name,
        "--rm",
        "--pull=never",
        "--network=none",
        "--read-only",
        "--cap-drop=ALL",
        "--security-opt=no-new-privileges",
        "--pids-limit=48",
        "--memory=192m",
        "--cpus=1",
        "--user=65534:65534",
        "--ulimit=fsize=16777216:16777216",
        "--tmpfs=/tmp:rw,nosuid,nodev,noexec,size=12m,mode=1777",
        "--tmpfs=/work:rw,nosuid,nodev,noexec,size=48m,mode=1777",
        "--workdir=/work",
        "--log-driver=none",
        "--env=HOME=/tmp",
        "--env=PYTHONDONTWRITEBYTECODE=1",
        "--env=npm_config_offline=true",
        "--env=npm_config_ignore_scripts=true",
        "--entrypoint=/usr/local/bin/" + runtime,
        "-i",
        image,
        *script,
    ]
    child = await resources.async_process(args, stdin=-1, stdout=-1, stderr=-1)

    async def feed():
        child.stdin.write(
            json.dumps({"command": command, "count": len(original)}).encode() + b"\n"
        )
        for path, content in original.items():
            data = base64.b64encode(content.encode()).decode()
            child.stdin.write(json.dumps([path, data]).encode() + b"\n")
            await child.stdin.drain()
        child.stdin.close()

    try:
        out, _, _, _ = await asyncio.wait_for(
            asyncio.gather(
                _bounded(child.stdout, 7 * 1024**2),
                _bounded(child.stderr, 64000),
                feed(),
                child.wait(),
            ),
            24,
        )
    finally:
        if child.returncode is None:
            child.kill()
            await child.wait()
            cleanup = await resources.async_process(
                [*base, "rm", "-f", name], stdout=-3, stderr=-3
            )
            await asyncio.wait_for(cleanup.wait(), 5)
    if child.returncode:
        raise ValueError(
            f"隔离环境运行失败或结果包含链接、超限文件。需要本机 {image} 镜像，未写回。"
        )
    return merge(files, original, json.loads(out), runtime)
