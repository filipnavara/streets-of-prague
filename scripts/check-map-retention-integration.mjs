// Exercise the real CLI against isolated fake command-line services; no network/R2.
import assert from 'node:assert/strict';
import { copyFileSync, mkdirSync, mkdtempSync, readFileSync, symlinkSync, writeFileSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { join, resolve } from 'node:path';
import { spawnSync } from 'node:child_process';
import { retained } from './lib/map-retention.mjs';
const work = mkdtempSync(join(tmpdir(), 'streets-retention-test-'));
mkdirSync(join(work, 'scripts/lib'), { recursive: true });
mkdirSync(join(work, 'bin'));
mkdirSync(join(work, 'deploy'));
writeFileSync(join(work,'deploy/data-history'),'2026-11-15\n2026-11-19\n2026-11-27b\n');
for (const name of ['map-retention.mjs', 'lib/map-retention.mjs']) copyFileSync(resolve('scripts', name), join(work, 'scripts', name));
const mock = `#!/usr/bin/env node
import {readFileSync, writeFileSync, mkdirSync} from 'node:fs';
import {basename,join} from 'node:path';
const file=process.env.RETENTION_FIXTURE, s=JSON.parse(readFileSync(file)), cmd=basename(process.argv[1]), a=process.argv.slice(2), arg=(key)=>a[a.indexOf(key)+1];
s.calls.push([cmd,...a]);
const save=()=>writeFileSync(file,JSON.stringify(s));
const out=(v)=>console.log(JSON.stringify(v));
if(cmd==='curl') {
 const url=a.find(v=>v.startsWith('https://api.cloudflare.com'));
 if(!url) out(s.live[a.at(-1).includes('beta.')?'beta':'prod']);
 else {
  if(!readFileSync(0,'utf8').includes('Authorization: Bearer fixture-token')) throw Error('Missing bearer header on stdin');
  const method=arg('--request');let result;
  if(url.endsWith('/lock')) {
   if(method==='PUT') s.rules=JSON.parse(readFileSync(arg('--data-binary').slice(1))).rules;
   result={rules:s.rules};
  } else if(method==='POST') {
   const prefix=JSON.parse(readFileSync(arg('--data-binary').slice(1))).prefix;
   s.job={id:'fixture-job',jobType:'prefixDelete',status:'COMPLETED',prefixDelete:{prefix,deletedObjects:1}};
   s.job.id='fixture-'+prefix.replaceAll('/','-');s.jobsById??={};s.jobsById[s.job.id]=s.job;
   s.folders=s.folders.filter(f=>f+'/'!==prefix);result=s.job;
  } else result=s.jobsById?.[url.split('/').at(-1)]??s.job;
  out({success:true,result});
 }
}
else if(cmd==='cf') {
 if(a[2]==='jobs') {
  if(a.includes('--dry-run')) out({preview:true});
  else if(a[3]==='get') out(s.jobsById?.[a[4]]??s.job);
  else {
   const prefix=arg('--prefix');
   s.job={id:'fixture-job',jobType:'prefixDelete',status:s.behavior==='job-failure'?'FAILED':s.behavior==='job-stale'?'RUNNING':'COMPLETED',prefixDelete:{prefix:s.behavior==='bad-prefix'?'':prefix,deletedObjects:1}};
   s.job.id='fixture-'+prefix.replaceAll('/','-');s.jobsById??={};s.jobsById[s.job.id]=s.job;
   if(['COMPLETED','RUNNING'].includes(s.job.status)) s.folders=s.folders.filter(f=>f+'/'!==prefix);
   out(s.job);
  }
 } else if(a[3]==='get') out({rules:s.rules});
 else if(a.includes('--dry-run')) out({preview:true});
 else if(s.behavior==='lock-abort'||!a.includes('--force')) console.log('Aborted.');
 else {s.rules=JSON.parse(readFileSync(arg('--rules').slice(1)));out({rules:s.rules});}
} else if(cmd==='rclone') {
 if(a[0]==='config') out({streets:{type:'s3', endpoint:'https://7756b12931ecfb3900a31049e157d706.r2.cloudflarestorage.com',access_key_id:'test',secret_access_key:'test'}});
 else if(a[0]==='cat') out(s.state);
 else if(a[0]==='lsf') console.log([...s.folders,'_retention'].map(f=>f+'/').join('\\n'));
 else if(a[0]==='purge') s.folders=s.folders.filter(f=>!a[1].endsWith('/'+f));
 else throw Error('Unexpected rclone call');
} else if(cmd==='aws') {
 const key=arg('--key');
 if(a[1]==='put-object') {
  const v=JSON.parse(readFileSync(arg('--body')));
  if(key.endsWith('deploy.lock')) {if(s.lock){save();process.exit(12);} s.lock=v;}
  else s.state=v;
  out({ETag:'test'});
 } else if(a[1]==='get-object') {
  const v=key.endsWith('deploy.lock')?s.lock:s.behavior==='bad-index'?{}:{format:2,tiles:['tile']};
  writeFileSync(a[a.indexOf('--endpoint-url')-1],JSON.stringify(v));out({ETag:'test'});
 } else if(a[1]==='list-objects-v2') {const prefix=arg('--prefix');out({Contents:s.folders.includes(prefix.slice(0,-1))?[{Key:prefix+'tile'}]:[]});}
 else if(a[1]==='list-multipart-uploads') out({Uploads:[]});
 else if(a[1]==='delete-object') {s.lock=null;out({});}
 else throw Error('Unexpected AWS call');
} else if(cmd==='bash') {
 if(s.behavior==='failure') {save();process.exit(17);}
 const channel=a[0].includes('-beta')?'beta':'prod', map=s.newMap||s.state[channel].current;
 const v={game:'fixture-build',map};
 mkdirSync(channel==='beta'?'dist-cf-beta':'dist-cf',{recursive:true});
 writeFileSync(join(channel==='beta'?'dist-cf-beta':'dist-cf','version.json'),JSON.stringify(v));
 s.live[channel]=s.behavior==='bad-live'?{game:'broken'}:v;
} else throw Error('Unexpected command '+cmd);
save();
`;
writeFileSync(join(work, 'mock.mjs'), mock, { mode: 0o755 });
for (const cmd of ['aws', 'cf', 'rclone', 'curl', 'bash']) symlinkSync(join(work, 'mock.mjs'), join(work, 'bin', cmd));
const initial = { schema: 1, prod: { current: '2026-11-19', previous: '2026-11-15' }, beta: { current: 'beta-99a85aec8b20', previous: 'beta-efe4733a1e2e' } };
function scenario(name, options, expectedStatus) {
 const fixture = join(work, `${name}.json`);
 const s = { state: structuredClone(initial), live: { prod: {game:'old',map:initial.prod.current}, beta: {game:'old',map:initial.beta.current} }, folders: [...retained(initial), '2026-10-02', 'beta-27205fdd273b', ...(options.newMap ? [options.newMap] : [])], rules: [], calls: [], ...options };
 writeFileSync(fixture, JSON.stringify(s));
 const env={...process.env, PATH:join(work,'bin')+':'+process.env.PATH,RETENTION_FIXTURE:fixture};
 delete env.R2_REMOTE;
 delete env.R2_CF_TRANSPORT;
 delete env.R2_CLEANUP_WORKERS;
 if(options.workers) env.R2_CLEANUP_WORKERS=String(options.workers);
 if(options.transport) {env.R2_CF_TRANSPORT=options.transport;env.CLOUDFLARE_API_TOKEN='fixture-token';}
 const args=options.mode==='upload'?['upload','scripts/upload-data.sh',options.uploadMap,'--resume']:['cleanup','plan'].includes(options.mode)?[options.mode]:['deploy','beta','scripts/deploy-cloudflare-beta.sh'];
 const r=spawnSync(process.execPath,[join(work,'scripts/map-retention.mjs'),...args],{env,encoding:'utf8'});
 assert.equal(r.status,expectedStatus,`${name}: ${r.stdout}\n${r.stderr}`);
 return JSON.parse(readFileSync(fixture));
}
let s=scenario('success',{newMap:'beta-f2f6699f4fb0'},0);
assert.deepEqual(s.state.beta,{current:'beta-f2f6699f4fb0',previous:initial.beta.current});
assert.deepEqual(s.folders.sort(),retained(s.state));
assert.equal(s.rules.length,4);assert.equal(s.lock,null);
const update=s.calls.findIndex(c=>c[0]==='cf'&&c[4]==='replace'&&!c.includes('--dry-run'));
const purge=s.calls.findIndex(c=>c[0]==='cf'&&c[3]==='jobs'&&c[4]==='create'&&!c.includes('--dry-run'));
assert.ok(update>=0&&purge>update,'locks must protect retained maps before deletion');
s=scenario('code-only',{},0);
assert.deepEqual(s.state,initial);assert.equal(s.lock,null);
for(const behavior of ['failure','bad-live']) {
 s=scenario(behavior,{behavior,newMap:'beta-f2f6699f4fb0'},1);
 assert.deepEqual(s.state,initial);assert.equal(s.lock,null);
 assert.ok(!s.calls.some(c=>c[0]==='cf'&&c[3]==='jobs'&&c[4]==='create'&&!c.includes('--dry-run')));
}
s=scenario('busy',{lock:{token:'other-machine'},mode:'cleanup'},1);
assert.equal(s.lock.token,'other-machine');
assert.ok(!s.calls.some(c=>c[0]==='cf'&&c[3]==='jobs'&&c[4]==='create'&&!c.includes('--dry-run')));
s=scenario('live-mismatch',{mode:'cleanup',live:{prod:{game:'unknown',map:'2026-11-12'},beta:{game:'old',map:initial.beta.current}}},1);
assert.equal(s.lock,null);assert.ok(!s.calls.some(c=>c[0]==='cf'&&c[3]==='jobs'&&c[4]==='create'&&!c.includes('--dry-run')));
for(const behavior of ['lock-abort','bad-index']) {
 s=scenario(behavior,{behavior,mode:'cleanup'},1);
 assert.equal(s.lock,null);assert.ok(!s.calls.some(c=>c[0]==='cf'&&c[3]==='jobs'&&c[4]==='create'&&!c.includes('--dry-run')));
}
s=scenario('read-only-plan',{mode:'plan'},0);
assert.ok(!s.calls.some(c=>c[0]==='aws'||c[0]==='cf'||(c[0]==='cf'&&c[3]==='jobs'&&c[4]==='create'&&!c.includes('--dry-run'))));
for(const behavior of ['bad-prefix','job-failure']) {
 s=scenario(behavior,{behavior,mode:'cleanup'},1);
 assert.equal(s.lock,null);
 assert.deepEqual(s.state.prod,initial.prod);
 assert.deepEqual(s.state.beta,initial.beta);
}
s=scenario('resume-job',{mode:'cleanup',state:{...initial,jobs:{'2026-10-02':'saved-job'}},job:{id:'saved-job',jobType:'prefixDelete',status:'COMPLETED',prefixDelete:{prefix:'2026-10-02/',deletedObjects:1}},folders:[...retained(initial),'beta-27205fdd273b']},0);
assert.equal(s.state.jobs,undefined);assert.equal(s.lock,null);
s=scenario('lagging-job-status',{mode:'cleanup',behavior:'job-stale'},0);
assert.deepEqual(s.folders.sort(),retained(s.state));
s=scenario('parallel-jobs',{mode:'cleanup',transport:'curl',workers:4,folders:[...retained(initial),'2026-10-02','2026-10-03','2026-10-26','2026-11-02','beta-27205fdd273b']},0);
assert.deepEqual(s.folders.sort(),retained(s.state));assert.equal(s.lock,null);assert.equal(s.state.jobs,undefined);
s=scenario('pruned-upload-name',{mode:'upload',uploadMap:'2026-11-27b'},1);
assert.deepEqual(s.state,initial);assert.equal(s.lock,null);assert.ok(!s.calls.some(c=>c[0]==='bash'));
s=scenario('curl-transport',{transport:'curl',newMap:'beta-f2f6699f4fb0'},0);
assert.deepEqual(s.folders.sort(),retained(s.state));assert.equal(s.lock,null);
assert.ok(!JSON.stringify(s.calls).includes('fixture-token'),'bearer token must not appear in child arguments');
console.log('Retention CLI integration: verified deploy, code-only deploy, failed deploy, invalid live version, concurrent lock, live-state mismatch, aborted lock update, missing index, foreign job prefix, failed job, read-only plan, completed-job recovery, empty-folder verification, parallel jobs, pruned version-name refusal and curl fallback passed.');
