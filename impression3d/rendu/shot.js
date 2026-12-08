const {chromium}=require('playwright');const http=require('http');const fs=require('fs');const path=require('path');
const root=__dirname; // sert rendu/ : asm/, node_modules/ et sortie -> ../sortie
const srv=http.createServer((q,r)=>{const f=path.join(root,decodeURIComponent(q.url.split('?')[0].split('#')[0]));
 fs.readFile(f,(e,d)=>{if(e){r.writeHead(404);r.end();return;}r.writeHead(200,{'Content-Type':f.endsWith('.js')?'text/javascript':f.endsWith('.html')?'text/html':'application/octet-stream'});r.end(d);});}).listen(8765);
(async()=>{const scenes=JSON.parse(fs.readFileSync(process.argv[2]));
 const b=await chromium.launch({args:['--use-gl=angle','--use-angle=swiftshader','--enable-unsafe-swiftshader']});
 for(const [out,q] of Object.entries(scenes)){const p=await b.newPage({viewport:{width:q.w||1200,height:q.h||900}});
  p.on('console',m=>{if(m.type()==='error')console.log(out,m.text())});
  await p.goto('http://localhost:8765/render.html#'+encodeURIComponent(JSON.stringify(q)));
  await p.waitForFunction(()=>document.title==='done',null,{timeout:120000});
  await p.screenshot({path:out});await p.close();console.log('ok',out);}
 await b.close();srv.close();})();
