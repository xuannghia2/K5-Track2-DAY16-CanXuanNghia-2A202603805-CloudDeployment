"""Build the lab image with disposable CodeBuild resources, without sending .env."""
import io, json, os, re, subprocess, sys, time, uuid, zipfile
from pathlib import Path
import boto3

ROOT = Path(__file__).resolve().parents[1]
repository, release = sys.argv[1:3]
verify = len(sys.argv)>3 and sys.argv[3]=='--verify'
url, security_group = sys.argv[4:6] if verify else ('','')
if verify and (not re.fullmatch(r'http://[0-9.]+:8080',url) or not re.fullmatch(r'sg-[a-f0-9]+',security_group)):
    raise SystemExit('Invalid verification target')
match = re.fullmatch(r'(\d{12})\.dkr\.ecr\.([a-z0-9-]+)\.amazonaws\.com/(day16-[a-z0-9-]+)', repository)
if not match or not re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9._-]{0,60}', release):
    raise SystemExit('Invalid remote build target')
account, region, repo = match.groups()
credentials = json.loads(subprocess.check_output([os.environ['AWSCLI_BIN'], 'configure', 'export-credentials', '--profile', os.environ['AWS_PROFILE'], '--format', 'process'], text=True))
session = boto3.Session(aws_access_key_id=credentials['AccessKeyId'], aws_secret_access_key=credentials['SecretAccessKey'], aws_session_token=credentials['SessionToken'], region_name=region)
if session.client('sts').get_caller_identity()['Account'] != account:
    raise SystemExit('Build account does not match repository')
s3, iam, cb, logs = [session.client(service) for service in ('s3','iam','codebuild','logs')]
name = 'day16-build-' + uuid.uuid4().hex[:12]
bucket = name + '-' + account
log_group = '/aws/codebuild/' + name
record = ROOT / '.evidence-private' / (name + '.json')
record.parent.mkdir(exist_ok=True)
resources = {'mode':'verify' if verify else 'build','name':name,'bucket':bucket,'region':region,'repository':repository,'release':release,'build_id':None}
record.write_text(json.dumps(resources,indent=2))
created = set()
status = None
cleanup_errors = []

def cleanup(label, action):
    try:
        action()
        print('remote_build_cleanup '+label, flush=True)
    except Exception as error:
        cleanup_errors.append(label+': '+type(error).__name__)
        print('REMOTE_BUILD_CLEANUP_FAILED '+label+' '+type(error).__name__, flush=True)

try:
    source = io.BytesIO()
    with zipfile.ZipFile(source,'w',zipfile.ZIP_DEFLATED) as archive:
        for filename in (('smoke.py',) if verify else ('Dockerfile','pyproject.toml','uv.lock','main.py','llm.py','read_key.py','index.html')):
            archive.write(ROOT/'app'/filename, filename)
    kwargs = {'Bucket':bucket}
    if region != 'us-east-1': kwargs['CreateBucketConfiguration']={'LocationConstraint':region}
    s3.create_bucket(**kwargs); created.add('bucket')
    s3.put_public_access_block(Bucket=bucket,PublicAccessBlockConfiguration={key:True for key in ('BlockPublicAcls','IgnorePublicAcls','BlockPublicPolicy','RestrictPublicBuckets')})
    s3.put_object(Bucket=bucket,Key='source.zip',Body=source.getvalue(),ServerSideEncryption='AES256')
    trust={'Version':'2012-10-17','Statement':[{'Effect':'Allow','Principal':{'Service':'codebuild.amazonaws.com'},'Action':'sts:AssumeRole','Condition':{'StringEquals':{'aws:SourceAccount':account}}}]}
    role=iam.create_role(RoleName=name,AssumeRolePolicyDocument=json.dumps(trust),Tags=[{'Key':'course','Value':'day16'}])['Role']; created.add('role')
    policy={'Version':'2012-10-17','Statement':[
        {'Effect':'Allow','Action':['s3:GetBucketLocation','s3:GetBucketAcl'],'Resource':'arn:aws:s3:::'+bucket},
        {'Effect':'Allow','Action':['s3:GetObject','s3:GetObjectVersion'],'Resource':'arn:aws:s3:::'+bucket+'/source.zip'},
        {'Effect':'Allow','Action':['logs:CreateLogStream','logs:PutLogEvents'],'Resource':f'arn:aws:logs:{region}:{account}:log-group:{log_group}:*'},
        {'Effect':'Allow','Action':'ecr:GetAuthorizationToken','Resource':'*'},
        {'Effect':'Allow','Action':['ecr:BatchCheckLayerAvailability','ecr:InitiateLayerUpload','ecr:UploadLayerPart','ecr:CompleteLayerUpload','ecr:PutImage','ecr:BatchGetImage','ecr:GetDownloadUrlForLayer'],'Resource':f'arn:aws:ecr:{region}:{account}:repository/{repo}'}]}
    if verify:
        policy['Statement']=policy['Statement'][:3]+[{'Effect':'Allow','Action':['ec2:AuthorizeSecurityGroupIngress','ec2:RevokeSecurityGroupIngress'],'Resource':f'arn:aws:ec2:{region}:{account}:security-group/{security_group}'}]
    iam.put_role_policy(RoleName=name,PolicyName='LabImageBuild',PolicyDocument=json.dumps(policy)); created.add('policy')
    logs.create_log_group(logGroupName=log_group,tags={'course':'day16'}); created.add('logs')
    buildspec={'version':0.2,'phases':{'pre_build':{'commands':[f'aws ecr get-login-password --region {region} | docker login --username AWS --password-stdin {repository.split("/")[0]}']},'build':{'commands':[f'docker buildx build --platform linux/amd64 --provenance=false --push --tag {repository}:{release} .']}}}
    if verify:
        authorize=f'''python3 -c 'import json,os,subprocess; p=[{{"IpProtocol":"tcp","FromPort":8080,"ToPort":8080,"IpRanges":[{{"CidrIp":os.environ["TEST_CIDR"],"Description":"day16-remote-test"}}]}}]; subprocess.run(["aws","ec2","authorize-security-group-ingress","--region","{region}","--group-id","{security_group}","--ip-permissions",json.dumps(p)],check=True)' '''
        buildspec={'version':0.2,'phases':{'pre_build':{'commands':['TEST_CIDR="$(curl -4fsS https://checkip.amazonaws.com)/32"; export TEST_CIDR',authorize]},'build':{'commands':[f'DAY16_SERVICE_URL={url} python3 smoke.py']},'post_build':{'commands':[f'aws ec2 revoke-security-group-ingress --region {region} --group-id {security_group} --protocol tcp --port 8080 --cidr "$TEST_CIDR"']}}}
    for attempt in range(8):
        try:
            cb.create_project(name=name,source={'type':'S3','location':bucket+'/source.zip','buildspec':json.dumps(buildspec)},artifacts={'type':'NO_ARTIFACTS'},environment={'type':'LINUX_CONTAINER','image':'aws/codebuild/standard:7.0','computeType':'BUILD_GENERAL1_SMALL','privilegedMode':not verify},serviceRole=role['Arn'],timeoutInMinutes=10,queuedTimeoutInMinutes=10,logsConfig={'cloudWatchLogs':{'status':'ENABLED','groupName':log_group}},tags=[{'key':'course','value':'day16'}])
            created.add('project'); break
        except cb.exceptions.InvalidInputException:
            if attempt == 7: raise
            time.sleep(5)
    build=cb.start_build(projectName=name)['build']
    resources['build_id']=build['id']; record.write_text(json.dumps(resources,indent=2))
    previous=None
    for _ in range(150):
        build=cb.batch_get_builds(ids=[build['id']])['builds'][0]
        status=build['buildStatus']
        phase=build.get('currentPhase','unknown')
        if phase != previous:
            print('REMOTE_BUILD phase='+phase+' status='+status,flush=True); previous=phase
        if status != 'IN_PROGRESS': break
        time.sleep(8)
    if status == 'IN_PROGRESS': raise TimeoutError('Remote build exceeded monitoring limit')
    stream=build.get('logs',{}).get('streamName')
    if stream:
        events=[]; token=None
        while True:
            query={'logGroupName':log_group,'logStreamName':stream,'startFromHead':True}
            if token: query['nextToken']=token
            response=logs.get_log_events(**query)
            events.extend(event['message'] for event in response['events'])
            new_token=response.get('nextForwardToken')
            if new_token==token: break
            token=new_token
        record.with_suffix('.log').write_text('\n'.join(events),encoding='utf-8')
        if verify:
            for event in events:
                for line in event.splitlines():
                    if line.startswith('DAY16_SMOKE '): print(line,flush=True)
    if status != 'SUCCEEDED':
        for phase in build.get('phases',[]):
            for context in phase.get('contexts',[]): print(context.get('message','')[:500],flush=True)
        raise RuntimeError('CodeBuild finished '+status)
    print('REMOTE_BUILD_SUCCEEDED release='+release,flush=True)
finally:
    if resources['build_id'] and status in (None,'IN_PROGRESS'):
        try:
            cb.stop_build(id=resources['build_id'])
            for _ in range(30):
                state=cb.batch_get_builds(ids=[resources['build_id']])['builds'][0]['buildStatus']
                if state != 'IN_PROGRESS': break
                time.sleep(2)
            else: raise RuntimeError('Build still running')
        except Exception as error: cleanup_errors.append('stop_build: '+type(error).__name__)
    if verify:
        ec2=session.client('ec2')
        try:
            group=ec2.describe_security_groups(GroupIds=[security_group])['SecurityGroups'][0]
            for permission in group.get('IpPermissions',[]):
                for ip_range in permission.get('IpRanges',[]):
                    if ip_range.get('Description')=='day16-remote-test':
                        cleanup('verification_ingress',lambda r=ip_range,p=permission:ec2.revoke_security_group_ingress(GroupId=security_group,IpPermissions=[{'IpProtocol':p['IpProtocol'],'FromPort':p['FromPort'],'ToPort':p['ToPort'],'IpRanges':[r]}]))
        except Exception as error: cleanup_errors.append('verification_ingress: '+type(error).__name__)
    if 'project' in created: cleanup('project',lambda:cb.delete_project(name=name))
    if 'logs' in created: cleanup('logs',lambda:logs.delete_log_group(logGroupName=log_group))
    if 'policy' in created: cleanup('policy',lambda:iam.delete_role_policy(RoleName=name,PolicyName='LabImageBuild'))
    if 'role' in created: cleanup('role',lambda:iam.delete_role(RoleName=name))
    if 'bucket' in created:
        cleanup('source',lambda:s3.delete_object(Bucket=bucket,Key='source.zip'))
        cleanup('bucket',lambda:s3.delete_bucket(Bucket=bucket))
    resources['cleanup_errors']=cleanup_errors
    record.write_text(json.dumps(resources,indent=2))
    if cleanup_errors: raise RuntimeError('Remote build cleanup incomplete; inspect private receipt')