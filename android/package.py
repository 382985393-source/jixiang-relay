"""Build a signed Android package with the platform tools. See README.md."""
from pathlib import Path
import argparse
import hashlib
import os
import subprocess
import zipfile

ROOT = Path(__file__).resolve().parent
ZXING = '71de5d89341b5fcf5dd89da7f44e84d825d0e084cdf3ec77c9abe26b0f0ceb13'
R8 = '58366f77067207c39a17d469de7b05701d2877212a9c55201bcb0af43e59e903'


def build(args):
    tools, sdk = args.tools.resolve(), args.platform.resolve() / 'android.jar'
    jar, work, apk = args.zxing.resolve(),args.work.resolve(),args.apk.resolve()
    if hashlib.sha256(jar.read_bytes()).hexdigest() != ZXING:
        raise SystemExit('ZXing 校验失败 / ZXing hash mismatch')
    if hashlib.sha256(args.r8.read_bytes()).hexdigest() != R8:
        raise SystemExit('R8 校验失败 / R8 hash mismatch')
    if not os.getenv('JX_STORE_PASS') or apk.exists() or work.exists():
        raise SystemExit('请设置签名环境变量并使用新目录 / Set signing credentials and use a new output path')
    work.mkdir(parents=True)
    classes=work/'classes'
    classes.mkdir()
    (work/'dex').mkdir()
    ext = '.exe' if os.name=='nt' else ''
    aapt=tools/('aapt2'+ext)
    def run(*cmd):
        subprocess.run(list(map(str,cmd)),cwd=work,check=True)
    run(aapt,'compile','--dir',ROOT/'res','-o','res.zip')
    run(aapt,'link','-I',sdk,'--manifest',ROOT/'AndroidManifest.xml','--java','gen',
        '-A',ROOT/'assets','-o','resources.apk','res.zip')
    sources=sorted((ROOT/'src').glob('*.java'))+sorted((work/'gen').rglob('*.java'))
    run('javac','--release','8','-encoding','UTF-8','-g:source,lines','-classpath',
        os.pathsep.join(map(str,[sdk,jar])),'-d',classes,*sources)
    with zipfile.ZipFile(work/'application.jar','x') as app:
        for item in sorted(classes.rglob('*.class')):
            app.write(item,item.relative_to(classes).as_posix())
    run('java','-cp',args.r8.resolve(),'com.android.tools.r8.D8','--release',
        '--min-api','26','--lib',sdk,'--output','dex','application.jar',jar)
    with zipfile.ZipFile(work/'resources.apk','a') as unsigned:
        unsigned.write(ROOT.parent/'NOTICE.md','assets/Jixiang-NOTICE.md',compress_type=zipfile.ZIP_DEFLATED)
        unsigned.write(ROOT.parent/'LICENSE','assets/Jixiang-LICENSE.txt',compress_type=zipfile.ZIP_DEFLATED)
        for item in sorted((work/'dex').glob('*.dex')):
            unsigned.write(item,item.name,compress_type=zipfile.ZIP_DEFLATED)
    run(tools/('zipalign'+ext),'-p','4','resources.apk','aligned.apk')
    signer=['java','-jar',tools/'lib'/'apksigner.jar']
    run(*signer,'sign','--ks',args.keystore.resolve(),'--ks-key-alias',args.alias,
        '--ks-pass','env:JX_STORE_PASS','--key-pass','env:JX_STORE_PASS',
        '--v1-signing-enabled','false','--v2-signing-enabled','true',
        '--v3-signing-enabled','true','--v4-signing-enabled','false',
        '--out',apk,'aligned.apk')
    run(*signer,'verify','--verbose',apk)
    run(tools/('zipalign'+ext),'-c','4',apk)
    print(apk.name,hashlib.sha256(apk.read_bytes()).hexdigest())


if __name__=='__main__':
    p=argparse.ArgumentParser()
    for arg in ('tools','platform','zxing','r8','work','apk','keystore'):
        p.add_argument('--'+arg,required=True,type=Path)
    p.add_argument('--alias',required=True)
    build(p.parse_args())
