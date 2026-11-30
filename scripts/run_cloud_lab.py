"""Run the AWS CLI lab and always clean up its infrastructure after evidence capture."""
import datetime,json,os,re,subprocess,sys,time,urllib.request
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
os.chdir(ROOT)
env=os.environ.copy()
env.update(AWS_PROFILE='day16-lab',AWS_REGION='ap-southeast-2',LAB_NAME='day16-nghiacx-cli',AWS_BUILD_MODE='codebuild',AWS_VERIFY_MODE='codebuild',AWSCLI_BIN='D:/VinAI/.tools/awscli/extracted/Amazon/AWSCLIV2/aws.exe',PYTHONUTF8='1')
env['PATH']=str(ROOT/'.local-tools')+os.pathsep+'D:/Git/bin'+os.pathsep+env['PATH']
BASH='D:/Git/bin/bash.exe'
run_dir=ROOT/'.evidence-private'/datetime.datetime.now(datetime.timezone.utc).strftime('aws-%Y%m%dT%H%M%SZ')
run_dir.mkdir(parents=True)
proof={'cloud':'AWS','method':'CLI / CloudFormation; image built and API verified by disposable CodeBuild','lab':env['LAB_NAME'],'region':env['AWS_REGION'],'release':'v1','cloud_verified':False,'cleanup_ok':False,'run_dir':str(run_dir)}
(run_dir/'proof.json').write_text(json.dumps(proof,indent=2))

def execute(action,label=None):
    label=label or action
    print('LAB_STEP '+label,flush=True)
    with (run_dir/(label+'.txt')).open('w',encoding='utf-8') as log:
        process=subprocess.Popen([BASH,'aws/lab.sh',action]+(['v1'] if action=='deploy' else []),env=env,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,text=True,encoding='utf-8',errors='replace')
        lines=[]
        for line in process.stdout:
            log.write(line);log.flush();lines.append(line)
            print(line,end='',flush=True)
        process.wait()
    return process.returncode,''.join(lines)

try:
    with urllib.request.urlopen('https://checkip.amazonaws.com',timeout=15) as response:
        ip=response.read().decode().strip()
    if not re.fullmatch(r'\d{1,3}(?:\.\d{1,3}){3}',ip):raise RuntimeError('Could not identify public IPv4')
    env['STUDENT_CIDR']=ip+'/32'
    code,deploy=execute('deploy')
    if code:raise RuntimeError('Deploy failed; inspect deploy.txt')
    digest=re.search(r'sha256:[a-f0-9]{64}',deploy)
    if not digest:raise RuntimeError('Missing deployed image digest')
    proof['image_digest']=digest.group()
    smoke=None
    for attempt in range(3):
        code,verify=execute('verify','verify-'+str(attempt+1))
        if code==0:
            for line in verify.splitlines():
                if line.startswith('DAY16_SMOKE '):smoke=json.loads(line.removeprefix('DAY16_SMOKE '))
            if smoke:break
        if attempt<2:time.sleep(10)
    if not smoke:raise RuntimeError('Cloud API verification failed')
    proof['smoke']=smoke
    matching=None
    for attempt in range(8):
        code,log=execute('logs','logs-'+str(attempt+1))
        matching=next((line for line in log.splitlines() if 'chat_ok ' in line and 'request_id='+smoke['request_id'] in line and 'version='+smoke['version'] in line),None)
        if code==0 and matching:break
        time.sleep(5)
    if not matching:raise RuntimeError('No matching CloudWatch chat_ok log')
    proof['matching_log']=matching
    proof['cloud_verified']=True
    print('CLOUD_EVIDENCE_MATCHED request_id='+smoke['request_id'],flush=True)
except Exception as error:
    proof['error']=str(error)
    print('LAB_ERROR '+str(error),flush=True)
finally:
    code,cleanup=execute('destroy')
    proof['cleanup_ok']=code==0 and ('cleanup_ok lab='+env['LAB_NAME']) in cleanup
    (run_dir/'proof.json').write_text(json.dumps(proof,ensure_ascii=False,indent=2),encoding='utf-8')
    print('LAB_RESULT '+json.dumps({'verified':proof['cloud_verified'],'cleanup_ok':proof['cleanup_ok'],'proof_file':str(run_dir/'proof.json')}),flush=True)
if not(proof['cloud_verified'] and proof['cleanup_ok']):sys.exit(1)